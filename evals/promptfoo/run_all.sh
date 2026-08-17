#!/usr/bin/env bash
# Run every per-skill promptfoo suite (bare vs with-skill, 3 models via Vertex AI).
#
# Prerequisites:
#   gcloud auth application-default login
#   export VERTEX_PROJECT_ID=<your-project>
#   export VERTEX_REGION=global          # or us-east5 etc. for Claude-model regions
#   npx promptfoo --version              # >= 0.100 recommended
#
# Usage:
#   ./run_all.sh                # all skills
#   ./run_all.sh gke-storage    # one skill
set -euo pipefail
cd "$(dirname "$0")/configs"

: "${VERTEX_PROJECT_ID:?set VERTEX_PROJECT_ID to your GCP project}"

mkdir -p ../results
dirty=0
for cfg in ${1:+$1.yaml} ${1:-*.yaml}; do
  [ -f "$cfg" ] || continue
  skill="${cfg%.yaml}"
  echo "=== $skill ==="
  npx promptfoo eval -c "$cfg" \
    --output "../results/${skill}.json" \
    --no-cache || echo "!!! $skill had failures (expected for defect-sentinel cases)"

  # promptfoo writes BOTH judge rubric reasons and infrastructure errors into the
  # same `error` field, and scores both as success:false. They are not the same
  # thing: a rubric failure is a real graded result (the model answered and the
  # judge rejected it), while an infra error is MISSING DATA that must be excluded
  # before computing lift. Discriminator: an infra error has no model output.
  # Only infra errors make a run untrustworthy.
  python3 - "$skill" <<'PY' || dirty=1
import json, sys, collections
skill = sys.argv[1]
INFRA = ("RateLimitExhaustedError", "No output found", "Could not extract JSON",
         "ECONNRESET", "fetch failed", "500 Internal", "deadline",
         "MALFORMED_FUNCTION_CALL", "blocked due to safety")
try:
    rs = json.load(open(f"../results/{skill}.json"))["results"]["results"]
except Exception as e:
    print(f"!!! {skill}: could not read results ({e})"); sys.exit(1)
tally = collections.Counter()
infra = collections.Counter()
for r in rs:
    err = r.get("error") or ""
    out = (r.get("response") or {}).get("output") or ""
    if not err:
        tally["pass"] += 1
    elif any(s in err for s in INFRA) or not out.strip():
        tally["infra"] += 1
        infra[r["provider"]["label"]] += 1
    else:
        tally["fail"] += 1
graded = tally["pass"] + tally["fail"]
print(f"    {skill}: {tally['pass']} pass / {tally['fail']} rubric-fail "
      f"of {graded} graded ({100*tally['pass']//graded if graded else 0}%)")
if infra:
    print(f"!!! {skill}: {tally['infra']}/{len(rs)} cells had INFRA errors "
          "(missing data — exclude from lift, do not count as failures): "
          + ", ".join(f"{m}={c}" for m, c in infra.most_common()))
    print(f"!!! lower maxConcurrency or check per-model quota")
    sys.exit(1)
PY
done

echo
if [ "$dirty" -ne 0 ]; then
  echo "!!! At least one suite had INFRA errors — see above. Those cells are missing"
  echo "!!! data: exclude them before computing lift. Rubric failures are fine."
fi
echo "View results: npx promptfoo view   (or inspect evals/promptfoo/results/*.json)"
exit "$dirty"
