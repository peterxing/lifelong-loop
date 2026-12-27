# Package the game for Windows.   tools\unreal\package.ps1 [-Config Shipping] [-Out folder] [-SkipCook]
param([ValidateSet('Shipping', 'Development')][string]$Config = 'Shipping', [string]$Out, [switch]$SkipCook, [double]$Need = 4.5)
. "$PSScriptRoot\env.ps1"
if (-not $Out) { $Out = Join-Path (Split-Path $LL_ROOT) '_ll-package' }
$jobs = if ($env:LL_SHADER_JOBS) { [int]$env:LL_SHADER_JOBS } else { 5 }
$idle = [math]::Max(0, [Environment]::ProcessorCount - $jobs)
$run = @("$LL_ENGINE\Engine\Build\BatchFiles\RunUAT.bat", 'BuildCookRun', "-project=$LL_PROJECT", '-noP4', '-platform=Win64', "-clientconfig=$Config", '-target=LifelongLoop', '-unattended', '-utf8output',
	'-build', '-stage', '-pak', '-iostore', '-compressed', '-prereqs', '-archive', "-archivedirectory=$Out", "-ubtargs=-MaxParallelActions=3 -NoUBA",
	"-AdditionalCookerOptions=-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=$idle,[DevOptions.Shaders]:ShaderCompilerCoreCountThreshold=999 -ini:Editor:[CookSettings]:MemoryMinFreeVirtual=2600,[CookSettings]:MemoryMinFreePhysical=1200")
# Cook only what has changed since last time; a cook that was stopped carries on from where it got to.
$run += if ($SkipCook) { '-skipcook' } else { '-cook', '-cookincremental' }
$sw = [Diagnostics.Stopwatch]::StartNew()
$log = Join-Path $LL_CACHE 'package.log'
Invoke-Slot $Need $run 0 3 *>&1 | Tee-Object -FilePath $log | Select-String -Pattern 'BUILD (SUCCESSFUL|FAILED)|ERROR:|Error:.*LL|AutomationTool exiting|Cooked packages|^slot:' | ForEach-Object { $_.Line }
"finished after $([math]::Round($sw.Elapsed.TotalMinutes, 1)) minutes (log: $log)"
$exe = Get-ChildItem $Out -Recurse -Filter 'LifelongLoop*.exe' -ErrorAction SilentlyContinue
$exe | ForEach-Object { "$($_.FullName) $([math]::Round($_.Length / 1MB)) MB" }
"total {0:N2} GB" -f ((Get-ChildItem $Out -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1GB)
