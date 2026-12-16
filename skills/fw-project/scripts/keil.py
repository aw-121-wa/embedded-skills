"""Keil uVision batch commands. Preview by default."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

def find_uv4():
    if os.getenv("KEIL_UV4"):
        return os.environ["KEIL_UV4"]
    if shutil.which("UV4.exe"):
        return shutil.which("UV4.exe")
    roots = [Path("C:/Keil_v5"), Path("C:/Keil")]
    if os.name == "nt":
        import winreg
        for key in (r"SOFTWARE\Keil\Products\MDK", r"SOFTWARE\WOW6432Node\Keil\Products\MDK"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key) as k:
                    root = Path(winreg.QueryValueEx(k,"Path")[0])
                    roots.extend([root,root.parent])
            except OSError:
                pass
    return next((str(r/"UV4/UV4.exe") for r in roots if (r/"UV4/UV4.exe").is_file()),"UV4.exe")

def main(argv=None, run=subprocess.run):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["list","build","rebuild","flash","build-flash"])
    p.add_argument("project",type=Path)
    p.add_argument("--target")
    p.add_argument("--uv4")
    p.add_argument("--execute",action="store_true")
    p.add_argument("--allow-warnings",action="store_true",help="allow download after build code 1")
    a = p.parse_args(argv)
    project = a.project.resolve()
    if project.suffix.lower() not in (".uvprojx",".uvproj") or not project.is_file():
        p.error("expected a single .uvprojx or .uvproj file")
    try:
        nodes = ET.parse(project).findall("./Targets/Target")
    except (ET.ParseError,OSError) as exc:
        p.error(str(exc))
    names = [t.findtext("TargetName") for t in nodes]
    if not names or not all(names) or len(set(names))!=len(names):
        p.error("invalid or duplicate targets")
    for name,t in zip(names,nodes):
        print(name,t.findtext(".//Device"),"uAC6="+str(t.findtext("uAC6")))
    if a.mode=="list":
        return 0
    target = a.target or (names[0] if len(names)==1 else None)
    if target not in names:
        p.error("select --target from the listed names")
    exe = a.uv4 or find_uv4()
    if a.execute and not shutil.which(exe):
        p.error("UV4.exe missing, specify --uv4 or KEIL_UV4")
    actions = {"build":["-b"],"rebuild":["-r"],"flash":["-f"],"build-flash":["-b","-f"]}
    logs = Path(tempfile.mkdtemp(prefix="uv4-")) if a.execute else Path("<log-dir>")
    for flag in actions[a.mode]:
        cmd = [exe,flag,str(project),"-t",target,"-j0","-o",str(logs/(flag[1:]+".log"))]
        print("RUN" if a.execute else "PREVIEW",subprocess.list2cmdline(cmd),flush=True)
        if not a.execute:
            continue
        result = run(cmd,cwd=project.parent)
        print("UV4 exit:",result.returncode,"log:",cmd[-1])
        if result.returncode==1 and flag!="-f":
            print("Build warnings",file=sys.stderr)
            if a.mode=="build-flash" and not a.allow_warnings:
                return 1
        elif result.returncode:
            return result.returncode
    return 0

if __name__=="__main__":
    sys.exit(main())
