# Fault-V 2.0 H2T: run one board job for target fv2-pynq-h2t-k4_62 on the PYNQ-Z2 and bring the raw receipts back.
# Same steps as v2/verify/board/board_run.ps1 (G8, unchanged), with three differences:
#   - only the 8 files listed in manifest.json are copied (a PC dry-run leaves dryrun_* files in the bundle dir);
#   - the board directory is /home/<user>/fv2_h2t/<tag>;
#   - receipts go to v2/evidence/h2t_board/board/<tag>/ (not to the pinned v2/evidence/g8/).
# Run by the HUMAN (it asks for the board's SSH and sudo passwords interactively; nothing is stored).
#   powershell -ExecutionPolicy Bypass -File v2\verify\h2t\board_run_h2t.ps1 -Bundle <bundle dir> [-HostAddr 192.168.2.99]
#              [-User xilinx] [-HostArgs "--repeat=1000 --max-seconds=1800"] [-Key <private key>]
# Loading the overlay REPLACES the PL design currently on the board.
param([Parameter(Mandatory)][string]$Bundle, [string]$HostAddr = '192.168.2.99', [string]$User = 'xilinx',
      [string]$HostArgs = '', [string]$Key = '')
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$v2 = Resolve-Path (Join-Path $here '..\..')
$py = Resolve-Path (Join-Path $v2 '..\..\venv\Scripts\python.exe')
$verify = Join-Path $v2 'verify\board\verify_receipts.py'
$kh = Resolve-Path (Join-Path $v2 '..\history\17_extension_c_streaming\known_hosts')
$ssh = @('-o', "UserKnownHostsFile=$kh", '-o', 'StrictHostKeyChecking=yes', '-o', 'ServerAliveInterval=30')
$tty = @('-t')
if ($Key) { $ssh += @('-i', $Key, '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes'); $tty = @() }
function Assert-Ok($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (exit $LASTEXITCODE)" } }
$man = Get-Content (Join-Path $Bundle 'manifest.json') -Raw | ConvertFrom-Json
$tag = $man.tag
$map = @{bit='fv2.bit'; hwh='fv2.hwh'; imem='imem.hex'; dmem='dmem.hex'; scratch='scratch.hex'; stream='stream.bin'; job='job.json'; host='fv2_host.py'}
$files = @((Join-Path $Bundle 'manifest.json'))
foreach ($k in $map.Keys) {
    $f = Join-Path $Bundle $map[$k]
    $h = (Get-FileHash -Algorithm SHA256 $f).Hash.ToLower()
    if ($h -ne $man.sha256.$k) { throw "bundle file $($map[$k]) does not match manifest.json" }
    $files += $f
}
Write-Host "bundle $tag OK; fv2.bit sha256 $($man.sha256.bit)"
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$remote = "/home/$User/fv2_h2t/$tag"
$rec = "receipts_$stamp.jsonl"
Write-Host "[1/4] copy bundle $tag -> $remote (you will be asked for the SSH password)"
ssh @ssh "$User@$HostAddr" "mkdir -p $remote"; Assert-Ok 'ssh mkdir'
scp @ssh @files "${User}@${HostAddr}:$remote/"; Assert-Ok 'scp bundle'
Write-Host "[2/4] run on the board (SSH password, then the sudo password). This replaces the loaded PL overlay."
$ev = Join-Path $v2 "evidence\h2t_board\board\$tag"
New-Item -ItemType Directory -Force $ev | Out-Null
ssh @tty @ssh "$User@$HostAddr" "cd $remote && sudo python3 fv2_host.py job.json $rec $HostArgs 2>&1 | tee host_$stamp.log; exit `${PIPESTATUS[0]}"
$hostExit = $LASTEXITCODE
Write-Host "[3/4] fetch receipts (fv2_host.py exit $hostExit)"
scp @ssh "${User}@${HostAddr}:$remote/$rec" $ev; Assert-Ok 'scp receipts'
scp @ssh "${User}@${HostAddr}:$remote/host_$stamp.log" $ev; Assert-Ok 'scp host log'
if ($hostExit -ne 0) { Write-Warning "fv2_host.py exited $hostExit; the receipts are verified anyway" }
Copy-Item (Join-Path $Bundle 'manifest.json') (Join-Path $ev "manifest_$stamp.json")
Write-Host "[4/4] verify on this PC with the independent oracle"
& $py $verify $Bundle (Join-Path $ev $rec) (Join-Path $ev "summary_$stamp.json")
