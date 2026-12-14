#!/usr/bin/env python3
"""Reproducible extraction for the Fullsend risk/confidence signal analysis.

Stages (run in order):

    extract.py --out DIR                       # cohort + sticky parse  -> cohort.csv / summary.json
    extract.py --out DIR --followups           # cross-refs + bodies    -> followups.csv
    extract.py --out DIR --stability --sample N  # artifact re-runs    -> stability.csv

Requires an authenticated `gh` CLI with `repo` scope, python3 >= 3.9, and network access.
Everything is read-only against GitHub.

Design notes
------------
* A PR enters the cohort when its latest sticky comment contains
  `<!-- fullsend:review-agent -->` and a `### Signals` table (schema v3). Pre-signal
  v2 stickies and reviews that never posted a sticky are counted but excluded.
* The sticky is rewritten in place (`keep_history: false`), so one row = one PR and the
  values are from the last review of that PR.
* `shape` comes from changed files, in priority order:
  revert > dependency > harness > docs > cross-package > single-package > other.
* Follow-up detection uses same-repo CrossReferencedEvent timelines. Candidates are
  *not* verdicts; see `data/followup-adjudication.csv` for the manual adjudication.
* Stability uses the `fullsend-review` Actions artifact, which carries
  `output/agent-result.json`. Artifact `workflow_run.head_sha` is the *workflow* head
  (usually main), never group on it; group on the `head_sha` written by the agent.
"""

import argparse
import collections
import csv
import json
import os
import random
import re
import subprocess
import time
import zipfile

RUN_MARKER = "<!-- fullsend:review-agent -->"
SIGNAL_HEADING = "### Signals"


# --------------------------------------------------------------------------- gh helpers
def gh(*args, check=True):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"gh {' '.join(args[:3])} failed: {r.stderr[:400]}")
    return r


def gh_json(*args):
    return json.loads(gh(*args).stdout)


def paginate_search(query, limit=None):
    out, page = [], 1
    while True:
        data = gh_json(
            "api", "-X", "GET", "search/issues",
            "-f", f"q={query}", "-f", "per_page=100", "-f", f"page={page}",
        )
        items = data.get("items", [])
        out.extend(items)
        if len(items) < 100 or (limit and len(out) >= limit):
            break
        page += 1
        time.sleep(0.3)
    return out[:limit] if limit else out


# --------------------------------------------------------------------------- parsing
def latest_sticky(comments):
    best = None
    for c in comments:
        body = c.get("body") or ""
        if RUN_MARKER not in body:
            continue
        if best is None or (c.get("updatedAt") or c.get("updated_at") or "") > (
            best.get("updatedAt") or best.get("updated_at") or ""
        ):
            best = c
    return best


def parse_body(body):
    o = {}
    m = re.search(r"\*\*Head SHA:\*\*\s*([0-9a-f]{40})", body)
    o["head_sha"] = m.group(1) if m else None
    m = re.search(r"Finished Review\s*·\s*`([a-z-]+)`", body)
    o["action"] = m.group(1) if m else None
    m = re.search(r"(\d+) producer\(s\) ran(?:,\s*(\d+) errored)?(?:,\s*(\d+) skipped)?", body)
    o["producers_ran"] = int(m.group(1)) if m else None
    o["producers_errored"] = int(m.group(2)) if m and m.group(2) else 0
    o["producers_skipped"] = int(m.group(3)) if m and m.group(3) else 0
    for kind in ("Risk", "Confidence"):
        m = re.search(r"\|\s*" + kind + r"\s*\|\s*`([a-z]+)`\s*\|\s*(.*?)\s*\|", body)
        o[kind.lower()] = (m.group(1), m.group(2)) if m else (None, None)
    o["checks"] = [
        (name.strip(), status.split()[0])
        for name, status in re.findall(
            r"\|\s*([^|]+?)\s*\|\s*(✅ pass|❌ fail|⚠️ warning|➖ not-applicable|❔ could-not-verify)\s*\|", body
        )
    ]
    m = re.search(r"\*\*Status:\*\*\s*`([a-z-]+)`", body)
    o["product_ask"] = m.group(1) if m else None
    o["sev"] = {k.lower(): int(v) for k, v in re.findall(
        r"### (Critical|High|Medium|Low|Info) \((\d+)\)", body)}
    return o


