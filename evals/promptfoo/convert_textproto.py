#!/usr/bin/env python3
"""Convert EvalSuite textproto files into promptfoo configs.

For each evals/gke/<skill>-eval.textproto this generates:
  evals/promptfoo/tests/<skill>.tests.yaml     - promptfoo test cases (llm-rubric asserts)
  evals/promptfoo/prompts/<skill>.with_skill.txt - prompt template with the skill injected
  evals/promptfoo/configs/<skill>.yaml         - promptfoo config: 3 models x (bare|with-skill)

Model x skill lift design:
  - Each model appears twice: once paired with the 'bare' prompt, once with 'with-skill'.
  - Expectations become `llm-rubric` assertions, graded by a fixed judge model
    (claude-sonnet-5 on Vertex) that is NOT one of the contestants.

Reading results: promptfoo writes judge rubric reasons AND infrastructure errors
into the same `error` field, scoring both as success:false. They are different.
A rubric failure is a real graded result; an infra error is missing data and must
be excluded before computing lift. Discriminator: an infra error has no model
output. Do NOT treat every error-bearing cell as missing data — that discards
legitimate failures and flattens real lift to zero.

Usage (from repo root):
  python3 evals/promptfoo/convert_textproto.py [--no-references] [--include-assets]
"""

import argparse
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SUITES_DIR = REPO_ROOT / "evals" / "gke"
OUT_DIR = REPO_ROOT / "evals" / "promptfoo"
SKILLS_DIR = REPO_ROOT / "skills" / "cloud"

# Vertex AI model IDs, verified reachable in this project (location: global).
# Claude models on Vertex use bare first-party IDs (no `anthropic.` prefix,
# no date suffixes). Gemini 3.1 Pro's Vertex ID carries a -preview suffix.
CONTESTANTS = [
    ("gemini-3.1-pro", "vertex:gemini-3.1-pro-preview"),
    ("gemini-3.7-flash", "vertex:gemini-3.7-flash"),
    ("claude-opus-5", "vertex:claude-opus-5"),
]
# The Flash column moved 3.6 -> 3.7 on 2026-08-18. Flash is the weakest contestant
# and therefore where the skills show the most lift, so measuring it against a
# superseded model overstates their value. Swap rather than add a fourth column:
# a fourth makes it 880 cells and still doesn't answer whether 3.6 was stale.
# Note `gemini-3.7-flash-preview` and `gemini-3.6-pro` both 404 — use bare IDs.
#
# claude-fable-5 was a contestant until 2026-08-14, when access was lost. Opus
# covers the frontier-Claude column now. Its per-base-model quota in this project
# was also intermittently exhausted (429, not 403) — 23 of 240 Fable cells, and
# 20 of those concentrated in just two suites (gke-app-onboarding, gke-golden-path,
# 10/10 each) run at maxConcurrency 8. Do not re-add Fable without confirming quota.
#
# Judge for llm-rubric grading. Must NOT be a contestant. claude-sonnet-4-6 is
# a nonexistent model ID (404, not an entitlement problem) — the earlier
# fallback to haiku-4-5 put the weakest model in the setup in charge of grading
# everything stronger than it. sonnet-5 is reachable and is the intended tier.
JUDGE = "vertex:claude-sonnet-5"

# MUST be set explicitly. promptfoo's Vertex Claude provider defaults max_tokens
# to 2048 for thinking models and 512 otherwise (vertex bundle:
#   let maxTokens = config.max_tokens || config.maxOutputTokens || 0;
#   if (!maxTokens) maxTokens = thinkingConsumesTokens ? 2048 : 512;
# ). claude-opus-5 emits a `thinking` block before its `text` block, and real
# answers to these prompts run 2200-3400 output tokens — so at the 2048 default
# the budget is exhausted during thinking and the response comes back HTTP 200,
# stop_reason=max_tokens, with ZERO content blocks. promptfoo reports that as
# "No output found in Claude API response" with a null raw payload, which reads
# like throttling but is truncation. Measured cost of the default: 19% of all
# cells lost (129/660) in the 2026-08-14 sweep, concentrated on opus-5.
# Verified by direct Vertex probe: max_tokens=1 reproduces blocks={} exactly.
MAX_OUTPUT_TOKENS = 8192
# The judge only emits a short JSON verdict, but truncating it mid-object is
# what produces "Could not extract JSON from llm-rubric response".
JUDGE_MAX_TOKENS = 2048

TOKEN_RE = re.compile(
    r"""
    "((?:\\.|[^"\\])*)"      # quoted string (group 1)
    | ([A-Za-z_][A-Za-z0-9_]*) # identifier (group 2)
    | ([{}:])                  # punctuation (group 3)
    """,
    re.VERBOSE,
)


_ESCAPES = {'\\"': '"', "\\\\": "\\", "\\n": "\n", "\\t": "\t"}


def unescape(s: str) -> str:
    # Targeted unescaping only — unicode_escape would corrupt non-ASCII (em dashes etc.)
    return re.sub(r'\\["\\nt]', lambda m: _ESCAPES[m.group(0)], s)


def tokenize(text: str):
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        for m in TOKEN_RE.finditer(line):
            if m.group(1) is not None:
                yield ("STR", unescape(m.group(1)))
            elif m.group(2) is not None:
                yield ("ID", m.group(2))
            else:
                yield ("PUNCT", m.group(3))


