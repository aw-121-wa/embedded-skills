"""Preview or run OpenOCD operations with Arm ELF files."""
import argparse
from pathlib import Path
import re
import subprocess
import sys

def plan(args):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["flash", "server", "attach"])
    p.add_argument("--elf", type=Path)
    p.add_argument("--interface", help="OpenOCD interface basename, e.g. cmsis-dap")
    p.add_argument("--target", help="OpenOCD target basename, e.g. stm32h7x")
    p.add_argument("--serial", help="adapter serial if supported")
    p.add_argument("--port", type=int, default=3333)
    p.add_argument("--reset-run", action="store_true", help="run after verified flash")
    p.add_argument("--execute", action="store_true", help="contact hardware")
    a = p.parse_args(args)
    if not 1 <= a.port <= 65535 or (a.reset_run and a.mode != "flash"):
        p.error("invalid port or reset option")
    if a.mode != "server":
        if not a.elf or not a.elf.is_file():
            p.error("supply --elf")
        elf = a.elf.resolve()
        with elf.open("rb") as f:
            h = f.read(52)
        if len(h)!=52 or h[:6]!=b"\x7fELF\x01\x01" or h[16:20]!=b"\x02\x00\x28\x00":
            p.error("expected a little-endian ELF32 Arm executable")
    elif a.elf:
        p.error("pass --elf to attach, not server")
    if a.mode == "attach":
        if a.interface or a.target or a.serial:
            p.error("set adapter options on server")
        return a, ["arm-none-eabi-gdb","-nx","-iex","set auto-load off",
                   "-ex",f"target extended-remote 127.0.0.1:{a.port}",str(elf)]
    for v in [a.interface,a.target]+([a.serial] if a.serial is not None else []):
        if not v or not re.fullmatch(r"[A-Za-z0-9_][-A-Za-z0-9_.]*",v):
            p.error("supply simple --interface and --target names and valid serial")
    cmd = ["openocd","-c","bindto 127.0.0.1","-c","tcl_port disabled",
           "-c","telnet_port disabled","-c","gdb_port "+(str(a.port) if a.mode=="server" else "disabled"),
           "-f",f"interface/{a.interface}.cfg"]
    if a.serial:
        cmd += ["-c","adapter serial "+a.serial]
    cmd += ["-f",f"target/{a.target}.cfg"]
    if a.mode=="flash":
        path = elf.as_posix()
        if any(c in path for c in "{}\\\n\r"):
            p.error("unsupported ELF path")
        cmd += ["-c","program {"+path+"} verify "+("reset " if a.reset_run else "")+"exit"]
    return a,cmd

if __name__=="__main__":
    opts,command = plan(sys.argv[1:])
    print("EXECUTE" if opts.execute else "PREVIEW",command,flush=True)
    if opts.execute:
        try:
            sys.exit(subprocess.call(command))
        except OSError as exc:
            sys.exit(str(exc))
