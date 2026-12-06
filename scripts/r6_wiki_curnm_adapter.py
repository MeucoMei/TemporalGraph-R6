"""CurNM sampler on detached shared TGN states, with a fixed supervised K per positive."""
import ast
from collections import defaultdict
from pathlib import Path
import hashlib
import sys
from types import SimpleNamespace

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from r6_wiki_control_contract import K, require


REVISION = "496afdc1103c95c0d14f85850cf761b9c05498c9"
PINNED = {
    "Ring_dens/policy.py": "dabddb1bdb39b1769dc8e0f14082eb9299e3ff1ae26d6c81765b9510cbe6cb4c",
    "Ring_dens/ring_robust.py": "d3db20bf196d26aad04753a7cef516cde118c52755d92aa7f24df4cdecd08fad",
    "t2v_dens/periodic_activations.py": "fe80e497995e807afeb53a907c779ac59bf5eb6ac11433ff378f87a001b07c34",
    "layers.py": "86cc5f54ccc62528960102d0508618a61c41dada0fd497668c940c722b44032c",
    "utils.py": "2037cf33b9fec39c2e8ac04754347d4c0a57014a8674a5193228d444d22be54c",
    "main.py": "572e7156492351f81429f45d24f52355647f0e82b88338c5af28a34192935adf",
}
PROPOSALS = 8
MAX_HIST = 4
RANDOM_FLOOR = .3
HARD_PER_QUERY = K - int(np.ceil(K * RANDOM_FLOOR))


def upstream(path):
    for name, expected in PINNED.items():
        raw = (path / name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(raw).hexdigest() == expected, f"CurNM frozen source changed: {name}")
    # Execute only the dependency-free predictor definition, avoiding upstream DGL imports.
    layers = ast.parse((path / "layers.py").read_text(encoding="utf-8"))
    classes = [n for n in layers.body if isinstance(n, ast.ClassDef) and n.name == "EdgePredictor"]
    require(len(classes) == 1, "Missing pinned CurNM predictor")
    symbols = {"torch": torch}
    exec(compile(ast.Module(body=classes, type_ignores=[]), "CurNM/layers.py", "exec"), symbols)
    sys.path.insert(0, str(path))
    from Ring_dens import ring_robust
    from t2v_dens.periodic_activations import Time2Vec
    return ring_robust, Time2Vec, symbols["EdgePredictor"]


class GateLearner(nn.Module):
    """All auxiliary gradients stop at the adapter inputs."""
    def __init__(self, dim, time2vec, predictor):
        super().__init__()
        self.user_gate, self.item_gate = nn.Linear(dim, dim), nn.Linear(dim, dim)
        self.neg_gate, self.pos_gate = nn.Linear(dim, dim), nn.Linear(dim, dim)
        self.current, self.pair_last, self.node_last = (time2vec("sin", 32, dim) for _ in range(3))
        self.predictor = predictor(dim)

    def forward(self, src, pos, proposed, clock, contact, last_seen, epoch):
        src, pos, proposed = src.detach(), pos.detach(), proposed.detach()
        a, b, c = (self.current(clock[:, None]), self.pair_last(contact[..., None]),
                   self.node_last(last_seen[..., None]))
        relevant_p = pos * torch.sigmoid(self.user_gate(src) + self.item_gate(pos)) * F.normalize(a, dim=-1)
        relevant_n = proposed * torch.sigmoid(self.pos_gate(relevant_p)[:, None] + self.neg_gate(proposed))
        relevant_n = relevant_n * F.normalize(b + c, dim=-1)

        def pred(p, n):
            pp, nn_ = self.predictor(torch.cat((src, p, n.flatten(0, 1))), neg_samples=PROPOSALS)
            return pp, nn_.reshape(len(src), PROPOSALS)

        pr, nr = pred(relevant_p, relevant_n)
        pi, ni = pred(pos - relevant_p, proposed - relevant_n)
        phase = min(1., epoch / 10.)
        rank = -phase * (pr - nr).abs() - (2. - phase) * (ni - pi).abs()
        # Equivalent stable form of the frozen contrastive terms where sigmoid is nonzero.
        contrast = -(F.logsigmoid(pr - pi).mean() + F.logsigmoid(ni - nr).mean()
                     + F.logsigmoid(pr - nr).mean() + F.logsigmoid(ni - pi).mean()) / 4
        reg = (a.square().sum() + b.square().sum() + c.square().sum()) / (2 * max(1, len(src)))
        return rank, .3 * contrast + 1e-13 * reg


