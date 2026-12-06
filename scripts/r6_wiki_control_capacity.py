"""Independently refit randomized TGN with only neighbor identity masked."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch.nn import functional as F

from r6_wiki_control_contract import BACKBONE, K, SEEDS, Wikipedia, atomic_json, ranges, require, sha
from r6_wiki_control_samplers import Samplers, StrictNeighbors
from r6_wiki_control_train import CONFIG, commit, eval_range, logits, reference, save_tensor, seed_all, snapshot


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("backbone", type=Path)
    p.add_argument("runs", type=Path)
    p.add_argument("seed", type=int, choices=SEEDS)
    a = p.parse_args()
    require(torch.cuda.is_available(), "CUDA required for matched TGN re-fit")
    seed = a.seed
    base = a.runs / "random" / f"seed{seed}"
    source = json.loads((base / "fit_receipt.json").read_text(encoding="utf-8"))
    require(source["status"] == "FIT_AND_VALIDATION_COMPLETE" and source["identity"]["method"] == "random"
            and source["identity"]["seed"] == seed and source["identity"]["config"] == CONFIG
            and source["identity"]["backbone"] == BACKBONE and sha(base / "best.pt") == source["checkpoint_sha256"],
            "Unverified full random arm")
    selected = source["best_epoch"]
    match_hash = source["checkpoint_sha256"]
    path = a.runs / "random_reduced" / f"seed{seed}"
    path.mkdir(parents=True, exist_ok=True)
    require(not (path / "fit_receipt.json").exists(), "Diagnostic already finalized")
    d = Wikipedia(a.root)
    graph = StrictNeighbors(d)
    TGN = reference(a.backbone)
    device = torch.device("cuda:0")
    seed_all(seed)
    model = TGN(graph, d.node, d.edge, device, n_layers=1, n_heads=2, dropout=.1, use_memory=True,
                message_function="identity", memory_dimension=d.node.shape[1], n_neighbors=CONFIG["neighbors"]).to(device)
    opt = torch.optim.Adam((param for param in model.parameters() if param.requires_grad), lr=CONFIG["lr"])
    timings = []
    resume = path / "resume.pt"
    if resume.is_file():
        old = torch.load(resume, map_location=device, weights_only=True)
        require(old["random_sha256"] == match_hash, "The full-arm match changed")
        model.load_state_dict(old["model"])
        opt.load_state_dict(old["optimizer"])
        timings = old["epochs"]
    for epoch in range(len(timings), selected + 1):
        started = time.perf_counter()
        sampler_s = 0.
        seed_all(seed * 1000 + epoch)
        torch.cuda.reset_peak_memory_stats(device)
        sam = Samplers(d, seed, epoch, "random", CONFIG["epochs"])
        model.train()
        model.memory.__init_memory__()
        for sl in ranges(d.ts, 0, d.train_end, CONFIG["batch"]):
            start = time.perf_counter()
            negative_src, negative_dst = sam.select(sl)
            sampler_s += time.perf_counter() - start
            n = sl.stop - sl.start
            src, dst, ts = d.src[sl], d.dst[sl], d.ts[sl]
            valid = negative_dst.ravel() != 0
            z = logits(model, graph, snapshot(model), np.r_[src, negative_src.ravel()[valid]],
                       np.r_[dst, negative_dst.ravel()[valid]], np.r_[ts, np.repeat(ts, K)[valid]], True)
            loss = F.softplus(-z[:n]).mean() + (F.softplus(z[n:]).mean() if valid.any() else 0.)
            require(bool(torch.isfinite(loss)), "Nonfinite reduced training loss")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            commit(model, src, dst, ts, np.arange(sl.start + 1, sl.stop + 1))
        torch.cuda.synchronize(device)
        count = int(sam.counters["loss_negative_slots"])
        require(count == source["epochs"][epoch]["loss_negative_slots"], "Random negative budget differs")
        row = {"epoch": epoch, "train_s": time.perf_counter() - started, "sampler_s": sampler_s,
               "loss_negative_slots": count, "peak_bytes": torch.cuda.max_memory_allocated(device)}
        timings.append(row)
        if epoch == selected:
            m, t, messages = model.memory.backup_memory()
            save_tensor(path / "best.pt", {"model": model.state_dict(),
                        "train_end_memory": (m, t, {int(k): v for k, v in messages.items() if v})})
        save_tensor(resume, {"random_sha256": match_hash, "model": model.state_dict(),
                             "optimizer": opt.state_dict(), "epochs": timings})
        print(json.dumps(row), flush=True)
    cp = path / "best.pt"
    final = torch.load(cp, map_location=device, weights_only=True)
    model.load_state_dict(final["model"])
    model.memory.restore_memory(final["train_end_memory"])
    q, rank, auc, elapsed = eval_range(model, graph, d, "validation", reduced=True)
    with (path / "validation_ranks.part").open("wb") as stream:
        np.savez_compressed(stream, event_index=q, ranks=rank, auc=auc)
    ranks = path / "validation_ranks.npz"
    (path / "validation_ranks.part").replace(ranks)
    atomic_json(path / "fit_receipt.json", {"status": "MATCHED_REDUCED_DIAGNOSTIC_COMPLETE",
        "matched_random_sha256": match_hash, "matched_epoch": selected, "seed": seed,
        "checkpoint_sha256": sha(cp), "validation_rank_sha256": sha(ranks),
        "epochs": timings, "validation_s": elapsed, "adapter_sha256": sha(Path(__file__))})


if __name__ == "__main__":
    main()
