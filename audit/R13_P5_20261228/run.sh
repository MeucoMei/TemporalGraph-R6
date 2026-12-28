#!/bin/bash
set -euo pipefail
umask 077
cd "$D"
check() {
 for t in "$V" "$B" "$C"; do
 if [[ $t == "$V" ]];then h=1c9d218ccef34dfea35c459bc02b8e56d49f2ad6d4c46800bd88195ff9edb18c;elif [[ $t == "$B" ]];then h=6752e00bb214d0fd02d7d790efb49cadb6f4e5d2f4af09aac21eb6c1e5536eb8;else h=9cdeb6a8be82a1019fd5bed4cffac798d525ae53ca62e47e06a741e0274740ac;fi
 (cd "$t";echo "$h  SEALED_SHA256SUMS"|sha256sum -c --quiet;sha256sum --quiet -c SEALED_SHA256SUMS;wc -l < SEALED_SHA256SUMS;echo "VERIFIED $h")
 done
}
date -u
echo "7716b02520c0d729569896bf21e6c381ef98ff9faba7153af0d1fef51f856c6c  src/protocol.md"|sha256sum --quiet -c -
sha256sum src/{protocol.md,run.sh,scores.py} > "$tag.source"
check
one(){
 local ds="$1"
 P="$B";if [[ $ds == email-dnc ]];then P="$C";fi
 source "$P/src/base.sh"
 ro "$D/src" /study
 ro "$P/public" /pub
 ro "$P/private/fit-$ds" /fits/$ds
 ro "$P/private/test-$ds" /saved/$ds
 if [[ $ds == sx-* ]];then
 ro "$V/private/preflight/preflight.json" /seal/preflight.json
 ro "$V/private/lock/readout_lock.json" /seal/readout_lock.json
 ro "$F/inputs_score" /inputs
 ro "$R/test_out/$ds" /baselines/$ds
 ro "$R/audit/all_tests_verified.json" /baselines/all_tests_verified.json
 for d in sx-askubuntu sx-superuser;do
 ro "$V/private/$d" "/seal/$d"
 ro "$F/output/$d/readouts" "/orig/$d/readouts"
 if [[ $d != "$ds" ]];then ro "$P/private/fit-$d" /fits/$d;fi
 for j in 0 1 2;do for x in validation_export.json validation_logits_PRIVATE.npz validation_ranks.npz fit_receipt.json test_export.json test_claim.json test_logits_PRIVATE.npz;do ro "$F/output/$d/seed$j/$x" "/orig/$d/seed$j/$x";done;done
 done
 else
 ro "$P/private/input" /ext/input
 for j in 0 1 2;do ro "$P/private/seed$j" /ext/seed$j;done
 fi
 cd "$D"
 mkdir "$tag-$ds"
 docker run --rm "${opts[@]}" --mount "type=bind,source=$D/$tag-$ds,target=/out" "$img" -B -u /study/scores.py "$ds"
}
for site in "$@";do one "$site";done
check
date -u
