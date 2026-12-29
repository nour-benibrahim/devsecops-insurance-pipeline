# DevSecOps for an insurance quote API

[Workflow](.github/workflows/devsecops.yml) · [GitHub Actions runs](https://github.com/nour-benibrahim/devsecops-insurance-pipeline/actions) · [Remediation example](#remediation-example)

This project uses a small Flask service to demonstrate how a security check can stop a build, identify the affected package and verify a fix. The API exposes a welcome message and a health endpoint. It does not calculate quotes or process customer data.

**Two security findings fail the workflow:** a secret detected by Gitleaks or a critical vulnerability for which Trivy reports a fixed version and no active exception applies. The workflow also produces a software bill of materials (SBOM) and a separate Grype assessment. Manual releases can also publish and sign the tested image.

## Trivy remediation demo

**[Watch the demo · 2 min 16 s](https://raw.githubusercontent.com/nour-benibrahim/devsecops-insurance-pipeline/main/docs/demo/demo_devsecops.mp4)** · [MP4 file in this repository](docs/demo/demo_devsecops.mp4)

On the `demo/trivy-remediation` branch, the API passed its health check, but three critical vulnerabilities in Debian's `perl-base` package blocked the build. A targeted package upgrade in the [Dockerfile](Dockerfile) cleared all three findings without changing the [security policy](scripts/trivy_gate.py) or adding an exception.

| GitHub Actions run | Critical | With a fix | Exceptions used | Result |
|---|---:|---:|---:|---|
| [#24 · Before the upgrade](https://github.com/nour-benibrahim/devsecops-insurance-pipeline/actions/runs/52596380224) | 5 | 3 | 0 | Failed |
| [#25 · After the upgrade](https://github.com/nour-benibrahim/devsecops-insurance-pipeline/actions/runs/52598055619) | 2 | 0 | 0 | Passed |

Trivy reported no available fix for the two remaining critical findings at the time of the scan. Both still require follow-up.

[![Security dashboard comparing runs 24 and 25. Critical findings fell from five to two, with zero blocking findings after the upgrade.](docs/demo/dashboard.png)](https://raw.githubusercontent.com/nour-benibrahim/devsecops-insurance-pipeline/main/docs/demo/demo_devsecops.mp4)

<details>
<summary>Inspect the failed security check in run #24</summary>

![The policy script reported three blocking findings and exited with code 1.](docs/demo/trivy-blocked.png)

</details>

## Run locally

Install Git and Docker with Compose v2. On Windows, start Docker Desktop in Linux container mode. From PowerShell:

```powershell
git clone https://github.com/nour-benibrahim/devsecops-insurance-pipeline.git
cd devsecops-insurance-pipeline
docker compose up --build -d
```

Open [the health endpoint](http://127.0.0.1:8080/health). Once Waitress starts, the expected response is `{"status":"healthy"}`.

| Check | PowerShell command | Expected result |
|---|---|---|
| API health | `Invoke-RestMethod http://127.0.0.1:8080/health` | Status is `healthy` |
| Process identity | `docker compose exec api id` | UID and GID are 10001 |
| Write protection | `docker compose exec api touch /app/test.txt` | The write fails with a read-only filesystem error |
| Startup logs | `docker compose logs api` | Waitress listens on port 8000 inside the container |

Stop the service with `docker compose down`.

The [Dockerfile](Dockerfile) uses a versioned Python slim image, installs dependencies before copying the application and runs Waitress as a non-root user. [Docker's build context](.dockerignore) excludes the local virtual environment, Git history and unrelated files. [Compose](compose.yaml) publishes port 8080 on localhost only, makes the root filesystem read-only, drops Linux capabilities and prevents privilege escalation.

## Run the pipeline

Push a commit or open or update a pull request. In **Actions → DevSecOps**, select the run for that commit. Open a job to inspect its logs or **Summary** to review findings and download artifacts. Analysis jobs use `contents: read`. The dashboard also reads artifacts. Only the notification job requests `issues: write`. No custom secret is required.

```mermaid
flowchart TD
    A[Push or pull request] --> B[Full Git history]
    A --> C[Build image and test UID and health]
    B --> D[Gitleaks]
    D --> E[Redacted report and secret check result]
    C --> F[Export Docker image]
    F --> G[Trivy vulnerability report]
    F --> H[Syft CycloneDX SBOM]
    H --> I[Grype assessment]
    G --> J[Archive full Trivy report]
    I --> K[Archive SBOM and Grype report]
    J --> L[Evaluate Trivy findings]
    K --> L
```

The diagram shows data dependencies. GitHub runs three dashboard inputs and an independent infrastructure job in parallel, then builds the dashboard. The static-analysis job runs independently of the two paths shown above. Within `build-and-test`, Trivy and Syft read the same exported image in sequence.

| Tool | What the workflow checks | Effect on the run |
|---|---|---|
| Gitleaks | All fetched Git references and HEAD | A detection returns exit code 42. The job still attempts to upload the redacted report. |
| Trivy | OS packages and application dependencies | The [Python check](scripts/trivy_gate.py) fails if a CRITICAL finding has a non-empty FixedVersion and no valid exception. |
| Syft | Components in the built image | A CycloneDX JSON inventory is required. |
| Grype | Known vulnerabilities matching the SBOM | Findings are informational, including critical ones. |

A failed build, failed smoke test, scanner error or missing required report can also fail the workflow. A failed workflow signals a problem. Preventing a merge additionally requires repository rules that enforce the checks.

## Offline security dashboard

Open **Actions → DevSecOps → Summary → Artifacts**, extract the `dashboard-` archive and open `index.html` in a browser. Select a build and switch between Trivy and Grype. The gate card covers only the two blocking security rules. Check the Actions job status for technical failures.

The dashboard job requests read-only access to artifacts. For branch pushes it looks up to nine earlier pushes on the same branch and reads available `metrics.json` summaries. History starts with the first dashboard run. Missing or expired reports appear as unavailable or are omitted from history. Pull requests show the current run only. Each archive is retained for 30 days.

## Static analysis

The independent `static-analysis` job runs two offline checks after Docker pulls the scanner images. Findings are advisory. A tool execution error can still fail the job.

- **Semgrep** checks `app.py` and Python files under `scripts/` against [four local rules](.semgrep.yml) covering Flask debug mode, dynamic execution, shell calls and disabled TLS verification. These targeted patterns do not cover every Python security issue.
- **Hadolint** reviews the Dockerfile. DL3008 flags the unpinned Debian package upgrade. The build deliberately allows a newer patched version of `perl-base` when the layer is rebuilt. This trades exact reproducibility for patch availability. Review the SBOM for the installed version.

Download `semgrep.json` and `hadolint.json` from the `static-` artifact on the run summary.

## Temporary risk acceptance

[exceptions.json](exceptions.json) is empty by default. Use a reviewed change for each exception. The following synthetic example belongs in documentation only.

```json
[{"cve":"CVE-2099-12345","package":"demo","version":"1","owner":"Test team","reason":"Synthetic example only","expires":"2030-01-02"}]
```

Match the exact vulnerability ID, package and installed version. Acceptance ends at 00:00 UTC on the expiry date. Each run reevaluates the policy. A malformed or duplicate entry fails the check. Keep reasons free of sensitive information because this repository is public. Exceptions never apply to Gitleaks.

The original Trivy report retains every finding. The decision artifact lists accepted and blocking findings in decision.json. The dashboard, notifications and release condition use the blocking count. Test from the repository root with `python -m unittest discover -s tests -v`.

## Remediation example

During initial development, before the recorded demo, Trivy identified three fixable critical findings in Debian's `perl-base`. The [Dockerfile change](https://github.com/nour-benibrahim/devsecops-insurance-pipeline/commit/af268a7) upgraded the package during the build. The security rule stayed the same.

| Original commit | Installed perl-base | Critical | Critical with a fix | Decision |
|---|---|---:|---:|---|
| Before · `342b500` | 5.36.0-7+deb12u3 | 5 | 3 | Fail |
| After · `af268a7` | 5.36.0-7+deb12u4 | 2 | 0 | Pass |

These are historical results. Package repositories and vulnerability databases change over time. To reproduce the decision on a saved report, extract `trivy.json` into the repository root and run the following with Python 3:

```powershell
python scripts/trivy_gate.py trivy.json
$LASTEXITCODE
```

For a valid report, expect 1 for the first case and 0 for the second. Keep downloaded reports out of Git.

## Audit evidence

Under **Summary → Artifacts**, match the commit SHA and run attempt in each archive name to the run being reviewed. The requested retention period is **30 days**. Preserve a copy before expiry if a longer audit period is needed.

| Archive prefix | Files | What to inspect |
|---|---|---|
| `gitleaks-` | `gitleaks.json` | Rule, file, line and commit for each detection |
| `trivy-` | `trivy.json` | Package, vulnerability ID, installed version, severity and fixed version |
| `inventory-` | `sbom.cdx.json`, `grype.json` | Component versions and corresponding vulnerability matches |

The workflow archives reports before the final Trivy decision. If an earlier technical failure prevents report generation, check the job logs for the missing evidence.

### ISO/IEC 27001 and DORA mapping

| Control | ISO/IEC 27001:2022 Annex A | DORA | Evidence |
|---|---|---|---|
| Scan Git history for secrets | A.8.29 — Security testing during development and acceptance | Art. 25(1) — Partial support for source code review | Redacted Gitleaks report and job result |
| Scan the image and verify remediation | A.8.8 — Management of technical vulnerabilities | Art. 25(1) — Vulnerability assessments and scans | Trivy reports before and after the fix, plus the decision summary |
| Inventory image components | A.5.9 — Inventory of information and other associated assets | Art. 8(4) and 8(6) — ICT asset identification and inventory | CycloneDX SBOM linked to the commit |
| Assess the SBOM for known vulnerabilities | A.8.8 — Management of technical vulnerabilities | Art. 25(1) — Vulnerability scans and open-source analysis | Grype report and severity counts |

These mappings describe how the checks contribute to [ISO/IEC 27001](https://www.iso.org/standard/27001) and [DORA](https://eur-lex.europa.eu/eli/reg/2022/2554/oj/eng). An image inventory covers only part of an organization's assets. The reports alone cannot establish certification or regulatory compliance. The blocking thresholds come from the case study.

## Design questions

### Why block only fixable critical vulnerabilities?

This policy prioritizes severe findings for which a patch is available. For a critical finding without a fix, I would assess whether the affected code is reachable, limit exposure, document the risk and assign an owner and review date. If the residual risk were unacceptable, I would escalate the release decision even with a green workflow.

### How do Trivy, Syft and Grype overlap?

Trivy scans the image directly. Syft records components and versions in a reusable inventory. Grype scans that inventory. Trivy and Grype both identify vulnerable packages, but their matching rules and severity sources can differ. I would compare vulnerability IDs, affected packages and versions before drawing conclusions from different totals.

### How would the SBOM help during a Log4Shell-style incident?

I would search archived inventories for the affected package, such as `org.apache.logging.log4j:log4j-core`, and compare its versions with the advisory. The artifact names identify candidate commits. I could rescan their SBOMs with an updated database, confirm which images are deployed using deployment records, then rebuild and verify affected versions. A package match alone does not establish exploitability.

## What I learned

- **Separating detection from enforcement.** Trivy can complete a scan successfully while the pipeline fails. I used a Python policy check to evaluate severity, fix availability and exception expiry independently of the scan. Keeping the full report lets me explain each decision.
- **Tracing risk to the base image.** I traced three blocking findings to a single Debian package, `perl-base`. Upgrading it cleared all three without changing the policy. The two remaining critical findings still needed review because Trivy listed no fix.
- **Comparing scanners.** Trivy scanned the image directly, while Grype analyzed the CycloneDX inventory generated by Syft. When totals differ, I compare vulnerability IDs, package names and installed versions before drawing conclusions about coverage.
- **Verifying what gets deployed.** Pinning an image by digest identifies the exact artifact. Verifying its Cosign signature also checks who signed it. The Kyverno policy checks the digest format, so signature verification remains a separate step.

## AI assistance

I used OpenAI Codex to understand security controls, troubleshoot failures and help draft code and documentation. I ran local tests and reviewed the GitHub Actions results.

## Security notifications

Enable GitHub Issues in the repository. On pushes to main, a positive Gitleaks count or fixable critical Trivy count triggers an issue with counts, commit and run link. A count of -1 means the report was unavailable. The job checks existing bot issues by run ID to avoid repeat alerts on retries. Pull requests, scanner outages alone and advisory findings do not create issues. Delivery depends on the dashboard producing metrics and the workflow token having issue permissions.

## Manual GHCR release

In Actions → DevSecOps → Run workflow, select main and enable the publish checkbox only when ready. Regular pushes and pull requests never publish. The release job alone requests package write and OIDC permissions. It loads the scanned archive (retained for one day), pushes the commit tag to GHCR, then signs the registry digest with keyless Cosign. Sigstore records signing information publicly. Check package visibility separately.

Require a successful verification against the workflow identity and GitHub issuer before using the image. A push can succeed before signing fails. Use the verified digest from the run summary and download verification.json from the signature artifact.

## AWS infrastructure review (no deployment)

[Terraform](infra/main.tf) describes a private, versioned S3 bucket with SSE-S3 encryption and a denial of insecure transport. The standalone writer policy only grants PutObject under reports/. It grants no read, list or delete permission. No identity is attached and no reports are actually sent to S3.

The independent infrastructure job checks formatting and scans the source offline. Findings are advisory. Parsing failures, an empty resource inventory or a failed format check indicate technical problems. Download checkov.json from the checkov artifact. This check runs separately from the dashboard.

From the repository root in PowerShell:

```powershell
docker run --rm --network none -v "${PWD}/infra:/infra:ro" hashicorp/terraform:1.12.2 fmt -check -diff /infra
docker run --rm --network none -v "${PWD}/infra:/infra:ro" bridgecrew/checkov:3.2.495 -d /infra --framework terraform --skip-download --soft-fail --compact
```

No AWS account, credentials, Terraform initialization or deployment are required for these checks.

### Checkov review

The initial offline scan reported 21 passes and five findings. After enabling S3 events for EventBridge and aborting incomplete multipart uploads after seven days, Checkov reported 24 passes and three findings across eight resources. No checks were skipped. This lifecycle rule does not expire completed reports. EventBridge still needs a rule and target to notify an operator.

Three recommendations remain open in this design:

- CKV_AWS_145: SSE-S3 is configured. Switching to SSE-KMS requires a key access design and a review of writer permissions.
- CKV_AWS_18: define a separate protected destination and retention policy for access logs before deployment.
- CKV_AWS_144: decide on a secondary region, recovery objectives and data residency constraints before configuring replication.

These are static scan results. No live AWS environment was tested.

## Local Kubernetes deployment

Use Docker Desktop in Linux mode, kubectl and [Kind](https://kind.sigs.k8s.io/). The following PowerShell example uses Kind v0.30.0. Set $kind to the path of your executable. Keep the generated kubeconfig outside the repository because it contains cluster credentials.

```powershell
$kind = "$env:LOCALAPPDATA\insurance-kind\kind.exe"
$cfg = "$env:LOCALAPPDATA\insurance-kind\config"
# Only for a new cluster
& $kind create cluster --name insurance --kubeconfig $cfg --wait 120s
kubectl --kubeconfig $cfg apply -f k8s/api.yaml
kubectl --kubeconfig $cfg -n insurance rollout status deployment/insurance-api
kubectl --kubeconfig $cfg -n insurance get pods,svc
kubectl --kubeconfig $cfg -n insurance port-forward service/insurance-api 9091:80
```

Open http://127.0.0.1:9091/health while forwarding is active. Ctrl+C ends forwarding. The two replicas share one local node, so they cannot survive loss of that node. The ClusterIP service stays internal. The namespace enforces the restricted Pod Security profile. The pods run as UID 10001 with a read-only root filesystem, no Linux capabilities and no mounted API token.

[The manifest](k8s/api.yaml) pins the GHCR digest from release 66af178. Update it deliberately after verifying a new release. Pinning alone does not enforce signature verification at admission. To remove the entire disposable cluster, run `& $kind delete cluster --name insurance --kubeconfig $cfg`.

## Kyverno admission tests

The insurance namespace already uses Kubernetes Restricted Pod Security for non-root execution and privilege restrictions. The [Kyverno policy](k8s/kyverno.yaml) additionally requires application containers to use a read-only root filesystem, a SHA-256 image reference and CPU and memory limits. The digest pattern checks the reference format only. It does not verify Cosign signatures.

For a fresh Kind cluster, deploy k8s/api.yaml first. Run these commands from the repository root in PowerShell. Install the controllers once per cluster.

```powershell
$cfg = "$env:LOCALAPPDATA\insurance-kind\config"
kubectl --kubeconfig="$cfg" --context kind-insurance apply --server-side -f https://github.com/kyverno/kyverno/releases/download/v1.16.2/install.yaml
kubectl --kubeconfig="$cfg" --context kind-insurance -n kyverno rollout status deployment/kyverno-admission-controller
kubectl --kubeconfig="$cfg" --context kind-insurance apply -f k8s/kyverno.yaml
kubectl --kubeconfig="$cfg" --context kind-insurance -n insurance wait --for=condition=Ready policy.kyverno.io/insurance-container-guard --timeout=90s
.\k8s\test-policy.ps1
```

The test submits four server-side dry runs using the live Deployment template. It expects one acceptance and three denials (writable root, unpinned image, missing memory limit). Each denial must name the expected policy and rule. No test Pod is persisted. These tests run locally, outside GitHub Actions.

## Runtime detection with Falco

After deploying the API on Kind, run `.\runtime\test.ps1` from the repository root in PowerShell. The test starts a temporary network-isolated Falco 0.41.3 container with BPF, PERFMON and SYS_RESOURCE capabilities. The modern eBPF probe observes Linux kernel events across the Docker VM. Use only on a dedicated local test environment.

The script runs a harmless marked echo command through sh in the API deployment. The rule matches shell execution by UID 10001 with the demo marker. Expect a Warning named Insurance shell demo and a JSON Lines file in the Windows temporary directory. The script removes the sensor after testing. This is a targeted demonstration, not continuous monitoring. Kubernetes pod and namespace metadata were unavailable in the local event. The rule alone cannot identify a specific deployment.

## External audit archive

[Archive GitHub Actions reports in local MinIO](archive/README.md) and verify their SHA-256 checksums after transfer.
