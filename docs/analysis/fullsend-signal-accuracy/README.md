# Fullsend `risk` / `confidence` signal accuracy — historic cohort analysis

- **Ticket:** [RHAI-58491](https://redhat.atlassian.net/browse/RHAI-58491)
- **Repo:** `opendatahub-io/odh-dashboard`
- **Analysis date:** 2026-11-23
- **Cohort:** 570 Fullsend reviews with emitted signals (603 PRs touched by the bot, see [Cohort](#1-cohort))
- **Data:** [`data/cohort.csv`](data/cohort.csv), [`data/followup-adjudication.csv`](data/followup-adjudication.csv), [`data/stability.csv`](data/stability.csv)
- **Reproduce:** [`extract.py`](extract.py)

---

## 0. Headline findings

1. **The signal gate is broad, not sharp.** 278 of 570 reviews (48.8%) are refused approval on
   `risk ∈ {high, critical}` or `confidence = low`. Of those, 176 (63.3%) were merged with the
   exact reviewed head and no follow-up fix. Of the 89 refusals where the *only* objection was the
   signal (no failing check, no unjustified product-ask mismatch), 60 (67%) merged unchanged and
   never needed a fix.
2. **Confirmed misses are rare but real: 3 of 183 bot approvals (1.6%).** All three were
   `risk = medium`; one (`#10270`) turned `main` red for every PR, two (`#10474`, `#10491`) broke
   Cypress selectors. No approved PR was reverted.
3. **The gate catches real problems mostly through `risk`, not `confidence`.** All 8 confirmed
   defect catches had `risk = high` or `critical`. `confidence = low` alone (94 refusals) produced
   no confirmed product-defect catch.
4. **Dependency bumps are systematically refused.** 46 of 57 (81%) are `confidence = low`, none
   reached `high`, and only 3 were approved — yet 25 of the 26 that merged did so unchanged and
   produced no confirmed defect. This is the largest single block of over-caution.
5. **Signals are unstable across re-runs of the same head.** In 14 repeated-head groups, risk was
   identical 79% of the time, confidence 57%, and both 57%. 2 of 14 (14%) flipped the gate, both
   toward leniency; 8 of 14 (57%) produced a different `action`.
6. **The written rationale is not machine-readable.** Only 16 of 570 risk rationales name a
   "binding dimension"; the rest require prose interpretation. `confidence` rationales name
   evidence (81%), intent (13%) and completeness (6%) under a documented keyword rule.

---

## 1. Cohort

### Definition

| Item | Value |
| --- | --- |
| Inclusion | PRs in `opendatahub-io/odh-dashboard` that received a Fullsend review comment **and** whose latest sticky comment contains the `### Signals` table (schema v3) |
| Window (review time) | 2026-09-23 → 2026-11-23 |
| Window (PR creation) | 2026-08-26 → 2026-11-23 |
| Minimum sample | 250 (requirement); **570** captured |
| Excluded | 22 PRs whose latest sticky uses the pre-signal v2 layout (no `risk`/`confidence`), 11 PRs with bot activity but no sticky (failed/aborted reviews) |
| Unit | one row per PR = the **latest** reviewed head (Fullsend rewrites the sticky in place, `keep_history: false`) |

### Funnel

| Stage | PRs |
| --- | --- |
| PRs with a `fullsend-ai-review[bot]` comment | 603 |
| … with a `<!-- fullsend:review-agent -->` sticky | 592 |
| … with a Signals table (cohort) | **570** |
| … pre-signal v2 sticky | 22 |
| … no sticky (review failed before posting) | 11 |

Signal-era coverage by month: Sep 2026 = 11 reviews, Oct = 308, Nov = 251.

> The 22 pre-signal PRs include 8 repository reverts' targets — see §3.4. Signals did not exist
> when those PRs merged.

---

## 2. Q1 — Distribution

### 2.1 Levels

**Risk**

| level | n | share |
| --- | ---: | ---: |
| `low` | 97 | 17.0% |
| `medium` | 289 | 50.7% |
| `high` | 150 | 26.3% |
| `critical` | 34 | 6.0% |

**Confidence**

| level | n | share |
| --- | ---: | ---: |
| `low` | 154 | 27.0% |
| `medium` | 305 | 53.5% |
| `high` | 111 | 19.5% |

### 2.2 Risk × confidence

| risk \ confidence | `low` | `medium` | `high` | total |
| --- | ---: | ---: | ---: | ---: |
| `low` | 22 | 45 | 30 | 97 |
| `medium` | 72 | 158 | 59 | 289 |
| `high` | 46 | 85 | 19 | 150 |
| `critical` | 14 | 17 | 3 | 34 |
| **total** | **154** | **305** | **111** | **570** |

Only 30 of 570 (5.3%) are `low` risk + `high` confidence — the "obviously safe" cell. 278 reviews
(48.8%) are refused by at least one dimension; 60 (10.5%) are refused by both at once.

### 2.3 By PR shape

Shape is derived from the changed-file set (see `extract.py`), in priority order:
revert → dependency → harness (`.fullsend/`, `.github/`, `.tekton/`, `.claude/`) → docs →
cross-package → single-package → other.

| shape | n | risk low/med/high/crit | confidence low/med/high | signal-clear | approved | merged |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| docs | 3 | 3 / 0 / 0 / 0 | 1 / 1 / 1 | 2 | 1 | 2 |
| dependency | 57 | 11 / 30 / 9 / 7 | 46 / 11 / 0 | 6 | 3 | 26 |
| harness | 98 | 2 / 11 / 78 / 7 | 31 / 60 / 7 | 5 | 3 | 80 |
| single-package | 195 | 61 / 115 / 13 / 6 | 40 / 107 / 48 | 143 | 99 | 162 |
| cross-package | 195 | 19 / 119 / 48 / 9 | 32 / 118 / 45 | 123 | 67 | 151 |
| other | 22 | 1 / 14 / 2 / 5 | 4 / 8 / 10 | 13 | 10 | 17 |
| **total** | **570** | 97 / 289 / 150 / 34 | 154 / 305 / 111 | **292** | **183** | **438** |

Notes:

- **Harness PRs are effectively pre-refused**: 85 of 98 (87%) are `high`/`critical`; only 5 are
  signal-clear and 3 were approved. This is the design (`rating.md` says harness behavior is
  `high`), but it means Fullsend's own changes can never pass its gate.
- **Docs are rated correctly**: all 3 are `low` risk.
- **Reverts did not appear in the signal cohort** (0 rows); the repo's 8 reverts in the window all
  targeted pre-signal PRs.
- **Dependency**: 33 of 57 are authored by `dependabot`, 13 by `odh-dashboard-agent`.

---

## 3. Q2 — Outcomes

### 3.1 Outcome labels

| label | definition | n |
| --- | --- | ---: |
| merged as-is | merged, final head SHA == last reviewed head SHA | 408 (71.6%) |
| merged after changes | merged, commit(s) pushed after the last review | 30 (5.3%) |
| closed unmerged | abandoned/closed | 38 (6.7%) |
| still open | open at analysis time | 94 (16.5%) |

Median time from last review to merge: **2.7 h** (approved PRs: 2.4 h).

### 3.2 Gate outcome vs merge

| | merged | merged as-is | closed unmerged | open |
| --- | ---: | ---: | ---: | ---: |
| signal-clear (292) | 240 (82.2%) | 232 | 11 (3.8%) | 41 |
| refused (278) | 198 (71.2%) | 176 | 27 (9.7%) | 53 |

A refused PR is still merged 71% of the time; the refusal changes *how* it merges (30 vs 8
after-change merges) far more than *whether* it merges.

### 3.3 Follow-up fix PRs

Method: same-repo PRs created after merge, cross-referencing the target PR, with a fix/repair/
regression title, excluding backports and `[v3.6.0-fixes]` cherry-picks. 62 candidates → 26 after
title/backport filtering → 11 confirmed defect incidents after reading each body.

Confirmed attribution requires the follow-up body to name the target as the cause (e.g. "#10270
omits it", "#10459 started sending the header"). Full table:
[`data/followup-adjudication.csv`](data/followup-adjudication.csv).

### 3.4 Reverts

Zero reverts affected the 570 reviewed PRs. In the same window the repo merged 8 revert commits,
all targeting PRs that merged **before** signals existed (`#10380`, `#9680`, `#10048`, `#9763`,
`#9808`, `#9720`, `#9578`, `#9202`). Revert is too rare (8 events in ~600 merges) to calibrate
signals on its own.

### 3.5 Post-merge CI breakage

Not directly recorded. Proxy: a follow-up PR whose body says it repairs `main` or the CI pipeline.
Two such events: `#10274` (repair main after `#10268` + `#10270`) and `#10752` (Cypress tag jobs
after `#10588`). Both were refused by the gate at least once — except `#10270`, which was approved.

> **Unanswerable as stated.** GitHub does not retain post-merge CI state on the PR, and Fullsend
> stores no merge-time CI result. See §7.

---

## 4. Q3 — Accuracy

### 4.1 Definitions

- **Gate decision.** *clear* = `risk ∈ {low, medium}` **and** `confidence ∈ {medium, high}`;
  *refused* otherwise (this is exactly `rating-policy.json`'s refuse sets).
- **Confirmed defect.** A later same-repo PR whose body attributes a defect to the target (see §3.3).
- **False approve.** Gate clear **and** the bot's action was `approve` **and** a confirmed defect
  followed.
- **False alarm / over-caution.** Gate refused, yet the PR merged with the reviewed head unchanged
  and produced no confirmed defect.

### 4.2 Confusion matrix (confirmed defects only)

| | confirmed defect | no confirmed defect | rate |
| --- | ---: | ---: | ---: |
| **gate clear** (292) | 3 | 289 | **1.0%** |
| **gate refused** (278) | 8 | 270 | **2.9%** |

Fisher exact two-sided p = 0.13 (3/292 vs 8/278); restricting to bot `approve` (3/183) vs refused
(8/278) gives p = 0.05. With 11 events the confidence intervals are wide: the gate separates
defects only weakly, and it is not a defect predictor by design (risk = blast radius,
confidence = reviewability).

### 4.3 False approves (3 of 183 approvals = 1.6%)

| approved PR | risk / conf | shape | what materialised | follow-up | impact |
| --- | --- | --- | --- | --- | --- |
| [#10270](https://github.com/opendatahub-io/odh-dashboard/pull/10270) | medium / high | cross-package | `createTarget` helper omitted a newly required `installTargetName`; `main` type-check went red for every PR | [#10274](https://github.com/opendatahub-io/odh-dashboard/pull/10274) | **main-branch CI breakage** |
| [#10474](https://github.com/opendatahub-io/odh-dashboard/pull/10474) | medium / medium | single-package | whole-tile clickable change inserted a test id between the card root and the title; `.parents().first()` resolved the wrong node | [#10514](https://github.com/opendatahub-io/odh-dashboard/pull/10514) | Cypress suite failures |
| [#10491](https://github.com/opendatahub-io/odh-dashboard/pull/10491) | medium / medium | single-package | same pattern; invalidated the selector assumption in the benchmark gallery | [#10531](https://github.com/opendatahub-io/odh-dashboard/pull/10531) | Cypress suite failures |

All three sit in `medium` risk. Two are **test-only** impact. The one product-CI miss (`#10270`)
was co-caused by `#10268`, which *was* `high`/`high` and refused — the pair merged independently
because neither conflicted textually.

Candidate misses that did **not** survive adjudication (useful for honesty about the method):

- `#10240` — `#10274` repaired a test it added, but the breaking change came later from `#9802`.
- `#10398` — `#10403` fixed MLflow REST kwarg/endpoint bugs; the body does not attribute them to
  the SDK bump.
- `#10250` — `#10324` is an explicitly planned second phase of the cache redesign.
- `#10697` / `#10706` — `#10720` is an import-boundary guardrail plus test stabilisation.

### 4.4 Confirmed catches (8 refusals, 2.9%)

| refused PR | risk / conf | what the gate caught |
| --- | --- | --- |
| [#9929](https://github.com/opendatahub-io/odh-dashboard/pull/9929) | high / medium | challenger ledger refactor caused a host parsing bug (`#9949`) |
| [#10268](https://github.com/opendatahub-io/odh-dashboard/pull/10268) | high / high | required prop broke the install-target contract (`#10274`) |
| [#10331](https://github.com/opendatahub-io/odh-dashboard/pull/10331) | high / medium | adapters moved into pre-script; errors read as clean reviews, dispatch aborted (`#10357`, `#10434`) |
| [#10358](https://github.com/opendatahub-io/odh-dashboard/pull/10358) | high / low | challenger dispatch regression (`#10434`) |
| [#10459](https://github.com/opendatahub-io/odh-dashboard/pull/10459) | high / low | `x-forwarded-access-token` forwarded on every relayed request (`#10533`) |
| [#10481](https://github.com/opendatahub-io/odh-dashboard/pull/10481) | high / medium | removed `JIRA_URL`; review job lost `JIRA_BASE_URL` (`#10536`) |
| [#10588](https://github.com/opendatahub-io/odh-dashboard/pull/10588) | high / low | Cypress tag scoping reported `0 passing` for 131 specs (`#10752`) |
| [#10325](https://github.com/opendatahub-io/odh-dashboard/pull/10325) | critical / medium | TLS hardening disabled HTTP/2 on TLS 1.3-only profiles (`#10561`) |

**Every confirmed catch was `high` or `critical` risk.** By refusal reason:

| refusal reason | n | merged | merged as-is | confirmed defects |
| --- | ---: | ---: | ---: | ---: |
| `risk` only (high/critical, conf ≥ medium) | 124 | 102 | 91 | 5 |
| `confidence` only (low, risk ≤ medium) | 94 | 62 | 55 | 0 |
| both | 60 | 34 | 30 | 3 |

### 4.5 Over-caution

| measure | value |
| --- | --- |
| refusals merged with the reviewed head unchanged | 176 / 278 (63.3%) |
| *signal-only* refusals (action `comment`, no failing/`could-not-verify` check, no unjustified product-ask mismatch) | 89 |
| … merged as-is | 65 (73.0%) |
| … merged as-is **and** no follow-up fix | **60 (67.4%)** |

The 89 signal-only refusals are the cleanest false-alarm estimate: two thirds of them merged
untouched and never needed repair. By confidence, 85 of 96 merged `low`-confidence PRs merged as-is.

---

## 5. Q4 — Drivers

### 5.1 Which dimensions dominate

Keyword mentions after stripping negated clauses ("no exposed contract", "isolated …"):

| dimension | high/critical (n=184) | low/medium (n=386) |
| --- | ---: | ---: |
| package/shared-surface span | 92 (50%) | 45 (12%) |
| exposed contract churn | 85 (46%) | 143 (37%) |
| sensitivity (trust/secrets/auth) | 76 (41%) | 148 (38%) |
| isolation (reason for staying low) | 46 (25%) | 153 (40%) |
| foundation / substrate | 20 (11%) | 65 (17%) |
| focus (multi-concern) | 20 (11%) | 41 (11%) |
| audience | 14 (8%) | 22 (6%) |
| verification difficulty | 13 (7%) | 3 (1%) |
| reversibility | 3 (2%) | 21 (5%) |

Among `high`/`critical` rationales the three binding drivers are almost equally split between
**span**, **contract churn**, and **sensitivity**. A hand-labelled random sample of 30 rationales
(all bands) gave: isolation 14, span 8, sensitivity 3, contract 2, foundation 2, audience 1 —
isolation dominates overall because it is the reason most PRs stay `low`/`medium`.

> Only 16 of 570 rationales literally say "binding dimension(s) are…". The rest are prose; the
> percentages above are a documented heuristic, not a structured field. See recommendation R7.

### 5.2 Stated dimension vs what materialised

| PR | stated driver | what actually failed | match? |
| --- | --- | --- | --- |
| `#10270` (medium/high) | feature-local install availability; no exported-contract change | omitted a required property on an exported install-target extension → cross-package type-check failure | **no** — under-rated contract/span |
| `#10474`, `#10491` (medium/medium) | feature-local drawer behaviour, one package | test-id/nesting change broke selectors consumed by other Cypress page objects | **partly** — span was intra-package but *cross-suite* |
| `#10459` (high/low) | cross-package relay + token sensitivity | exactly that: token forwarding broke playground auth | **yes** |
| `#10325` (critical/medium) | TLS trust boundary across 11 BFFs | HTTP/2 policy bug + docs gap | **yes** |
| `#10331`/`#10358` (high) | shared review-pipeline foundation | adapter/dispatch failures | **yes** |
| `#10481` (high/medium) | review harness credential plumbing | missing env var in review job | **yes** |

The misses share a pattern: the rating saw the change as **feature-local** and missed a
**consumer outside the changed package** (a TypeScript extension contract, or Cypress page objects).
This is the one concrete dimension error worth encoding in `rating.md`.

---

## 6. Q5 — Confidence composition

Binding concern for the 459 reviews below `high` (documented keyword rule in `extract.py`;
intent/evidence/completeness):

| binding concern | n | share |
| --- | ---: | ---: |
| verified evidence | 374 | 81.5% |
| intent (claim ↔ diff) | 59 | 12.9% |
| completeness ceiling | 26 | 5.7% |

Completeness is rarely the stated binding concern. `could-not-verify` appears in only 10 reviews
(1.8%) and only 26 rationales attribute the cap to completeness/review incompleteness.

Readiness checks in the cohort:

| check | pass | fail | could-not-verify |
| --- | ---: | ---: | ---: |
| PR description | 328 | 77 | 0 |
| Test impact | 201 | 135 | 0 |
| Security (all name variants) | 12 | 0 | 5 |
| Product ask (all variants) | 6 | 0 | 9 |

**Dependency bumps** are the dominant confidence problem: 46/57 `low`, 0 `high`, 3 approvals.
The recurring rationale is "no build, lockfile-resolution, or test verification is supplied for
this head" — a bar a bot-authored bump PR cannot meet, even when CI is green. Example rationales:

- `#9782` — "The stated version bump matches the diff, but the PR description provides no test,
  build, or other verification evidence, leaving verified evidence low."
- `#9910` — "no build, type-check, test, or manual verification evidence is supplied for this head."
- `#10685` — tests pass but findings show removed `ZodEffects` types → genuine `low`.

---

## 7. Q6 — Stability

Data source: the retained `fullsend-review` GitHub Actions artifacts (2,472 artifacts,
2026-09-15 → 2026-11-23, none expired). 242 sampled artifacts parsed → 217 distinct `(pr, head)`
pairs → **14 heads reviewed more than once**.

| measure | result |
| --- | --- |
| identical `risk` | 11 / 14 (79%) |
| identical `confidence` | 8 / 14 (57%) |
| identical `(risk, confidence)` | 8 / 14 (57%) |
| risk moved by 1 level | 3 / 14 |
| confidence moved by 1 level | 5 / 14 |
| confidence moved by 2 levels (`low`→`high`) | 1 / 14 |
| **gating decision flipped** | **2 / 14 (14%)** |
| **`action` changed** | **8 / 14 (57%)** |

Both gate flips moved toward leniency:

- `#10405` — `medium/low` (request-changes) → **`medium/medium` (comment)**
- `#10108` — `high/low` (request-changes) → **`medium/medium` (request-changes)**

A third case changed confidence by two levels and `request-changes`→`comment` without clearing the
gate: `#10674` — `critical/low` → `critical/low` → `high/high` (still `high` risk, so still refused).

Across the 14 groups, the number of surviving findings also changed (e.g. `#10729` 4 → 2,
`#10170` 2 → 2 → 3), so the whole review — not just rating — is nondeterministic.

**Caveats.** Re-runs are not controlled experiments: the rating model changed during the window
(`openai/gpt-6.1-sol` from 2026-11-19, `sonnet` before), PR context can gain comments, and the
skill/policy text changed several times. Some differences are version drift, not sampling noise.
The sticky retains no history (`keep_history: false`), so this is the only stability evidence
available without re-running the agent.

---

## 8. Q7 — Data gaps and what is retrievable

| Source | What it holds | Retrievable today? | Gap |
| --- | --- | --- | --- |
| Sticky comment | `risk`/`confidence` + prose `why`, checks, findings, product ask, head SHA | Yes (REST/GraphQL) | Overwritten each run; no prior runs (only 8 stickies retained a "Previous run" block, 3 with signals) |
| Inline base64 in sticky (`fullsend:review-findings-v2`) | action + findings only | Yes | No signals, no checks |
| `agent-result.json` in `fullsend-review` artifact | full result: signals, findings, producers, checks, inspected | **Yes** — 2,472 artifacts, 90-day retention | Not uploaded by the shim run itself (0 artifacts on the `fullsend` run); it lives on the reusable dispatch run; requires artifact download + unzip |
| MLflow trace (`fullsend-trace.yaml` → `trace-bridge.py`) | `review_result` span (verdict, counts, risk, confidence), per-persona cost/tokens, guidance coverage | Requires MLflow endpoint + service-account token (env secrets) | Not accessible from the repo; no documented query recipe |
| Post-merge CI | — | **No** | Nothing links a merge to later CI state; only reopen/revert can be inferred |
| Downstream reverts/backports | Cross-repo PRs referencing a PR | Partially (GraphQL cross-references) | No repository filter by default; backports pollute naive matching |
| Re-run provenance | model, prompt/skill version, temperature | Artifact transcripts only | Not in the sticky or result; cannot attribute drift without downloading artifacts |

Missing-data effects on this analysis:

- **Action-level history is lost.** Prior runs' `action` and reasons are unrecoverable from the
  sticky; stability was reconstructed from artifacts (n=14 same-head groups, small).
- **Post-merge CI breakage is inferred**, not measured (§3.5).
- **Follow-up attribution is manual.** Cross-references include backports and incidental mentions;
  62 candidates had to be read one by one.
- **Pre-signal and failed reviews are excluded** (33 PRs), so the cohort is conditional on a
  successful review.

**To make this repeatable:** persist one JSON line per run (PR, head, model, skill hash, risk,
confidence, action, checks, could-not-verify) to a durable store (artifact is fine but expires;
MLflow is better), and keep a compact run history in the sticky.

---

## 9. Recommendations (prioritized, evidence-linked)

### R1 — Give dependency bumps their own confidence rule *(P0)*
`rating.md` §"Proportionate-proof bars" demands a CVE list + build/lock verification for lockfile
bumps; bot-authored PRs never supply it. 46/57 dependency PRs are `confidence = low`, 0 are
`high`, 3 are approved, yet 25/26 merges were unchanged with no confirmed defect (§6).
**Change:** in `.fullsend/skills/pr-review/sub-agents/rating.md`, add a dependency clause — when
the diff is lockfile/manifest-only and CI is green, verified evidence is `medium` from CI +
semver baseline; require the CVE list only for CVE overrides. Consider a separate
`dependency` profile rather than the generic bar.
**Evidence:** §2.3, §6.

### R2 — Re-scope the `confidence = low` hard refusal *(P0)*
`confidence = low` alone accounts for 94 refusals, 62 merges, 55 unchanged merges, and **zero**
confirmed defect catches. All confirmed catches were `high`/`critical` risk (§4.4).
**Change:** in `.fullsend/rating-policy.json`, keep `risk_refuse_approve: [high, critical]`, and
move `confidence: low` from a silent refuse to an explicit *needs-human* disposition (comment with
a "confidence too low to auto-approve" banner) so it is visible and measurable rather than blended
into `comment`. Keep `low` as a refuse when the change is `medium` risk and touches a shared
contract.
**Evidence:** §4.2, §4.4, §4.5.

### R3 — Close the "consumer outside the package" blind spot *(P1)*
All 3 false approves were `medium` risk and all involved a consumer outside the changed files:
an exported extension contract (`#10270`) or Cypress page objects (`#10474`, `#10491`).
**Change:** in `rating.md` dimension 4 (package/shared-surface span), add: *count test-id and
extension-contract consumers, not only runtime imports*; a change that renames or inserts DOM
structure or adds a required field to an exported type is at least `high` span when a consumer
exists in another package or suite. In `.fullsend/skills/pr-review/sub-agents/test-impact-review/`
(or the test-impact check), require the check to flag moved test ids consumed by other specs.
**Evidence:** §4.3, §5.2.

### R4 — Split "harness" into review-pipeline vs CI/workflow *(P1)*
98 harness PRs, 85 rated `high`/`critical`, 3 approvals, and 5 of 8 confirmed catches. Doc-only
`.fullsend/**/*.md` changes are rated the same as workflow code.
**Change:** in `rating.md` repo profile, add a harness sub-table: review-pipeline code
(`.fullsend/scripts/`, `agents/`, `harness/`) → `high`; CI workflow/manifest
(`.github/workflows/`, `.tekton/`) → `high` when it changes job wiring, `medium` when it only
touches docs/skills text.
**Evidence:** §2.3, §4.4.

### R5 — Make approvals sticky against run-to-run drift *(P1)*
57% of same-head re-reviews changed the pair, 21% flipped the gate, always toward leniency (§7).
**Change:** in `.fullsend/skills/pr-review/sub-agents/rating.md` / `.fullsend/agents/review.md`,
pin the rating model and record `model`, `skill_sha`, `policy_sha` in `agent-result.json` and the
sticky header. Require two agreeing runs before downgrading a refusal to approve on an unchanged
head.
**Evidence:** §7.

### R6 — Persist a compact run history *(P2)*
`keep_history: false` erases the only in-PR evidence of prior levels; only 8 stickies kept a
previous run.
**Change:** in `.fullsend/config.yaml` / `post-review.sh`, keep a one-line `### Run history`
table (timestamp, head, risk, confidence, action) regardless of `keep_history`, and upload
`agent-result.json` from the shim run too (today only the reusable run has artifacts).
**Evidence:** §8.

### R7 — Make `why` machine-readable *(P2)*
Only 16/570 risk rationales name a binding dimension.
**Change:** in `.fullsend/meta-prompts/signal-output.md`, add optional
`"binding": ["span","contract"]` / `"binding": ["evidence"]` arrays (schema in
`.fullsend/schemas/review-result.schema.json`) while keeping the prose `why`.
**Evidence:** §5.1, §8.

### R8 — Record post-merge outcome linkage *(P2)*
Post-merge CI state is unmeasurable today.
**Change:** a scheduled job that labels merged PRs with `postmerge-reverted` /
`postmerge-fix` when a revert or a body-linked fix PR appears, so the next calibration run does
not need manual adjudication.
**Evidence:** §3.3–3.5, §8.

---

## 10. Proposed follow-up tickets

| # | Title | Files | Priority |
| --- | --- | --- | --- |
| 1 | Dependency-bump confidence profile (R1) | `rating.md` | P0 |
| 2 | Re-scope `confidence: low` refuse set to needs-human (R2) | `rating-policy.json`, `post-review.sh` | P0 |
| 3 | Rate consumers outside the changed package (R3) | `rating.md`, test-impact sub-agent | P1 |
| 4 | Harness sub-classification + doc-only harness band (R4) | `rating.md` | P1 |
| 5 | Record model/skill provenance and require agreement before leniency (R5) | `review.md`, `rating.md`, schema | P1 |
| 6 | Compact run history + shim artifact upload (R6) | `config.yaml`, `post-review.sh`, workflow | P2 |
| 7 | Structured `binding` field in signal output (R7) | `signal-output.md`, schema | P2 |
| 8 | Automated post-merge outcome labels (R8) | new scheduled workflow | P2 |

Implementation is out of scope for RHAI-58491.

---

## 11. Reproduction

Prerequisites: `gh` authenticated with `repo` scope; `python3`; network access.

```bash
# 1. Cohort + PR metadata + sticky parsing  (~8 min, ~730 GitHub API calls)
python3 docs/analysis/fullsend-signal-accuracy/extract.py \
  --repo opendatahub-io/odh-dashboard \
  --since 2026-09-15 --until 2026-11-23 \
  --out /tmp/fullsend-cohort

# 2. Follow-up candidates (cross-references of merged PRs)
python3 docs/analysis/fullsend-signal-accuracy/extract.py --followups /tmp/fullsend-cohort

# 3. Stability sample (downloads artifacts; ~140 artifacts / ~200 MB)
python3 docs/analysis/fullsend-signal-accuracy/extract.py --stability /tmp/fullsend-cohort --sample 170
```

Outputs: `cohort.csv` (570 rows, one per reviewed PR), `followups.csv`, `stability.csv`,
`summary.json`. The pipeline is deterministic given the same GitHub state; re-running later will
include newer PRs, so pin `--until` to reproduce this exact cohort.

### Field dictionary (`data/cohort.csv`)

| field | meaning |
| --- | --- |
| `number`, `url`, `title`, `author` | PR identity |
| `shape` | derived category (docs / dependency / harness / single-package / cross-package / other) |
| `risk`, `confidence`, `risk_why`, `conf_why` | latest sticky Signals table |
| `action` | sticky verdict (`approve` / `comment` / `request-changes`) |
| `product_ask` | `aligned` / `mismatch-justified` / `mismatch-unjustified` / empty |
| `outcome` | `merged` / `closed-unmerged` / `still-open` |
| `post_review_changes` | `as-is` if final head == reviewed head, else `after-changes` |
| `reverted` | revert commit subjects naming this PR (none in this cohort) |
| `followup_fixes` | same-repo fix PRs cross-referencing this PR (candidate list) |
| `review_updated`, `createdAt`, `mergedAt` | timestamps (UTC) |

---

## 12. Threats to validity

- **Outcome proxy.** "Confirmed defect" requires an explicit same-repo follow-up PR. Defects fixed
  in a batch, in a downstream repo, or never fixed are invisible.
- **Silent fixes.** 30 PRs merged after changes; we cannot tell whether the change was caused by
  the signal, the findings, or the author's own review.
- **Selection.** 33 PRs without a successful signal review are excluded; they may be systematically
  different (very large or very broken).
- **Small event counts.** 11 confirmed defect incidents; every rate here has wide confidence
  intervals. The 1.0% vs 2.9% split is not statistically robust (p=0.13).
- **Heuristic tagging.** Dimension/concern shares come from keyword rules on prose, validated only
  by a 30-row manual sample.
- **Drifting configuration.** The rating model, skill text, and policy changed during the window;
  this is a historic, not a controlled, cohort.
