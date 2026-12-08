"""Initialize the CUDA runtime with no visible devices before invoking unchanged R9-D code."""
import os, runpy, sys
from pathlib import Path
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
import torch
if torch.cuda.is_available() or torch.cuda.device_count() != 0:
    raise SystemExit("CPU guard failed: a CUDA device is visible")
print(f"CPU_GUARD_VISIBLE_DEVICES={os.environ.get('CUDA_VISIBLE_DEVICES')!r}; torch={torch.__version__}; cuda_devices=0", flush=True)
script = Path(sys.argv[1]).resolve()
args = sys.argv[2:]
sys.path.insert(0, str(script.parent))
sys.argv = [str(script), *args]
runpy.run_path(str(script), run_name="__main__")
