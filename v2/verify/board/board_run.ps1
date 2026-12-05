# Fault-V 2.0 G8: run one board job on the authorized PYNQ-Z2 and bring the raw receipts back.
# Run by the HUMAN (it asks for the board's SSH and sudo passwords interactively; nothing is stored).
#   powershell -ExecutionPolicy Bypass -File board_run.ps1 -Bundle <bundle dir> [-HostAddr 192.168.2.99]
#              [-User xilinx] [-HostArgs "--repeat=3 --max-seconds=1800"] [-Key <private key>]
# With -Key the run is non-interactive (key login, BatchMode); the board must then allow `sudo python3` without a
# password. Every ssh/scp exit code is checked; the board's console output is saved next to the receipts.
# Steps: check the bundle files against manifest.json -> copy the bundle to /home/<user>/fv2_g8/<tag> ->
# run fv2_host.py there as root (it loads the overlay, which REPLACES the current PL design) -> copy the receipts
# back to v2/evidence/g8/board/<tag>/ -> verify them on this PC (verify_receipts.py, independent oracle).
# The SSH host key is checked against the project's recorded key (history/17_extension_c_streaming/known_hosts).
param([Parameter(Mandatory)][string]$Bundle, [string]$HostAddr = '192.168.2.99', [string]$User = 'xilinx',
      [string]$HostArgs = '', [string]$Key = '')
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$v2 = Resolve-Path (Join-Path $here '..\..')
$py = Resolve-Path (Join-Path $v2 '..\..\venv\Scripts\python.exe')
$kh = Resolve-Path (Join-Path $v2 '..\history\17_extension_c_streaming\known_hosts')
$ssh = @('-o', "UserKnownHostsFile=$kh", '-o', 'StrictHostKeyChecking=yes', '-o', 'ServerAliveInterval=30')
$tty = @('-t')
if ($Key) { $ssh += @('-i', $Key, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes'); $tty = @() }
function Assert-Ok($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (exit $LASTEXITCODE)" } }
$man = Get-Content (Join-Path $Bundle 'manifest.json') -Raw | ConvertFrom-Json
$tag = $man.tag
$map = @{bit='fv2.bit'; hwh='fv2.hwh'; imem='imem.hex'; dmem='dmem.hex'; scratch='scratch.hex'; stream='stream.bin'; job='job.json'; host='fv2_host.py'}
foreach ($k in $map.Keys) {
    $h = (Get-FileHash -Algorithm SHA256 (Join-Path $Bundle $map[$k])).Hash.ToLower()
    if ($h -ne $man.sha256.$k) { throw "bundle file $($map[$k]) does not match manifest.json" }
}
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$remote = "/home/$User/fv2_g8/$tag"
$rec = "receipts_$stamp.jsonl"
Write-Host "[1/4] copy bundle $tag -> $remote (you will be asked for the SSH password)"
ssh @ssh "$User@$HostAddr" "mkdir -p $remote"; Assert-Ok 'ssh mkdir'
scp @ssh (Join-Path $Bundle '*') "${User}@${HostAddr}:$remote/"; Assert-Ok 'scp bundle'
Write-Host "[2/4] run on the board (SSH password, then the sudo password). This replaces the loaded PL overlay."
$ev = Join-Path $v2 "evidence\g8\board\$tag"
New-Item -ItemType Directory -Force $ev | Out-Null
ssh @tty @ssh "$User@$HostAddr" "cd $remote && sudo python3 fv2_host.py job.json $rec $HostArgs 2>&1 | tee host_$stamp.log; exit `${PIPESTATUS[0]}"
$hostExit = $LASTEXITCODE
Write-Host "[3/4] fetch receipts (fv2_host.py exit $hostExit)"
scp @ssh "${User}@${HostAddr}:$remote/$rec" $ev; Assert-Ok 'scp receipts'
scp @ssh "${User}@${HostAddr}:$remote/host_$stamp.log" $ev; Assert-Ok 'scp host log'
if ($hostExit -ne 0) { Write-Warning "fv2_host.py exited $hostExit; the receipts are verified anyway" }
Copy-Item (Join-Path $Bundle 'manifest.json') (Join-Path $ev "manifest_$stamp.json")
Write-Host "[4/4] verify on this PC with the independent oracle"
& $py (Join-Path $here 'verify_receipts.py') $Bundle (Join-Path $ev $rec) (Join-Path $ev "summary_$stamp.json")
