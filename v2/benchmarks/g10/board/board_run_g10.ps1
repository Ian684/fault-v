# Copy a verified bundle, run it in the owner's board session, and fetch receipts.
param(
    [Parameter(Mandatory)][string]$Bundle,
    [Parameter(Mandatory)][string]$OutDir,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9.-]*$')][string]$HostAddr = '192.168.2.99',
    [ValidatePattern('^[a-z_][a-z0-9_-]*$')][string]$User = 'xilinx'
)
$ErrorActionPreference = 'Stop'
$repo = Resolve-Path (Join-Path $PSScriptRoot '..\..\..\..')
$kh = Resolve-Path (Join-Path $repo 'history\17_extension_c_streaming\known_hosts')
$sshOpts = @('-o', "UserKnownHostsFile=$kh", '-o', 'StrictHostKeyChecking=yes', '-o', 'UpdateHostKeys=no',
             '-o', 'BatchMode=no', '-o', 'ServerAliveInterval=30')

function Assert-Ok($operation) {
    if ($LASTEXITCODE -ne 0) { throw "$operation failed (exit $LASTEXITCODE)" }
}

$manifest = Join-Path $Bundle 'manifest.json'
$man = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
if ($man.tag -notmatch '^(B10|B7|B6)_[A-Za-z0-9_]+_primary$') { throw 'Invalid G10 bundle tag' }
$required = @('fv2.bit', 'fv2.hwh', 'imem.hex', 'dmem.hex', 'scratch.hex',
              'stream.bin', 'fv2_host_g10.py', 'job.json')
foreach ($name in $required) {
    if ($null -eq $man.sha256.PSObject.Properties[$name]) { throw "Missing file hash for $name" }
}
$files = @($manifest)
foreach ($entry in $man.sha256.PSObject.Properties) {
    if ($entry.Name -notin $required -and $entry.Name -notmatch '^seg[0-9]+_(imem|dmem|scratch)\.hex$') {
        throw "Invalid bundle filename $($entry.Name)"
    }
    $path = Join-Path $Bundle $entry.Name
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "File hash mismatch for $($entry.Name)"
    }
    $files += $path
}
if (Test-Path -LiteralPath $OutDir) { throw "Output directory already exists: $OutDir" }
$local = New-Item -ItemType Directory -Path $OutDir
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssfffZ')
$target = "$User@$HostAddr"
$remote = "/home/$User/fv2_g10/$($man.tag)/$stamp"

Write-Host '[1/3] Copy bundle to the board. SSH may ask for your password.'
ssh @sshOpts $target "mkdir -p $remote"
Assert-Ok 'ssh mkdir'
scp @sshOpts @files "${target}:$remote/"
Assert-Ok 'scp bundle'

Write-Host '[2/3] Run on the board. sudo may ask for your password. This replaces the PL overlay.'
ssh -t @sshOpts $target "cd $remote && sudo python3 fv2_host_g10.py job.json receipts.jsonl"
$hostExit = $LASTEXITCODE

Write-Host "[3/3] Fetch receipts (board exit $hostExit)."
scp @sshOpts "${target}:$remote/receipts.jsonl" $local.FullName
Assert-Ok 'scp receipts'
Copy-Item -LiteralPath $manifest -Destination $local.FullName
Write-Host "Receipts: $($local.FullName)\receipts.jsonl"
exit $hostExit
