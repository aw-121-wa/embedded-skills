"""Heuristic C source triage. Does not preprocess or follow function calls."""
import argparse
from collections import defaultdict
from pathlib import Path
import re

LEX = re.compile(r"""//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""", re.S)
INCLUDE = re.compile(r'^\s*#\s*include\s*"([^"]+)"')
IRQ = re.compile(r"\b(\w+IRQHandler)\s*\([^;{}]*\)\s*\{")
BLOCK = re.compile(r"\b(HAL_Delay|osDelay(?:Until)?|vTaskDelay(?:Until)?|HAL_(?:UART|SPI)_(?:Transmit|Receive|TransmitReceive))\s*\(")
HEADERS = {".h", ".hpp"}


def mask(text, comments_only=False):
    def replace(m):
        if comments_only and not m[0].startswith("/"):
            return m[0]
        return re.sub(r"[^\n]", " ", m[0])
    return LEX.sub(replace, text)


def cycles(graph):
    done = set()
    for start in sorted(graph):
        if start in done:
            continue
        active = {start: 0}
        stack = [(start, iter(sorted(graph[start])))]
        while stack:
            node, children = stack[-1]
            nxt = next(children, None)
            if nxt is None:
                done.add(node)
                active.pop(node)
                stack.pop()
            elif nxt in active:
                yield [part[0] for part in stack[active[nxt]:]] + [nxt]
            elif nxt not in done:
                active[nxt] = len(stack)
                stack.append((nxt, iter(sorted(graph[nxt]))))


def scan(root, rules, strict):
    root = root.resolve()
    files = sorted(f for f in root.rglob("*") if f.suffix.lower() in HEADERS | {".c", ".cpp"}
                   and f.is_file() and not f.is_symlink() and root in f.resolve().parents)
    if not files:
        raise ValueError("no C sources or headers")
    paths = set(files)
    names = defaultdict(list)
    graph = {f:set() for f in files if f.suffix.lower() in HEADERS}
    for f in files:
        names[f.name].append(f)
    issues = []
    edges = missing = 0
    for f in files:
        src = f.relative_to(root).as_posix()
        text = f.read_text(encoding="utf-8-sig",errors="replace")
        for line, row in enumerate(mask(text, True).splitlines(), 1):
            m = INCLUDE.match(row)
            if not m:
                continue
            inc = Path(m[1].replace(chr(92), "/"))
            options = [(f.parent/inc).resolve(), (root/inc).resolve()]
            if len(inc.parts)==1 and len(names[inc.name])==1:
                options.extend(names[inc.name])
            dst = next((d for d in options if d in paths), None)
            if dst is None:
                missing += 1
                if strict:
                    issues.append(f"{src}:{line} UNRESOLVED {inc}")
                continue
            edges += 1
            if f in graph and dst in graph:
                graph[f].add(dst)
            dest = dst.relative_to(root).as_posix()
            if any(src.startswith(a+"/") and dest.startswith(b+"/") for a,b in rules):
                issues.append(f"{src}:{line} DEPENDENCY {dest}")
        code = mask(text)
        for handler in IRQ.finditer(code):
            depth = 1
            for pos in range(handler.end(),len(code)):
                depth += (code[pos]=="{") - (code[pos]=="}")
                if depth==0:
                    for call in BLOCK.finditer(code,handler.end(),pos):
                        line = code.count("\n",0,call.start())+1
                        issues.append(f"{src}:{line} IRQ_WAIT {handler[1]} -> {call[1]}")
                    break
    for cycle in cycles(graph):
        issues.append("CYCLE "+" -> ".join(p.relative_to(root).as_posix() for p in cycle))
    print(f"files={len(files)} resolved={edges} unresolved={missing} candidates={len(issues)}")
    for issue in issues:
        print(issue)
    return int(bool(issues))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--deny",action="append",default=[],metavar="FROM=TO")
    parser.add_argument("--strict-includes",action="store_true")
    args = parser.parse_args()
    rules = [[s.strip("/") for s in r.split("=")] for r in args.deny]
    if any(len(r)!=2 or not all(r) for r in rules):
        parser.error("expected FROM=TO")
    try:
        raise SystemExit(scan(args.root,rules,args.strict_includes))
    except (OSError,ValueError) as e:
        parser.error(str(e))
