"""Run the audited CurNM sampling adaptation with the unchanged R6 link predictor."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch.nn import functional as F

from r6_wiki_control_contract import BACKBONE, K, SEEDS, Wikipedia, atomic_json, ranges, require, sha
from r6_wiki_control_samplers import Samplers, StrictNeighbors
from r6_wiki_control_train import (CONFIG, SOURCE_FILES, commit, embed, eval_range, logits, metrics, reference,
                                  save_tensor, seed_all, snapshot)
from r6_wiki_curnm_adapter import (PROPOSALS, REVISION, PINNED, CurNMHistory, GateLearner, annealer,
                                  refresh_cache, select_with_ring, upstream)


def group_ap(scores, labels):
    order = np.argsort(-scores, kind="stable")
    scores, labels = scores[order], labels[order]
    groups = np.r_[np.flatnonzero(scores[:-1] != scores[1:]), len(scores) - 1]
    hits = np.cumsum(labels)[groups]
    return float(np.sum(np.diff(np.r_[0, hits]) / hits[-1] * hits / (groups + 1)))


def training_ap(model, graph, data, seed, epoch):
    """The native adaptive schedule uses training AP, evaluated with random negatives."""
    model.eval()
    model.memory.__init_memory__()
    random = Samplers(data, seed + 1541, epoch, "random", CONFIG["epochs"])
    aps, positions = [], 0
    with torch.no_grad():
        for sl in ranges(data.ts, 0, data.train_end, CONFIG["batch"]):
            src, dst, ts = data.src[sl], data.dst[sl], data.ts[sl]
            _, rows = random.select(sl)
            random_d = rows[:, 0]
            allowed = random_d != 0
            n = int(allowed.sum())
            if n:
                s, d, t = src[allowed], dst[allowed], ts[allowed]
                z = logits(model, graph, snapshot(model), np.tile(s, 2), np.r_[d, random_d[allowed]],
                           np.tile(t, 2), False)
                aps.append(group_ap(z.cpu().numpy(), np.r_[np.ones(n), np.zeros(n)]))
                positions += n
            commit(model, src, dst, ts, np.arange(sl.start + 1, sl.stop + 1))
    return float(np.mean(aps)), positions


def model_embeddings(model, graph, data, sl, proposals, valid):
    src, pos, ts = data.src[sl][valid], data.dst[sl][valid], data.ts[sl][valid]
    n = len(src)
    model.eval()
    try:
        with torch.no_grad():
            emb = embed(model, graph, snapshot(model), np.r_[src, pos, proposals[valid].ravel()],
                        np.r_[ts, ts, np.repeat(ts, PROPOSALS)], reduced=False)
            a, b, c = emb[:n], emb[n:2 * n], emb[2 * n:].reshape(n, PROPOSALS, -1)
            pred = model.affinity_score(a.repeat_interleave(PROPOSALS, dim=0), c.flatten(0, 1))
            return a, b, c, pred.reshape(n, PROPOSALS).cpu().numpy()
    finally:
        model.train()


def capture(model):
    m, t, messages = model.memory.backup_memory()
    return m, t, {int(node): msgs for node, msgs in messages.items() if msgs}


def run(a):
    device = torch.device(a.device)
    require(a.pilot or device.type == "cuda", "Formal CUDA fit required")
    require(device.type != "cuda" or torch.cuda.is_available(), "CUDA is unavailable")
    seed_all(a.seed)
    d = Wikipedia(a.root)
    graph = StrictNeighbors(d)
    TGN = reference(a.backbone)
    ring, t2v, pred = upstream(a.curnm_source)
    model = TGN(graph, d.node, d.edge, device, n_layers=1, n_heads=2, dropout=.1, use_memory=True,
                message_function="identity", memory_dimension=d.node.shape[1], n_neighbors=CONFIG["neighbors"]).to(device)
    gate = GateLearner(d.node.shape[1], t2v, pred).to(device)
    opt = torch.optim.Adam((v for v in model.parameters() if v.requires_grad), lr=CONFIG["lr"])
    aux = torch.optim.Adam(gate.parameters(), lr=CONFIG["lr"])
    schedule = annealer(ring, CONFIG["epochs"])
    past = []
    cache = np.zeros((d.train_end, PROPOSALS // 2), dtype=np.int32)
    cache_start = None
    timings, best, best_epoch = [], (-1., -1.), -1
    path = a.output
    if a.pilot:
        require(not path.exists(), "New pilot directory required")
    path.mkdir(parents=True, exist_ok=True)
    require(not (path / "fit_receipt.json").exists(), "Fit already finalized")
    script_dir = Path(__file__).parent
    identity = {"seed": a.seed, "method": "curnm", "backbone": BACKBONE, "config": CONFIG,
                "training_track": "controlled_sampling_adaptation",
                "curnm_rev": REVISION, "pinned_components": PINNED,
                "scripts": {p: sha(script_dir / p) for p in (*SOURCE_FILES, Path(__file__).name, "r6_wiki_curnm_adapter.py")},
                "environment": {"torch": str(torch.__version__), "cuda": torch.version.cuda, "device": str(device),
                                "gpu": torch.cuda.get_device_name(device) if device.type == "cuda" else None}}
    resume = path / "resume.pt"
    if resume.is_file():
        s = torch.load(resume, map_location="cpu", weights_only=True)
        require(s["identity"] == identity, "Incompatible CurNM checkpoint")
        model.load_state_dict(s["model"])
        gate.load_state_dict(s["sampler"])
        opt.load_state_dict(s["optimizer"])
        aux.load_state_dict(s["sampler_optimizer"])
        schedule.metrics, schedule.thres = s["annealer"]
        timings, best, best_epoch = s["timings"], tuple(s["best"]), s["best_epoch"]
        cache = s["cache"].numpy()
        past = [(nodes.numpy(), scores.numpy()) for nodes, scores in s["past"]]
        cache_start = s["cache_start"]
    for epoch in range(len(timings), CONFIG["epochs"]):
        if best_epoch >= 0 and epoch - best_epoch > CONFIG["patience"]:
            break
        begin = time.perf_counter()
        seed_all(a.seed * 1000 + epoch)
        model.train()
        model.memory.__init_memory__()
        if device.type == "cuda":
            torch.cuda.reset_peak_memory_stats(device)
        base = Samplers(d, a.seed, epoch, "random", CONFIG["epochs"])
        history = CurNMHistory(d, a.seed, epoch, cache)
        next_cache = cache.copy()
        stats = np.zeros((d.train_end, PROPOSALS), dtype=np.float32)
        proposals_seen = np.zeros((d.train_end, PROPOSALS), dtype=np.int32)
        hard_count = n_proposals = hist_count = reused = 0
        selector_s = 0.
        outer = float(schedule.get_threshold(epoch))
        if cache_start is None and outer <= .5:
            cache_start = epoch
        n_done = 0
        for number, sl in enumerate(ranges(d.ts, 0, d.train_end, CONFIG["batch"]), start=1):
            start = time.perf_counter()
            src, dst, ts = d.src[sl], d.dst[sl], d.ts[sl]
            _, random_dst = base.select(sl)
            valid = random_dst.any(axis=1)
            eligible = int(valid.sum())
            proposals, contact, last, hist, reused_count = history.draw(
                sl, random_dst, cache_start is not None and epoch > cache_start)
            hist_count += hist
            reused += reused_count
            selected = random_dst.copy()
            if eligible:
                s, p, n, scores = model_embeddings(model, graph, d, sl, proposals, valid)
                as_device = lambda x: torch.as_tensor(x, device=device, dtype=torch.float32)
                ranked, sam_loss = gate(s, p, n, as_device(ts[valid]), as_device(contact[valid]),
                                        as_device(last[valid]), epoch)
                require(bool(torch.isfinite(sam_loss)) and bool(torch.isfinite(ranked).all()), "Nonfinite CurNM selector")
                packed = np.zeros_like(contact)
                packed[valid] = ranked.detach().cpu().numpy()
                selected, hard = select_with_ring(ring.Ring, outer, packed, proposals, random_dst)
                n_proposals += eligible * PROPOSALS
                hard_count += hard
                aux.zero_grad(set_to_none=True)
                sam_loss.backward()
                aux.step()
                if cache_start is not None:
                    stats[sl][valid] = scores
                    proposals_seen[sl] = proposals
                    refresh_cache(history, sl, proposals, stats[sl], past, next_cache, epoch, CONFIG["epochs"])
            selector_s += time.perf_counter() - start
            candidate = selected.ravel() > 0
            z = logits(model, graph, snapshot(model), np.r_[src, np.repeat(src, K)[candidate]],
                       np.r_[dst, selected.ravel()[candidate]], np.r_[ts, np.repeat(ts, K)[candidate]], False)
            batch_size = len(src)
            loss = F.softplus(-z[:batch_size]).mean()
            if candidate.any():
                loss = loss + F.softplus(z[batch_size:]).mean()
            require(bool(torch.isfinite(loss)), "Nonfinite shared prediction loss")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            commit(model, src, dst, ts, np.arange(sl.start + 1, sl.stop + 1))
            n_done += batch_size
            if a.pilot and number >= a.pilot:
                if device.type == "cuda":
                    torch.cuda.synchronize(device)
                atomic_json(path / "pilot.json", {"status": "PILOT_ONLY", "method": "curnm",
                    "positives": n_done, "common_loss_slots": base.counters["loss_negative_slots"],
                    "selector_proposals": n_proposals, "selected_hard_slots": hard_count,
                    "historical_proposals": hist_count, "selector_s": selector_s,
                    "total_s": time.perf_counter() - begin, "test_scores_read": False, "identity": identity})
                return
        if device.type == "cuda":
            torch.cuda.synchronize(device)
        train_s = time.perf_counter() - begin
        hold = capture(model)
        start_ap = time.perf_counter()
        ap, ap_count = training_ap(model, graph, d, a.seed, epoch)
        ap_s = time.perf_counter() - start_ap
        schedule.record(ap)
        model.memory.restore_memory(hold)
        q, ranks, auc, val_s = eval_range(model, graph, d, "validation", reduced=False)
        selection, diag, diag_auc = metrics(d, q, ranks, auc)
        model.memory.restore_memory(hold)
        current = (selection[1], selection[0])
        row = {"epoch": epoch, "train_s": train_s, "selector_s": selector_s, "native_schedule_ap": ap,
               "native_schedule_ap_s": ap_s, "native_schedule_negatives": ap_count,
               "selector_proposals": n_proposals, "selected_hard_slots": hard_count,
               "historical_proposals": hist_count, "cache_slots_reused": reused, "outer_threshold": outer,
               "positive_count": n_done, "loss_negative_slots": base.counters["loss_negative_slots"],
               "validation_s": val_s, "selection_mrr": selection,
               "peak_bytes": torch.cuda.max_memory_allocated(device) if device.type == "cuda" else None}
        timings.append(row)
        if current > best:
            best, best_epoch = current, epoch
            save_tensor(path / "best.pt", {"identity": identity, "model": model.state_dict(),
                                          "train_end_memory": hold, "epoch": epoch})
            with (path / "validation_ranks.part").open("wb") as stream:
                np.savez_compressed(stream, event_index=q, ranks=ranks, auc=auc)
            (path / "validation_ranks.part").replace(path / "validation_ranks.npz")
            atomic_json(path / "best_validation.json", {"best_epoch": epoch, "selection_mrr": selection,
                        "diagnosis_mrr": diag, "diagnosis_auc": diag_auc, "checkpoint_sha256": sha(path / "best.pt"),
                        "validation_rank_sha256": sha(path / "validation_ranks.npz")})
        if cache_start is not None:
            past = [*past, (proposals_seen, stats)][-5:]
        cache = next_cache
        save_tensor(resume, {"identity": identity, "model": model.state_dict(), "optimizer": opt.state_dict(),
            "sampler": gate.state_dict(), "sampler_optimizer": aux.state_dict(), "sampler_epoch": epoch,
            "annealer": (list(schedule.metrics), float(schedule.thres)), "cache_start": cache_start,
            "cache": torch.from_numpy(cache), "past": [(torch.from_numpy(x), torch.from_numpy(y)) for x, y in past],
            "timings": timings, "best": best, "best_epoch": best_epoch})
        print(json.dumps(row, allow_nan=False), flush=True)
    atomic_json(path / "fit_receipt.json", {"status": "FIT_AND_VALIDATION_COMPLETE", "identity": identity,
        "epochs": timings, **json.loads((path / "best_validation.json").read_text(encoding="utf-8"))})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("backbone", type=Path)
    p.add_argument("curnm_source", type=Path)
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("output", type=Path)
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--pilot", type=int, choices=range(1, 21))
    run(p.parse_args())


if __name__ == "__main__":
    main()
