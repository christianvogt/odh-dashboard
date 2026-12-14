#!/usr/bin/env python3
"""Aggregate the Fullsend signal-accuracy cohort into the figures used in README.md.

Inputs (produced by extract.py plus the manual adjudication):
  <dir>/cohort.csv                 review rows (one per PR, latest head)
  <dir>/followups.csv              candidate follow-up PRs (optional, informational)
  <dir>/stability_final.json       stability summary (optional)
  <adjudication>                   data/followup-adjudication.csv (manual verdicts)

Output: facts.json with every count/rate referenced in the report.

    python3 analyze.py --dir /tmp/fullsend-cohort \
        --adjudication data/followup-adjudication.csv --out /tmp/facts.json
"""

import argparse
import collections
import csv
import datetime
import json
import os
import re
import statistics
from math import comb

RISK = ["low", "medium", "high", "critical"]
CONF = ["low", "medium", "high"]
SHAPES = ["docs", "dependency", "revert", "harness", "single-package", "cross-package", "other"]

DIMS = {
    "sensitivity": r"sensitiv|secret|token|credential|privileg|trust|auth|data[- ]loss|irreversible|permission|security|ssrf|cors",
    "foundation": r"foundation|substrate|monorepo|package manager|workspace|core ui|runtime stack|react|patternfly|rspack|webpack|toolchain|build (system|config)|minifier|shared platform",
    "audience": r"audience|user[- ]facing|end[- ]user|customer|product surface|every user",
    "span": r"cross[- ]package|multi[- ]package|multiple packages|across (several|many|multiple|ten|eleven) .*packages|package span|shared surface|shared layer|shared review|harness|couples? .*(packages|bff|frontend|backend)",
    "contract": r"contract|exported|public api|shared api|schema|envelope|protocol|interface|adapter|hook api",
    "focus": r"unfocused|multiple (concerns|purposes)|unrelated|one coherent|coherent single purpose|scope",
    "verification": r"hard to (validate|verify)|difficult to (validate|verify)|many interacting|interacting edges|verification difficulty",
    "reversibility": r"rollback|reversib|irreversible",
    "isolation": r"isolat|narrow|single[- ](component|package|feature|spec|file|helper)|feature[- ]local|contained|limited to",
}
NEG = re.compile(r"\b(no|not|without|never|neither|nor|cannot|isn't|doesn't|don't|none|little|limited|unrelated)\b|n't\b", re.I)


def clear(r):
    return r["risk"] in ("low", "medium") and r["confidence"] in ("medium", "high")


def refused(r):
    return not clear(r)


def reason(r):
    hi = r["risk"] in ("high", "critical")
    lo = r["confidence"] == "low"
    return "both" if hi and lo else ("risk" if hi else "confidence")


def positive(text):
    clauses = re.split(r"[;,.()]| — | and ", text or "")
    return " , ".join(c for c in clauses if c.strip() and not NEG.search(c)).lower()


def dims(text):
    t = positive(text)
    return [k for k, p in DIMS.items() if re.search(p, t)]


def conf_binding(text):
    t = (text or "").lower()
    if re.search(r"completeness [^.;]{0,40}(cap|limit|prevent|below high|not high|cannot|does not allow|was (the|a) binding)|capped (at|below)|could[- ]not[- ]verify|incomplete review|producers? (did not|didn't|never) (run|return)|review completeness (is|was) (the )?(binding|limiting)", t):
        return "completeness"
    if re.search(r"contradict|does not fulfill|not fulfilled|mismatch|undeclared|outside .*scope|weakly documented|cannot be evaluated|does not match|differs from the (stated|declared)|is not implemented", t):
        return "intent"
    return "evidence"


def fisher(a, b, c, d):
    n = a + b + c + d

    def hyp(x):
        return comb(a + b, x) * comb(c + d, a + c - x) / comb(n, a + c)

    pobs = hyp(a)
    rng = range(max(0, a + c - (c + d)), min(a + b, a + c) + 1)
    return round(sum(hyp(x) for x in rng if hyp(x) <= pobs + 1e-12), 4)


