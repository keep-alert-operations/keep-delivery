# Dot-sourced by local-identity.ps1 and local-runtime.ps1. A process record's Profile
# names the local stack profile it was started under: full (everything) or ui (what the
# UI needs). Records written before profiles existed have none and count as full.
# Callers pass records they already found owned; these functions read fields only.

function Get-RecordProfile($Record) {
    $value = if ($Record -and $Record.PSObject.Properties['Profile'] -and $Record.Profile) { [string]$Record.Profile } else { 'full' }
    return $value.ToLowerInvariant()
}

function Get-RunningProfile([object[]]$Records, [string]$Default) {
    # The running API's profile; without a running API, another owned process's; else $Default.
    $owned = @(@($Records) | Where-Object { $_ })
    $ordered = @($owned | Where-Object { $_.Role -eq 'Api' }) + @($owned | Where-Object { $_.Role -ne 'Api' })
    if ($ordered.Count) { return Get-RecordProfile $ordered[0] }
    return $Default
}

function Get-ProfileSummary([object[]]$Records) {
    $names = @(@($Records) | Where-Object { $_ } | ForEach-Object { Get-RecordProfile $_ } | Sort-Object -Unique)
    if (-not $names.Count) { return 'none running' }
    if ($names.Count -eq 1) { return $names[0] }
    return "mixed ($($names -join ', '))"
}

# The assistant's model key (REV-79). Processes inherit the launcher's environment, so
# the launchers take the key out of it and put it back only while the two processes that
# call the model start. It is never written to app-environment.json or a log.
$assistantKeyNames = @('KEEP_LOCAL_ASSISTANT_API_KEY', 'KEEP_ASSISTANT_API_KEY')
$assistantKeyRoles = @('Api', 'assistant_review')

function Hide-AssistantKey {
    # Removes both names from this process and returns their values for the functions below.
    $values = @{}
    foreach ($name in $assistantKeyNames) {
        $value = [Environment]::GetEnvironmentVariable($name, 'Process')
        if ($value) { $values[$name] = $value }
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
    return $values
}

function Invoke-WithAssistantKey([string]$Role, [hashtable]$Keys, [scriptblock]$Command) {
    # KEEP_LOCAL_ASSISTANT_API_KEY wins, like the other KEEP_LOCAL_ASSISTANT_* overrides.
    $key = @($assistantKeyNames | ForEach-Object { $Keys[$_] } | Where-Object { $_ })[0]
    if (-not $key -or $Role -notin $assistantKeyRoles) { return & $Command }
    $env:KEEP_ASSISTANT_API_KEY = $key
    try { return & $Command } finally { Remove-Item Env:KEEP_ASSISTANT_API_KEY -ErrorAction SilentlyContinue }
}

function Restore-AssistantKey([hashtable]$Keys) {
    # A launcher runs inside the caller's shell, which keeps its key for the next Start.
    if ($Keys) { foreach ($name in $Keys.Keys) { [Environment]::SetEnvironmentVariable($name, $Keys[$name], 'Process') } }
}