DEPFILE = re.compile(
    r"(^|/)(pnpm-lock\.yaml|package-lock\.json|yarn\.lock|go\.sum|go\.mod|package\.json|"
    r"Dockerfile|Containerfile|\.github/dependabot\.yml)$"
)
DEPS_TITLE = re.compile(
    r"^(chore|fix|build)\(deps\)|bump |lock file maintenance|"
    r"update (npm|go|docker|github actions|module)|CVE|dependencies|dependency|renovate|konflux", re.I
)
DOCS_EXT = (".md", ".adoc", ".png", ".jpg", ".jpeg", ".svg", ".gif", ".txt")


def areas(files):
    s = set()
    for f in files:
        p = f.split("/")
        if f.startswith("packages/") and len(p) > 1:
            s.add("packages/" + p[1])
        elif f.startswith("distributions/") and len(p) > 1:
            s.add("distributions/" + p[1])
        elif p[0] in ("frontend", "backend", "dashboard-operator"):
            s.add(p[0])
        elif p[0] in (".github", ".tekton", ".fullsend", ".claude", ".agents"):
            s.add("harness")
        elif f.startswith("docs/") or f.endswith((".md", ".adoc")):
            s.add("docs")
        else:
            s.add("root")
    return s


def classify_shape(title, files, labels):
    t = title or ""
    if re.match(r"^revert\b", t, re.I) or "revert" in " ".join(labels).lower():
        return "revert"
    dep = sum(1 for f in files if DEPFILE.search(f))
    if DEPS_TITLE.search(t) and (dep > 0 or not files):
        return "dependency"
    if files and dep / len(files) >= 0.6 and not any(
        f.endswith((".ts", ".tsx", ".go", ".py", ".scss", ".css", ".sh")) and "lock" not in f for f in files
    ):
        return "dependency"
    a = areas(files)
    if "harness" in a:
        return "harness"
    if files and all(f.endswith(DOCS_EXT) or f.startswith("docs/") for f in files):
        return "docs"
    if len(a - {"docs", "root"}) >= 2:
        return "cross-package"
    if len(a) == 1:
        return "single-package"
    return "other"


# --------------------------------------------------------------------------- stage 1
GRAPHQL_FIELDS = """
  number title state isDraft createdAt mergedAt closedAt
  additions deletions changedFiles baseRefName headRefName
  author { login }
  labels(first:25) { nodes { name } }
  commits(last:1) { nodes { commit { oid committedDate } } }
  mergeCommit { oid }
  files(first:100) { nodes { path } }
  comments(last:100) { nodes { author { login } body createdAt updatedAt } }
"""


def fetch_details(repo, numbers, batch=5):
    owner, name = repo.split("/")
    out = {}
    for i in range(0, len(numbers), batch):
        chunk = numbers[i:i + batch]
        parts = [f"p{j}: pullRequest(number: {n}) {{ {GRAPHQL_FIELDS} }}" for j, n in enumerate(chunk)]
        q = 'query { repository(owner: "%s", name: "%s") { %s } }' % (owner, name, "\n".join(parts))
        data = gh_json("api", "graphql", "-f", "query=" + q)["data"]["repository"]
        for v in data.values():
            if v:
                out[v["number"]] = v
        print(f"  details {i + len(chunk)}/{len(numbers)}", flush=True)
        time.sleep(0.35)
    return out


