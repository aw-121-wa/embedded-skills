"""Hardware-free tests. Supply --clang and --target for Arm Compiler 6."""
import argparse
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace

base = Path(__file__).resolve().parent/"skills"
live = runpy.run_path(str(base/"fw-debug/scripts/live.py"))
table = "20000000 00000004 B ticks\n20000004 00000004 d delta\n20000008 00000004 b gain"
symbols = live["resolve"](table,["ticks","delta:i32","gain:f32"])
for invalid in ("",table+"\n"+table,table.replace("04 B","08 B"),table.replace(" B "," T "),
                table.replace("20000000","20000001")):
    try:
        live["resolve"](invalid,["ticks"])
    except ValueError:
        continue
    raise RuntimeError(invalid)

class Memory:
    def get_region_for_address(self,addr):
        return SimpleNamespace(is_ram=addr>=0x20000000,end=0x2000000b)

class Target:
    memory_map = Memory()
    def __init__(self):
        self.calls = []
    def read32(self,addr):
        self.calls.append(addr)
        return {0x20000000:len(self.calls),0x20000004:0xffffffff,0x20000008:0x3f800000}[addr]

target = Target()
output = io.StringIO()
live["sample"](target,symbols,2,0.01,output)
rows = output.getvalue().splitlines()
if len(rows)!=3 or not rows[1].endswith(",1,-1,1.0") or not rows[2].endswith(",4,-1,1.0"):
    raise RuntimeError(rows)
try:
    live["sample"](target,dict(ticks=(0x08000000,"u32")),1,0.01,output)
except ValueError:
    pass
else:
    raise RuntimeError("non-RAM accepted")
print("Live watch: preview inputs, decoding, repeated samples and RAM bounds passed")

p = argparse.ArgumentParser()
p.add_argument("--clang",default="clang")
p.add_argument("--target")
a = p.parse_args()
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp)/"fixture.c"
    src.write_text("""
static int state;
void slow(void);
#define POST() slow()
void step(void (*fn)(void)) {
    if (state && fn) fn();
#if ENABLE
    POST();
#endif
}
int peek(void) {return state;}
""")
    cmd = [sys.executable,str(base/"fw-review/scripts/ast_review.py"),str(src),
           "--function","step","--function","peek","--clang",a.clang]
    if a.target:
        cmd.extend(["--target",a.target])
    for enabled in (0,1):
        result = json.loads(subprocess.check_output(cmd+["--flags",*(["-mcpu=cortex-m7"] if a.target=="arm-arm-none-eabi" else []),f"-DENABLE={enabled}"]))
        step = result["functions"][0]
        if (step["indirect"]!=1 or step["direct"]!=(["slow"] if enabled else [])
                or step["complexity_estimate"]!=3 or result["common"]!={"state":["peek","step"]}):
            raise RuntimeError(result)
print("AST: macro, conditional compilation, indirect call, shared reference and branch estimate passed")
