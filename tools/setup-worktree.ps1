$ErrorActionPreference = 'Stop'
if (-not $env:ORCA_ROOT_PATH -or -not $env:ORCA_WORKTREE_PATH) { throw 'Orca workspace paths are missing.' }
$chatSourcePath = [IO.Path]::GetFullPath($env:ORCA_ROOT_PATH)
$chatTargetPath = [IO.Path]::GetFullPath($env:ORCA_WORKTREE_PATH)
if ($chatSourcePath -eq $chatTargetPath) { return }
$chatEnvSource = Join-Path $chatSourcePath '.env'
$chatEnvTarget = Join-Path $chatTargetPath '.env'
if ((Test-Path -LiteralPath $chatEnvSource) -and -not (Test-Path -LiteralPath $chatEnvTarget)) {
    Copy-Item -LiteralPath $chatEnvSource -Destination $chatEnvTarget
}
# Each checkout keeps an independent database, encryption key, and Python env.
Write-Output 'Workspace ready. Run .\start.ps1 to install and start Qingliao.'
