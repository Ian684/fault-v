param([switch]$Live,[string]$BoardHost='192.168.2.99',[string]$Repo=(Join-Path $PSScriptRoot '..\..'))
$ErrorActionPreference='Stop'
$argsList=@('--repo',$Repo,'--host',$BoardHost)
if($Live){$argsList+='--live'}
python (Join-Path $PSScriptRoot 'demo.py') @argsList
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
