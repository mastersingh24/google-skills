# GKE Skills — promptfoo eval harness (Vertex AI)

Runs every GKE skill eval suite as a **model × skill matrix** on Vertex AI. Each case is
asked twice per model: once with a bare prompt, once with the skill injected. The gap
between the two arms is the skill's measured value.

| Contestant | Vertex ID | Notes |
|---|---|---|
| `gemini-3.1-pro` | `gemini-3.1-pro-preview` | Pro-tier Gemini; the Vertex ID carries a `-preview` suffix |
| `gemini-3.6-flash` | `gemini-3.6-flash` | Flash tier — cheapest, and consistently shows the largest lift |
| `claude-opus-5` | `claude-opus-5` | Claude on Vertex uses bare first-party IDs: **no** `anthropic.` prefix, **no** date suffix |

Judge for all `llm-rubric` assertions: `vertex:claude-sonnet-5` — deliberately **not** a
contestant, so no model grades itself and grading is consistent across columns.

Three models × two arms = six columns per case. With 110 cases that's 660 target calls plus
rubric grading per full sweep (~2 hours at `maxConcurrency: 3`).

## Layout

```
convert_textproto.py     # evals/gke/*.textproto -> configs/ + tests/ + prompts/
make_focus.py            # results/ -> configs_focus/ + tests_focus/ (high-repetition reruns)
run_all.sh               # full sweep, or one suite
run_focus.sh             # the focused high-repetition suites
configs/<skill>.yaml     # one promptfoo config per skill
tests/<skill>.tests.yaml
prompts/bare.txt                 # {{prompt}} only
prompts/<skill>.with_skill.txt   # SKILL.md + references/ injected, then {{prompt}}
configs_focus/, tests_focus/     # per-run focus selection (gitignored)
results/                 # JSON output per suite (gitignored)
```

`configs_focus/` and `tests_focus/` are a selection derived from whatever is in `results/` at
the time you run `make_focus.py`. They are rewritten on every invocation and describe one
run, not the repo, so they are gitignored — regenerate rather than expecting them present.

`configs/`, `tests/`, and `prompts/` are **generated**. Skill content is snapshotted into
`prompts/*.with_skill.txt` at generation time, so `convert_textproto.py` must be rerun after
any SKILL.md edit — and must *not* be rerun mid-sweep, or the corpus ends up half-old and
half-new.

## Setup

```bash
gcloud auth application-default login
export VERTEX_PROJECT_ID=<your-project>
export VERTEX_REGION=global        # Claude models: "global", or a region where they're
                                   # enabled for your project (e.g. us-east5)
```

## Run

```bash
python3 evals/promptfoo/convert_textproto.py   # regenerate first — always
./evals/promptfoo/run_all.sh                   # all 22 suites
./evals/promptfoo/run_all.sh gke-storage       # one suite
npx promptfoo view                             # browse the matrix UI
```

## Reading results — the 2×2 that matters

Per case and per model, compare the `bare` and `with-skill` arms:

| | with-skill passes | with-skill fails |
|---|---|---|
| **bare passes** | skill redundant for this model (deletion evidence) | **skill harms** — fix the skill |
| **bare fails** | genuine lift — the skill's justification | content gap |

A skill whose cases are redundant across *all* models is a deletion candidate; redundant on
the strong model but lifting the weak one means keep it for that model's users.

The **harm** quadrant is the one to act on. It is usually the anchoring failure mode: a
loaded skill narrows the model to the skill's framing, so an incomplete inline summary makes
a strong model *worse* than it was with no skill at all. The fix is to enumerate every
load-bearing field inline rather than deferring to `references/`.

## Two traps that will silently corrupt your numbers

**1. promptfoo conflates rubric failures with infrastructure errors.** Both are written to
the same `error` field and both score `success: false`. They are completely different: a
rubric failure is a real graded result, an infra error is *missing data* and must be excluded
before computing lift. Discriminator: an infra error has no model output. Treating every
error-bearing cell as missing discards legitimate failures and flattens real lift toward
zero; treating every one as a failure invents harm that isn't there. `run_all.sh` and
`make_focus.py` separate the two and fail loudly on infra.

**2. `max_tokens` must be set explicitly.** promptfoo's Vertex Claude provider defaults it to
2048 for thinking models and 512 otherwise. `claude-opus-5` emits a `thinking` block before
its `text` block and real answers to these prompts run 2200–3400 output tokens, so at the
default the budget is exhausted *during thinking* and the response returns HTTP 200,
`stop_reason: max_tokens`, with zero content blocks. promptfoo reports that as "No output
found in Claude API response" — which reads like throttling but is truncation. Measured cost
of leaving it at the default: **19% of all cells lost**, concentrated on the strongest model
and on the longer with-skill arm, which suppressed measured lift. The configs now set
`max_tokens: 8192` (judge: 2048); infra loss dropped to under 1%.

## Repetition and noise

Single-run results are noisy: measured cell-level test-retest flip rate is **~13%**, so any
individual case that differs by one cell between arms is inside the noise floor. Don't act on
it.

Rather than rerun all 110 cases at n=8 (5280 cells, ~12h), classify first and spend the
repetitions where the classification is actually in doubt:

```bash
python3 evals/promptfoo/make_focus.py --results evals/promptfoo/results
./evals/promptfoo/run_focus.sh
```

`make_focus.py` marks a case **settled** when both arms are unanimous across ≥2 graded cells
and the pair is decisive, and **ambiguous** otherwise (harm, dead-fail, partial, weak lift).
Settled cases stay at n=1 as regression tripwires.

If the ambiguous set is dominated by "thin-data" cases, that means cells were *lost*, not
mixed — fix infra loss before spending 8× on them.

## Model-specific notes

- **Do not add `temperature` / `top_p` / `top_k`** to the Claude providers — they reject
  sampling parameters with a 400. The configs omit them.
- **Keep `maxConcurrency` low.** At 8, the Vertex per-base-model rate limit rejected cells in
  bursts — one model could lose a whole 10-cell suite — and promptfoo records a rate-limit
  error as a test failure, silently, behind a plausible-looking pass rate.
- **Safety classifiers** can return `stop_reason: "refusal"` (HTTP 200) on security-adjacent
  prompts. A refusal grades as a failed rubric, so eyeball rows in the workload-security and
  platform-security suites before drawing conclusions.

## Fidelity caveat

This is the **content arm**: the skill is injected into the prompt, which measures whether
the skill's content adds value — not whether the skill's frontmatter description would have
caused it to load in a real harness. Routing failures (bad descriptions) need the harness
arm: wrap `claude -p` / gemini-cli with promptfoo's `exec:` provider, with the skills
directory present vs absent. The suites' routing cases (e.g.
`gke_basics_routes_to_specialized_skill`) only fully exercise routing in that arm.
