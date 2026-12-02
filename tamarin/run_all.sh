#!/usr/bin/env bash
# Authors: Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva
# Generates and verifies every model variant (U0-U8, D0-D3) and writes
# ../results/tamarin_results.csv. Requires tamarin-prover >= 1.8 and Maude.
#   bash run_all.sh                 # default 30-minute timeout per variant
#   TIMEOUT=7200 bash run_all.sh
set -u
cd "$(dirname "$0")"
export LANG=C.UTF-8 LC_ALL=C.UTF-8
TIMEOUT="${TIMEOUT:-3600}"
python3 gen_models.py >/dev/null
OUT=../results/tamarin_results.csv
mkdir -p ../results logs
tamarin-prover --version 2>&1 | head -n 4 > logs/version.txt
echo "variant,lemma,result,steps,seconds" > "$OUT"

run() {  # $1 variant id, $2 mode (--diff or "")
  local id="$1" mode="$2" log="logs/$1.log" start end secs rc
  start=$(date +%s.%N)
  timeout "$TIMEOUT" tamarin-prover $mode "models/$id.spthy" --prove --derivcheck-timeout=0 > "$log" 2>&1; rc=$?
  end=$(date +%s.%N); secs=$(python3 -c "print(round($end-$start,1))")
  if [ $rc -eq 124 ]; then echo "$id,ALL,timeout,,$secs" >> "$OUT"; return; fi
  # summary lines:  [LHS :|RHS :|DiffLemma:] lemma (...): verified (12 steps)
  sed -n '/summary of summaries/,$p' "$log" | grep -E '(verified|falsified|incomplete)' | while read -r line; do
    side=""; case "$line" in LHS*) side="[left] ";; RHS*) side="[right] ";; esac
    lemma=$(echo "$line" | sed -E 's/^(LHS :|RHS :|DiffLemma:)? *//; s/ .*//')
    res=$(echo "$line" | grep -oE 'verified|falsified|analysis incomplete' | head -1)
    steps=$(echo "$line" | sed -nE 's/.*\(([0-9]+) steps\).*/\1/p')
    echo "$id,${side}${lemma},$res,$steps,$secs" >> "$OUT"
  done
}

for v in U0_hygiene U1_reuse U2_ts_batch U3_idx_contig U4_corevoke U5_decoy_batch U6_signer_batch U7_overask U8_issuer_log; do
  run "$v" --diff
done
for v in D0_bound D1_unbound D2_nocheck D3_name_collision; do run "$v" ""; done
echo "Results written to $OUT"; cat "$OUT"
