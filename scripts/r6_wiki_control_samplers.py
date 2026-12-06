"""Fixed R6 training samplers and strictly past histories for Wikipedia."""
from collections import defaultdict

import numpy as np

from r6_wiki_control_contract import K, require


class StrictNeighbors:
    """Chronological adjacency, with float64 boundaries and actual event feature IDs."""
    def __init__(self, data):
        size = len(data.node)
        s, d, t = data.src, data.dst, data.ts
        keys = np.r_[s, d]
        order = np.argsort(keys, kind="stable")
        self.offsets = np.r_[0, np.cumsum(np.bincount(keys, minlength=size))]
        self.nodes = np.r_[d, s][order]
        self.times = np.r_[t, t][order]
        ids = np.arange(1, len(s) + 1)
        self.edges = np.r_[ids, ids][order]

    def get_temporal_neighbor(self, source_nodes, timestamps, n_neighbors=10):
        num = len(source_nodes)
        neigh = np.zeros((num, n_neighbors), dtype=np.int64)
        eid = np.zeros_like(neigh)
        times = np.zeros_like(neigh, dtype=np.float64)
        for i, (node, ts) in enumerate(zip(source_nodes, timestamps, strict=True)):
            left, right = self.offsets[node:node + 2]
            stop = left + np.searchsorted(self.times[left:right], ts, side="left")
            take = slice(max(left, stop - n_neighbors), stop)
            n = stop - take.start
            if n:
                # Full-graph IDs start at 1. Index zero keeps its upstream padding behavior.
                neigh[i, -n:] = self.nodes[take]
                eid[i, -n:] = self.edges[take]
                times[i, -n:] = self.times[take]
        return neigh, eid, times


