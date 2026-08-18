#!/usr/bin/env python3
"""Build focused high-repetition promptfoo configs for the AMBIGUOUS cases only.

Why not just raise `repeat` on every suite: at n=8 the full matrix is
110 cases x 3 models x 2 arms x 8 = 5280 cells (~12h). Most of that re-confirms
cases that were unanimous across two independent runs. Measured cell-level
test-retest flip rate is ~13%, and it is concentrated in a handful of cases.

So classify first, then spend the repetitions where the classification is
actually in doubt:

  SETTLED   bare arm unanimous AND skill arm unanimous, >=2 graded cells each,
            and the pair is decisive (all-fail -> all-pass, or all-pass both).
            Keep at n=1 as a regression tripwire.
  AMBIGUOUS everything else: HARM, DEAD-FAIL, PARTIAL, weak/partial LIFT, and
            "thin-data" cases where infra loss left <2 graded cells in an arm.

Run convert_textproto.py first (this reuses its parser and its prompt files),
then:
  python3 evals/promptfoo/make_focus.py --results evals/promptfoo/results
  evals/promptfoo/run_focus.sh

NOTE: thin-data cases are ambiguous only because cells were LOST, not because
the result was mixed. Fix infra loss before spending 8x on them — see the
MAX_OUTPUT_TOKENS comment in convert_textproto.py.
"""

import argparse
import collections
import importlib.util
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]

spec = importlib.util.spec_from_file_location("cv", HERE / "convert_textproto.py")
cv = importlib.util.module_from_spec(spec)
_argv, sys.argv = sys.argv, ["convert_textproto.py"]
spec.loader.exec_module(cv)
sys.argv = _argv

# An infra error is missing data; a rubric failure is a real graded result.
# Discriminator: infra errors carry no model output. Keep in sync with run_all.sh.
INFRA = ("RateLimitExhaustedError", "No output found", "Could not extract JSON",
         "ECONNRESET", "fetch failed", "500 Internal", "deadline",
         "MALFORMED_FUNCTION_CALL", "blocked due to safety")


