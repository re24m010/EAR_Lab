"""Verify the local MRPT installation (tools/MRPT) without modifying anything.

Checks:
  * version (version_prefix.txt, rawlog-edit --version)
  * presence of required programs and icp-slam example configurations
  * static DLL dependencies of selected executables: the PE import and
    delay-import tables are parsed (stdlib only) and resolved recursively
    against tools/MRPT/bin, C:\\Windows\\System32 and Windows API sets
  * system changes vs. tools/install_logs/pre_install_state.json:
    PATH (machine/user), uninstall + vendor registry keys, start-menu folders

Output: results/mrpt_install/install_check.json and install_check.md

Usage:  python src/check_mrpt_install.py
"""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import winreg
from datetime import datetime
from pathlib import Path

from project_config import PROJECT_ROOT

MRPT = PROJECT_ROOT / "tools" / "MRPT"
BIN = MRPT / "bin"
SYSTEM32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
OUT_DIR = PROJECT_ROOT / "results" / "mrpt_install"
PRE_STATE = PROJECT_ROOT / "tools" / "install_logs" / "pre_install_state.json"

REQUIRED_EXES = ["icp-slam.exe", "rawlog-edit.exe", "RawLogViewer.exe"]
EXPECTED_VERSION = "2.14.12"


# ------------------------------------------------------------ PE imports

def _rva_to_offset(rva: int, sections) -> int | None:
    for va, vsize, raw_ptr, raw_size in sections:
        if va <= rva < va + max(vsize, raw_size):
            return raw_ptr + (rva - va)
    return None


def _cstring(data: bytes, off: int) -> str:
    end = data.index(b"\0", off)
    return data[off:end].decode("ascii", errors="replace")


def pe_imports(path: Path) -> dict:
    """Return machine type and imported DLL names (normal + delay-load)."""
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError(f"{path.name}: not a PE file")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError(f"{path.name}: missing PE signature")
    machine, n_sections, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", data, pe + 4)
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    dd_off = opt + (112 if magic == 0x20B else 96)  # PE32+ vs PE32
    n_dirs = struct.unpack_from("<I", data, dd_off - 4)[0]
    dirs = [struct.unpack_from("<II", data, dd_off + 8 * i) for i in range(n_dirs)]
    sec_off = opt + opt_size
    sections = []
    for i in range(n_sections):
        s = sec_off + 40 * i
        vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", data, s + 8)
        sections.append((va, vsize, raw_ptr, raw_size))

    def read_descriptors(dir_index, size, name_field):
        names = []
        if dir_index >= len(dirs) or dirs[dir_index][0] == 0:
            return names
        off = _rva_to_offset(dirs[dir_index][0], sections)
        while off is not None:
            desc = data[off:off + size]
            if len(desc) < size or not any(desc):
                break
            name_rva = struct.unpack_from("<I", desc, name_field)[0]
            name_off = _rva_to_offset(name_rva, sections)
            if name_off is None:
                break
            names.append(_cstring(data, name_off))
            off += size
        return names

    return {
        "machine": {0x8664: "x64", 0x14C: "x86", 0xAA64: "arm64"}.get(machine, hex(machine)),
        "imports": read_descriptors(1, 20, 12),         # IMAGE_IMPORT_DESCRIPTOR.Name
        "delay_imports": read_descriptors(13, 32, 4),   # IMAGE_DELAYLOAD_DESCRIPTOR.DllNameRVA
    }


def resolve(dll: str) -> str:
    low = dll.lower()
    if low.startswith(("api-ms-", "ext-ms-")):
        return "apiset"
    if (BIN / dll).exists():
        return "mrpt_bin"
    if (SYSTEM32 / dll).exists():
        return "system32"
    return "MISSING"