def hours(a, b):
    f = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (f(b) - f(a)).total_seconds() / 3600


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--adjudication", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    d = args.dir
    coh = list(csv.DictReader(open(os.path.join(d, "cohort.csv"))))
    adj = list(csv.DictReader(open(args.adjudication)))
    summary_path = os.path.join(d, "summary.json")
    summary = json.load(open(summary_path)) if os.path.exists(summary_path) else {}
    stab = None
    for name in ("stability_final.json", "stability-summary.json"):
        p = os.path.join(d, name)
        if os.path.exists(p):
            stab = json.load(open(p))
            break

    F = {}
    F["cohort"] = dict(
        n=len(coh), bot=summary.get("bot_commented"), sticky=summary.get("sticky"),
        pre_signal=summary.get("pre_signal_v2"), no_sticky=summary.get("no_sticky"),
        created_min=min(r["createdAt"] for r in coh)[:10], created_max=max(r["createdAt"] for r in coh)[:10],
        review_min=min(r["review_updated"] for r in coh)[:10], review_max=max(r["review_updated"] for r in coh)[:10],
        by_month=dict(collections.Counter(r["review_updated"][:7] for r in coh)),
    )
    F["risk"] = {k: sum(1 for r in coh if r["risk"] == k) for k in RISK}
    F["confidence"] = {k: sum(1 for r in coh if r["confidence"] == k) for k in CONF}
    F["action"] = dict(collections.Counter(r["action"] for r in coh))
    F["outcome"] = dict(collections.Counter(r["outcome"] for r in coh))
    F["post_review"] = dict(collections.Counter(r["post_review_changes"] for r in coh if r["outcome"] == "merged"))
    F["risk_conf"] = {f"{a}|{b}": sum(1 for r in coh if r["risk"] == a and r["confidence"] == b) for a in RISK for b in CONF}
    F["shape"] = {
        s: dict(
            n=sum(1 for r in coh if r["shape"] == s),
            risk={k: sum(1 for r in coh if r["shape"] == s and r["risk"] == k) for k in RISK},
            conf={k: sum(1 for r in coh if r["shape"] == s and r["confidence"] == k) for k in CONF},
            clear=sum(1 for r in coh if r["shape"] == s and clear(r)),
            approve=sum(1 for r in coh if r["shape"] == s and r["action"] == "approve"),
            merged=sum(1 for r in coh if r["shape"] == s and r["outcome"] == "merged"),
        )
        for s in SHAPES
    }
    for name, fn in (("clear", clear), ("refused", refused)):
        sub = [r for r in coh if fn(r)]
        F[name] = dict(n=len(sub), action=dict(collections.Counter(r["action"] for r in sub)),
                       outcome=dict(collections.Counter(r["outcome"] for r in sub)),
                       as_is=sum(1 for r in sub if r["post_review_changes"] == "as-is"),
                       after=sum(1 for r in sub if r["post_review_changes"] == "after-changes"))
    F["refusal_reason"] = {
        k: dict(n=sum(1 for r in coh if refused(r) and reason(r) == k),
                merged=sum(1 for r in coh if refused(r) and reason(r) == k and r["outcome"] == "merged"),
                as_is=sum(1 for r in coh if refused(r) and reason(r) == k and r["post_review_changes"] == "as-is"))
        for k in ("risk", "confidence", "both")
    }

    by_num = {int(r["number"]): r for r in coh}
    targets = sorted({int(r["target_pr"]) for r in adj if r["verdict"] == "confirmed-defect"})
    approved = [t for t in targets if by_num.get(t, {}).get("action") == "approve"]
    signal_refused = [t for t in targets if t in by_num and refused(by_num[t])]
    F["confirmed"] = dict(distinct_targets=len(targets), approved=approved, signal_refused=signal_refused,
                          other=[t for t in targets if t not in approved and t not in signal_refused],
                          list=[dict(pr=t, title=by_num[t]["title"], risk=by_num[t]["risk"], conf=by_num[t]["confidence"],
                                     action=by_num[t]["action"],
                                     followups=[r["followup_pr"] for r in adj if r["verdict"] == "confirmed-defect" and int(r["target_pr"]) == t])
                                for t in targets if t in by_num])
    F["refusal_reason_confirmed"] = {k: sum(1 for t in signal_refused if reason(by_num[t]) == k) for k in ("risk", "confidence", "both")}

    def sig_only(r):
        if not refused(r) or r["action"] != "comment" or r["product_ask"] == "mismatch-unjustified":
            return False
        checks = r["checks"] or ""
        return bool(checks.strip()) and "❌" not in checks and "❔" not in checks

    so = [r for r in coh if sig_only(r)]
    F["signal_only"] = dict(n=len(so), merged=sum(1 for r in so if r["outcome"] == "merged"),
                            as_is=sum(1 for r in so if r["post_review_changes"] == "as-is"),
                            as_is_no_followup=sum(1 for r in so if r["post_review_changes"] == "as-is" and int(r["number"]) not in targets))
    F["approvals"] = dict(n=sum(1 for r in coh if r["action"] == "approve"), confirmed=len(approved))

    hi = [r for r in coh if r["risk"] in ("high", "critical")]
    lo = [r for r in coh if r["risk"] in ("low", "medium")]
    F["n_high"], F["n_low"] = len(hi), len(lo)
    F["dims_high"] = dict(collections.Counter(d for r in hi for d in dims(r["risk_why"])))
    F["dims_low"] = dict(collections.Counter(d for r in lo for d in dims(r["risk_why"])))

    below = [r for r in coh if r["confidence"] != "high"]
    F["n_below"] = len(below)
    F["conf_binding_below"] = dict(collections.Counter(conf_binding(r["conf_why"]) for r in below))

    chk = collections.Counter()
    for r in coh:
        for part in (r["checks"] or "").split(";"):
            part = part.strip()
            if ":" in part:
                name, st = part.rsplit(":", 1)
                chk[(name.strip(), st.strip())] += 1
    F["checks"] = {f"{a}|{b}": c for (a, b), c in chk.most_common(12)}
    F["could_not_verify"] = sum(1 for r in coh if "❔" in (r["checks"] or ""))
    F["fail_rows"] = sum(1 for r in coh if "❌" in (r["checks"] or ""))

    dep = [r for r in coh if r["shape"] == "dependency"]
    F["dependency"] = dict(n=len(dep), low=sum(1 for r in dep if r["confidence"] == "low"),
                           high=sum(1 for r in dep if r["confidence"] == "high"),
                           approve=sum(1 for r in dep if r["action"] == "approve"),
                           merged=sum(1 for r in dep if r["outcome"] == "merged"),
                           as_is=sum(1 for r in dep if r["post_review_changes"] == "as-is"),
                           authors=dict(collections.Counter(r["author"] for r in dep).most_common(6)))

    lat = [hours(r["review_updated"], r["mergedAt"]) for r in coh if r["outcome"] == "merged" and r["mergedAt"]]
    F["median_merge_hours"] = round(statistics.median(lat), 1)
    lat2 = [hours(r["review_updated"], r["mergedAt"]) for r in coh if r["action"] == "approve" and r["mergedAt"]]
    F["median_approve_hours"] = round(statistics.median(lat2), 1) if lat2 else None

    F["fisher"] = dict(
        clear_vs_refused=fisher(len(approved), F["clear"]["n"] - len(approved), len(signal_refused), F["refused"]["n"] - len(signal_refused)),
        approve_vs_refused=fisher(len(approved), F["approvals"]["n"] - len(approved), len(signal_refused), F["refused"]["n"] - len(signal_refused)),
    )
    F["stability"] = stab
    out = args.out or os.path.join(d, "facts.json")
    json.dump(F, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in F.items() if k not in ("confirmed", "shape", "stability", "checks")}, indent=1, default=str))


if __name__ == "__main__":
    main()