def stage_cohort(repo, since, until, outdir, limit=None):
    q = f"repo:{repo} is:pr commenter:fullsend-ai-review[bot] created:>={since} created:<={until}"
    items = paginate_search(q, limit)
    print(f"search: {len(items)} PRs with bot comments")
    numbers = sorted({it["number"] for it in items})
    details = fetch_details(repo, numbers)
    rows, pre_signal, no_sticky = [], [], []
    for num, pr in sorted(details.items()):
        st = latest_sticky(pr["comments"]["nodes"])
        if not st:
            no_sticky.append(num)
            continue
        body = st["body"]
        if SIGNAL_HEADING not in body:
            pre_signal.append(num)
            continue
        p = parse_body(body)
        if not p["risk"][0] or not p["confidence"][0]:
            # a `### Signals` string can survive in old "Previous run" history without a live table
            pre_signal.append(num)
            continue
        files = [f["path"] for f in pr["files"]["nodes"]]
        merged = bool(pr["mergedAt"])
        last = pr["commits"]["nodes"][0]["commit"]["oid"] if pr["commits"]["nodes"] else None
        outcome = "still-open" if pr["state"] == "OPEN" else ("merged" if merged else "closed-unmerged")
        changes = ("as-is" if p["head_sha"] and last == p["head_sha"] else "after-changes") if merged else None
        rows.append(dict(
            number=num, url=f"https://github.com/{repo}/pull/{num}", title=pr["title"],
            author=(pr["author"] or {}).get("login"), shape=classify_shape(
                pr["title"], files, [l["name"] for l in pr["labels"]["nodes"]]),
            risk=p["risk"][0], confidence=p["confidence"][0],
            risk_why=p["risk"][1], conf_why=p["confidence"][1],
            action=p["action"], product_ask=p["product_ask"], outcome=outcome,
            post_review_changes=changes, reverted="", followup_fixes="",
            createdAt=pr["createdAt"], mergedAt=pr["mergedAt"],
            review_updated=st.get("updatedAt") or st.get("updated_at") or pr["createdAt"],
            changedFiles=pr["changedFiles"], producers_ran=p["producers_ran"],
            checks="; ".join(f"{n}:{s}" for n, s in p["checks"]),
        ))
    os.makedirs(outdir, exist_ok=True)
    cols = list(rows[0].keys()) if rows else []
    with open(os.path.join(outdir, "cohort.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    summary = dict(
        repo=repo, since=since, until=until,
        bot_commented=len(numbers), sticky=len(details) - len(no_sticky),
        cohort=len(rows), pre_signal_v2=len(pre_signal), no_sticky=len(no_sticky),
        risk=dict(collections.Counter(r["risk"] for r in rows)),
        confidence=dict(collections.Counter(r["confidence"] for r in rows)),
        action=dict(collections.Counter(r["action"] for r in rows)),
        outcome=dict(collections.Counter(r["outcome"] for r in rows)),
        shape=dict(collections.Counter(r["shape"] for r in rows)),
    )
    json.dump(summary, open(os.path.join(outdir, "summary.json"), "w"), indent=2)
    print(json.dumps(summary, indent=2))
    return rows, details


# --------------------------------------------------------------------------- stage 2
FIX_TITLE = re.compile(r"\b(fix|repair|regression|hotfix|restore|revert|correct|resolve|stop|broken)\b", re.I)
BACKPORT = re.compile(r"\[v3\.6\.0-fixes\]|cherry-pick|automated sync|backport", re.I)


def stage_followups(repo, rows, outdir):
    owner, name = repo.split("/")
    merged = [r for r in rows if r["outcome"] == "merged"]
    q = """
      number
      timelineItems(itemTypes: [CROSS_REFERENCED_EVENT], last: 50) {
        nodes { ... on CrossReferencedEvent { createdAt willCloseTarget
          source { __typename
            ... on PullRequest { number title state mergedAt repository { nameWithOwner } } } } }
      }
    """
    refs = collections.defaultdict(list)
    for i in range(0, len(merged), 8):
        chunk = merged[i:i + 8]
        parts = [f"p{j}: pullRequest(number:{r['number']}) {{ {q} }}" for j, r in enumerate(chunk)]
        query = 'query { repository(owner:"%s",name:"%s") { %s } }' % (owner, name, "\n".join(parts))
        data = gh_json("api", "graphql", "-f", "query=" + query)["data"]["repository"]
        for v in data.values():
            if v:
                refs[v["number"]] = v["timelineItems"]["nodes"]
        print(f"  timelines {i + len(chunk)}/{len(merged)}", flush=True)
        time.sleep(0.3)

    by_target = collections.defaultdict(list)
    for target, events in refs.items():
        row = next(r for r in merged if int(r["number"]) == target)
        for ev in events:
            s = ev.get("source") or {}
            if s.get("__typename") != "PullRequest":
                continue
            if (s.get("repository") or {}).get("nameWithOwner") != repo:
                continue
            if s.get("number") == target or BACKPORT.search(s.get("title") or ""):
                continue
            if not FIX_TITLE.search(s.get("title") or ""):
                continue
            if s.get("mergedAt") and row["mergedAt"] and s["mergedAt"] < row["mergedAt"]:
                continue
            if ev.get("createdAt") and row["mergedAt"] and ev["createdAt"] < row["mergedAt"]:
                continue
            by_target[target].append(s["number"])

    out = []
    for target, nums in sorted(by_target.items()):
        row = next(r for r in merged if int(r["number"]) == target)
        for n in sorted(set(nums)):
            pr = gh_json("api", f"repos/{repo}/pulls/{n}")
            body = pr.get("body") or ""
            out.append(dict(
                target_pr=target, target_title=row["title"], target_risk=row["risk"],
                target_confidence=row["confidence"], target_action=row["action"],
                followup_pr=n, followup_title=pr.get("title"), followup_state=pr.get("state"),
                followup_merged=pr.get("merged_at"),
                mentions_target=(f"#{target}" in body or f"/pull/{target}" in body),
                defect_language=bool(re.search(
                    r"(regression|introduced (by|in)|broke(n)?|caused by|follow[- ]?up|repair main)", body, re.I)),
            ))
    with open(os.path.join(outdir, "followups.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()) if out else ["target_pr"])
        w.writeheader()
        w.writerows(out)
    print(f"followup candidates: {len(out)}")
    return out


# --------------------------------------------------------------------------- stage 3
def stage_stability(repo, outdir, sample):
    """Collect same-(pr, head) re-reviews from retained `fullsend-review` artifacts.

    Artifact layout changed during the window: older artifacts carry `risk`/`confidence`
    inside `output/agent-result.json`; newer ones keep only the transformed shell there and
    put the raw rating output in `output/odh/rating.json`. Read rating.json first.

    Random artifact sampling almost never lands twice on the same `(pr, head)`; PR-branch
    groups are far more likely to contain re-reviews, so prefer artifacts whose
    `workflow_run.head_branch` is not a default/integration branch and sample those first.
    """
    arts, page = [], 1
    while True:
        d = gh_json("api", f"repos/{repo}/actions/artifacts?name=fullsend-review&per_page=100&page={page}")
        items = d.get("artifacts", [])
        for a in items:
            w = a.get("workflow_run") or {}
            arts.append(dict(id=a["id"], created=a["created_at"], branch=w.get("head_branch"),
                             expired=a["expired"]))
        if len(items) < 100:
            break
        page += 1
        time.sleep(0.2)
    arts = [a for a in arts if not a["expired"]]
    skip = {"main", "master", "stable", "rhoai-3.6", "v3.6.0-fixes"}
    by_branch = collections.defaultdict(list)
    for a in arts:
        b = a["branch"] or "?"
        if b.lower() in skip or b.startswith("cherry-pick"):
            continue
        by_branch[b].append(a)
    groups = sorted((v for v in by_branch.values() if len(v) > 1), key=len, reverse=True)
    picked = [a for v in groups for a in sorted(v, key=lambda x: x["created"])]
    if len(picked) < sample:  # top up with random artifacts when branches are exhausted
        random.seed(11)
        rest = [a for a in arts if a not in picked]
        picked += random.sample(rest, min(sample - len(picked), len(rest)))
    picked = picked[:sample]
    print(f"retained artifacts: {len(arts)}; downloading {len(picked)}")
    run_dir = os.path.join(outdir, "artifacts")
    os.makedirs(run_dir, exist_ok=True)
    runs = []
    for i, a in enumerate(picked):
        p = os.path.join(run_dir, f"{a['id']}.zip")
        if not os.path.exists(p):
            r = subprocess.run(
                ["gh", "api", f"repos/{repo}/actions/artifacts/{a['id']}/zip"], capture_output=True
            )
            if r.returncode != 0 or len(r.stdout) < 1000:
                continue
            open(p, "wb").write(r.stdout)
        try:
            z = zipfile.ZipFile(p)
            names = z.namelist()
            base = None
            for n in names:
                if n.endswith("output/agent-result.json"):
                    base = json.loads(z.read(n))
                    break
            if not base:
                continue
            rating = None
            for n in names:
                if n.endswith("output/odh/rating.json"):
                    rating = json.loads(z.read(n))
                    break
            risk = (rating or {}).get("risk") or (base.get("risk") or {})
            conf = (rating or {}).get("confidence") or (base.get("confidence") or {})
            runs.append(dict(
                artifact=a["id"], created=a["created"], branch=a["branch"],
                pr=base.get("pr_number"), head=base.get("head_sha"),
                risk=risk.get("level"), confidence=conf.get("level"),
                action=base.get("action"), findings=len(base.get("findings") or []),
            ))
        except Exception as exc:  # corrupt/partial zip
            print(f"  skip {a['id']}: {exc}")
        if i % 40 == 0:
            print(f"  artifacts {i}/{len(picked)}", flush=True)

    pairs = collections.defaultdict(list)
    for r in runs:
        if r["pr"] and r["head"] and r["risk"]:
            pairs[(r["pr"], r["head"])].append(r)
    repeated = {k: sorted(v, key=lambda x: x["created"]) for k, v in pairs.items() if len(v) > 1}

    def clear(risk, conf):
        return risk in ("low", "medium") and conf in ("medium", "high")

    stats = dict(artifacts_parsed=len(runs), distinct_heads=len(pairs), repeated_heads=len(repeated))
    if repeated:
        stats.update(
            risk_identical=sum(1 for v in repeated.values() if len({x["risk"] for x in v}) == 1),
            confidence_identical=sum(1 for v in repeated.values() if len({x["confidence"] for x in v}) == 1),
            gate_flips=sum(1 for v in repeated.values() if len({clear(x["risk"], x["confidence"]) for x in v}) > 1),
            action_changes=sum(1 for v in repeated.values() if len({x["action"] for x in v}) > 1),
        )
    with open(os.path.join(outdir, "stability.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pr", "head_sha", "risk", "confidence", "action", "findings"])
        for (pr, sha), v in sorted(repeated.items()):
            for x in v:
                w.writerow([pr, sha, x["risk"], x["confidence"], x["action"], x["findings"]])
    json.dump(stats, open(os.path.join(outdir, "stability-summary.json"), "w"), indent=2)
    print(json.dumps(stats, indent=2))
    return stats


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="opendatahub-io/odh-dashboard")
    ap.add_argument("--since", default="2026-09-15", help="PR creation lower bound (YYYY-MM-DD)")
    ap.add_argument("--until", default="2026-12-14", help="PR creation upper bound (YYYY-MM-DD)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, help="cap the number of PRs (smoke test)")
    ap.add_argument("--followups", action="store_true", help="also extract follow-up candidates")
    ap.add_argument("--stability", action="store_true", help="also sample artifacts for re-run stability")
    ap.add_argument("--sample", type=int, default=170, help="artifacts to download for stability")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    cohort_path = os.path.join(args.out, "cohort.csv")
    if not os.path.exists(cohort_path):
        rows, _ = stage_cohort(args.repo, args.since, args.until, args.out, args.limit)
    else:
        rows = list(csv.DictReader(open(cohort_path)))
        print(f"reusing {cohort_path} ({len(rows)} rows)")
    if args.followups:
        stage_followups(args.repo, rows, args.out)
    if args.stability:
        stage_stability(args.repo, args.out, args.sample)


if __name__ == "__main__":
    main()
