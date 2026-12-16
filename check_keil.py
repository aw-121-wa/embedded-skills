"""Simulate UV4 outcomes and directly listed CMSIS paths without hardware."""
from pathlib import Path
from subprocess import CompletedProcess
import runpy
import sys
import tempfile

root=Path(__file__).resolve().parent/"skills"
keil=runpy.run_path(str(root/"fw-project/scripts/keil.py"))["main"]
audit=runpy.run_path(str(root/"fw-ac6/scripts/audit.py"))["audit"]
with tempfile.TemporaryDirectory() as temp:
    project=Path(temp)/"my board.uvprojx"
    project.write_text("<Project><Targets><Target><TargetName>Board A</TargetName></Target></Targets></Project>")
    for mode, rc, allow, result, expected in [
        ("build",0,False,0,["-b"]),("rebuild",0,False,0,["-r"]),
        ("flash",0,False,0,["-f"]),("build-flash",0,False,0,["-b","-f"]),
        ("build-flash",1,False,1,["-b"]),("build-flash",1,True,0,["-b","-f"]),
        ("build-flash",2,True,2,["-b"]),("build-flash",3,False,3,["-b"])]:
        events=[]
        def fake(cmd,cwd):
            assert cmd[4]=="Board A" and cwd==project.parent
            events.append(cmd[1])
            return CompletedProcess(cmd,rc if cmd[1]!="-f" else 0)
        args=[mode,str(project),"--execute","--uv4",sys.executable]
        if allow:
            args.append("--allow-warnings")
        code=keil(args,run=fake)
        if code!=result or events!=expected:
            raise RuntimeError((mode,code,events))
    config=Path(temp)/"test.cproject.yml"
    config.write_text("project:\n  files:\n    - file: missing.c\n")
    assert audit(config,project)==1
    (Path(temp)/"missing.c").touch()
    assert audit(config,project)==0
print("Keil and CMSIS checks 10/10")
