# R6 RP-NS comparison — execution registration

**Status:** registered before any RP-NS fitting or new test scoring. This execution record supplements, and does not alter, `R6_RPNS_Comparison/README_CN.md`.

- Registration time: server filesystem mtime 2026-12-07 00:51:28 Asia/Singapore (2026-12-06 16:51:28 UTC), before the first validation contract at 00:54:35. The workstation clock was ahead of the server clock during the initial check, so the server timestamp is authoritative for ordering.
- Original input: `D:/Games/R6_RPNS_Comparison.zip`.
- Archive SHA-256: `58882D235731A53CB739740C1864F5C0F392B72BFE141D2F322BF0A2EEC430F9`.
- README SHA-256: `7EDB96F1CEED12CAFC711B14AF93BBF914F48B7F26DA89204773476EADA7AC63`.
- Independent server output root: `/home/book/temporalgraph-r6-20261207/rpns_comparison`.
- Frozen execution image: `sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a`.
- Verified runtime: Python 3.11.11; PyTorch 2.6.0+cu124; CUDA 12.4; NumPy 1.26.4; pandas 2.2.3; SciPy 1.14.1; NVIDIA GeForce RTX 3090 (CUDA available).
- Frozen Wiki engine source hashes: train `46636ae6cc3fe6eae5b23517bd152440d6df5caee29740b1f6215641dedd6be5`; samplers `1d62d11c00e6df99d7037eee35a38e511911d58d8c59787220ae6e0c615641e2`; contract `4e642d759e0fc122f29fbe751a8ce8ccdd37d4293cb0a12ef9caef0591606430`.
- Frozen LastFM adapter SHA-256: `6e6024f2c3b2ed922f5aac073569b51ee9d3ef54885d55ce1d46e1edd27f8a1d`.

## Registered run matrix

Run `rpns90_global` and `rpns50_pool` at seeds 0, 1, and 2 on Wikipedia and LastFM: 12 new formal fits. TAM (`fixed_50pct`), `static_degree`, all old checkpoints, ranks, and locks stay frozen and are only read during analysis. The old LastFM `NOT_CONFIRMED` finding is preserved unchanged. No other datasets or experiments are in scope.

Use the README's shared per-dataset validation-only decay selection, frozen backbone and training configuration, 20-batch plus full-validation pilot for each dataset/method, and at most two fits per GPU. Record each run's training, sampler, validation, GPU, CPU, and peak-memory information. Complete all six fits and seal each dataset's validation lock. No RP-NS test scoring is permitted until **both** Wikipedia and LastFM locks exist and verify. Then score each new checkpoint once; do not rescore old models. Report all registered metrics and statistics, including negative outcomes, all seeds, the 12-comparison Holm family, and compute cost. Do not change thresholds, seeds, methods, or the old LastFM conclusion based on outcomes.

## Verification before fitting

The local package manifest contains 10 files and all listed SHA-256 values passed. Server-side input, candidate, original lock, and old-rank checks are required to pass again through the frozen adapter before analysis. The two RP-NS contracts must record `test_scores_read: false` and retain the full validation decay grid. Raw test-rank arrays and model checkpoints remain on the server; GitHub receives the protocol, summary results, and audit receipts permitted by the README.