class CurNMHistory:
    """Keep a chronological prefix and use a timestamp-specific cross-epoch cache."""
    def __init__(self, data, seed, epoch, cache):
        self.data = data
        self.rng = np.random.default_rng(np.random.SeedSequence([seed, epoch, 723]))
        self.visible = np.zeros(len(data.node), dtype=bool)
        self.last = np.full(len(data.node), -1., dtype=np.float64)
        self.by_src = defaultdict(dict)
        self.catalog = np.unique(data.dst[:data.train_end])
        self.head = 0
        self.cache = cache

    def draw(self, sl, random_dst, cache_enabled):
        dt = self.data
        n = sl.stop - sl.start
        candidates = random_dst.copy()
        contact = np.zeros((n, PROPOSALS), dtype=np.float32)
        last_seen = np.zeros_like(contact)
        historical = 0
        reuse = 0
        a = sl.start
        while a < sl.stop:
            b = int(np.searchsorted(dt.ts, dt.ts[a], side="right"))
            require(b <= sl.stop and a == self.head, "Timestamp group split or skipped")
            current = defaultdict(set)
            for src, dst in zip(dt.src[a:b], dt.dst[a:b], strict=True):
                current[src].add(dst)
            for idx in range(a, b):
                j = idx - sl.start
                if not random_dst[j].any():
                    continue
                src = dt.src[idx]
                banned = current[src]
                visible = self.catalog[self.visible[self.catalog]]
                eligible = visible[~np.isin(visible, list(banned))]
                # Same-training-query cache: no proposal may depend on later events.
                reuse_slots = []
                if cache_enabled:
                    for dest in self.cache[idx]:
                        if dest > 0 and self.visible[dest] and dest not in banned:
                            reuse_slots.append(int(dest))
                available = [(dest, ts) for dest, ts in self.by_src[src].items() if dest not in banned]
                amount = min(MAX_HIST if not reuse_slots else MAX_HIST // 2, len(available))
                proposals = list(reuse_slots)
                hist_pair = self.by_src[src]
                if amount:
                    available.sort(key=lambda item: item[1])
                    dests = np.array([i[0] for i in available], dtype=np.int64)
                    times = np.array([i[1] for i in available])
                    expo = np.exp(1e-6 * (times - times.max()))
                    z = np.exp(expo / np.cumsum(expo))
                    proposals += self.rng.choice(dests, size=amount, replace=True, p=z / z.sum()).tolist()
                    historical += amount
                reuse += len(reuse_slots)
                k = PROPOSALS - len(proposals)
                proposals += self.rng.choice(eligible, size=k, replace=len(eligible) < k).tolist()
                candidates[j] = proposals
                contact[j] = [hist_pair.get(dest, 0.) for dest in proposals]
                last_seen[j] = self.last[proposals]
            for src, dst, ts in zip(dt.src[a:b], dt.dst[a:b], dt.ts[a:b], strict=True):
                self.visible[dst] = True
                self.last[dst] = ts
                self.by_src[src][dst] = ts
            a = b
            self.head = b
        return candidates, contact, last_seen, historical, reuse


def select_with_ring(ring_type, outer, ranked, proposals, random_dst):
    """Global native ring order, truncated per row to enforce the common per-query budget."""
    real = random_dst.any(axis=1)
    result = random_dst.copy()
    if not real.any():
        return result, 0
    ring = ring_type(thres_outer=outer, thres_inner=0., dynamic_inner=True)
    _, outer_idx, inner_idx = ring.compute_hard_num(int(real.sum()) * PROPOSALS)
    rank = ranked[real]
    true_rows = np.flatnonzero(real)
    indices = np.argsort(-rank.reshape(-1), kind="stable")[inner_idx:outer_idx]
    per_row = np.zeros(len(result), dtype=np.int64)
    for i in indices:
        local, column = divmod(int(i), PROPOSALS)
        row = true_rows[local]
        slot = per_row[row]
        if slot < HARD_PER_QUERY:
            result[row, slot] = proposals[row, column]
            per_row[row] += 1
    require(np.array_equal((result != 0).sum(axis=1), (random_dst != 0).sum(axis=1)), "Negative quota changed")
    return result, int(per_row.sum())


def refresh_cache(history, sl, proposals, base_scores, past, cache, epoch, max_epoch):
    """Half of the next proposal buffer is sampled by scores plus five-epoch variance."""
    for j, row in enumerate(proposals):
        if not row.any():
            continue
        idx = sl.start + j
        score = base_scores[j].astype(np.float64)
        if len(past) == 5:
            spread = np.zeros(PROPOSALS)
            for k, node in enumerate(row):
                known = [float(p[1][idx, i]) for p in past
                         for i in np.flatnonzero(p[0][idx] == node)[-1:]]
                if known:
                    spread[k] = np.std(known)
            score -= .006 * min(1., epoch / max_epoch) * spread
        distribution = np.exp(score - score.max())
        choice = history.rng.choice(PROPOSALS, size=PROPOSALS // 2, replace=False,
                                    p=distribution / distribution.sum())
        cache[idx] = row[choice]


def annealer(ring, max_epoch):
    args = SimpleNamespace(anneal_mode="adaptive_anneal_on_loss", num_epoch=max_epoch, shrinkage=.03, thres_inner=0.)
    outer, _ = ring.create_negative_annealing_schedule(args)
    return outer