def parse_suite(path: Path):
    tokens = list(tokenize(path.read_text()))
    suite_name = None
    cases = []
    i = 0

    def collect_strings(j):
        parts = []
        while j < len(tokens) and tokens[j][0] == "STR":
            parts.append(tokens[j][1])
            j += 1
        return "".join(parts), j

    while i < len(tokens):
        kind, val = tokens[i]
        if kind == "ID" and val == "suite_name":
            suite_name, i = collect_strings(i + 2)
        elif kind == "ID" and val == "cases":
            assert tokens[i + 1] == ("PUNCT", "{"), f"expected {{ after cases in {path}"
            i += 2
            case = {"name": None, "prompt": None, "expectations": []}
            while tokens[i] != ("PUNCT", "}"):
                k, v = tokens[i]
                if k == "ID" and v == "name":
                    case["name"], i = collect_strings(i + 2)
                elif k == "ID" and v == "prompt":
                    case["prompt"], i = collect_strings(i + 2)
                elif k == "ID" and v == "expectations":
                    exp, i = collect_strings(i + 2)
                    case["expectations"].append(exp)
                else:
                    i += 1
            cases.append(case)
            i += 1
        else:
            i += 1
    return suite_name, cases


def skill_content(skill: str, include_references: bool, include_assets: bool) -> str:
    skill_dir = SKILLS_DIR / skill
    parts = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        sys.exit(f"missing {skill_md}")
    parts.append(f"===== {skill}/SKILL.md =====\n{skill_md.read_text()}")
    if include_references:
        for ref in sorted((skill_dir / "references").glob("*.md")) if (skill_dir / "references").is_dir() else []:
            parts.append(f"===== {skill}/references/{ref.name} =====\n{ref.read_text()}")
    if include_assets:
        assets_dir = skill_dir / "assets"
        if assets_dir.is_dir():
            for asset in sorted(assets_dir.iterdir()):
                if asset.is_file():
                    parts.append(f"===== {skill}/assets/{asset.name} =====\n{asset.read_text()}")
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-references", action="store_true",
                    help="inject only SKILL.md (skip references/ - not recommended: "
                    "skills follow the lean-SKILL.md format and keep detail in references)")
    ap.add_argument("--include-assets", action="store_true",
                    help="also inject assets/ files into the with-skill arm")
    args = ap.parse_args()

    for sub in ("configs", "tests", "prompts"):
        (OUT_DIR / sub).mkdir(parents=True, exist_ok=True)

    bare_prompt = OUT_DIR / "prompts" / "bare.txt"
    bare_prompt.write_text("{{prompt}}\n")

    suites = sorted(SUITES_DIR.glob("*-eval.textproto"))
    if not suites:
        sys.exit(f"no suites found in {SUITES_DIR}")

    for suite_path in suites:
        skill = suite_path.stem.removesuffix("-eval")
        suite_name, cases = parse_suite(suite_path)

        tests = []
        for case in cases:
            tests.append({
                "description": case["name"],
                "vars": {"prompt": case["prompt"]},
                "assert": [{"type": "llm-rubric", "value": exp} for exp in case["expectations"]],
            })
        tests_path = OUT_DIR / "tests" / f"{skill}.tests.yaml"
        tests_path.write_text(yaml.safe_dump(tests, sort_keys=False, width=100, allow_unicode=True))

        content = skill_content(skill, not args.no_references, args.include_assets)
        # promptfoo splits .txt prompt files into multiple prompts on lines of
        # bare dashes ("---"). Skill content is full of those (frontmatter,
        # horizontal rules) — neutralize them so the file stays ONE prompt.
        content = re.sub(r"(?m)^(\s*)-{3,}\s*$", r"\1- - -", content)
        with_skill_path = OUT_DIR / "prompts" / f"{skill}.with_skill.txt"
        with_skill_path.write_text(
            "You are assisting with Google Kubernetes Engine (GKE) tasks. The following "
            "Agent Skill is loaded; follow its instructions and facts when answering.\n\n"
            f'<skill name="{skill}">\n{content}\n</skill>\n\n{{{{prompt}}}}\n'
        )

        # One provider per model; promptfoo runs every prompt x every provider,
        # so the two prompt templates (bare / with-skill) produce the 2-arm
        # matrix per model natively. Do NOT add temperature/top_p/top_k:
        # the Claude providers reject sampling params with a 400.
        # Both keys are set because the provider reads `max_tokens` for Claude
        # and `maxOutputTokens` for Gemini; the unused one is ignored.
        providers = [{"id": model_id, "label": label,
                      "config": {"max_tokens": MAX_OUTPUT_TOKENS,
                                 "maxOutputTokens": MAX_OUTPUT_TOKENS}}
                     for label, model_id in CONTESTANTS]

        config = {
            "description": f"{suite_name}: bare vs with-skill on "
                           + " / ".join(label for label, _ in CONTESTANTS) + " (Vertex AI)",
            "prompts": [
                {"id": "file://../prompts/bare.txt", "label": "bare"},
                {"id": f"file://../prompts/{skill}.with_skill.txt", "label": "with-skill"},
            ],
            "providers": providers,
            "defaultTest": {
                "options": {
                    # Fixed judge for llm-rubric grading. Deliberately NOT one of the
                    # contestants so no model grades itself.
                    "provider": {"id": JUDGE,
                                 "config": {"max_tokens": JUDGE_MAX_TOKENS}},
                },
            },
            "tests": f"file://../tests/{skill}.tests.yaml",
            # Keep this low. At 8 the Vertex per-base-model rate limit rejected
            # cells in bursts (one model could lose a whole 10-cell suite), and
            # promptfoo records a rate-limit error as a test failure — silently,
            # with a plausible-looking pass rate. run_all.sh now separates infra
            # errors from rubric failures and fails loudly on the former.
            "evaluateOptions": {"maxConcurrency": 3},
        }
        config_path = OUT_DIR / "configs" / f"{skill}.yaml"
        config_path.write_text(yaml.safe_dump(config, sort_keys=False, width=110, allow_unicode=True))
        print(f"{skill}: {len(cases)} cases -> {config_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
