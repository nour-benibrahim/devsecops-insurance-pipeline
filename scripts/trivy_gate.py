"""Apply the Trivy policy without altering scanner evidence."""
import json
import os
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path


def evaluate(report, exceptions, today):
    if not isinstance(exceptions, list) or not report["Results"]:
        raise ValueError("Expected an exception list and non-empty Trivy results")
    rules = {}
    for item in exceptions:
        fields = {"cve", "package", "version", "owner", "reason", "expires"}
        if set(item) != fields or any(not isinstance(v, str) or not v.strip() for v in item.values()):
            raise ValueError("Missing or invalid exception fields")
        key = (item["cve"], item["package"], item["version"])
        if key in rules or date.fromisoformat(item["expires"]).isoformat() != item["expires"]:
            raise ValueError("Duplicate exception or invalid ISO date")
        rules[key] = item

    counts = Counter()
    accepted, blocked = [], []
    for result in report["Results"]:
        for v in result.get("Vulnerabilities") or []:
            counts[v["Severity"]] += 1
            if v["Severity"] != "CRITICAL" or not (v.get("FixedVersion") or "").strip():
                continue
            key = (v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"])
            rule = rules.get(key)
            if rule and today < date.fromisoformat(rule["expires"]):
                accepted.append(rule)
            else:
                blocked.append(dict(cve=key[0], package=key[1], version=key[2], expired=bool(rule)))
    return dict(day=str(today), counts=dict(counts), accepted=accepted, blocked=blocked)


def main():
    policy = Path(__file__).resolve().parents[1] / "exceptions.json"
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    decision = evaluate(report, json.loads(policy.read_text(encoding="utf-8-sig")),
                        datetime.now(timezone.utc).date())
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(decision, indent=2), encoding="utf-8")
    levels = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"]
    summary = "### Trivy\n\n" + " | ".join(f"{s}: {decision['counts'].get(s, 0)}" for s in levels)
    n, a = len(decision["blocked"]), len(decision["accepted"])
    summary += f"\n\nCritical with a fix: **{n+a}** | Accepted: **{a}** | Blocking: **{n}**"
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            print(summary, file=out)
    return int(n > 0)


if __name__ == "__main__":
    sys.exit(main())