class Samplers:
    """All RNG streams are seeded independently of model initialization and dropout."""
    def __init__(self, data, seed, epoch, method, max_epochs):
        self.data = data
        self.method = method
        self.rng = np.random.default_rng(np.random.SeedSequence([seed, epoch, 11]))
        self.aux = np.random.default_rng(np.random.SeedSequence([seed, epoch, 29]))
        self.catalog = np.unique(data.dst[:data.train_end])
        self.nodes = len(data.node)
        self.totals = np.zeros(self.nodes, dtype=np.int64)
        self.day = self.totals.copy()
        self.month = self.totals.copy()
        self.head = self.day_head = self.month_head = 0
        self.history = {}
        self.proximity = min(.05 + epoch / max_epochs, 1.)
        self.scale = self.activity_scale() if method == "fixed_50pct" else None
        self.counters = {"loss_negative_slots": 0, "zero_risk_positives": 0,
                         "positions_repeated_in_small_pool": 0, "history_selected": 0,
                         "same_timestamp_exclusions": 0, "history_fallback": 0,
                         "destination_proposals": 0}

    @staticmethod
    def activity(now, day, month):
        day_rate = day / min(max(now, 1.0), 86400.) * 86400.
        month_rate = month / min(max(now, 1.0), 2592000.) * 86400.
        return np.stack((np.log1p(day_rate), np.log1p(month_rate),
                         np.log((day_rate + .05) / (month_rate + .05))), axis=-1)

    def activity_scale(self):
        t, d = self.data.ts, self.data.dst
        end = np.searchsorted(t, 604800., side="left")
        day = np.searchsorted(t, 518400., side="left")
        whole = np.bincount(d[:end], minlength=self.nodes)
        short = np.bincount(d[day:end], minlength=self.nodes)
        return np.maximum(.1, self.activity(604800., short[whole > 0], whole[whole > 0]).std(axis=0))

    def move_clock(self, index):
        t, d = self.data.ts, self.data.dst
        now = t[index]
        require(index >= self.head, "Sampler moved backwards")
        added = d[self.head:index]
        np.add.at(self.totals, added, 1)
        np.add.at(self.day, added, 1)
        np.add.at(self.month, added, 1)
        day = int(np.searchsorted(t, now - 86400., side="left"))
        month = int(np.searchsorted(t, now - 2592000., side="left"))
        np.add.at(self.day, d[self.day_head:day], -1)
        np.add.at(self.month, d[self.month_head:month], -1)
        self.head, self.day_head, self.month_head = index, day, month

    def ens_history(self, batch):
        data = self.data
        # The publication records the first timestamp of each historical edge.
        left = getattr(self, "ens_end", 0)
        for i in range(left, batch.start):
            self.history.setdefault((data.src[i], data.dst[i]), data.ts[i])
        self.ens_end = batch.start
        current = set(zip(data.src[batch], data.dst[batch], strict=True))
        self.counters["same_timestamp_exclusions"] += sum(edge in self.history for edge in current)
        hist = [(edge[1], first) for edge, first in self.history.items() if edge not in current]
        if not hist:
            return np.empty(0, dtype=np.int64)
        nodes, first = np.asarray(hist).T
        distance = data.ts[batch.start] - first
        spread = np.ptp(distance)
        weight = np.ones(len(distance)) if spread == 0 else (
            1 - np.abs((1 - self.proximity) - (distance - distance.min()) / spread))
        amount = len(data.src[batch]) * K
        hist_count = amount - int((1 - self.proximity) * amount)
        return self.aux.choice(nodes.astype(np.int64), hist_count, replace=True, p=weight / weight.sum())

    def select(self, batch):
        data = self.data
        bs = batch.stop - batch.start
        block_s, block_d = data.src[batch], data.dst[batch]
        out_s = np.repeat(block_s[:, None], K, axis=1)
        out_d = np.zeros_like(out_s)
        at_candidates = np.empty(0, dtype=np.int64)
        ens_candidates = np.empty(0, dtype=np.int64)
        cursor = 0
        if self.method == "ens_linear":
            ens_candidates = self.ens_history(batch)
        if self.method == "atnsf":
            # Freeze the rolling pool at batch start as in the upstream pipeline.
            limit = max(0, batch.start - 200_000)
            amount = min(int(bs * K * .1), batch.start - limit)
            if amount:
                at_candidates = self.aux.integers(limit, batch.start, size=amount)
        hist_positions = set(self.aux.choice(bs * K, len(at_candidates) + len(ens_candidates),
                                             replace=False))
        index = batch.start
        while index < batch.stop:
            self.move_clock(index)
            now = data.ts[index]
            end = int(np.searchsorted(data.ts, now, side="right"))
            require(end <= batch.stop, "Split timestamp")
            current = defaultdict(set)
            for a, b in zip(data.src[index:end], data.dst[index:end], strict=True):
                current[a].add(b)
            visible = self.catalog[self.totals[self.catalog] > 0]
            for event in range(index, end):
                i = event - batch.start
                u, v = block_s[i], block_d[i]
                allowed = visible[~np.isin(visible, tuple(current[u]))]
                if not len(allowed):
                    self.counters["zero_risk_positives"] += 1
                else:
                    pool = self.rng.choice(allowed, min(128, len(allowed)), replace=False)
                    self.counters["destination_proposals"] += len(pool)
                    draw = pool[:K].copy()
                    if len(draw) < K:
                        missing = K - len(draw)
                        self.counters["positions_repeated_in_small_pool"] += missing
                        draw = np.r_[draw, self.rng.choice(pool, missing, replace=True)]
                    elif self.method in ("static_degree", "fixed_50pct"):
                        if self.method == "static_degree":
                            dist = np.abs(np.log1p(self.totals[pool]) - np.log1p(self.totals[v]))
                        else:
                            activity = self.activity(now, self.day[pool], self.month[pool])
                            target = self.activity(now, self.day[v], self.month[v])
                            dist = np.linalg.norm((activity - target) / self.scale, axis=1)
                        rest = np.arange(4, len(pool))
                        draw[4:] = pool[rest[np.argsort(dist[rest], kind="stable")[:4]]]
                    out_d[i] = draw
                for j in range(K):
                    if i * K + j not in hist_positions:
                        continue
                    if self.method == "atnsf":
                        edge = at_candidates[cursor]
                        hist_s, hist_d = data.src[edge], data.dst[edge]
                    else:
                        hist_s, hist_d = u, ens_candidates[cursor]
                    cursor += 1
                    if len(allowed) and self.totals[hist_d] > 0 and hist_d not in current[hist_s]:
                        out_s[i, j], out_d[i, j] = hist_s, hist_d
                        self.counters["history_selected"] += 1
                    else:
                        self.counters["history_fallback"] += 1
            index = end
        self.counters["loss_negative_slots"] += int(np.count_nonzero(out_d))
        return out_s, out_d
