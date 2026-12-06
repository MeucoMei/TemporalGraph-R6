"""Shared TGN fit and scoring driver. Only pre-registered adapters can launch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from torch.nn import functional as F

from r6_wiki_control_contract import BACKBONE, K, SEEDS, Wikipedia, atomic_json, ranges, require, sha
from r6_wiki_control_samplers import Samplers, StrictNeighbors


METHODS = ("random", "static_degree", "ens_linear", "atnsf", "fixed_50pct", "random_reduced")
SOURCE_FILES = ("r6_wiki_control_train.py", "r6_wiki_control_samplers.py",
                "r6_wiki_control_contract.py", "verify_r6_candidates.py", "r6_tgn_reference_SHA256.txt")
CONFIG = {"batch": 200, "neighbors": 10, "layers": 1, "heads": 2, "dropout": .1,
          "epochs": 50, "patience": 5, "lr": .0001, "training_negatives": K,
          "loss": "mean_positive_BCE_plus_mean_negative_BCE"}


def reference(path):
    manifest = Path(__file__).with_name("r6_tgn_reference_SHA256.txt")
    require(sha(manifest) == "5fc904e1a71687045b44b2b7028ce96b5b271f87346b63535653b940efc9544a",
            "Reference TGN manifest changed")
    entries = dict(line.split("  ", 1)[::-1] for line in manifest.read_text(encoding="utf-8").splitlines())
    require(set(entries) == {p.relative_to(path).as_posix() for p in path.rglob("*.py")},
            "Reference TGN has missing or extra Python source")
    for file, expected in entries.items():
        raw = (path / file).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(raw).hexdigest() == expected, f"Reference TGN source diverged: {file}")
    sys.path.insert(0, str(path))
    from model.tgn import TGN
    return TGN


def seed_all(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def snapshot(model):
    return model.get_updated_memory(list(model.memory.messages), model.memory.messages)[0]


def embed(model, neighbors, memory, nodes, times, reduced):
    if not reduced:
        return model.embedding_module.compute_embedding(memory, nodes, times, 1, CONFIG["neighbors"])
    # R6 capacity diagnostic: mask neighbor identity while keeping real padding, event time,
    # edge features and query-node state. Only the nuisance-controlled diagnostic uses this.
    targets, eids, ts = neighbors.get_temporal_neighbor(nodes, times, CONFIG["neighbors"])
    device = model.device
    q = model.node_raw_features[nodes] + memory[nodes]
    q_time = model.time_encoder(torch.zeros((len(nodes), 1), device=device))
    neighbor_time = model.time_encoder(torch.as_tensor(times[:, None] - ts, device=device, dtype=torch.float32))
    masked = (model.node_raw_features[0] + memory[0]).expand(*targets.shape, q.shape[-1])
    mask = torch.as_tensor(targets == 0, device=device)
    return model.embedding_module.aggregate(1, q, q_time, masked, neighbor_time,
                                           model.edge_raw_features[eids], mask)


def logits(model, graph, memory, src, dst, ts, reduced):
    size = len(src)
    nodes = np.concatenate((src, dst))
    times = np.tile(ts, 2)
    # Unique (node, exact timestamp) pairs bound repeated embeddings at evaluation K=100.
    pairs = np.empty(len(nodes), dtype=[("node", "i8"), ("ts", "f8")])
    pairs["node"], pairs["ts"] = nodes, times
    pairs, inverse = np.unique(pairs, return_inverse=True)
    # Upstream embedding calls torch.from_numpy, so give contiguous field arrays.
    embeddings = embed(model, graph, memory, pairs["node"].copy(), pairs["ts"].copy(), reduced)
    inverse = torch.as_tensor(inverse, device=model.device)
    return model.affinity_score(embeddings[inverse[:size]], embeddings[inverse[size:]]).flatten()


def commit(model, src, dst, ts, edge_index):
    """Read all candidates from the pre-batch state, then commit real interactions only."""
    with torch.no_grad():
        touched = np.unique(np.r_[src, dst])
        model.update_memory(touched, model.memory.messages)
        for node in touched:
            model.memory.messages.pop(int(node), None)
        su, sm = model.get_raw_messages(src, None, dst, None, ts, edge_index)
        du, dm = model.get_raw_messages(dst, None, src, None, ts, edge_index)
        model.memory.store_raw_messages(su, sm)
        model.memory.store_raw_messages(du, dm)
        model.memory.detach_memory()


def eval_range(model, graph, data, split, reduced):
    query, candidates = data.candidates_for(split)
    first, last = ((data.train_end, data.val_end) if split == "validation" else (data.val_end, data.test_end))
    ranks = np.empty((len(query), 2), dtype=np.float32)
    auc = np.empty_like(ranks)
    query_time = data.ts[query]
    model.eval()
    started = time.perf_counter()
    with torch.no_grad():
        for sl in ranges(data.ts, first, last, CONFIG["batch"]):
            start = int(np.searchsorted(query_time, data.ts[sl.start], side="left"))
            end = int(np.searchsorted(query_time, data.ts[sl.stop - 1], side="right"))
            q = query[start:end]
            if len(q):
                mem = snapshot(model)
                present = np.concatenate((data.dst[q, None, None].repeat(2, axis=1),
                                          candidates[start:end]), axis=2)
                width = present.shape[1] * present.shape[2]
                scr = logits(model, graph, mem, np.repeat(data.src[q], width), present.reshape(-1),
                             np.repeat(data.ts[q], width), reduced).reshape(present.shape).cpu().numpy()
                require(np.isfinite(scr).all(), "Nonfinite evaluation score")
                delta = scr[:, :, :1] - scr[:, :, 1:]
                ranks[start:end] = 1 + (delta < 0).sum(axis=2) + .5 * (delta == 0).sum(axis=2)
                auc[start:end] = (delta > 0).mean(axis=2) + .5 * (delta == 0).mean(axis=2)
            commit(model, data.src[sl], data.dst[sl], data.ts[sl], np.arange(sl.start + 1, sl.stop + 1))
    return query, ranks, auc, time.perf_counter() - started


def save_tensor(path, payload):
    tmp = path.with_suffix(".tmp")
    torch.save(payload, tmp)
    os.replace(tmp, path)


def metrics(data, query, ranks, auc):
    # Hold the later half of the same frozen validation queries for gate diagnostics.
    middle = data.ts[query[len(query) // 2]]
    early = data.ts[query] < middle
    rr = 1 / ranks
    return rr[early].mean(axis=0).tolist(), rr[~early].mean(axis=0).tolist(), auc[~early].mean(axis=0).tolist()


def train(model, graph, data, path, method, seed, identity, pilot_batches=None):
    optimizer = torch.optim.Adam((p for p in model.parameters() if p.requires_grad), lr=CONFIG["lr"])
    reduced = method == "random_reduced"
    best, best_epoch, start, timings = (-1., -1.), -1, 0, []
    resume = path / "resume.pt"
    if resume.is_file():
        old = torch.load(resume, map_location=model.device, weights_only=True)
        require(old["identity"] == identity, "Cannot resume a different experiment")
        model.load_state_dict(old["model"])
        optimizer.load_state_dict(old["optimizer"])
        start, best, best_epoch, timings = old["next_epoch"], tuple(old["best"]), old["best_epoch"], old["timings"]
    if start and start - best_epoch > CONFIG["patience"]:
        print(json.dumps({"status": "EARLY_STOP_RECOVERED", "completed_epochs": start}), flush=True)
    for epoch in range(start, CONFIG["epochs"]):
        if epoch - best_epoch > CONFIG["patience"] and best_epoch >= 0:
            break
        begin = time.perf_counter()
        seed_all(seed * 1000 + epoch)
        torch.cuda.reset_peak_memory_stats(model.device)
        sampler = Samplers(data, seed, epoch, "random" if reduced else method, CONFIG["epochs"])
        model.train()
        model.memory.__init_memory__()
        sampler_s = 0.
        seen = 0
        for i, sl in enumerate(ranges(data.ts, 0, data.train_end, CONFIG["batch"])):
            before = time.perf_counter()
            neg_s, neg_d = sampler.select(sl)
            sampler_s += time.perf_counter() - before
            n = sl.stop - sl.start
            src, dst, ts = data.src[sl], data.dst[sl], data.ts[sl]
            valid = neg_d.ravel() != 0
            mem = snapshot(model)
            z = logits(model, graph, mem, np.r_[src, neg_s.ravel()[valid]], np.r_[dst, neg_d.ravel()[valid]],
                       np.r_[ts, np.repeat(ts, K)[valid]], reduced)
            pos_loss = F.softplus(-z[:n]).mean()
            neg_loss = F.softplus(z[n:]).mean() if valid.any() else 0.
            loss = pos_loss + neg_loss
            require(bool(torch.isfinite(loss)), "Nonfinite loss")
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            commit(model, src, dst, ts, np.arange(sl.start + 1, sl.stop + 1))
            seen += int(n)
            if pilot_batches is not None and i + 1 == pilot_batches:
                torch.cuda.synchronize(model.device)
                return {"status": "PILOT_ONLY", "batches": i + 1, "positives": seen,
                        "seconds": time.perf_counter() - begin, "sampler_seconds": sampler_s,
                        "peak_bytes": torch.cuda.max_memory_allocated(model.device), **sampler.counters}
        # Store epoch-boundary positives-only memory so evaluation is exactly replayable.
        m, t, messages = model.memory.backup_memory()
        hold = (m, t, {int(node): value for node, value in messages.items() if value})
        torch.cuda.synchronize(model.device)
        elapsed = time.perf_counter() - begin
        q, rank, auc, val_s = eval_range(model, graph, data, "validation", reduced)
        selection, diagnosis, diag_auc = metrics(data, q, rank, auc)
        model.memory.restore_memory(hold)
        candidate = (selection[1], selection[0])
        row = {"epoch": epoch, "train_s": elapsed, "sampler_s": sampler_s, "validation_s": val_s,
               "positive_count": seen, "selection_mrr": selection, "peak_bytes": torch.cuda.max_memory_allocated(model.device),
               **sampler.counters}
        row = {k: v.item() if isinstance(v, np.generic) else v for k, v in row.items()}
        timings.append(row)
        if candidate > best:
            best, best_epoch = candidate, epoch
            save_tensor(path / "best.pt", {"identity": identity, "model": model.state_dict(),
                        "train_end_memory": hold, "epoch": epoch})
            with (path / "validation_ranks.part").open("wb") as stream:
                np.savez_compressed(stream, event_index=q, ranks=rank, auc=auc)
            (path / "validation_ranks.part").replace(path / "validation_ranks.npz")
            atomic_json(path / "best_validation.json", {"best_epoch": epoch, "selection_mrr": selection,
                        "diagnosis_mrr": diagnosis, "diagnosis_auc": diag_auc,
                        "checkpoint_sha256": sha(path / "best.pt"),
                        "validation_rank_sha256": sha(path / "validation_ranks.npz")})
        save_tensor(resume, {"identity": identity, "model": model.state_dict(), "optimizer": optimizer.state_dict(),
                            "next_epoch": epoch + 1, "best": list(best), "best_epoch": best_epoch, "timings": timings})
        print(json.dumps(row, allow_nan=False), flush=True)
    result = {"status": "FIT_AND_VALIDATION_COMPLETE", "identity": identity, "epochs": timings,
              **json.loads((path / "best_validation.json").read_text(encoding="utf-8"))}
    atomic_json(path / "fit_receipt.json", result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("backbone", type=Path)
    p.add_argument("method", choices=METHODS)
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("output", type=Path)
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--pilot-batches", type=int, choices=range(1, 21))
    args = p.parse_args()
    require(torch.cuda.is_available(), "CUDA required for the controlled track")
    require(not (args.output / "fit_receipt.json").exists(), "This fit has a completed receipt")
    require(args.pilot_batches is None or not args.output.exists(), "Pilot needs a new directory")
    args.output.mkdir(parents=True, exist_ok=True)
    seed_all(args.seed)
    data = Wikipedia(args.root)
    graph = StrictNeighbors(data)
    TGN = reference(args.backbone)
    device = torch.device(args.device)
    model = TGN(graph, data.node, data.edge, device, n_layers=1, n_heads=2, dropout=.1, use_memory=True,
                message_function="identity", memory_dimension=data.node.shape[1], n_neighbors=CONFIG["neighbors"]).to(device)
    source = Path(__file__).parent
    identity = {"seed": args.seed, "method": args.method, "backbone": BACKBONE, "config": CONFIG,
                "scripts": {name: sha(source / name) for name in SOURCE_FILES},
                "environment": {"torch": str(torch.__version__), "cuda": torch.version.cuda,
                                "gpu": torch.cuda.get_device_name(device)}}
    result = train(model, graph, data, args.output, args.method, args.seed, identity, args.pilot_batches)
    if args.pilot_batches:
        atomic_json(args.output / "pilot.json", result | {"identity": identity})
    print(json.dumps({"status": result["status"]}), flush=True)


if __name__ == "__main__":
    main()
