# Watch memory while something heavy of ours runs, and stop it before it can hurt anything else.
#   tools\unreal\guard.ps1 -Name UnrealEditor -Match LifelongLoop -Least 1.5
param([string]$Name = 'UnrealEditor', [string]$Match = 'LifelongLoop', [double]$Least = 1.5, [int]$Minutes = 40)
$end = (Get-Date).AddMinutes($Minutes)
$low = 99
while ((Get-Date) -lt $end) {
	$free = (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory / 1MB
	if ($free -lt $low) { $low = $free }
	if ($free -lt $Least) {
		# Only ever our own project's processes, by id.
		Get-CimInstance Win32_Process -Filter "Name='$Name.exe'" | Where-Object { $_.CommandLine -match $Match } | ForEach-Object {
			"stopping $($_.ProcessId): only $([math]::Round($free, 1)) GB of memory left"
			Stop-Process -Id $_.ProcessId -Force
		}
		break
	}
	Start-Sleep 4
	if (-not (Get-CimInstance Win32_Process -Filter "Name='$Name.exe'" | Where-Object { $_.CommandLine -match $Match })) { if ($seen) { break } } else { $seen = $true }
}
"least memory free: $([math]::Round($low, 1)) GB"