def classify(results_dir: Path):
    cases = collections.defaultdict(lambda: collections.defaultdict(list))
    for p in sorted(results_dir.glob("*.json")):
        suite = p.stem
        try:
            rows = json.loads(p.read_text())["results"]["results"]
        except Exception:
            continue
        for r in rows:
            err = r.get("error") or ""
            out = (r.get("response") or {}).get("output") or ""
            if not err:
                st = "P"
            elif any(s in err for s in INFRA) or not out.strip():
                st = "I"
            else:
                st = "F"
            arm = "skill" if "with-skill" in (r.get("prompt") or {}).get("label", "") else "bare"
            cases[(suite, (r.get("testCase") or {}).get("description", ""))][arm].append(st)

    ambiguous, settled = [], []
    for (suite, desc), arms in sorted(cases.items()):
        bare = [x for x in arms["bare"] if x != "I"]
        skill = [x for x in arms["skill"] if x != "I"]
        if len(bare) < 2 or len(skill) < 2:
            ambiguous.append((suite, desc, "thin-data")); continue
        bp, kp = bare.count("P") / len(bare), skill.count("P") / len(skill)
        if (bp == 0 and kp == 1) or (bp == 1 and kp == 1):
            settled.append((suite, desc))
        else:
            tag = ("DEAD-FAIL" if bp == 0 and kp == 0 else "HARM" if kp < bp
                   else "PARTIAL" if kp == bp else "weak-LIFT")
            ambiguous.append((suite, desc, tag))
    return ambiguous, settled


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(HERE / "results"))
    ap.add_argument("--repeat", type=int, default=8)
    ap.add_argument("--tags", default="",
                    help="comma-separated subset of HARM,DEAD-FAIL,PARTIAL,weak-LIFT,"
                    "thin-data. Default: all ambiguous. Use HARM,DEAD-FAIL,PARTIAL to "
                    "spend repetitions only where the skill may be failing to help.")
    ap.add_argument("--cases", default="",
                    help="comma-separated suite/case-name pairs to rerun, bypassing "
                    "classification entirely. Use this to re-confirm specific cases after "
                    "a skill edit: the n=1 tags describe the OLD corpus and will not match "
                    "the set you actually care about.")
    args = ap.parse_args()

    ambiguous, settled = classify(Path(args.results))
    if args.cases:
        picked = [p.strip().split("/", 1) for p in args.cases.split(",") if p.strip()]
        ambiguous = [(s, c, "explicit") for s, c in picked]
        print(f"--cases: rerunning {len(ambiguous)} explicitly named cases "
              "(classification bypassed)")
    keep = {t.strip() for t in args.tags.split(",") if t.strip()}
    if keep:
        dropped = [a for a in ambiguous if a[2] not in keep]
        ambiguous = [a for a in ambiguous if a[2] in keep]
        print(f"--tags {','.join(sorted(keep))}: keeping {len(ambiguous)} cases, "
              f"SKIPPING {len(dropped)} ambiguous cases "
              f"({', '.join(f'{t}={n}' for t, n in collections.Counter(d[2] for d in dropped).most_common())})")
    want = collections.defaultdict(set)
    for suite, desc, _ in ambiguous:
        want[suite].add(desc)

    (HERE / "configs_focus").mkdir(exist_ok=True)
    (HERE / "tests_focus").mkdir(exist_ok=True)

    # run_focus.sh globs these directories, so a stale config from an earlier
    # selection would be silently re-run as if it were part of this one. Clear
    # first: the selection you just made is the selection that runs.
    stale = 0
    for old in (*(HERE / "configs_focus").glob("*.yaml"),
                *(HERE / "tests_focus").glob("*.tests.yaml")):
        old.unlink()
        stale += 1
    if stale:
        print(f"cleared {stale} stale focus files from a previous selection")

    written = 0
    for suite_path in sorted(cv.SUITES_DIR.glob("*-eval.textproto")):
        skill = suite_path.stem.removesuffix("-eval")
        if skill not in want:
            continue
        suite_name, cases = cv.parse_suite(suite_path)
        picked = [c for c in cases if c["name"] in want[skill]]
        if not picked:
            continue

        tests = [{"description": c["name"], "vars": {"prompt": c["prompt"]},
                  "assert": [{"type": "llm-rubric", "value": e} for e in c["expectations"]]}
                 for c in picked]
        (HERE / "tests_focus" / f"{skill}.tests.yaml").write_text(
            yaml.safe_dump(tests, sort_keys=False, width=100, allow_unicode=True))

        providers = [{"id": mid, "label": label,
                      "config": {"max_tokens": cv.MAX_OUTPUT_TOKENS,
                                 "maxOutputTokens": cv.MAX_OUTPUT_TOKENS}}
                     for label, mid in cv.CONTESTANTS]
        config = {
            "description": f"{suite_name}: FOCUS x{args.repeat} on {len(picked)} ambiguous cases",
            "prompts": [
                {"id": "file://../prompts/bare.txt", "label": "bare"},
                {"id": f"file://../prompts/{skill}.with_skill.txt", "label": "with-skill"},
            ],
            "providers": providers,
            "defaultTest": {"options": {"provider": {
                "id": cv.JUDGE, "config": {"max_tokens": cv.JUDGE_MAX_TOKENS}}}},
            "tests": f"file://../tests_focus/{skill}.tests.yaml",
            "evaluateOptions": {"maxConcurrency": 3, "repeat": args.repeat},
        }
        (HERE / "configs_focus" / f"{skill}.yaml").write_text(
            yaml.safe_dump(config, sort_keys=False, width=110, allow_unicode=True))
        written += 1
        print(f"{skill}: {len(picked)} ambiguous cases x{args.repeat}")

    cells = sum(len(v) for v in want.values()) * len(cv.CONTESTANTS) * 2 * args.repeat
    print(f"\n{written} focus suites, {sum(len(v) for v in want.values())} ambiguous cases "
          f"({len(settled)} settled cases left at n=1)")
    print(f"{cells} cells at repeat={args.repeat}")
    by = collections.Counter(t for _, _, t in ambiguous)
    print("breakdown: " + ", ".join(f"{t}={n}" for t, n in by.most_common()))


if __name__ == "__main__":
    main()
