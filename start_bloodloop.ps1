$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectDir

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker CLI was not found. Install/start Docker Desktop, then run this script again.'
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    throw 'Docker is installed but unavailable. Start Docker Desktop and wait for its engine.'
}
if (-not (Test-Path '.env')) {
    Copy-Item '.env.example' '.env'
    Write-Host 'Created .env from .env.example.'
}
if (Select-String -Path '.env' -Pattern '^(DJANGO_SECRET_KEY|DB_PASSWORD|MYSQL_ROOT_PASSWORD)=replace-' -Quiet) {
    throw 'Edit .env and replace DJANGO_SECRET_KEY, DB_PASSWORD, and MYSQL_ROOT_PASSWORD before starting BLOODLOOP. See README.md.'
}
$dbPortLine = Get-Content '.env' | Where-Object { $_ -match '^DB_PORT=' } | Select-Object -First 1
$dbPort = if ($dbPortLine) { [int]($dbPortLine -replace '^DB_PORT=', '') } else { 3306 }
$portOwner = Get-NetTCPConnection -LocalPort $dbPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
$mysqlContainerId = (docker compose ps -q mysql | Select-Object -First 1)
$composeOwnsPort = $false
if ($mysqlContainerId) {
    $publishedPort = docker port $mysqlContainerId 3306/tcp 2>$null
    $composeOwnsPort = ($publishedPort | Where-Object { $_ -match ":$dbPort$" }).Count -gt 0
}
if ($portOwner -and -not $composeOwnsPort) {
    $owner = Get-Process -Id $portOwner.OwningProcess -ErrorAction SilentlyContinue
    $ownerName = if ($owner) { $owner.ProcessName } else { "PID $($portOwner.OwningProcess)" }
    throw "Host port $dbPort is already in use by $ownerName. Stop that service or change the BLOODLOOP port in .env and docker-compose.yml."
}

docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose configuration validation failed.' }
docker compose up -d mysql
if ($LASTEXITCODE -ne 0) { throw 'Could not start the MySQL service.' }

$containerId = (docker compose ps -q mysql | Select-Object -First 1).Trim()
if (-not $containerId) { throw 'Compose did not return the MySQL container ID.' }
$deadline = (Get-Date).AddMinutes(3)
do {
    $health = docker inspect --format '{{.State.Health.Status}}' $containerId
    if ($health -eq 'healthy') { break }
    if ($health -eq 'unhealthy') { throw 'MySQL reported an unhealthy status. Inspect with: docker compose logs mysql' }
    if ((Get-Date) -ge $deadline) { throw 'Timed out waiting for MySQL health. Inspect with: docker compose logs mysql' }
    Start-Sleep -Seconds 3
} while ($true)
Write-Host 'MySQL container is healthy.'

# Verify root authentication; Django's database check below verifies the app account.
docker exec $containerId sh -c 'mysqladmin ping -h 127.0.0.1 -uroot -p"$MYSQL_ROOT_PASSWORD" --silent'
if ($LASTEXITCODE -ne 0) { throw 'MySQL root authentication failed.' }

$python = 'python'
foreach ($venv in @('.venv', 'venv')) {
    $candidate = Join-Path $projectDir "$venv\Scripts\python.exe"
    if (Test-Path $candidate) {
        $python = $candidate
        Write-Host "Using existing virtual environment: $venv"
        break
    }
}
& $python -c "import django, dotenv, pymysql; print('Python dependencies are available.')"
if ($LASTEXITCODE -ne 0) { throw 'Python dependencies are missing. Install them with: python -m pip install -r requirements.txt' }
& $python manage.py check --database default
if ($LASTEXITCODE -ne 0) { throw 'Django database connectivity/system check failed.' }

# Existing Phase 1 installs used Django's built-in auth.User. Apply the custom
# user table's initial migration under the old setting first so migration
# history stays consistent, then normal migrations import the existing admin.
$legacyAuthState = & $python manage.py shell -c "from django.db import connection; tables=set(connection.introspection.table_names()); print('bridge' if 'auth_user' in tables and 'users' not in tables else 'ready')"
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the existing database user schema.' }
if ($legacyAuthState -contains 'bridge') {
    Write-Host 'Bridging the existing Django administrator to BLOODLOOP roles.'
    & $python manage.py migrate accounts 0001 --settings=config.legacy_auth_settings --noinput --skip-checks
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the BLOODLOOP user table for the existing database.' }
}
& $python manage.py migrate
if ($LASTEXITCODE -ne 0) { throw 'Django migrations failed.' }

Write-Host 'Starting BLOODLOOP at http://127.0.0.1:8000/ (Ctrl+C to stop).'
& $python manage.py runserver 127.0.0.1:8000
exit $LASTEXITCODE
