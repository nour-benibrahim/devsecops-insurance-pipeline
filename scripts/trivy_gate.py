import json
import os
import sys
from collections import Counter

with open(sys.argv[1], encoding="utf-8") as source:
    report = json.load(source)
if not report["Results"]:
    sys.exit("Trivy returned no scan targets")

counts = Counter()
blocking = 0
for result in report["Results"]:
    for finding in result.get("Vulnerabilities") or []:
        severity = finding["Severity"]
        counts[severity] += 1
        if severity == "CRITICAL" and (finding.get("FixedVersion") or "").strip():
            blocking += 1

levels = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"]
summary = "### Trivy\n\n" + " | ".join(f"{s}: {counts[s]}" for s in levels)
summary += f"\n\nCritical findings with a fix: **{blocking}**"
print(summary)
if os.getenv("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
        print(summary, file=out)
sys.exit(1 if blocking else 0)
