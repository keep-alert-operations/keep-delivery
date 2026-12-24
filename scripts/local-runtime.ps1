#Requires -Version 7
[CmdletBinding()]
param([ValidateSet('Start', 'Stop', 'Status')][string]$Action = 'Status', [switch]$Restart, [ValidateSet('Full', 'Ui')][string]$Profile = 'Full')
$ErrorActionPreference = 'Stop'
if ($Restart -and $Action -ne 'Start') { throw '-Restart is only valid with -Action Start.' }
if ($PSBoundParameters.ContainsKey('Profile') -and $Action -ne 'Start') { throw '-Profile is only valid with -Action Start.' }
$profileName = $Profile.ToLowerInvariant()
. (Join-Path $PSScriptRoot 'local-profile.ps1')
# The UI profile (-Profile Ui) runs the indexer and the assistant's review service, which
# need no Kafka: PostgreSQL reconciliation keeps search current for edits made in the UI.
$profileRoles = @{ full=@('source','indexer','correlation','assistant_review'); ui=@('indexer','assistant_review') }
$repository = Split-Path -Parent $PSScriptRoot
$state = Join-Path $repository '.local/runtime'
$python = Join-Path $repository '.venv/Scripts/python.exe'
$compose = Join-Path $repository 'deploy/local/compose.yaml'
$modules = @{ source='keep.processor.main'; correlation='keep.correlation.main'; indexer='keep.search.main'; assistant_review='keep.assistant.review' }
# Each worker serves /metrics on its own loopback port (REV-74), scraped by the stack's
# Prometheus. The API and ingestion ports are in local-identity.ps1.
$metrics = @{ source='59103'; indexer='59104'; correlation='59105'; assistant_review='59106' }
$recordFile = Join-Path $state 'workers.json'
$stackMarker = Join-Path $state 'compose-stack.json'
$env:KEEP_LOCAL_KAFKA_PORT = '19093'

