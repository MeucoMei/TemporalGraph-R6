#!/usr/bin/env python3
"""Validate existing sealed Wikipedia validation exports before run02 resume."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "/kit")
from common import gate, validate_export

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--r9-results", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    gate_sha = gate(a.r9_results)
    exports = [validate_export(a.out, "Wikipedia", seed, gate_sha) for seed in range(3)]
    print(json.dumps({
        "status": "EXISTING_WIKIPEDIA_EXPORTS_VERIFIED",
        "exports": exports,
        "test_scores_read": False,
        "logits_content_emitted": False
    }, sort_keys=True))

if __name__ == "__main__":
    main()
