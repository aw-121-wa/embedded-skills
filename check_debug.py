"""Compile a tiny offline Arm fixture and verify the CLI failure modes."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

script = Path(__file__).resolve().parent / "skills/fw-debug/scripts/elf_check.py"
with tempfile.TemporaryDirectory() as tmp:
    cwd = Path(tmp)
    src = cwd / "test.c"
    src.write_text("void entry(void) { for (;;) {} }\n")
    subprocess.run(["arm-none-eabi-gcc","-g","-O0","-nostdlib","-mcpu=cortex-m7",
                    "-mthumb","-Wl,-e,entry,-Map=test.map,-Ttext=0x8000000",
                    "test.c","-o","test.elf"],cwd=cwd,check=True)
    def expect(label, code, text, *args):
        p = subprocess.run([sys.executable,str(script),"test.elf",*args],cwd=cwd,
                           text=True,capture_output=True)
        if p.returncode != code or text not in p.stdout+p.stderr:
            raise RuntimeError((label,p.stdout,p.stderr))
        print(label,"OK")
    expect("line",0,"test.c:1","--require-debug","--pc","0x8000000","--map","test.map","--section",".text")
    expect("missing",1,"missing section","--section",".unknown")
    (cwd/"wrong.map").write_text(".text 0x8000000 0x0\n")
    expect("layout",1,"MAP mismatch","--map","wrong.map","--section",".text")
    expect("pc",1,"unresolved PC","--pc","0xffffffff")
    t=(cwd/"test.elf").stat().st_mtime+60
    os.utime(src,(t,t))
    expect("stale",1,"missing or newer","--source","test.c")
    subprocess.run(["arm-none-eabi-strip","--strip-debug","test.elf"],cwd=cwd,check=True)
    expect("stripped",1,"no embedded DWARF","--require-debug")
