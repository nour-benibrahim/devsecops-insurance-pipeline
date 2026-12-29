"""Copy audit evidence to local MinIO without exposing it to GitHub runners."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import zipfile

from minio import Minio
from minio.commonconfig import ENABLED
from minio.versioningconfig import VersioningConfig
from minio.error import S3Error

BUCKET = "insurance-audit"
REPO = "nour-benibrahim/devsecops-insurance-pipeline"
BASE = f"repos/{REPO}/actions/artifacts"
HOME = Path(os.environ["LOCALAPPDATA"]) / "insurance-archive"


def connect():
    settings = dict(line.split("=", 1) for line in (HOME / "minio.env").read_text().splitlines())
    client = Minio("127.0.0.1:19000", settings["MINIO_ROOT_USER"],
                   settings["MINIO_ROOT_PASSWORD"], secure=False)
    if not client.bucket_exists(BUCKET):
        client.make_bucket(BUCKET)
    if client.get_bucket_versioning(BUCKET).status != ENABLED:
        client.set_bucket_versioning(BUCKET, VersioningConfig(ENABLED))
    return client


def read(client, key):
    try:
        response = client.get_object(BUCKET, key)
    except S3Error as err:
        if err.code == "NoSuchKey":
            return None
        raise
    try:
        return response.read()
    finally:
        response.close()
        response.release_conn()


def save(client, key, data):
    previous = read(client, key)
    if previous is None:
        client.put_object(BUCKET, key, io.BytesIO(data), len(data))
        previous = read(client, key)
    if previous != data:
        raise ValueError(f"Stored content mismatch for {key}")


def archive(client, key, fetch, expected=None):
    sidecar = key + ".sha256"
    checksum = read(client, sidecar)
    data = read(client, key) if checksum else None
    if data is None:
        data = fetch()
    digest = hashlib.sha256(data).hexdigest()
    if expected and expected != "sha256:" + digest:
        raise ValueError(f"GitHub digest mismatch for {key}")
    if key.endswith(".zip") and not zipfile.is_zipfile(io.BytesIO(data)):
        raise ValueError("Invalid artifact ZIP")
    line = f"{digest}  {key.split('/')[-1]}\n".encode()
    if checksum is not None and checksum != line:
        raise ValueError(f"Checksum mismatch for {key}")
    save(client, key, data)
    save(client, sidecar, line)
    print("Verified", key, digest, flush=True)


def github(client):
    gh = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"

    def api(path):
        return subprocess.check_output([gh, "api", "--hostname", "github.com", path], timeout=120)

    page = 1
    while True:
        items = json.loads(api(f"{BASE}?per_page=100&page={page}"))["artifacts"]
        for item in items:
            name = item["name"]
            if item["expired"] or not re.fullmatch(
                r"(static|gitleaks|trivy|inventory|decision|dashboard|signature|checkov)-[a-f0-9]+-\d+", name
            ):
                continue
            run = item["workflow_run"]
            key = f"github/{REPO}/{run['head_sha']}/{run['id']}/{item['id']}/{name}.zip"
            archive(client, key, lambda i=item["id"]: api(f"{BASE}/{i}/zip"), item.get("digest"))
        if len(items) < 100:
            break
        page += 1
    print("Sync complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--file", type=Path)
    mode.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    while True:
        try:
            store = connect()
            if args.file:
                payload = args.file.read_bytes()
                key = f"local/{hashlib.sha256(payload).hexdigest()}/{args.file.name}"
                archive(store, key, lambda: payload)
            else:
                github(store)
        except Exception as error:
            if not args.watch:
                raise
            print("Sync failed, retrying in 15 minutes", type(error).__name__, flush=True)
        if not args.watch:
            break
        time.sleep(900)
