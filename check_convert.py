"""Isolated conversion tests, no CMSIS tools or board required."""
from pathlib import Path
import subprocess
import sys
import tempfile

tool = Path(__file__).resolve().parent/"skills/fw-ac6/scripts/convert.py"
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    project = root/"demo.uvprojx"
    target = """<Target><TargetName>Board A</TargetName><Device>STM32H750VBTx</Device>
    <Cpu>FPU3(DFPU)</Cpu><Cads><VariousControls><Define>USE_HAL_DRIVER,N=2</Define>
    <IncludePath>portable/RVDS/ARM_CM4F</IncludePath></VariousControls></Cads>
    <Groups><Group><Files><File><FilePath>portable/RVDS/ARM_CM4F/port.c</FilePath>
    </File></Files></Group></Groups></Target>"""
    def write(body):
        project.write_text("<Project><Targets>"+body+"</Targets></Project>")
    def case(folder, ok, *extra):
        r = subprocess.run([sys.executable,str(tool),str(project),"--out",folder,*extra],
                           cwd=root,capture_output=True,text=True)
        if (r.returncode==0)!=ok:
            raise RuntimeError(folder,r.stdout,r.stderr)
    write(target)
    for name in ("User/app.c","User/app.h","portable/GCC/ARM_CM4F/port.c","demo.sct"):
        path=root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.touch()
    case("missing-port",False)
    case("work area",True,"--gcc-port","--user","User")
    output = root/"work area/Board_A.cproject.yml"
    content = output.read_text()
    for value in ("portable/GCC/ARM_CM4F/port.c","User/app.c","demo.sct","STM32H7xx_DFP","fpu: dp",'"N": "2"'):
        if value not in content:
            raise RuntimeError(value)
    case("work area",False,"--gcc-port")
    if output.read_text()!=content:
        raise RuntimeError("overwrite")
    case("pack",True,"--gcc-port","--pack-layout")
    if "demo.sct" in (root/"pack/Board_A.cproject.yml").read_text():
        raise RuntimeError("layout")
    write(target+target.replace("Board A","Board B"))
    case("ambiguous",False,"--gcc-port")
    case("selected",True,"--gcc-port","--target","Board B")
    write(target.replace("<File>","<File><FileOption/>"))
    case("custom",False,"--gcc-port")
    write(target)
    (root/"demo.sct").unlink()
    case("missing-layout",False,"--gcc-port")
print("Conversion checks 8/8")
