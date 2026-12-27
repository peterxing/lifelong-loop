# Compile the game's C++.   tools\unreal\compile.ps1 [-Target Game] [-Jobs 2]
param([ValidateSet('Editor', 'Game')][string]$Target = 'Editor', [string]$Config = 'Development', [int]$Jobs = 2)
. "$PSScriptRoot\env.ps1"
$name = if ($Target -eq 'Editor') { 'LifelongLoopEditor' } else { 'LifelongLoop' }
# -NoHotReloadFromIDE lets this run while another Unreal window is open.
# The compiler is small, so it needn't queue behind Blender and Unreal.
Invoke-Slot 1.2 @("$LL_ENGINE\Engine\Build\BatchFiles\Build.bat", $name, 'Win64', $Config, "-Project=$LL_PROJECT", "-MaxParallelActions=$Jobs", '-NoUBA', '-NoHotReloadFromIDE', '-WaitMutex') 0 4
exit $LASTEXITCODE
