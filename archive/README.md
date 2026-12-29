# External evidence archive

From the repository root on Windows with Python, Docker Desktop and GitHub CLI, run

```powershell
gh auth login --hostname github.com --web
.\archive\sync.ps1
.\archive\sync.ps1 -Watch
```

The first sync copies available matching artifacts including failed runs. Watch repeats every 15 minutes while the terminal stays open. Stop with Ctrl+C. Restart it after reboot. An expired GitHub artifact cannot be recovered unless already copied. Run before the GitHub retention period ends.

The PC initiates downloads with GitHub CLI (Actions read access). GitHub runners never need a route to the PC. The script keeps original ZIP files under github/owner/repository/commit/run-id/artifact-id/ and skips container image exports. It checks GitHub SHA-256 digests when supplied, reads objects back and stores .sha256 files. Repeat runs check existing data and fail on mismatches. A missing upstream digest limits verification to the local copy.

Open [MinIO](http://127.0.0.1:19001) and select insurance-audit. Find the generated credentials in %LOCALAPPDATA%\insurance-archive\minio.env. Keep this file private. Download a ZIP and its checksum and compare Get-FileHash -Algorithm SHA256 with the sidecar before use.

For an offline source test use .\archive\sync.ps1 -File .\README.md after setup. These objects live under local/ separately from CI evidence.

This single-user lab uses a digest-pinned community pgsty/minio image (RELEASE.2026-08-04T00-00-00Z), localhost HTTP and local admin credentials accessible to Docker administrators. Versioning and the insurance-archive_evidence volume preserve data across container recreation. Avoid deleting the volume. This is separate from GitHub but remains on one PC. It provides neither immutable retention nor disaster recovery. Production requires independent backups, restricted writer credentials and an enforced retention policy.
