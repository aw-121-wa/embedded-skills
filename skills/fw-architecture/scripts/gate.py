"""Compare selected firmware paths with a pre-edit snapshot. Python 3.9+."""
import argparse
from collections import Counter, defaultdict, deque
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
from scan import mask, INCLUDE

VERSION = 1
FUNC = re.compile(r"(?m)(?:^|(?<=\}))[ \t]*((?:[\w*]+[ \t\r\n]+)+)\**(\w+)\s*\([^;{}]*\)\s*\{")
CALL = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
BLOCK = re.compile(r"HAL_Delay|osDelay(?:Until)?|[vx]TaskDelay(?:Until)?|HAL_(?:I2C_(?:Master|Slave|Mem)|UART|USART|SPI)_(?:Transmit|Receive|TransmitReceive|Read|Write)")
ALLOC = {"malloc","calloc","realloc","free","pvPortMalloc","vPortFree"}
TASK = re.compile(r"xQueue(?:Send\w*|Receive|Peek|Overwrite)|xSemaphore(?:Give|Take)\w*|[vx]TaskNotify\w*|xEventGroupWaitBits|osMutex(?:Acquire|Release)")
SUFFIX = {".c",".h",".cpp",".hpp",".cc"}
IGNORE = {".git","build","out","tmp","node_modules",".venv","__pycache__"}


def functions(text):
    end = 0
    for m in FUNC.finditer(text):
        if m.start() < end or m[2] in ("if","for","while","switch"):
            continue
        depth = 1
        for i in range(m.end(),len(text)):
            depth += (text[i]=="{") - (text[i]=="}")
            if not depth:
                end = i+1
                yield m[2], "static" in m[1].split(), m.end(), text[m.end():i]
                break


def inspect(root, config):
    if not root.is_dir():
        raise ValueError("root must be a directory")
    files = set()
    for scope in config["scope"]:
        start = (root/scope).resolve()
        if not start.is_dir() or (start!=root and root not in start.parents):
            raise ValueError("missing or outside scope: "+scope)
        selected = {p for p in start.rglob("*") if p.suffix.lower() in SUFFIX
                    and p.is_file() and not p.is_symlink() and root in p.resolve().parents
                    and not IGNORE.intersection(p.relative_to(root).parts)}
        if not selected:
            raise ValueError("empty scope: "+scope)
        files.update(selected)
    names = defaultdict(list)
    for f in files:
        names[f.name].append(f)
    hits, funcs = [], {}
    local, external = defaultdict(list), defaultdict(list)
    unresolved = 0
    for f in sorted(files):
        src = f.relative_to(root).as_posix()
        raw = f.read_text(encoding="utf-8-sig",errors="replace")
        for n,line in enumerate(mask(raw,True).splitlines(),1):
            m = INCLUDE.match(line)
            if not m:
                continue
            inc = Path(m[1].replace(chr(92),"/"))
            candidates = [(base/inc).resolve() for base in (f.parent,root)]
            if len(inc.parts)==1 and len(names[inc.name])==1:
                candidates.extend(names[inc.name])
            dst = next((d for d in candidates if d in files),None)
            if dst is None:
                unresolved += 1
                continue
            dest = dst.relative_to(root).as_posix()
            for a,b in config["deny"]:
                if src.startswith(a+"/") and dest.startswith(b+"/"):
                    hits.append((src,n,"DEPENDENCY "+dest))
        clean = mask(raw)
        for name,private,offset,body in functions(clean):
            key = (src,name,offset)
            local[src,name].append(key)
            if not private:
                external[name].append(key)
            first = clean.count("\n",0,offset)+1
            funcs[key] = [(m[1],first+body.count("\n",0,m.start())) for m in CALL.finditer(body)]
            for m in re.finditer(r"\b(?:portMAX_DELAY|HAL_MAX_DELAY|osWaitForever)\b",body):
                funcs[key].append(("@"+m[0],first+body.count("\n",0,m.start())))
    entries = []
    for key in funcs:
        name = key[1]
        if name.endswith("IRQHandler") or name=="SysTick_Handler" or name in config["isr"]:
            entries.append(("ISR",key))
        if name in config["periodic"]:
            entries.append(("STEP",key))
    absent = set(config["isr"]+config["periodic"])-{k[1] for k in funcs}
    if absent:
        raise ValueError("entry not found: "+str(sorted(absent)))
    for context,entry in entries:
        queue = deque([(entry,[entry[1]])])
        visited = {entry}
        while queue:
            key,chain = queue.popleft()
            for call,line in funcs[key]:
                reason = None
                if call.startswith("@"):
                    reason = "UNBOUNDED"
                elif BLOCK.fullmatch(call):
                    reason = "WAIT"
                elif call in ALLOC:
                    reason = "HEAP"
                elif context=="ISR" and not call.endswith("FromISR") and TASK.fullmatch(call):
                    reason = "TASK_API"
                if reason:
                    hits.append((key[0],line,context+"_"+reason+" "+" -> ".join(chain+[call])))
                possible = local[key[0],call] or external[call]
                if len(possible)==1 and possible[0] not in visited:
                    visited.add(possible[0])
                    queue.append((possible[0],chain+[call]))
    print(f"files={len(files)} functions={len(funcs)} entries={len(entries)} unresolved_includes={unresolved}")
    if not funcs:
        raise ValueError("no recognizable function bodies")
    if not entries and not config["deny"]:
        raise ValueError("no entry points; specify --isr, --periodic or --deny")
    return hits


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    for opt in ("scope","periodic","isr","deny"):
        p.add_argument("--"+opt,action="append",default=[])
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--save",type=Path)
    mode.add_argument("--baseline",type=Path)
    a = p.parse_args()
    root = a.root.resolve()
    rules = [[v.strip("/") for v in item.replace(chr(92),"/").split("=")] for item in sorted(set(a.deny))]
    if any(len(r)!=2 or not all(r) for r in rules):
        p.error("expected --deny FROM=TO")
    config = dict(version=VERSION,root=str(root),scope=sorted(set(a.scope or ["."])),
                  periodic=sorted(set(a.periodic)),isr=sorted(set(a.isr)),deny=rules)
    hits = inspect(root,config)
    def signature(hit):
        return json.dumps([hit[0],hit[2]],ensure_ascii=False)
    counts = Counter(map(signature,hits))
    if a.save:
        with a.save.open("x",encoding="utf8") as f:
            json.dump(dict(config=config,counts=counts),f,ensure_ascii=False,indent=2)
        print("saved candidates:",len(hits))
        return 0
    old = Counter()
    if a.baseline:
        data = json.loads(a.baseline.read_text(encoding="utf8"))
        if not isinstance(data,dict) or not isinstance(data.get("counts"),dict) or not all(
            type(v) is int and v > 0 for v in data["counts"].values()
        ):
            raise ValueError("invalid baseline")
        if data["config"]!=config:
            raise ValueError("different baseline configuration")
        old.update(data["counts"])
    new = 0
    for hit in hits:
        sig = signature(hit)
        if old[sig]>0:
            old[sig]-=1
        else:
            print(f"{hit[0]}:{hit[1]} {hit[2]}")
            new += 1
    print(f"current={len(hits)} new={new} removed={sum(old.values())}")
    return int(new>0)


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("gate:",exc,file=sys.stderr)
        sys.exit(2)
