#!/usr/bin/env bash
# Run the focused high-repetition suites built by make_focus.py.
#
# These cover only the cases whose LIFT/HARM/DEAD classification was ambiguous
# at n=1. Settled cases stay in the normal run_all.sh sweep at n=1.
#
# Usage:
#   python3 evals/promptfoo/make_focus.py     # build configs_focus/
#   ./run_focus.sh                            # all focus suites
#   ./run_focus.sh gke-upgrades               # one
set -euo pipefail
cd "$(dirname "$0")/configs_focus"

: "${VERTEX_PROJECT_ID:?set VERTEX_PROJECT_ID to your GCP project}"

mkdir -p ../results_focus
dirty=0
for cfg in ${1:+$1.yaml} ${1:-*.yaml}; do
  [ -f "$cfg" ] || continue
  skill="${cfg%.yaml}"
  echo "=== $skill ==="
  npx promptfoo eval -c "$cfg" \
    --output "../results_focus/${skill}.json" \
    --no-cache || echo "!!! $skill had failures (expected — these are the ambiguous cases)"

  python3 - "$skill" <<'PY' || dirty=1
import json, sys, collections
skill = sys.argv[1]
INFRA = ("RateLimitExhaustedError", "No output found", "Could not extract JSON",
         "ECONNRESET", "fetch failed", "500 Internal", "deadline",
         "MALFORMED_FUNCTION_CALL", "blocked due to safety")
try:
    rs = json.load(open(f"../results_focus/{skill}.json"))["results"]["results"]
except Exception as e:
    print(f"!!! {skill}: could not read results ({e})"); sys.exit(1)
tally = collections.Counter(); infra = collections.Counter()
for r in rs:
    err = r.get("error") or ""
    out = (r.get("response") or {}).get("output") or ""
    if not err: tally["pass"] += 1
    elif any(s in err for s in INFRA) or not out.strip():
        tally["infra"] += 1; infra[r["provider"]["label"]] += 1
    else: tally["fail"] += 1
graded = tally["pass"] + tally["fail"]
print(f"    {skill}: {tally['pass']} pass / {tally['fail']} rubric-fail "
      f"of {graded} graded ({100*tally['pass']//graded if graded else 0}%)")
if infra:
    print(f"!!! {skill}: {tally['infra']}/{len(rs)} INFRA errors: "
          + ", ".join(f"{m}={c}" for m, c in infra.most_common()))
    sys.exit(1)
PY
done

echo
if [ "$dirty" -ne 0 ]; then
  echo "!!! Some focus suites had INFRA errors. With max_tokens set explicitly this"
  echo "!!! should be near zero — investigate before trusting the reclassification."
fi
echo "Reclassify with: python3 evals/promptfoo/make_focus.py --results evals/promptfoo/results_focus"
exit "$dirty"
