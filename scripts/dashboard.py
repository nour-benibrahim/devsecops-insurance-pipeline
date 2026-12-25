"""Build a standalone dashboard from the current reports and previous summaries."""
import json
import os
from collections import Counter
from pathlib import Path

env = os.environ
base = Path("reports")
out = Path("dashboard")
out.mkdir(exist_ok=True)


def read(name, parse):
    try:
        data = json.loads((base / name).read_text(encoding="utf-8-sig"))
        return parse(data)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def array(data):
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array")
    return data


def trivy(report):
    if not array(report["Results"]):
        raise ValueError("No targets")
    findings = [v for r in report["Results"] for v in array(r.get("Vulnerabilities") or [])]
    counts = Counter(v["Severity"].upper() for v in findings)
    blocked = sum(1 for v in findings if v["Severity"] == "CRITICAL"
                  and (v.get("FixedVersion") or "").strip())
    return dict(counts), blocked


def grype(report):
    return dict(Counter(m["vulnerability"]["severity"].upper()
                        for m in array(report["matches"])))


scan = read("trivy.json", trivy)
current = dict(
    number=env["GITHUB_RUN_NUMBER"], sha=env["GITHUB_SHA"][:7],
    trivy=scan[0] if scan else None, fixed=scan[1] if scan else None,
    grype=read("grype.json", grype),
    secrets=read("gitleaks.json", lambda d: len(array(d))),
    syft=read("sbom.cdx.json", lambda d: len(array(d["components"]))),
    semgrep=read("semgrep.json", lambda d: len(array(d["results"])) if not d.get("errors") else None),
    hadolint=read("hadolint.json", lambda d: len(array(d))),
)
rows = []
for path in Path("history").rglob("metrics.json"):
    try:
        item = json.loads(path.read_text(encoding="utf-8"))
        if current.keys() == item.keys() and int(item["number"]) < int(current["number"]):
            rows.append(item)
    except (ValueError, AttributeError, TypeError):
        continue
rows.sort(key=lambda r: int(r["number"]))
(out / "metrics.json").write_text(json.dumps(current), encoding="utf-8")
template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
payload = json.dumps(rows[-9:] + [current]).replace("<", "\\u003c")
(out / "index.html").write_text(template.replace("__DATA__", payload), encoding="utf-8")

