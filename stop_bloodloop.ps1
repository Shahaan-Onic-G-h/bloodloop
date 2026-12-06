$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectDir
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker CLI was not found.'
}
docker compose stop mysql
if ($LASTEXITCODE -ne 0) { throw 'Could not stop the BLOODLOOP MySQL service.' }
Write-Host 'BLOODLOOP MySQL stopped. Its persistent data volume was preserved.'
