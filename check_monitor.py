"""Offline stream monitor checks. No device, API or model required."""
from pathlib import Path
import json
import subprocess
import sys

tool = Path(__file__).parent/"skills/fw-debug/scripts/monitor.py"


def check(rows, code, *args):
    text = "elapsed_ms,x\n"+rows
    r = subprocess.run([sys.executable,str(tool),*args],input=text,text=True,capture_output=True)
    if r.returncode != code:
        raise RuntimeError((args,r.stdout,r.stderr))
    return [json.loads(line) for line in r.stdout.splitlines()]


def require(value):
    if not value:
        raise RuntimeError("unexpected monitor summary")


require(check("0,0\n1,0\n",0,"--expected","2")[-1]["complete"])
require(check("0,0\n1,1\n2,2\n3,1\n",1,"--rise","x")[-1]["episodes"]==2)
require(check("1,3\n2,4\n3,1\n",1,"--above","x=2")[-1]["active"]==[])
require(check("0,-1\n",1,"--below","x=0")[0]["event"]=="below")
require(check("0,nan\n",1)[0]["event"]=="nonfinite")
require(check("1,2\n",2,"--expected","2")[-1]["complete"] is False)
check("1,2\n0,1\n",2)
check("0,2\n",2,"--rise","missing")
check("",2)
check("0,2,3\n",2)
series="".join(f"{n},{n%2}\n" for n in range(30))
require(check(series,1,"--above","x=0")[-1]["suppressed"]==5)
require(check("0,1\n1,2\n",0,"--window","2")[0]["progress"]==2)
print("12 monitor checks passed")
