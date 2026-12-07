# R7 CPU and seed scheduling audit

Date: 2026-12-07 UTC

## Frozen workload and CPU path

- The active R7 fits retain the frozen R7 configuration, sampler, validation rules, and scoring protocol.
- `CPTAMSampler.select` advances through events in timestamp order and updates cumulative/day/month counters as it goes. Parallelizing one seed's event stream would change the sampler's state/order semantics, so the single-seed sampler remains unchanged.
- The R7 container has no Docker CPU quota or cpuset restriction. Its allowed CPU list is `0-63`; `getconf _NPROCESSORS_ONLN` reports 64. The runner sets `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, and `NUMEXPR_NUM_THREADS=1`. The Python sampler itself is sequential and uses about one core per fit.

## LastFM Seed 0 single-fit calibration

- Fit start: `2026-12-07T08:33:45Z`.
- Epoch 0 log mtime: `2026-12-07T08:41:25Z`.
- Measured wall time start-to-epoch-0 log: 460 seconds (timing record uncertainty +/-2 s).
- Epoch record: train 399.46 s; sampler 203.88 s; validation 50.96 s; solver 21.08 s; CUDA peak allocation 852,633,600 bytes; 905,172 positives; zero hard-constraint violations.
- Single-fit snapshot at `08:43:22Z`: GPU 0 used 2,047 MiB at 9% utilization; container CPU about 100%, RAM about 0.9 GiB; host had 64 logical CPUs, load 4.92, and 232 GiB available memory.

## Independent-seed concurrency decision

- GPU 1 and GPU 2 were not idle. They were running one two-process OpenOCR SVTRv2 Tiny CPPD training on Union14M-L-Filtered, with roughly 82–96% GPU utilization and about 11 GiB allocated on each. R7 does not use or interrupt them.
- Given the low GPU 0 utilization and large memory/CPU headroom, LastFM seeds 1 and 2 were started as independent formal fits on GPU 0 alongside seed 0. Each keeps its frozen seed, model configuration, and output directory.
- At `08:47:42Z`, the three R7 containers each used about one CPU core; host load was 6.28/64 with 230 GiB available memory. GPU 0 was at 31% utilization and 3,777 MiB; GPUs 1/2 remained occupied.
- This uses more CPU cores at the independent-seed level. It does not parallelize or alter the ordered within-seed sampler.

## Runner audit

- Original serial runner SHA-256: `690c98de4d3ca766bdc8f3198a4b3802a60e57d2c21538db2b2007d91f2760c6`; archived as `audit/run_r7b_gpu_serial_v1.sh`.
- Updated runner SHA-256: `093d98a7ca61c1187819f18f843ded17d0b0cea6e357c2c239fee1281c9d32f3`.
- The operational change is limited to fit-task deduplication: when the frozen queue reaches an independently started seed, it waits for that seed's status and reuses its successful fit receipt. Duplicate scoring still fails closed. The runner passed `bash -n` before deployment.

## ETA recalibration

The 460-second single-fit LastFM epoch is the pre-concurrency baseline. The new parallel epoch times and resource samples will be used to estimate remaining wall-clock time by concurrent completion time, not by summing three independent serial runtimes. Epoch counts still depend on the frozen early-stopping rule; the 50-epoch cap is unchanged.

## Live CPU core check (2026-12-07 08:55 UTC)

Three independent formal LastFM seeds are running concurrently on GPU 0. Each training process is consuming about 100% of one logical CPU; each container can run on CPUs 0-63, with no CPU affinity or cgroup restriction. Host load average is 6.52 across 64 logical CPUs and 229 GiB is available. GPU snapshot: GPU 0 31% / 6081 MiB, GPU 1 81% / 11079 MiB, GPU 2 92% / 11059 MiB. The runner sets OMP/MKL/NumExpr threads to 1, while the frozen temporal sampler updates state in timestamp order; changing its parallelization or runtime thread settings during formal fits is not justified by the current CPU evidence and would alter the execution protocol. No live fit or frozen configuration was changed.

## R7-B live schedule and ETA (2026-12-07 09:06 UTC)

Wikipedia seed0/1/2 fits have exit_code=0. LastFM seed0 has logged epochs 0-3; seeds1/2 have logged epochs 0-1 and all three fit processes remain active concurrently on GPU0. Actual observed epoch wall times: LastFM seed0 epoch0 460 s; its epoch1 during overlap was about 462 s; LastFM seed1 epoch0 about 485 s. Latest per-epoch records report sampler_s about 202-206 s and validation_s about 54-57 s; each fit process uses approximately one CPU core and 0.9 GiB host RAM. At this snapshot GPU0 was 25% / 6089 MiB; GPU1 87% / 11079 MiB and GPU2 84% / 11059 MiB, both occupied by the separate `openocr-exp` workload. Host load was 6.62 on 64 logical CPUs with 230 GiB available.

The frozen protocol allows at most 50 epochs with patience 5. Using the observed 7.7-8.2 min/epoch and the remaining 46/48/48 epochs to the cap, the longest concurrent fit has a fit-only upper-bound estimate of roughly 6.2-6.6 h from this snapshot; this uses the longest seed's remaining epochs, not the sum across seeds. Current validation MRR is still improving in the logged epochs, so early-stop savings cannot yet be assumed. This excludes validation locking, test scoring and final analysis. No fits were moved or restarted, and no algorithm, training parameter or acceptance criterion changed.

## R7-B live update (2026-12-07 09:32 UTC)

Wikipedia seed0/1/2 remain complete (22/16/27 epochs, exit_code=0). LastFM seeds0/1/2 are active concurrently on GPU0 with 7/5/5 logged epochs. Latest records show sampler_s about 200-207 s and train_s about 412-423 s, with roughly 52-54 s validation; each process uses ~100% of one CPU core and ~0.9-1.0 GiB host RAM. Host load is 5.03 on 64 logical CPUs, with 231 GiB available. GPU0 is 30% / 6089 MiB. GPUs1/2 are not safely free: they are at 83%/97% utilization and 22955/22975 MiB used, with the separate `openocr-exp` workload active. The remaining independent R7 fits are already running; moving or duplicating them is not warranted.

Using the observed 7.7-8.2 min per epoch and the frozen 50-epoch cap, remaining fit epochs are 43/45/45. Since these three seeds run concurrently, the fit-only upper-bound estimate is 45 x 7.7-8.2 min = about 5.8-6.2 h from this snapshot, not the sum over seeds. Validation locking, test scoring and final analysis are excluded. No running process was interrupted or moved, and no frozen setting was changed.

## R7-B live update (2026-12-07 10:32 UTC)

Wikipedia fits remain complete (22/16/27 epochs). LastFM seeds0/1/2 are concurrently active on GPU0 with 14/13/13 logged epochs. Latest best-epoch/staleness from validation selection: seed0 best epoch9, stale 4; seed1 best epoch10, stale 2; seed2 best epoch8, stale 4. A no-improvement epoch for seeds0/2 would bring them to patience 5; seed1 needs three such epochs. Current observed wall throughput across the parallel runs is about 8 min/epoch (seed0 first epoch 460 s, concurrent observed epoch about 462 s, and 7 completed epochs per seed over roughly 56 min). Thus, if validation does not improve again, the remaining fits may stop in roughly 3 rounds, about 24 min wall-clock; if improvements continue, the hard-cap estimate remains about 37 x 7.7-8.2 min = 4.8-5.1 h, using concurrent wall time rather than summing seeds.

At this snapshot GPU0 is 30% / 6095 MiB; GPU1 is 91% / 23035 MiB and GPU2 80% / 23015 MiB, both occupied by the same OpenOCR two-GPU training. Its current log shows epoch 2/20 and a remaining-time estimate of about 16 h 30 min, so GPU1/2 are not free; projected release is around 2026-12-08 11:02 Asia/Singapore, subject to the live ETA changing. Host load is 5.33 on 64 logical CPUs, with 229 GiB available; R7 processes use about one CPU core and 0.9-1.0 GiB RAM each. Sampler time is about 200-203 s/epoch. No R7 job was moved, interrupted or duplicated, and frozen settings were unchanged.

## Resource and seed0 status check (2026-12-07 10:34 UTC)

GPU0: 10% utilization / 4074 MiB; LastFM seeds1/2 remain active, each ~100% of one CPU core and ~0.9 GiB host RAM. LastFM seed0 stopped at 10:34:11 UTC with wrapper exit_code=127; its log says `/r6-runtime: No such file or directory`. Its fit receipt nevertheless states `FIT_AND_VALIDATION_COMPLETE`, records 15 epochs (0-14), best_epoch 9, and its checkpoint SHA matches `best.pt`; this status/receipt discrepancy is retained for investigation and no replay was launched. GPUs1/2 remain occupied by OpenOCR at 82%/85% and ~23000 MiB each. Host load is 4.60 on 64 logical CPUs with 230 GiB available. Thus system CPU/RAM are not saturated, but only GPU0 is safely available to R7 under the no-interruption constraint; the two remaining LastFM fits are already concurrent there. Ordered per-seed sampling and the frozen one-thread runtime were not changed.
