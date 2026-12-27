# Run the game without a window and take pictures.
#   tools\unreal\play.ps1 -Shots shots.json -Out folder [-Quality 1]
#   tools\unreal\play.ps1 -Robot 'preschool' -Out folder [-Packaged]   (-Packaged runs the game from package.ps1, which needs far less memory)
param([string]$Shots, [string]$Robot, [string]$Out = "$PSScriptRoot\..\..\..\_ll-cache\shots", [int]$Quality = 2, [int]$W = 1920, [int]$H = 1080, [string]$Log = 'play', [double]$Need = 4.5, [int]$Minutes = 25, [string[]]$More = @(), [switch]$Packaged)
. "$PSScriptRoot\env.ps1"
$logFile = Join-Path $LL_CACHE "$Log.log"
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$jobs = if ($env:LL_SHADER_JOBS) { [int]$env:LL_SHADER_JOBS } else { 5 }
$idle = [math]::Max(0, [Environment]::ProcessorCount - $jobs)
if ($Packaged) {
	$bin = Join-Path (Split-Path $LL_ROOT) '_ll-package\Windows\LifelongLoop\Binaries\Win64'
	$run = @((Get-ChildItem $bin -Filter 'LifelongLoop*.exe' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName)
} else {
	$run = @("$LL_ENGINE\Engine\Binaries\Win64\UnrealEditor.exe", (New-Twin '_ll-play'), '-game', "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=$idle,[DevOptions.Shaders]:ShaderCompilerCoreCountThreshold=999")
}
$run += '-RenderOffscreen', "-ResX=$W", "-ResY=$H", '-ForceRes', '-windowed', '-unattended', '-nosplash', '-nop4', '-LLNoSave', "-LLQuality=$Quality", "-LLOut=$Out", "-abslog=$logFile"
if ($Shots) { $run += "-LLShots=$((Resolve-Path $Shots).Path)", '-nosound' }
if ($Robot) { $run += "-LLRobot=$Robot", '-nosound' }
$run += $More
$sw = [Diagnostics.Stopwatch]::StartNew()
Invoke-Slot $Need $run $Minutes | Select-String -Pattern '^slot:' | ForEach-Object { $_.Line }
$code = $LASTEXITCODE
Select-String -Path $logFile -Pattern 'LogLL|Error:|Fatal|Ensure' | Where-Object { $_.Line -notmatch 'LogInit: Display|GPUSimulation' } | Select-Object -Last 60 | ForEach-Object { $_.Line -replace '^\[[^\]]*\]\[[^\]]*\]', '' }
"exit $code after $([math]::Round($sw.Elapsed.TotalSeconds))s (log: $logFile)"
exit $code