def dependency_closure(exe: Path) -> dict:
    """Recursive closure over DLLs found in tools/MRPT/bin (system DLLs are leaves)."""
    seen, missing_delay, missing, todo = {}, set(), set(), [exe.name]
    while todo:
        name = todo.pop()
        if name.lower() in seen:
            continue
        info = pe_imports(BIN / name)
        seen[name.lower()] = {"file": name, "machine": info["machine"]}
        for dll, delay in [(d, False) for d in info["imports"]] + [(d, True) for d in info["delay_imports"]]:
            where = resolve(dll)
            if where == "MISSING":
                (missing_delay if delay else missing).add(dll)
            elif where == "mrpt_bin":
                todo.append(dll)
    local = sorted(v["file"] for k, v in seen.items() if k != exe.name.lower())
    machines = sorted({v["machine"] for v in seen.values()})
    return {"bundled_dlls_used": local, "n_bundled_dlls_used": len(local), "machines": machines,
            "missing_required": sorted(missing), "missing_delay_load_only": sorted(missing_delay)}


# --------------------------------------------------------- system state

def _reg_value(root, key, name):
    try:
        with winreg.OpenKey(root, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def _reg_subkeys(root, key, contains):
    out = []
    try:
        with winreg.OpenKey(root, key) as k:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(k, i)
                except OSError:
                    break
                if contains in name.lower():
                    out.append(name)
                i += 1
    except OSError:
        pass
    return out


def _path_entries(value) -> set[str]:
    if not value:
        return set()
    return {os.path.expandvars(p).strip().rstrip("\\").lower() for p in value.split(";") if p.strip()}


def system_state() -> dict:
    HKLM, HKCU = winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER
    unin = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    vendor = r"SOFTWARE\Jose Luis Blanco Claraco"
    start_dirs = [Path(os.environ["ProgramData"]) / r"Microsoft\Windows\Start Menu\Programs",
                  Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs"]
    return {
        "path_machine": _reg_value(HKLM, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment", "Path"),
        "path_user": _reg_value(HKCU, "Environment", "Path"),
        "uninstall_keys_mrpt": {
            "HKLM": _reg_subkeys(HKLM, unin, "mrpt"),
            "HKCU": _reg_subkeys(HKCU, unin, "mrpt"),
            "HKLM_WOW64": _reg_subkeys(HKLM, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", "mrpt"),
        },
        "vendor_keys": {
            "HKLM": _reg_subkeys(HKLM, vendor, "mrpt"),
            "HKCU": _reg_subkeys(HKCU, vendor, "mrpt"),
            "HKLM_WOW64": _reg_subkeys(HKLM, r"SOFTWARE\WOW6432Node\Jose Luis Blanco Claraco", "mrpt"),
        },
        "install_location": _reg_value(HKLM, unin + r"\mrpt-2.14.12", "InstallLocation")
                            or _reg_value(HKLM, unin + r"\mrpt-2.14.12", "UninstallString"),
        "startmenu_mrpt": [str(p) for d in start_dirs if d.exists()
                           for p in d.iterdir() if "mrpt" in p.name.lower()],
    }


def compare_with_pre(now: dict) -> dict:
    pre = json.loads(PRE_STATE.read_text(encoding="utf-8-sig"))
    res = {}
    for key, pre_key in (("path_machine", "path_machine"), ("path_user", "path_user")):
        a, b = _path_entries(pre[pre_key]), _path_entries(now[key])
        res[key] = {"added": sorted(b - a), "removed": sorted(a - b),
                    "contains_mrpt": any("mrpt" in p for p in b)}
    res["uninstall_keys_before"] = pre["uninstall_keys_mrpt"]
    res["vendor_keys_before"] = pre["vendor_keys"]
    res["startmenu_before"] = pre["startmenu_mrpt_folders"]
    res["pre_state_timestamp"] = pre["timestamp"]
    return res


# ------------------------------------------------------------------ main

def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    r: dict = {"checked_at": datetime.now().isoformat(timespec="seconds"), "mrpt_dir": str(MRPT)}

    r["version_prefix_txt"] = (MRPT / "version_prefix.txt").read_text(encoding="utf-8").splitlines()[0].strip()
    ver = subprocess.run([str(BIN / "rawlog-edit.exe"), "--version"], capture_output=True, text=True,
                         stdin=subprocess.DEVNULL, timeout=60)
    r["rawlog_edit_version_output"] = " ".join((ver.stdout + ver.stderr).split()).split("version: ")[-1]
    r["version_ok"] = r["version_prefix_txt"] == EXPECTED_VERSION and EXPECTED_VERSION in r["rawlog_edit_version_output"]

    r["executables"] = {e: (BIN / e).exists() for e in REQUIRED_EXES}
    r["n_exe_in_bin"] = len(list(BIN.glob("*.exe")))
    r["n_dll_in_bin"] = len(list(BIN.glob("*.dll")))
    cfg = MRPT / "share" / "mrpt" / "config_files" / "icp-slam"
    r["icp_slam_example_configs"] = sorted(p.name for p in cfg.glob("*.ini"))
    r["source_files_installed"] = {ext: sum(1 for _ in MRPT.rglob(f"*.{ext}")) for ext in ("cpp", "h")}

    r["dependencies"] = {e: dependency_closure(BIN / e) for e in REQUIRED_EXES}
    r["all_dependencies_resolved"] = all(not d["missing_required"] for d in r["dependencies"].values())

    now = system_state()
    r["system_state_now"] = now
    r["changes_vs_pre_install"] = compare_with_pre(now)

    (OUT_DIR / "install_check.json").write_text(json.dumps(r, indent=2), encoding="utf-8")

    ch = r["changes_vs_pre_install"]
    md = [
        "# MRPT installation check", "",
        f"Generated by `src/check_mrpt_install.py` at {r['checked_at']}.", "",
        f"- Version: version_prefix.txt = {r['version_prefix_txt']}; rawlog-edit: `{r['rawlog_edit_version_output']}` "
        f"-> ok = {r['version_ok']}",
        f"- Required programs present: {r['executables']}",
        f"- bin/: {r['n_exe_in_bin']} exe, {r['n_dll_in_bin']} dll",
        f"- icp-slam example configs: {', '.join(r['icp_slam_example_configs'])}",
        f"- Installed source files: {r['source_files_installed']}",
        "", "## DLL dependencies (static PE import tables, recursive)",
    ]
    for e, d in r["dependencies"].items():
        md.append(f"- {e}: {d['n_bundled_dlls_used']} bundled DLLs, machine {d['machines']}, "
                  f"missing required: {d['missing_required'] or 'none'}, "
                  f"missing delay-load only: {d['missing_delay_load_only'] or 'none'}")
    md += [
        "", "## System changes vs. pre-install snapshot "
            f"({ch['pre_state_timestamp']})",
        f"- PATH machine: added {ch['path_machine']['added'] or 'none'}, removed {ch['path_machine']['removed'] or 'none'}, "
        f"contains mrpt: {ch['path_machine']['contains_mrpt']}",
        f"- PATH user: added {ch['path_user']['added'] or 'none'}, removed {ch['path_user']['removed'] or 'none'}, "
        f"contains mrpt: {ch['path_user']['contains_mrpt']}",
        f"- Uninstall keys now: {now['uninstall_keys_mrpt']} (before: {ch['uninstall_keys_before'] or 'none'})",
        f"- Vendor keys now: {now['vendor_keys']} (before: {ch['vendor_keys_before'] or 'none'})",
        f"- Registered install location: {now['install_location']}",
        f"- Start-menu entries now: {now['startmenu_mrpt'] or 'none'} (before: {ch['startmenu_before'] or 'none'})",
        "",
    ]
    (OUT_DIR / "install_check.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    return 0 if (r["version_ok"] and all(r["executables"].values()) and r["all_dependencies_resolved"]) else 1


if __name__ == "__main__":
    sys.exit(main())
