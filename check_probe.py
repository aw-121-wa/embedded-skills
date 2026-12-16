"""Offline plan checks. No probe or debug server is started."""
from pathlib import Path
import subprocess
import tempfile
import sys

script = Path(__file__).resolve().parent/"skills/fw-debug/scripts/probe.py"
with tempfile.TemporaryDirectory() as folder:
    elf = Path(folder)/"test image.elf"
    source = Path(folder)/"fixture.c"
    source.write_text("void entry(void) { for (;;) {} }\n")
    subprocess.run(["arm-none-eabi-gcc","-g","-nostdlib","-mthumb","-mcpu=cortex-m7",
                    "-Wl,-e,entry",str(source),"-o",str(elf)],check=True)
    def check(*args, bad=False):
        r = subprocess.run([sys.executable,str(script),*args],text=True,capture_output=True)
        if r.returncode != (2 if bad else 0) or (not bad and not r.stdout.startswith("PREVIEW")):
            raise RuntimeError(r)
        return r.stdout
    adapter = ["--interface","cmsis-dap","--target","stm32h7x"]
    flash = check("flash",*adapter,"--elf",elf)
    assert "verify exit" in flash and "reset" not in flash and "test image.elf}" in flash
    assert "verify reset exit" in check("flash",*adapter,"--elf",elf,"--reset-run")
    server = check("server",*adapter,"--serial","123456")
    assert "bindto 127.0.0.1" in server and "program " not in server and "adapter serial" in server
    attach = check("attach","--elf",elf)
    assert "extended-remote 127.0.0.1:3333" in attach and "reset" not in attach and "'load'" not in attach
    check("flash",*adapter,"--elf",source,bad=True)
    check("server",*adapter,"--serial","a;exit",bad=True)
    check("attach","--elf",elf,"--reset-run",bad=True)
    check("server",*adapter,"--port","0",bad=True)
    print("Probe preview checks 8/8")
