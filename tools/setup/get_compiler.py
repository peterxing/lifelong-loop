#!/usr/bin/env python3
"""Fetch the C++ compiler Unreal Engine 5.9 needs, without installing Visual Studio.

Downloads MSVC 14.44, the Windows 11 SDK (26100), the .NET Framework 4.6.2 SDK and the DIA SDK
from Microsoft's own Visual Studio channel, checks every SHA-256, and lays them out as an
"AutoSDK" folder. UnrealBuildTool finds that folder through the UE_SDKS_ROOT environment
variable. Nothing is registered with Windows and no admin rights are needed; delete the folder
to remove it.

    py tools\\setup\\get_compiler.py --out C:\\ue-sdks --accept-license

The packages are covered by the Visual Studio Build Tools licence:
https://go.microsoft.com/fwlink/?LinkId=2179911

The download method follows mmozeiko's portable-msvc.py.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CHANNEL = "https://aka.ms/vs/17/release/channel"
LICENCE = "https://go.microsoft.com/fwlink/?LinkId=2179911"
MSVC = "14.44.17.14"
SDK = "26100"

ap = argparse.ArgumentParser()
ap.add_argument("--out", type=Path, required=True, help="folder to use as UE_SDKS_ROOT")
ap.add_argument("--downloads", type=Path, help="where to keep the downloaded packages")
ap.add_argument("--accept-license", action="store_true")
args = ap.parse_args()

if not args.accept_license:
    sys.exit(f"Read the licence at {LICENCE}, then run again with --accept-license.")

root = args.out.resolve() / "HostWin64" / "Win64"
cache = (args.downloads or args.out / "_downloads").resolve()
work = cache / "_unpack"
root.mkdir(parents=True, exist_ok=True)
cache.mkdir(parents=True, exist_ok=True)


def read_json(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read())


def fetch(payload, name=None):
    """Download one payload into the cache, unless a good copy is already there."""
    path = cache / (name or Path(payload["fileName"].replace("\\", "/")).name)
    want = payload["sha256"].lower()
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == want:
        return path
    for attempt in range(4):
        try:
            digest = hashlib.sha256()
            with urllib.request.urlopen(payload["url"].replace(" ", "%20"), timeout=180) as r, path.open("wb") as f:
                while block := r.read(1 << 20):
                    f.write(block)
                    digest.update(block)
            if digest.hexdigest() == want:
                return path
            print(f"  bad hash, trying again: {path.name}")
        except OSError as e:
            print(f"  {path.name}: {e}, trying again")
        time.sleep(2 * (attempt + 1))
    sys.exit(f"Could not download {path.name}")


def pick(items, **want):
    return next((i for i in items if all(i.get(k) == v for k, v in want.items())), None)


print("Reading the Visual Studio 2022 catalogue...")
channel = read_json(CHANNEL)
manifest = read_json(pick(channel["channelItems"], id="Microsoft.VisualStudio.Manifests.VisualStudio")["payloads"][0]["url"])
packages = {}
for p in manifest["packages"]:
    packages.setdefault(p["id"].lower(), []).append(p)

vc = f"microsoft.vc.{MSVC}"
vsix = [
    f"{vc}.crt.headers.base",
    f"{vc}.crt.source.base",
    f"{vc}.asan.headers.base",
    f"{vc}.pgo.headers.base",
    f"{vc}.atl.headers.base",
    f"{vc}.atl.x64.base",
    f"{vc}.tools.hostx64.targetx64.base",
    f"{vc}.tools.hostx64.targetx64.res.base",
    f"{vc}.premium.tools.hostx64.targetx64.base",
    f"{vc}.crt.x64.desktop.base",
    f"{vc}.crt.x64.store.base",
    f"{vc}.pgo.x64.base",
    f"{vc}.asan.x64.base",
    f"{vc}.crt.redist.x64.base",
    "microsoft.visualcpp.dia.sdk",
]

jobs = []
for pid in vsix:
    if pid not in packages:
        print(f"  not in the catalogue, skipping: {pid}")
        continue
    p = next(p for p in packages[pid] if p.get("language") in (None, "en-US"))
    jobs += p["payloads"]
print(f"Downloading {len(jobs)} compiler packages ({sum(j.get('size', 0) for j in jobs) / 1e6:.0f} MB)...")
with ThreadPoolExecutor(6) as pool:
    archives = list(pool.map(fetch, jobs))

print("Unpacking the compiler...")
shutil.rmtree(work, ignore_errors=True)
for a in archives:
    with zipfile.ZipFile(a) as z:
        for n in z.namelist():
            if n.startswith("Contents/") and not n.endswith("/"):
                out = work / "vs" / n[len("Contents/"):].replace("%20", " ")
                out.parent.mkdir(parents=True, exist_ok=True)
                with z.open(n) as src, out.open("wb") as dst:
                    shutil.copyfileobj(src, dst)

tool_src = next((work / "vs/VC/Tools/MSVC").iterdir())
tool_dst = root / "VS2022" / tool_src.name
shutil.rmtree(tool_dst, ignore_errors=True)
tool_dst.parent.mkdir(parents=True, exist_ok=True)
shutil.move(tool_src, tool_dst)
for sub in ("lib/x64/store", "lib/x64/uwp", "lib/x64/enclave", "lib/x64/onecore"):
    shutil.rmtree(tool_dst / sub, ignore_errors=True)
# vctip.exe only collects usage data each time the compiler runs.
(tool_dst / "bin/Hostx64/x64/vctip.exe").unlink(missing_ok=True)

redist = next((work / "vs/VC/Redist/MSVC").iterdir(), None)
if redist:
    shutil.copytree(redist, tool_dst / "redist", dirs_exist_ok=True)
dia = work / "vs/DIA SDK"
if dia.exists():
    shutil.copytree(dia, root / "DIA SDK/VS2022", dirs_exist_ok=True)
    pdb_reader = dia / "bin/amd64/msdia140.dll"
    if pdb_reader.exists():
        shutil.copy2(pdb_reader, tool_dst / "bin/Hostx64/x64/msdia140.dll")

want = [
    "Windows SDK for Windows Store Apps Tools-x86_en-us.msi",
    "Windows SDK for Windows Store Apps Headers-x86_en-us.msi",
    "Windows SDK for Windows Store Apps Headers OnecoreUap-x86_en-us.msi",
    "Windows SDK for Windows Store Apps Libs-x86_en-us.msi",
    "Universal CRT Headers Libraries and Sources-x86_en-us.msi",
    "Windows SDK Desktop Headers x86-x86_en-us.msi",
    "Windows SDK Desktop Headers x64-x86_en-us.msi",
    "Windows SDK Desktop Headers arm64-x86_en-us.msi",
    "Windows SDK OnecoreUap Headers x86-x86_en-us.msi",
    "Windows SDK OnecoreUap Headers x64-x86_en-us.msi",
    "Windows SDK OnecoreUap Headers arm64-x86_en-us.msi",
    "Windows SDK Desktop Libs x64-x86_en-us.msi",
    "Windows SDK Desktop Tools x64-x86_en-us.msi",
]
component = packages[f"microsoft.visualstudio.component.windows11sdk.{SDK}"][0]
sdk_pkg = next(packages[d.lower()][0] for d in component["dependencies"] if d.lower() in packages)
by_name = {p["fileName"].replace("\\", "/").split("/")[-1].lower(): p for p in sdk_pkg["payloads"]}


def cabs_of(msi):
    """Find the .cab names an MSI refers to by scanning its bytes."""
    data, i = msi.read_bytes(), 0
    while (i := data.find(b".cab", i + 4)) > 0:
        yield data[i - 32:i + 4].decode("ascii", "ignore").lower()


print("Downloading the Windows SDK...")
msis = [fetch(by_name[w.lower()]) for w in want if w.lower() in by_name]
cabs = {c for m in msis for c in cabs_of(m) if c in by_name}
with ThreadPoolExecutor(6) as pool:
    list(pool.map(lambda c: fetch(by_name[c]), sorted(cabs)))

netfx = packages["microsoft.net.4.6.2.sdk"][0]
netfx_files = [fetch(p) for p in netfx["payloads"]]
msis += [f for f in netfx_files if f.suffix == ".msi"]

print("Unpacking the Windows SDK...")
target = work / "sdk"
target.mkdir(parents=True, exist_ok=True)
for m in msis:
    for attempt in range(12):
        code = subprocess.call(f'msiexec /a "{m}" /quiet /qn TARGETDIR="{target}"')
        if code != 1618:  # 1618: another installation is running
            break
        print("  another installer is running, waiting...")
        time.sleep(15)
    if code:
        sys.exit(f"msiexec returned {code} for {m.name}")

kits = next(p for p in (target / "Windows Kits", target / "Program Files" / "Windows Kits", target / "Program Files (x86)" / "Windows Kits") if p.exists())
shutil.copytree(kits / "10", root / "Windows Kits" / "10", dirs_exist_ok=True)
header = next(target.rglob("mscoree.h"), None)
if header is None:
    sys.exit("The .NET Framework SDK headers were not in the package.")
shutil.copytree(header.parents[2], root / "Windows Kits/NETFXSDK/4.6.2", dirs_exist_ok=True)

shutil.rmtree(work, ignore_errors=True)
size = sum(f.stat().st_size for f in root.rglob("*") if f.is_file()) / 1e9
print(f"Done: {root} ({size:.1f} GB)")
print(f"Before building, set UE_SDKS_ROOT={args.out.resolve()}")
