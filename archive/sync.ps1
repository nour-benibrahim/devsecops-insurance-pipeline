param([switch]$Watch, [string]$File, [switch]$StartOnly)
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:LOCALAPPDATA "insurance-archive"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$envFile = Join-Path $dir "minio.env"
if (!(Test-Path $envFile)) {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $password = [Convert]::ToBase64String($bytes)
    Set-Content -LiteralPath $envFile -Encoding ascii -Value @("MINIO_ROOT_USER=auditadmin","MINIO_ROOT_PASSWORD=$password")
}
$python = Join-Path $dir "venv\Scripts\python.exe"
if (!(Test-Path $python)) {
    python -m venv "$dir\venv"
    if ($LASTEXITCODE) { throw "venv failed" }
}
& $python -m pip install --disable-pip-version-check -q minio==7.2.18
if ($LASTEXITCODE) { throw "SDK setup failed" }
docker compose --project-name insurance-archive --env-file "$envFile" -f "$PSScriptRoot\compose.yaml" up -d
if ($LASTEXITCODE) { throw "MinIO startup failed" }
for ($i=0; $i -lt 45; $i++) {
    try {
        Invoke-RestMethod "http://127.0.0.1:19000/minio/health/ready" -TimeoutSec 2 | Out-Null
        break
    } catch { Start-Sleep -Seconds 1 }
}
if ($i -eq 45) { throw "MinIO unavailable" }
if ($StartOnly) { return }
$options = @()
if ($File) { $options += @("--file",$File) }
if ($Watch) { $options += "--watch" }
& $python "$PSScriptRoot\archive.py" @options
if ($LASTEXITCODE) { throw "Evidence archive failed" }
