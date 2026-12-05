
"""Make the published Linux training seed reach each method's sampler."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
CUR_NM_LOAD = "train_g, full_g, df, train_df, val_df, test_df, new_val_df, new_test_df, nfeat, efeat = load_data(args.data)\n"
ATNSF_TRAIN = """        pool_size=args.train_history_pool_size,
    )
else:
"""
ATNSF_EVAL = "\ntrainer = AsyncPipelineTrainer(\n"

SOURCES = {
    "curnm": (
        Path("CurNM/main.py"),
        [(CUR_NM_LOAD, CUR_NM_LOAD + 'set_random_seed(args.seed)\n'
                                   'logging.info("R6 CurNM training seed after data preparation: %d", args.seed)\n')],
    ),
    "atnsf": (
        Path("ATNSF/examples/tgn/train.py"),
        [
            (ATNSF_TRAIN, """        pool_size=args.train_history_pool_size,
    )
    if args.seed >= 0:
        neg_sampler.rng = np.random.default_rng(np.random.SeedSequence([args.seed, 0]))
else:
"""),
            (ATNSF_EVAL, """
if args.seed >= 0 and eval_neg_sampler is not neg_sampler and isinstance(eval_neg_sampler, support.HybridEdgeNegSampler):
    eval_neg_sampler.rng = np.random.default_rng(np.random.SeedSequence([args.seed, 1]))
""" + ATNSF_EVAL),
        ],
    ),
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in SOURCES:
        raise SystemExit("Provide curnm or atnsf followed by the frozen entry's arguments.")
    method = sys.argv.pop(1)
    relative, edits = SOURCES[method]
    source = ROOT / "official" / relative
    upstream = source.read_bytes()
    text = upstream.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            raise RuntimeError(f"The frozen {method} entry changed near {old[:100]}")
        text = text.replace(old, new)
    program = compile(text, str(source), "exec")
    print(json.dumps({
        "method": method, "source": relative.as_posix(),
        "upstream_sha256": hashlib.sha256(upstream).hexdigest(),
        "effective_source_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }), flush=True)
    if sys.argv[1:] == ["--verify-r6-seed-hook"]:
        return
    if method == "atnsf":
        sys.path.insert(0, str(source.parent.parent))
    sys.path.insert(0, str(source.parent))
    sys.argv[0] = str(source)
    exec(program, {"__name__": "__main__", "__file__": str(source), "__package__": None})


if __name__ == "__main__":
    main()

