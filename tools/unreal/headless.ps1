# Run Unreal without a window.
#   tools\unreal\headless.ps1 -Python tools\unreal\materials.py
#   tools\unreal\headless.ps1 -Commandlet LLImport -Arguments '-Textures=Art\textures'
param([string]$Python, [string]$Commandlet, [string[]]$Arguments = @(), [string]$Log = 'headless', [double]$Need = 3.5, [switch]$NoRender)
. "$PSScriptRoot\env.ps1"
$logFile = Join-Path $LL_CACHE "$Log.log"
$run = @("$LL_ENGINE\Engine\Binaries\Win64\UnrealEditor-Cmd.exe", $LL_PROJECT)
if ($Python) { $run += '-run=pythonscript', "-script=$((Resolve-Path $Python).Path.Replace('\', '/'))" } else { $run += "-run=$Commandlet" }
$run += $Arguments
# Each shader worker needs a few hundred MB, so only use as many as this PC can spare.
$jobs = if ($env:LL_SHADER_JOBS) { [int]$env:LL_SHADER_JOBS } else { 6 }
$idle = [math]::Max(0, [Environment]::ProcessorCount - $jobs)
$run += "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=$idle,[DevOptions.Shaders]:ShaderCompilerCoreCountThreshold=999"
$run += '-unattended', '-nosplash', '-nosound', '-nop4', "-abslog=$logFile"
$run += if ($NoRender) { '-nullrhi' } else { '-AllowCommandletRendering' }
if ($Python -match 'people\.py$') { Clear-StalePeople }
$sw = [Diagnostics.Stopwatch]::StartNew()
Invoke-Slot $Need $run | Select-String -Pattern '^slot:' | ForEach-Object { $_.Line }
$code = $LASTEXITCODE
Select-String -Path $logFile -Pattern 'LL |LogPython|Error:|Fatal|Ensure' | Where-Object { $_.Line -notmatch 'Python enabled via|LogInit: Display' } | Select-Object -Last 45 | ForEach-Object { $_.Line -replace '^\[[^\]]*\]\[[^\]]*\]', '' }
"exit $code after $([math]::Round($sw.Elapsed.TotalSeconds))s (log: $logFile)"
exit $code
