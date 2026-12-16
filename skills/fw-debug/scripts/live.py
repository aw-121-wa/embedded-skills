"""Preview Arm RAM symbols or sample them via an optional pyOCD attach session."""
import argparse
import csv
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


def resolve(table, specs):
    result = {}
    for spec in specs:
        name, _, fmt = spec.partition(":")
        fmt = fmt or "u32"
        if not re.fullmatch(r"[A-Za-z_]\w*",name) or name in result or fmt not in ("u32","i32","f32"):
            raise ValueError("expected unique NAME[:u32|i32|f32]")
        matches = [s.split() for s in table.splitlines() if s.split() and s.split()[-1]==name]
        if len(matches)!=1 or len(matches[0])!=4:
            raise ValueError("missing or ambiguous symbol: "+name)
        addr,size,kind,_ = matches[0]
        addr = int(addr,16)
        if kind not in ("b","B","d","D") or int(size,16)!=4 or addr%4:
            raise ValueError("expected aligned 4-byte data symbol: "+name)
        result[name] = (addr,fmt)
    return result


def sample(target, symbols, count, interval, stream):
    for addr,_ in symbols.values():
        region = target.memory_map.get_region_for_address(addr)
        if not region or not region.is_ram or addr+3 > region.end:
            raise ValueError(f"not in target RAM: {addr:#x}")
    writer = csv.writer(stream,lineterminator="\n")
    writer.writerow(["elapsed_ms",*symbols])
    start = time.monotonic()
    for index in range(count):
        if index:
            time.sleep(max(0,deadline-time.monotonic()))
        now = time.monotonic()
        deadline = now+interval
        row = [round((now-start)*1000,3)]
        for addr,fmt in symbols.values():
            raw = target.read32(addr)
            row.append(struct.unpack("<"+{"u32":"I","i32":"i","f32":"f"}[fmt],
                                     struct.pack("<I",raw))[0])
        writer.writerow(row)
        stream.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf",type=Path)
    p.add_argument("symbols",nargs="+")
    p.add_argument("--nm",default="arm-none-eabi-nm")
    p.add_argument("--target",required=True,help="pyOCD target name")
    p.add_argument("--uid",help="exact probe unique ID")
    p.add_argument("--ms",type=int,default=100)
    p.add_argument("--count",type=int,default=50)
    p.add_argument("--csv",type=Path)
    p.add_argument("--execute",action="store_true")
    a = p.parse_args()
    if a.ms<10 or a.count<1:
        p.error("use --ms >= 10 and --count >= 1")
    table = subprocess.check_output([a.nm,"-S","--defined-only",str(a.elf.resolve(strict=True))],
                                    text=True,errors="replace")
    symbols = resolve(table,a.symbols)
    for name,(addr,fmt) in symbols.items():
        print(name,hex(addr),fmt,file=sys.stderr)
    if not a.execute:
        print("Preview only. Verify firmware identity before --execute.", file=sys.stderr)
        return
    from pyocd.core.helpers import ConnectHelper
    from pyocd.core.session import Session
    from pyocd.target import TARGET
    if a.target.lower() not in TARGET:
        p.error("select a supported builtin pyOCD target")
    probes = [d for d in ConnectHelper.get_all_connected_probes(blocking=False)
              if a.uid is None or d.unique_id==a.uid]
    if len(probes)!=1:
        p.error("need one matching probe; use pyocd list and --uid")
    from contextlib import ExitStack
    with ExitStack() as stack:
        tmp = stack.enter_context(TemporaryDirectory())
        stream = stack.enter_context(a.csv.open("x",newline="",encoding="utf8")) if a.csv else sys.stdout
        opts = dict(target_override=a.target,connect_mode="attach",auto_unlock=False,
                    no_config=True,project_dir=tmp,resume_on_disconnect=False)
        opts["cache.enable_memory"] = False
        session = stack.enter_context(Session(probes[0],options=opts))
        sample(session.target,symbols,a.count,a.ms/1000,stream)


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,ImportError,subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
