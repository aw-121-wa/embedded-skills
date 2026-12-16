"""Limited path audit for directly listed CubeMX/CMSIS files. No YAML dependency."""
import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET

def audit(project, uv=None):
    bad = 0
    checked = 0
    paths = set()
    for line in project.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"^\s*-\s+(?:(?:file|script):\s+)?([.][.]/[^#]+|[^:#]+[.](?:c|s|cpp|sct))\s*(?:#.*)?$",line,re.I)
        if not m:
            continue
        value = m[1].strip().strip("'"+chr(34))
        if "$" in value or "*" in value:
            continue
        path = (project.parent/value.replace(chr(92),"/")).resolve()
        paths.add(path)
        checked += 1
        if not path.exists():
            print("MISSING",value)
            bad += 1
    if uv:
        for t in ET.parse(uv).findall("./Targets/Target"):
            files = {(uv.parent/x.text.replace(chr(92),"/")).resolve()
                     for x in t.findall(".//FilePath") if x.text}
            print("Target",t.findtext("TargetName"),"uAC6",t.findtext("uAC6"))
            for f in sorted(files ^ paths):
                if f.suffix.lower() in (".c",".cpp",".s"):
                    print("CMSIS only" if f in paths else "UV only",f)
    print("Direct paths:",checked,"missing:",bad,"(partial scan)")
    return int(bool(bad) or not checked)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path)
    p.add_argument("uv",type=Path,nargs="?")
    a=p.parse_args()
    raise SystemExit(audit(a.project,a.uv))
