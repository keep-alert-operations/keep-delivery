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
