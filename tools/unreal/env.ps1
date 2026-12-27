# Shared settings for the build scripts. Dot-source it:  . "$PSScriptRoot\env.ps1"
# Override any of these with environment variables of the same name.
$LL_ROOT = (Resolve-Path "$PSScriptRoot\..\..").Path
$LL_PROJECT = Join-Path $LL_ROOT 'LifelongLoop.uproject'
$LL_CACHE = if ($env:LL_CACHE) { $env:LL_CACHE } else { Join-Path (Split-Path $LL_ROOT) '_ll-cache' }

$LL_ENGINE = $env:LL_ENGINE
if (-not $LL_ENGINE) {
	$builds = Get-ItemProperty 'HKCU:\SOFTWARE\Epic Games\Unreal Engine\Builds' -ErrorAction SilentlyContinue
	$LL_ENGINE = if ($builds.'5.9') { $builds.'5.9' } else { (Get-ItemProperty 'HKLM:\SOFTWARE\EpicGames\Unreal Engine\5.9' -ErrorAction SilentlyContinue).InstalledDirectory }
}
if (-not $LL_ENGINE) { throw 'Unreal Engine 5.9 was not found. Set LL_ENGINE to its folder.' }

# A portable compiler from tools\setup\get_compiler.py, if there is one.
if (-not $env:UE_SDKS_ROOT) {
	$sdk = Join-Path (Split-Path $LL_ROOT) 'ue-sdks'
	if (Test-Path "$sdk\HostWin64") { $env:UE_SDKS_ROOT = $sdk }
}
$env:PYTHONUTF8 = '1'

function Invoke-Slot([double]$Need, [string[]]$Command, [double]$Limit = 0, [int]$Slots = 2) {
	& py "$LL_ROOT\tools\slot.py" --need $Need --limit $Limit --slots $Slots -- @Command
}

# Unreal can't replace a character that is already loaded, so clear out the ones whose model has changed first.
function Clear-StalePeople {
	Get-ChildItem "$LL_ROOT\Art\people" -Filter 'SK_*.glb' | ForEach-Object {
		$id = $_.BaseName.Substring(3)
		$made = "$LL_ROOT\Content\People\$id"
		$mesh = Get-Item "$made\SK_$id.uasset" -ErrorAction SilentlyContinue
		$idle = Get-ChildItem $made -Filter "A_$($id)_*.uasset" -ErrorAction SilentlyContinue
		if ((Test-Path $made) -and (-not $mesh -or -not $idle -or $mesh.LastWriteTime -lt $_.LastWriteTime)) { Remove-Item $made -Recurse -Force }
	}
}

# A second project folder with its own copy of the compiled game and links to everything else, so that a long
# import or a test run doesn't lock the files the compiler needs to replace.
function New-Twin([string]$Name) {
	$twin = Join-Path (Split-Path $LL_ROOT) $Name
	New-Item -ItemType Directory -Force $twin | Out-Null
	foreach ($n in 'Content', 'Config', 'Source', 'Art', 'tools') {
		if (-not (Test-Path "$twin\$n")) { New-Item -ItemType Junction -Path "$twin\$n" -Target "$LL_ROOT\$n" | Out-Null }
	}
	Copy-Item $LL_PROJECT $twin -Force
	robocopy "$LL_ROOT\Binaries" "$twin\Binaries" /MIR /XF *Shipping* /NFL /NDL /NJH /NJS /NP | Out-Null
	"$twin\LifelongLoop.uproject"
}
