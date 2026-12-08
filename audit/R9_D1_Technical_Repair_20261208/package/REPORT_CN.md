# R9-D1 CPU technical repair execution audit

**Execution date:** 2026-12-08 (Asia/Singapore)  
**Status:** `TECHNICAL_STOP` at pinned-runtime preflight; `0/6` real CPU replays started.

## Outcome

The frozen `run_r9d1.sh` launcher was run once on the original R6 lab host with the exact locally pinned Docker image. The image ID matched `sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a`. The package SHA-256 manifest passed. The original R6 TGN source manifest, R9-D locks, Wikipedia gate receipt, R9 result pins, and all eight R6 event/candidate/feature input pins were verified before launch.

The container imported Torch and passed the code's CPU visibility guard (`torch.cuda.device_count() == 0` and `torch.cuda.is_available() == false`). Preflight then stopped at `import scipy,pandas` with `ModuleNotFoundError: No module named 'pandas'`. Because runtime metadata is written only after that import, the exact Torch/NumPy/SciPy versions were not recorded by the runner. The image was not changed, dependencies were not installed, and no alternate image or environment was tried.

The launcher exited with code 1 at `2026-12-08T02:37:40Z`. Wikipedia seed 0 did not enter `extract`; therefore none of the six ranking replays, readout fits, joint analyses, or any test-data operation ran. No scientific parity result was produced. Frozen thresholds and R9-D conclusions remain unchanged.

Per D1's fail-closed protocol, the run was not retried. `outputs/run01` is preserved as the single failed attempt. No checkpoint, validation rank, candidate file, test file, per-query mismatch table, or model weight is included in this audit package.

## Input layout and preservation

The original R6 archives were split between the Wikipedia and LastFM roots. To satisfy the runner's single-root path layout without editing or copying archived inputs, a new `R6_INPUT_VIEW` was created with eight file-level symbolic links to the original event archives, validation candidates, and feature arrays. Their SHA-256 values match the frozen pins. The view contains no test candidates, test ranks, or test receipts. The launcher resolved all required frozen input paths. The original R6, R8, and R9 source/results were left unchanged.

The three validation locks matched the previously audited R9-D hashes. All six frozen `fixed_50pct/seed{0,1,2}` checkpoint, fit-receipt, and validation-rank files existed; this attempt did not open or hash checkpoint weights or ranking contents because runtime preflight failed before replay.

## Runtime restrictions applied

The exact D1 launcher used the pinned image with `--pull=never`, `--network none`, `--read-only`, a 2 CPU / 8 GiB memory limit, dropped Linux capabilities, no-new-privileges, `CUDA_VISIBLE_DEVICES=-1`, and `NVIDIA_VISIBLE_DEVICES=void`. No GPU was requested or passed to the container. The exact image ID matched the protocol pin; the local image had no RepoDigest metadata.

## Preserved evidence

- `run_status.txt`: exit code and end timestamp written by the frozen launcher.
- `image_binding.txt`: actual image ID, expected pin, and start timestamp.
- `logs/preflight.log`: unmodified runner preflight output showing the missing `pandas` dependency.
- `input_sha256.txt`: hashes for the pinned inputs and locks checked before the failed preflight.
- `SHA256SUMS.txt`: checksums of this public audit package.

This is an environment technical stop, not a negative scientific finding. The exact pinned image needs the already-frozen required dependency set for a future authorized attempt; this audit does not authorize modifying or rebuilding that image.
