# Fullsend `risk` / `confidence` signal accuracy — historic cohort analysis

- **Ticket:** [RHAI-58491](https://redhat.atlassian.net/browse/RHAI-58491)
- **Repo:** `opendatahub-io/odh-dashboard`
- **Analysis date:** 2026-12-14 (refreshed cut; supersedes the 2026-11-23 run)
- **Cohort:** 769 Fullsend reviews with emitted signals
- **Data:** [`data/cohort.csv`](data/cohort.csv), [`data/followup-adjudication.csv`](data/followup-adjudication.csv), [`data/stability.csv`](data/stability.csv), [`data/facts.json`](data/facts.json)
- **Reproduce:** [`extract.py`](extract.py) + [`analyze.py`](analyze.py)

---

## 0. Headline findings

1. **The signal gate refuses 47% of reviews and is right about 3% of the time.** 360 of 769
   reviews (46.8%) are refused on `risk ∈ {high, critical}` or `confidence = low`; 12 of those
   refused PRs (3.3%) later needed a confirmed defect fix. 232 of the 360 (64.4%) merged with the
   reviewed head unchanged.
2. **Confirmed misses are rare: 3 of 257 approvals (1.2%).** All three were `risk = medium`; one
   (`#10270`) turned `main` red for every PR, two (`#10474`, `#10491`) broke Cypress selectors.
   Result: 0.7% defect rate in the signal-clear bucket vs 3.3% in the refused bucket
   (Fisher p = 0.016).
3. **`risk` carries the gate; `confidence` does not.** All 12 confirmed catches were `high` or
   `critical` risk, and 8 were refused on risk alone. `confidence = low` alone (103 refusals)
   produced **zero** confirmed product-defect catch.
4. **Dependency bumps remain the largest block of over-caution.** 46 of 68 (68%) are
   `confidence = low`, none reach `high`, only 6 were approved — yet 34 of the 37 that merged did so
   unchanged and produced no confirmed defect.
5. **Signals are unstable on re-runs, but same-head re-reviews are rare.** Across 18 same-head
   groups collected over both cuts, risk was identical 83% of the time, confidence 61%, and both
   61%. Two groups (11%) flipped the gate, both toward leniency; 8 (44%) changed `action`.
6. **The rationale is still prose.** Only 24 of 769 risk rationales (3.1%) name a "binding
   dimension". `confidence` rationales attribute the cap to evidence 82%, intent 13%,
   completeness 5% under a documented keyword rule.

---

## 1. Cohort

### Definition

| Item | Value |
| --- | --- |
| Inclusion | PRs in `opendatahub-io/odh-dashboard` whose **latest** sticky comment contains the `### Signals` table (schema v3) |
| Review window | 2026-09-23 → 2026-12-14 |
| PR creation window | 2026-09-15 → 2026-12-14 (search bound; 4 older PRs surfaced by search lag) |
| Minimum sample | 250 (requirement); **769** captured |
| Excluded | 27 pre-signal v2 stickies (no `risk`/`confidence`), 11 PRs with bot activity but no sticky |
| Unit | one row per PR = the last reviewed head (sticky is rewritten in place) |

### Funnel

| Stage | PRs |
| --- | ---: |
| PRs with a `fullsend-ai-review[bot]` comment | 807 |
| … with a `<!-- fullsend:review-agent -->` sticky | 796 |
| … with a live Signals table (cohort) | **769** |
| … pre-signal v2 sticky | 27 |
| … no sticky (review failed before posting) | 11 |

Signal-era reviews by month: Sep 2026 = 11, Oct = 305, Nov = 269, Dec (to the 14th) = 184.

---

## 2. Q1 — Distribution

### 2.1 Levels

**Risk**

| level | n | share |
| --- | ---: | ---: |
| `low` | 138 | 17.9% |
| `medium` | 374 | 48.6% |
| `high` | 211 | 27.4% |
| `critical` | 46 | 6.0% |

**Confidence**

| level | n | share |
| --- | ---: | ---: |
| `low` | 174 | 22.6% |
| `medium` | 387 | 50.3% |
| `high` | 208 | 27.0% |

The `high` confidence share rose from 19.5% in the November cut to 27.0% now; `low` fell from
27.0% to 22.6%.

### 2.2 Risk × confidence

| risk \ confidence | `low` | `medium` | `high` | total |
| --- | ---: | ---: | ---: | ---: |
| `low` | 23 | 55 | 60 | 138 |
| `medium` | 80 | 189 | 105 | 374 |
| `high` | 57 | 115 | 39 | 211 |
| `critical` | 14 | 28 | 4 | 46 |
| **total** | **174** | **387** | **208** | **769** |

60 reviews (7.8%) are `low` risk + `high` confidence. 360 (46.8%) are refused by at least one
dimension; 71 (9.2%) by both at once.

### 2.3 By PR shape

Shape comes from the changed files, in priority order:
revert → dependency → harness (`.fullsend/`, `.github/`, `.tekton/`, `.claude/`) → docs →
cross-package → single-package → other.

| shape | n | risk low/med/high/crit | confidence low/med/high | signal-clear | approved | merged |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| docs | 8 | 8 / 0 / 0 / 0 | 1 / 2 / 5 | 7 | 5 | 3 |
| dependency | 68 | 11 / 33 / 10 / 14 | 46 / 22 / 0 | 9 | 6 | 37 |
| harness | 125 | 3 / 13 / 101 / 8 | 40 / 75 / 10 | 7 | 2 | 100 |
| single-package | 255 | 86 / 142 / 21 / 6 | 43 / 129 / 83 | 193 | 130 | 223 |
| cross-package | 278 | 29 / 164 / 74 / 11 | 40 / 147 / 91 | 173 | 99 | 237 |
| other | 35 | 1 / 22 / 5 / 7 | 4 / 12 / 19 | 20 | 15 | 30 |
| **total** | **769** | 138 / 374 / 211 / 46 | 174 / 387 / 208 | **409** | **257** | **630** |

Notes:

- **Harness is effectively pre-refused**: 109 of 125 (87.2%) are `high`/`critical`; 7 are
  signal-clear and 2 were approved. Six of the 12 confirmed defect catches are harness PRs.
- **Docs are rated correctly**: all 8 are `low` risk.
- **No revert PRs in the cohort** (0 rows).
- **Dependency**: 33 authored by `dependabot`, 13 by `odh-dashboard-agent`.

---

## 3. Q2 — Outcomes

### 3.1 Outcome labels

| label | definition | n |
| --- | --- | ---: |
| merged as-is | merged, final head SHA == last reviewed head SHA | 567 (73.7%) |
| merged after changes | merged, commits pushed after the last review | 63 (8.2%) |
| closed unmerged | abandoned/closed | 65 (8.5%) |
| still open | open at analysis time | 74 (9.6%) |

Median time from last review to merge: **4.2 h** (approved PRs: 3.5 h).

### 3.2 Gate outcome vs merge

| | merged | merged as-is | closed unmerged | open |
| --- | ---: | ---: | ---: | ---: |
| signal-clear (409) | 360 (88.0%) | 335 | 23 (5.6%) | 26 |
| refused (360) | 270 (75.0%) | 232 | 42 (11.7%) | 48 |

A refused PR still merges 75% of the time. The refusal changes *how* it merges: 38 after-change
merges vs 25 for clear PRs, despite clear PRs being more numerous.

### 3.3 Follow-up fix PRs

Method: same-repo PRs created after merge, cross-referencing the target, with a fix/repair/
regression title, excluding backports and `[v3.6.0-fixes]` cherry-picks. The extraction produced
75 candidates; after reading each body, **16 PRs have a confirmed defect follow-up**.

Attribution requires the follow-up body to name the target as the cause (e.g. "`createTarget`
helper added in #10270 omits it", "`#10459` started sending the header"). Full table:
[`data/followup-adjudication.csv`](data/followup-adjudication.csv).

### 3.4 Reverts

Zero reverts affected the 769 reviewed PRs. The 8 revert commits merged in the wider window all
target pre-signal PRs (`#10380`, `#9680`, `#10048`, `#9763`, `#9808`, `#9720`, `#9578`, `#9202`).

### 3.5 Post-merge CI breakage

Still not recorded anywhere. Proxy: follow-up PRs that say they repair `main` or CI. Three events:
`#10274` (repair main after `#10268` + `#10270`), `#10752` (Cypress tag jobs after `#10588`), and
`#10885` (Model Registry type-check after `#10942`).

> **Unanswerable as stated.** GitHub keeps no post-merge CI state on the PR; Fullsend stores none.

---

## 4. Q3 — Accuracy

### 4.1 Definitions

- **Gate decision.** *clear* = `risk ∈ {low, medium}` **and** `confidence ∈ {medium, high}`;
  *refused* otherwise (exactly `rating-policy.json`'s refuse sets).
- **Confirmed defect.** A later same-repo PR whose body attributes a defect to the target.
- **False approve.** Gate clear, bot `action = approve`, confirmed defect followed.
- **False alarm.** Gate refused, yet the PR merged with the reviewed head unchanged and produced no
  confirmed defect.

### 4.2 Confusion matrix

| | confirmed defect | no confirmed defect | rate |
| --- | ---: | ---: | ---: |
| **gate clear** (409) | 3 | 406 | **0.73%** |
| **gate refused** (360) | 12 | 348 | **3.33%** |

Fisher exact two-sided p = **0.016** (3/409 vs 12/360). Restricting to bot `approve` (3/257) vs
refused gives p = 0.11. The gate does separate defects, but the effect rests on 15 events, so the
intervals are wide.

### 4.3 False approves (3 of 257 approvals = 1.2%)

| approved PR | risk / conf | shape | what materialised | follow-up | impact |
| --- | --- | --- | --- | --- | --- |
| [#10270](https://github.com/opendatahub-io/odh-dashboard/pull/10270) | medium / high | cross-package | `createTarget` omitted a newly required `installTargetName`; `main` type-check red for every PR | [#10274](https://github.com/opendatahub-io/odh-dashboard/pull/10274) | **main-branch CI breakage** |
| [#10474](https://github.com/opendatahub-io/odh-dashboard/pull/10474) | medium / medium | single-package | whole-tile click inserted a test id between card root and title; `.parents().first()` resolved the wrong node | [#10514](https://github.com/opendatahub-io/odh-dashboard/pull/10514) | Cypress failures (test-only) |
| [#10491](https://github.com/opendatahub-io/odh-dashboard/pull/10491) | medium / medium | single-package | same pattern; invalidated the selector assumption in the benchmark gallery | [#10531](https://github.com/opendatahub-io/odh-dashboard/pull/10531) | Cypress failures (test-only) |

All three are `medium` risk. `#10270` was co-caused by `#10268` (`high`/`high`, refused); the pair
merged independently because neither conflicted textually.

Candidates that did **not** survive adjudication:

- `#10240` — `#10274` repaired a test it added, but the breaking change came later from `#9802`.
- `#10398` — `#10403` fixed MLflow REST kwarg/endpoint bugs; the body does not attribute them to
  the SDK bump.
- `#10250`, `#10653`, `#10677`, `#10755`, `#10763`, `#10697`, `#10706` — planned phases or a
  consolidated guardrail follow-up (`#10885`, `#10720`), not defects caused by the target.
- `#10948`/`#10951`/`#10952`/`#10953`/`#11027`/`#11032` — later CVE advisory batches, not defects.

### 4.4 Confirmed catches (12 signal refusals, 3.3%)

| refused PR | risk / conf | what the gate caught | follow-up |
| --- | --- | --- | --- |
| [#9929](https://github.com/opendatahub-io/odh-dashboard/pull/9929) | high / medium | challenger ledger refactor caused a host parsing bug | #9949 |
| [#10268](https://github.com/opendatahub-io/odh-dashboard/pull/10268) | high / high | required prop broke the install-target contract | #10274 |
| [#10325](https://github.com/opendatahub-io/odh-dashboard/pull/10325) | critical / medium | TLS hardening disabled HTTP/2 on TLS 1.3-only profiles | #10561 |
| [#10331](https://github.com/opendatahub-io/odh-dashboard/pull/10331) | high / medium | adapters moved into pre-script; errors read as clean reviews | #10357, #10434 |
| [#10358](https://github.com/opendatahub-io/odh-dashboard/pull/10358) | high / low | restored NOTE wording blocked sub-agent dispatch | #10434 |
| [#10459](https://github.com/opendatahub-io/odh-dashboard/pull/10459) | high / low | `x-forwarded-access-token` forwarded on every relayed request | #10533 |
| [#10481](https://github.com/opendatahub-io/odh-dashboard/pull/10481) | high / medium | removed `JIRA_URL`; review job lost `JIRA_BASE_URL` | #10536 |
| [#10588](https://github.com/opendatahub-io/odh-dashboard/pull/10588) | high / low | Cypress tag scoping reported `0 passing` for 131 specs | #10752 |
| [#10847](https://github.com/opendatahub-io/odh-dashboard/pull/10847) | high / low | v0.57.1 move left fork PRs unreviewed and CodeRabbit text unreadable | #10950 |
| [#10848](https://github.com/opendatahub-io/odh-dashboard/pull/10848) | high / high | exported a type import that broke the Data Registry type-check | #11038 |
| [#10869](https://github.com/opendatahub-io/odh-dashboard/pull/10869) | high / medium | Checks output stayed verbose after multi-check support | #11065 |
| [#10942](https://github.com/opendatahub-io/odh-dashboard/pull/10942) | high / high | `.at()` regression slipped CI and broke Model Registry type-check | #10885 |

**Every confirmed catch was `high` or `critical` risk.** By refusal reason:

| refusal reason | n | merged | merged as-is | confirmed defects |
| --- | ---: | ---: | ---: | ---: |
| `risk` only (high/critical, conf ≥ medium) | 186 | 155 | 134 | 8 |
| `confidence` only (low, risk ≤ medium) | 103 | 74 | 63 | 0 |
| both | 71 | 41 | 35 | 4 |

One further confirmed defect (`#10338`) was signal-clear but blocked by findings (`request-changes`),
so it is a findings catch rather than a signal catch.

### 4.5 Over-caution

| measure | value |
| --- | ---: |
| refusals merged with the reviewed head unchanged | 232 / 360 (64.4%) |
| *signal-only* refusals (action `comment`, non-empty checks, no fail/`could-not-verify`, no unjustified product-ask mismatch) | 139 |
| … merged | 116 (83.5%) |
| … merged as-is | 103 (74.1%) |
| … merged as-is **and** no confirmed follow-up | 99 (71.2%) |

By confidence, 63 of the 74 merged `low`-confidence PRs merged as-is.

---

## 5. Q4 — Drivers

### 5.1 Which dimensions dominate

Keyword mentions after stripping negated clauses:

| dimension | high/critical (n=257) | low/medium (n=512) |
| --- | ---: | ---: |
| exposed contract churn | 122 (47.5%) | 192 (37.5%) |
| package/shared-surface span | 114 (44.4%) | 55 (10.7%) |
| sensitivity (trust/secrets/auth) | 109 (42.4%) | 200 (39.1%) |
| isolation (reason for staying low) | 60 (23.3%) | 179 (35.0%) |
| focus (multi-concern) | 32 (12.5%) | 53 (10.4%) |
| foundation / substrate | 29 (11.3%) | 93 (18.2%) |
| audience | 15 (5.8%) | 28 (5.5%) |
| verification difficulty | 13 (5.1%) | 4 (0.8%) |
| reversibility | 9 (3.5%) | 23 (4.5%) |

For `high`/`critical`, three drivers are near-equal: **contract churn**, **span**, **sensitivity**.
A hand-labelled sample of 30 rationales (all bands) earlier gave isolation 14, span 8,
sensitivity 3 — isolation dominates overall because it is why most PRs stay `low`/`medium`.

> Only 24 of 769 rationales literally say "binding dimension". The rest are prose; the percentages
> above are a documented heuristic, not a structured field. See R7.

### 5.2 Stated dimension vs what materialised

| PR | stated driver | what actually failed | match? |
| --- | --- | --- | --- |
| `#10270` (medium/high) | feature-local install availability; no exported-contract change | omitted a required property on an exported install-target extension → cross-package type-check failure | **no** — under-rated contract/span |
| `#10474`, `#10491` (medium/medium) | feature-local drawer behaviour, one package | test-id/nesting change broke selectors consumed by other Cypress page objects | **partly** — intra-package but cross-suite |
| `#10848` (high/high) | DCH contract change | exported type import broke Data Registry's type-check | **yes** |
| `#10942` (high/high) | shared watch/notification API in ui-core | `.at()` required ES2022; Model Registry's tsconfig omitted it | **yes** (verification gap, not rating) |
| `#10459` (high/low) | cross-package relay + token sensitivity | exactly that | **yes** |
| `#10325` (critical/medium) | TLS trust boundary across 11 BFFs | HTTP/2 policy bug + docs gap | **yes** |
| `#10847`, `#10869` (high) | review-pipeline foundation | fork review + Checks verbosity regressions | **yes** |

The misses share one pattern: the rating saw a change as **feature-local** and missed a **consumer
outside the changed package** (an exported extension contract, or Cypress page objects). That is the
one concrete dimension error worth encoding in `rating.md`.

---

## 6. Q5 — Confidence composition

Binding concern for the 561 reviews below `high` (keyword rule in `analyze.py`):

| binding concern | n | share |
| --- | ---: | ---: |
| verified evidence | 461 | 82.2% |
| intent (claim ↔ diff) | 70 | 12.5% |
| completeness ceiling | 30 | 5.3% |

`could-not-verify` appears in 16 reviews (2.1%); 176 reviews (22.9%) have at least one failing check.

Readiness checks in the cohort:

| check | pass | fail |
| --- | ---: | ---: |
| PR description | 465 | 83 |
| Test impact | 256 | 155 |

**Dependency bumps** are the dominant confidence problem: 46/68 `low`, 0 `high`, 6 approvals.
The recurring rationale is "no build, lockfile-resolution, or test verification is supplied for this
head" — a bar a bot-authored bump cannot meet even with green CI:

- `#9782` — "The stated version bump matches the diff, but the PR description provides no test,
  build, or other verification evidence, leaving verified evidence low."
- `#9910` — "no build, type-check, test, or manual verification evidence is supplied for this head."
- `#10685` — tests pass but findings show removed `ZodEffects` types → genuinely `low`.

---

## 7. Q6 — Stability

Data source: retained `fullsend-review` Actions artifacts (3,655 artifacts, none expired). 608
artifacts parsed across both the November and December cuts; same-head re-reviews are rare
(~0.7% of sampled runs), so both cuts are pooled: **18 groups where the same `(pr, head)` was
reviewed more than once**.

| measure | result |
| --- | ---: |
| identical `risk` | 15 / 18 (83%) |
| identical `confidence` | 11 / 18 (61%) |
| identical `(risk, confidence)` | 11 / 18 (61%) |
| **gating decision flipped** | **2 / 18 (11%)** |
| **`action` changed** | **8 / 18 (44%)** |

Both gate flips moved toward leniency:

- `#10405` — `medium/low` (request-changes) → **`medium/medium` (comment)**
- `#10108` — `high/low` (request-changes) → **`medium/medium` (request-changes)**

A third case moved confidence two levels without clearing the gate: `#10674` — `critical/low` →
`critical/low` → `high/high` (still `high` risk, still refused).

**Caveats.** Re-runs are not controlled experiments: the rating model changed during the window,
PR context can gain comments, and skill/policy text changed several times. Some differences are
version drift, not sampling noise. The sticky keeps no history (`keep_history: false`), so artifacts
are the only stability source.

---

## 8. Q7 — Data gaps and what is retrievable

| Source | What it holds | Retrievable today? | Gap |
| --- | --- | --- | --- |
| Sticky comment | `risk`/`confidence` + prose `why`, checks, findings, product ask, head SHA | Yes | Overwritten each run; no prior runs |
| `output/odh/rating.json` in the artifact | raw rating output (`risk`, `confidence`, `why`, `change_summary`) | **Yes** — new format | Not in the sticky; requires artifact download |
| `agent-result.json` in the artifact | **now only the transformed shell** (`action`, `body`, `pr_number`, `head_sha`, `repo`) | Yes | Signals moved out of it; older artifacts still carry `risk`/`confidence` here |
| MLflow trace (`fullsend-trace.yaml`) | `review_result` span, per-persona cost/tokens, guidance coverage | Requires MLflow endpoint + token | No documented query recipe in-repo |
| Post-merge CI | — | **No** | Nothing links a merge to later CI state |
| Downstream reverts/backports | Cross-repo references | Partially | Backports pollute naive matching |

Missing-data effects:

- **Action-level history is lost.** Prior runs' `action` and reasons are unrecoverable from the
  sticky; stability came from artifacts (18 groups — small).
- **Post-merge CI breakage is inferred**, not measured.
- **Follow-up attribution is manual.** 75 candidates were read one by one; backports, planned
  phases, and consolidated guardrail PRs all look like "fix" PRs.
- **Artifact format is a moving target.** Parsers must read `output/odh/rating.json` first and fall
  back to `agent-result.json`.

**To make this repeatable:** persist one JSON line per run (PR, head, model, skill hash, risk,
confidence, action, checks) to a durable store, and keep a compact run history in the sticky.

---

## 9. Recommendations (prioritized, evidence-linked)

### R1 — Give dependency bumps their own confidence rule *(P0)*
`rating.md`'s proof bar demands a CVE list + build/lock verification; bot bumps never supply it.
46/68 dependency PRs are `confidence = low`, 0 are `high`, 6 are approved; 34 of 37 merges were
unchanged with no confirmed defect (§6). **Change:** in
`.fullsend/skills/pr-review/sub-agents/rating.md`, add a dependency clause — lockfile/manifest-only
diff plus green CI ⇒ verified evidence `medium`; require the CVE list only for CVE overrides.

### R2 — Re-scope the `confidence = low` hard refusal *(P0)*
`confidence = low` alone accounts for 103 refusals, 74 merges, 63 unchanged merges, and **zero**
confirmed defect catches; all confirmed catches were `high`/`critical` risk (§4.4). **Change:** in
`.fullsend/rating-policy.json`, keep `risk_refuse_approve: [high, critical]` and move
`confidence: low` to an explicit needs-human disposition, reserved as a hard refuse when risk is
`medium` and a shared contract moves.

### R3 — Close the "consumer outside the package" blind spot *(P1)*
All 3 false approves were `medium` risk and involved a consumer outside the changed files: an
exported extension contract (`#10270`) or Cypress page objects (`#10474`, `#10491`). **Change:** in
`rating.md` dimension 4, count test-id and extension-contract consumers, not only runtime imports;
in the test-impact sub-agent (`.../sub-agents/test-impact-review/`), require flagging moved test ids
consumed by other specs.

### R4 — Split "harness" into review-pipeline vs CI/workflow/docs *(P1)*
125 harness PRs, 109 rated `high`/`critical`, 2 approvals, 6 of 12 confirmed catches. Doc-only
`.fullsend/**/*.md` changes are rated like workflow code. **Change:** in `rating.md` repo profile,
add a harness sub-table: review-pipeline code (`.fullsend/scripts/`, `agents/`, `harness/`) →
`high`; CI wiring (`.github/workflows/`, `.tekton/`) → `high` when job wiring changes, `medium` for
docs/skills text.

### R5 — Make approvals sticky against run-to-run drift *(P1)*
39% of same-head re-reviews changed the pair, 11% flipped the gate, always toward leniency (§7).
**Change:** in `rating.md` / `.fullsend/agents/review.md`, pin the rating model and record `model`,
`skill_sha`, `policy_sha` in the result and sticky header; require two agreeing runs before
downgrading a refusal to approve on an unchanged head.

### R6 — Persist a compact run history *(P2)*
`keep_history: false` erases the only in-PR evidence of prior levels. **Change:** in
`.fullsend/config.yaml` / `post-review.sh`, keep a one-line `### Run history` table (timestamp,
head, risk, confidence, action) and upload the rating output alongside the transformed result.

### R7 — Make `why` machine-readable *(P2)*
Only 24 of 769 risk rationales name a binding dimension. **Change:** in
`.fullsend/meta-prompts/signal-output.md`, add optional `"binding": ["span","contract"]` /
`"binding": ["evidence"]` arrays, with the schema in
`.fullsend/schemas/review-result.schema.json`.

### R8 — Record post-merge outcome linkage *(P2)*
Post-merge CI state is unmeasurable today. **Change:** a scheduled job that labels merged PRs with
`postmerge-reverted` / `postmerge-fix` when a revert or body-linked fix appears, so the next
calibration run needs no manual adjudication.

---

## 10. Proposed follow-up tickets

| # | Title | Files | Priority |
| --- | --- | --- | --- |
| 1 | Dependency-bump confidence profile (R1) | `rating.md` | P0 |
| 2 | Re-scope `confidence: low` refuse set to needs-human (R2) | `rating-policy.json`, `post-review.sh` | P0 |
| 3 | Rate consumers outside the changed package (R3) | `rating.md`, test-impact sub-agent | P1 |
| 4 | Harness sub-classification + doc-only harness band (R4) | `rating.md` | P1 |
| 5 | Record model/skill provenance; require agreement before leniency (R5) | `review.md`, `rating.md`, schema | P1 |
| 6 | Compact run history + rating output next to the transformed result (R6) | `config.yaml`, `post-review.sh`, workflow | P2 |
| 7 | Structured `binding` field in signal output (R7) | `signal-output.md`, schema | P2 |
| 8 | Automated post-merge outcome labels (R8) | new scheduled workflow | P2 |

Implementation is out of scope for RHAI-58491.

---

## 11. Reproduction

Prerequisites: `gh` with `repo` scope, `python3`.

```bash
# 1. Cohort + sticky parse (writes cohort.csv / summary.json)
python3 docs/analysis/fullsend-signal-accuracy/extract.py \
  --out /tmp/fullsend-cohort --since 2026-09-15 --until 2026-12-14

# 2. Follow-up candidates (same-repo cross-references + bodies)
python3 docs/analysis/fullsend-signal-accuracy/extract.py \
  --out /tmp/fullsend-cohort --followups

# 3. Stability (downloads fullsend-review artifacts; rating output lives in output/odh/rating.json)
python3 docs/analysis/fullsend-signal-accuracy/extract.py \
  --out /tmp/fullsend-cohort --stability --sample 200

# 4. Aggregate every figure in this document
python3 docs/analysis/fullsend-signal-accuracy/analyze.py \
  --dir /tmp/fullsend-cohort \
  --adjudication docs/analysis/fullsend-signal-accuracy/data/followup-adjudication.csv \
  --out /tmp/fullsend-cohort/facts.json
```

`analyze.py` reproduces `data/facts.json` from the CSV inputs; the manual adjudication file is the
only human-in-the-loop step. The stability table pools the 2026-11-23 and 2026-12-14 artifact
samples — `data/stability.csv` is the pooled set. A fresh `--stability` run samples only the
artifacts retained at that moment, so it will surface a different, usually smaller set of
same-head re-reviews.

### Field dictionary (`data/cohort.csv`)

| field | meaning |
| --- | --- |
| `number`, `url`, `title`, `author` | PR identity |
| `shape` | docs / dependency / harness / single-package / cross-package / other |
| `risk`, `confidence`, `risk_why`, `conf_why` | latest sticky Signals table |
| `action` | sticky verdict (`approve` / `comment` / `request-changes`) |
| `product_ask` | `aligned` / `mismatch-justified` / `mismatch-unjustified` / empty |
| `outcome` | `merged` / `closed-unmerged` / `still-open` |
| `post_review_changes` | `as-is` when final head == reviewed head, else `after-changes` |
| `checks` | readiness checks as `Name:status; …` |
| `review_updated`, `createdAt`, `mergedAt` | timestamps (UTC) |

---

## 12. Threats to validity

- **Outcome proxy.** "Confirmed defect" needs an explicit same-repo follow-up. Defects fixed in a
  batch, downstream, or never fixed are invisible.
- **Silent fixes.** 63 PRs merged after changes; we cannot tell whether the signal, the findings, or
  the author caused the change.
- **Selection.** 38 PRs without a successful signal review are excluded.
- **Small event counts.** 15 confirmed defect events; every rate has wide intervals.
- **Heuristic tagging.** Dimension/concern shares come from keyword rules on prose, spot-checked on
  a 30-row manual sample.
- **Drifting configuration.** Model, skill text, and policy changed during the window; this is a
  historic cohort, not a controlled experiment.
