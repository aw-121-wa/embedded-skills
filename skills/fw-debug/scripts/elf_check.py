"""Offline ELF inspection. Requires GNU readelf and optionally addr2line."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

def tool(*args):
    return subprocess.run(args, env=dict(os.environ, LC_ALL="C"), check=True,
                          stdout=subprocess.PIPE, text=True, errors="replace").stdout

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf", type=Path)
    p.add_argument("--prefix", default="arm-none-eabi-")
    p.add_argument("--source", type=Path, action="append", default=[])
    p.add_argument("--map", type=Path, help="GNU ld map, requires --section")
    p.add_argument("--section", action="append", default=[], metavar="NAME")
    p.add_argument("--pc", action="append", type=lambda n: int(n, 0), default=[])
    p.add_argument("--require-debug", action="store_true")
    a = p.parse_args()
    if a.map and not a.section:
        p.error("--map requires --section")
    elf = a.elf.resolve(strict=True)
    info = tool(a.prefix+"readelf", "-hSW", str(elf))
    print("SHA256", hashlib.sha256(elf.read_bytes()).hexdigest())
    for line in info.splitlines():
        if re.match(r"\s*(Machine|Entry point address|Class):", line):
            print(line.strip())
    sections = {name:(int(addr,16),int(size,16)) for name,addr,size in
                re.findall(r"\[\s*\d+\]\s+(\.?.+?)\s+\S+\s+([\da-fA-F]+)\s+[\da-fA-F]+\s+([\da-fA-F]+)\b", info)}
    debug = bool({".debug_info",".zdebug_info"} & sections.keys())
    print("DWARF info:", debug, "symbol table:", ".symtab" in sections)
    errors = []
    if a.require_debug and not debug:
        errors.append("no embedded DWARF info")
    for src in a.source:
        if not src.is_file() or src.stat().st_mtime_ns > elf.stat().st_mtime_ns:
            errors.append("missing or newer input: "+str(src))
    layout = a.map.read_text(errors="replace") if a.map else ""
    for name in a.section:
        if name not in sections:
            errors.append("missing section: "+name)
            continue
        addr,size = sections[name]
        print(name, hex(addr), size, "bytes")
        if a.map:
            matches = re.findall("^"+re.escape(name)+r"\s+(0x[\da-fA-F]+)\s+(0x[\da-fA-F]+)\b",layout,re.M)
            if len(matches)!=1 or tuple(int(v,16) for v in matches[0])!=(addr,size):
                errors.append("MAP mismatch or ambiguous: "+name)
    if not errors:
        for pc in a.pc:
            result = tool(a.prefix+"addr2line","-f","-C","-i","-e",str(elf),hex(pc))
            print(hex(pc),result.strip())
            if not result.strip() or "??" in result or not re.search(r":\d*[1-9]\d*\b",result):
                errors.append("unresolved PC: "+hex(pc))
    for message in errors:
        print(message,file=sys.stderr)
    return int(bool(errors))

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
