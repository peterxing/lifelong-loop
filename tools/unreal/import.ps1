# Import in the background while you keep compiling.
#
#   tools\unreal\import.ps1 -Arguments '-City=...' [-Python script.py] [-Log name] [-Need GB]
param([string[]]$Arguments = @(), [string]$Python, [string]$Log = 'import', [double]$Need = 3.2)
. "$PSScriptRoot\env.ps1"
$project = New-Twin '_ll-import'
$logFile = Join-Path $LL_CACHE "$Log.log"
$run = @("$LL_ENGINE\Engine\Binaries\Win64\UnrealEditor-Cmd.exe", $project)
if ($Python) { $run += '-run=pythonscript', "-script=$((Resolve-Path $Python).Path.Replace('\', '/'))" } else { $run += '-run=LLImport' }
$run += $Arguments
$run += '-unattended', '-nosplash', '-nosound', '-nop4', '-nullrhi', "-abslog=$logFile"
if ($Python -match 'people\.py$') { Clear-StalePeople }
$sw = [Diagnostics.Stopwatch]::StartNew()
Invoke-Slot $Need $run | Select-String -Pattern '^slot:' | ForEach-Object { $_.Line }
$code = $LASTEXITCODE
Select-String -Path $logFile -Pattern 'LL (imp|mat|per|peo|aud|lev)|Traceback|Fatal|Critical' | Select-Object -Last 25 | ForEach-Object { $_.Line -replace '^\[[^\]]*\]\[[^\]]*\]', '' }
"exit $code after $([math]::Round($sw.Elapsed.TotalSeconds))s (log: $logFile)"