function Checked([scriptblock]$Command) {
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Local runtime command failed (exit $LASTEXITCODE)." }
}
function Owned($record) {
    $process = Get-Process -Id $record.Id -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().Ticks -eq ([datetime]$record.StartTime).ToUniversalTime().Ticks) { return $process }
    return $null
}
function Worker-Id($record) {
    # Windows venv python.exe is a launcher; its child writes the heartbeat.
    for ($attempt=0; $attempt -lt 20; $attempt++) {
        $child = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($record.Id)" | Where-Object { $_.CommandLine -and $_.CommandLine.EndsWith("$($modules[$record.Role])") } | Select-Object -First 1
        if ($child) { return $child.ProcessId }
        Start-Sleep -Milliseconds 100
    }
    throw "Cannot identify the owned $($record.Role) worker child."
}
function Stop-Worker($record) {
    $process = Owned $record
    if ($process) {
        foreach ($child in @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($process.Id)")) { Stop-Process -Id $child.ProcessId -ErrorAction SilentlyContinue }
        Stop-Process -Id $process.Id -ErrorAction SilentlyContinue
    }
}
Push-Location -LiteralPath $repository
$assistantKeys = $null
try {
    New-Item -ItemType Directory -Path $state -Force | Out-Null
    $restartManaged = $Action -eq 'Start' -and ([bool]$Restart -or -not (Test-Path -LiteralPath $stackMarker))
    $records = if (Test-Path -LiteralPath $recordFile) { @(Get-Content -LiteralPath $recordFile -Raw | ConvertFrom-Json) } else { @() }
    if ($Action -eq 'Start' -and @($records | Where-Object { $_.Role -in @('assignment-cleanup','inactivity','maintenance','operators','live') -and (Owned $_) }).Count) { $restartManaged = $true }
    # A worker started under the other profile carries that profile's environment, so a
    # Start in another profile restarts the managed processes, like -Restart.
    if ($Action -eq 'Start' -and @($records | Where-Object { (Owned $_) -and (Get-RecordProfile $_) -ne $profileName }).Count) { $restartManaged = $true }
    if ($Action -eq 'Stop' -or ($Action -eq 'Start' -and $restartManaged)) {
        foreach ($record in $records) { Stop-Worker $record }
        $records = @()
    }
    if ($Action -eq 'Start' -and $profileName -eq 'ui') {
        # A worker the UI profile leaves out stops even without a switch.
        foreach ($record in @($records | Where-Object { $_.Role -notin $profileRoles.ui })) { Stop-Worker $record }
        $records = @($records | Where-Object { $_.Role -in $profileRoles.ui })
        # Local v2's private ingestion and proof processes need Kafka and Kong.
        if (Test-Path -LiteralPath (Join-Path $repository '.local/operators/credentials.json')) {
            Checked { & scripts/local-v2.ps1 -Action Stop }
        }
    }
    if ($Action -eq 'Stop') {
        if (Test-Path -LiteralPath (Join-Path $repository '.local/operators/credentials.json')) {
            Checked { & scripts/local-v2.ps1 -Action Stop }
        }
        Checked { & scripts/local-identity.ps1 -Action Stop }
        Checked { docker compose -p keep-local-stack -f $compose stop }
        Write-Host 'Keep processes and all local Compose services stopped; credentials and volumes preserved.'
        return
    }
    if ($Action -eq 'Status') {
        if (Test-Path -LiteralPath (Join-Path $repository '.local/operators/credentials.json')) {
            Checked { & scripts/local-v2.ps1 -Action Status }
        }
        Checked { & scripts/local-identity.ps1 -Action Status }
        foreach ($record in $records) {
            $healthPath = Join-Path $state "$($record.Role).health.json"
            $ready = if (Test-Path -LiteralPath $healthPath) { (Get-Content -LiteralPath $healthPath -Raw | ConvertFrom-Json).ready } else { $false }
            Write-Host "$($record.Role): running=$([bool](Owned $record)) last_turn_ready=$ready profile=$(Get-RecordProfile $record)"
        }
        # From the owned processes, not the stack marker, which only a successful Start writes.
        $identityFile = Join-Path $repository '.local/identity/processes.json'
        $identity = if (Test-Path -LiteralPath $identityFile) { @(Get-Content -LiteralPath $identityFile -Raw | ConvertFrom-Json) } else { @() }
        $running = @(@($records) + @($identity) | Where-Object { $_ -and (Owned $_) })
        Write-Host "Profile: $(Get-ProfileSummary $running)"
        return
    }
    Checked { & scripts/local-identity.ps1 -Action Start -Restart:$restartManaged -Profile $Profile }
    # Only now: local-identity.ps1 runs in this process and gives the key to the API.
    $assistantKeys = Hide-AssistantKey
    $values = Get-Content -LiteralPath '.local/identity/app-environment.json' -Raw | ConvertFrom-Json
    foreach ($item in $values.PSObject.Properties) { [Environment]::SetEnvironmentVariable($item.Name,[string]$item.Value,'Process') }
    if ($profileName -eq 'ui') {
        # No Kafka or Fluent Bit runs; the workers get neither address (app-environment.json is unchanged).
        Remove-Item Env:KEEP_KAFKA_BOOTSTRAP, Env:KEEP_LOG_SHIP_URL -ErrorAction SilentlyContinue
    }
    $env:KEEP_DATABASE_URL = $env:KEEP_LOCAL_WORKER_DATABASE_URL
    $env:KEEP_POOL_SIZE = '1'
    if ($profileName -eq 'full') { Checked { & $python scripts/local_runtime.py require-kafka-cutover } }
    Checked { & $python scripts/local_runtime.py migrate-search }
    if ($profileName -eq 'full') { Checked { & $python scripts/local_runtime.py probe } } else { Checked { & $python scripts/local_runtime.py probe --without-kafka } }
    Checked { & $python -m keep.search.local_bootstrap --evidence qualification/pytest-local-runtime-es.xml }
    $roles = $profileRoles[$profileName]
    $current = @()
    foreach ($role in $roles) {
        $existing = @($records | Where-Object { $_.Role -eq $role -and (Owned $_) })
        if ($existing.Count) {
            $existing[0] | Add-Member -NotePropertyName WorkerId -NotePropertyValue (Worker-Id $existing[0]) -Force
            $current += $existing[0]
            continue
        }
        $env:KEEP_WORKER_HEALTH_PATH = Join-Path $state "$role.health.json"
        $env:KEEP_METRICS_PORT = $metrics[$role]
        # The assistant's review service (REV-82) signs in with its own login, which reads the
        # chats of every tenant, and holds one connection more for its heartbeat.
        $review = $role -eq 'assistant_review'
        $env:KEEP_DATABASE_URL = if ($review) { $env:KEEP_LOCAL_ASSISTANT_REVIEW_DATABASE_URL } else { $env:KEEP_LOCAL_WORKER_DATABASE_URL }
        $env:KEEP_POOL_SIZE = if ($review) { '2' } else { '1' }
        $process = Invoke-WithAssistantKey $role $assistantKeys { Start-Process -FilePath $python -ArgumentList "-m $($modules[$role])" -WorkingDirectory $repository -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $state "$role.out.log") -RedirectStandardError (Join-Path $state "$role.err.log") }
        $record = [pscustomobject]@{ Role=$role; Id=$process.Id; StartTime=$process.StartTime.ToUniversalTime().ToString('o'); WorkerId=0; Profile=$profileName }
        $record.WorkerId = Worker-Id $record
        $current += $record
        $current | ConvertTo-Json -AsArray | Set-Content -LiteralPath $recordFile -Encoding utf8
    }
    $current | ConvertTo-Json -AsArray | Set-Content -LiteralPath $recordFile -Encoding utf8
    Remove-Item Env:KEEP_METRICS_PORT -ErrorAction SilentlyContinue
    $env:KEEP_DATABASE_URL = $env:KEEP_LOCAL_WORKER_DATABASE_URL
    $env:KEEP_POOL_SIZE = '1'
    Checked { & $python scripts/local_runtime.py wait-workers }
    if ($profileName -eq 'full' -and (Test-Path -LiteralPath (Join-Path $repository '.local/operators/verification.json'))) {
        Checked { & scripts/local-v2.ps1 -Action Start -Restart:$restartManaged }
    }
    @{ compose_project='keep-local-stack'; initialized_at=[datetime]::UtcNow.ToString('o'); postgres_port=55433; elasticsearch_port=59201 } | ConvertTo-Json | Set-Content -LiteralPath $stackMarker
    if ($profileName -eq 'ui') {
        Write-Host 'Local Keep UI profile is running: https://localhost:3443'
        Write-Host 'Stopped: Kafka, Kong, Grafana, Fluent Bit, Prometheus, the Ingestion API, the source and correlation workers and local v2. Sending alerts, correlation, operator changes, Grafana panels and logs/metrics do not work; Start without -Profile for the full stack.'
        return
    }
    Write-Host 'Core local Keep is running: https://localhost:3443'
    Write-Host 'Correlation and maintenance are always on; protected recovery remains gated; optional local v2 uses scripts/local-v2.ps1.'
} finally { Restore-AssistantKey $assistantKeys; Pop-Location }
