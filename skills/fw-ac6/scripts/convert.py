"""Generate a separate CMSIS AC6 solution from a CubeMX MDK C project."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


def generate(a):
    base = a.project.resolve().parent
    out = a.out.resolve()
    targets = ET.parse(a.project).findall("./Targets/Target")
    matches = [t for t in targets if not a.target or t.findtext("TargetName")==a.target]
    if len(matches)!=1:
        raise ValueError("select one --target: "+str([t.findtext("TargetName") for t in targets]))
    t = matches[0]
    device = t.findtext(".//Device","")
    name = re.sub("[^a-zA-Z0-9_-]", "_", t.findtext("TargetName",""))
    family = re.match(r"STM32([A-Z][0-9])",device)
    if not name or not device or (not family and not a.pack):
        raise ValueError("missing name, device or --pack")
    pack = a.pack or "Keil::STM32"+family[1]+"xx_DFP"
    if t.findtext(".//TargetCommonOption/IncludeInBuild","1")=="0":
        raise ValueError("target is excluded from build")
    if t.findall(".//FileOption") or t.findall(".//GroupOption"):
        raise ValueError("per-file or group settings require manual review")
    controls = t.find(".//Cads/VariousControls")
    if controls is None or controls.findtext("MiscControls","").strip():
        raise ValueError("missing C options or custom C flags; review before conversion")
    sources, includes = [], []
    def resolve(raw):
        s = raw.strip().replace(chr(92),"/")
        if a.gcc_port:
            s = s.replace("portable/RVDS/","portable/GCC/")
        return (base/s).resolve()

    def add(path, is_dir=False):
        if not (path.is_dir() if is_dir else path.is_file()):
            raise ValueError("missing input "+str(path))
        dest = includes if is_dir else sources
        if path not in dest:
            dest.append(path)

    for node in t.findall("./Groups/Group/Files/File/FilePath"):
        f = resolve(node.text)
        if f.suffix.lower() in (".c",".s",".lib",".a",".o"):
            add(f)
        elif f.suffix.lower() not in (".h",".txt",".md"):
            raise ValueError("unsupported input "+str(f))
    for raw in controls.findtext("IncludePath","").split(";"):
        if raw.strip():
            add(resolve(raw),True)
    for folder in a.user:
        if not folder.is_dir():
            raise ValueError("missing user folder "+str(folder))
        for f in sorted(folder.resolve().rglob("*")):
            if f.suffix.lower()==".c":
                add(f)
            if f.suffix.lower()==".h":
                add(f.parent,True)
    if not sources:
        raise ValueError("no inputs")
    scatter = a.scatter
    configured = t.findtext(".//ScatterFile","").strip()
    if not scatter and not a.pack_layout and configured:
        scatter = resolve(configured)
    if not scatter and not a.pack_layout and a.project.with_suffix(".sct").exists():
        scatter = a.project.with_suffix(".sct")
    if scatter and not scatter.is_file():
        raise ValueError("missing scatter file")
    if not scatter and not a.pack_layout:
        raise ValueError("specify --scatter or explicitly allow --pack-layout")
    def rel(f):
        try:
            return Path(os.path.relpath(f.resolve(),out)).as_posix()
        except ValueError as exc:
            raise ValueError("use an output folder on the same drive as all inputs") from exc
    q = lambda x: json.dumps(x,ensure_ascii=False)
    solution = f"""solution:
  compiler: AC6
  target-types:
    - type: {q(name)}
      device: {q(device)}
      optimize: {a.optimize}
  projects:
    - project: {q(name+'.cproject.yml')}
"""
    project = ["project:","  packs:","    - pack: "+q(pack),"    - pack: "+q(a.cmsis),
               "  setups:","    - setup: AC6","      debug: \"on\""]
    cpu = t.findtext(".//Cpu","")
    if "DFPU" in cpu:
        project.extend(["      processor:","        fpu: dp"])
    if controls.findtext("Undefine","").strip() or any(c in controls.findtext("Define","") for c in ('"',"'")):
        raise ValueError("custom undefines or quoted defines need manual review")
    defines = [s for s in re.split(r"[,;\s]+",controls.findtext("Define","")) if s]
    for key,items in (("add-path",list(map(rel,includes))),("define",defines)):
        if items:
            project.append("      "+key+":")
            for item in items:
                k,sep,val = item.partition("=")
                project.append("        - "+(q(k)+": "+q(val) if sep and key=="define" else q(item)))
    project += ["      misc:","        - C:","            - -std=c11","            - -fno-finite-math-only",
                "          ASM:","            - -masm=auto","          Link:","            - --map"]
    if scatter:
        project += ["  linker:","    - script: "+q(rel(scatter))]
    project += ["  groups:","    - group: Firmware","      files:"]
    project += ["        - file: "+q(rel(f)) for f in sources]
    project += ["  components:","    - component: ARM::CMSIS:CORE"]
    out.mkdir(parents=True,exist_ok=False)
    sol = out/(name+".csolution.yml")
    sol.write_text(solution,encoding="utf8")
    (out/(name+".cproject.yml")).write_text("\n".join(project)+"\n",encoding="utf8")
    print(sol,device,pack,len(sources),"sources",len(includes),"includes",flush=True)
    if a.build:
        subprocess.run(["cbuild",sol.name,"-a",name],cwd=out,check=True)
    return sol


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path)
    p.add_argument("--out",type=Path,required=True,help="new folder on the source drive")
    p.add_argument("--target")
    p.add_argument("--pack")
    p.add_argument("--cmsis",default="ARM::CMSIS")
    p.add_argument("--user",type=Path,action="append",default=[],help="additional production C/header tree")
    p.add_argument("--gcc-port",action="store_true",help="replace RVDS portable paths with matching GCC paths")
    layout=p.add_mutually_exclusive_group()
    layout.add_argument("--scatter",type=Path)
    layout.add_argument("--pack-layout",action="store_true")
    p.add_argument("--optimize",choices=["debug","size","speed"],default="size")
    p.add_argument("--build",action="store_true")
    try:
        generate(p.parse_args())
    except (OSError,ValueError,ET.ParseError,subprocess.CalledProcessError) as e:
        sys.exit(str(e))


if __name__=="__main__":
    main()
