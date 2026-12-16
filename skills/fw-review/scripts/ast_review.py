"""Inspect selected C translation units with clang or armclang, without plugins."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys


def nodes(n):
    yield n
    for child in n.get("inner", []):
        yield from nodes(child)


def inspect(tree, name):
    globals_ = {n["id"]: n["name"] for n in tree["inner"]
                if n.get("kind") == "VarDecl" and "name" in n}
    for f in tree["inner"]:
        if f.get("kind") != "FunctionDecl" or f.get("name") != name:
            continue
        body = next((n for n in f.get("inner", []) if n["kind"] == "CompoundStmt"), None)
        if not body:
            continue
        calls, shared = set(), set()
        indirect = 0
        branches = 1
        for n in nodes(body):
            kind = n.get("kind")
            if kind in ("IfStmt", "ForStmt", "WhileStmt", "DoStmt", "CaseStmt", "ConditionalOperator") or n.get("opcode") in ("&&","||"):
                branches += 1
            if kind == "CallExpr":
                callee = n["inner"][0]
                while callee.get("kind") in ("ImplicitCastExpr","ParenExpr","CStyleCastExpr"):
                    callee = callee["inner"][0]
                ref = callee.get("referencedDecl",{})
                if ref.get("kind") == "FunctionDecl":
                    calls.add(ref["name"])
                else:
                    indirect += 1
            if kind == "DeclRefExpr":
                key = n.get("referencedDecl",{}).get("id")
                if key in globals_:
                    shared.add(globals_[key])
        return dict(function=name, direct=sorted(calls), indirect=indirect,
                    globals=sorted(shared), complexity_estimate=branches)
    raise ValueError("missing definition: "+name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("--clang",default="clang")
    p.add_argument("--function",action="append",required=True)
    p.add_argument("--target")
    p.add_argument("--flags",nargs=argparse.REMAINDER,default=[])
    a = p.parse_args()
    flags = a.flags
    if any(not x.startswith(("-D","-U","-I","-std=","-mcpu=","-mfloat-abi=","-mfpu=","-mthumb","--sysroot=")) for x in flags):
        p.error("use joined -Ipath, -Dname, -Uname or target flags only")
    cmd = [a.clang, "-fsyntax-only", "-Xclang", "-ast-dump=json"]
    if a.target:
        cmd.append("--target="+a.target)
    data = subprocess.check_output(cmd+flags+[str(a.source.resolve(strict=True))])
    tree = json.loads(data)
    rows = [inspect(tree,name) for name in a.function]
    used = defaultdict(set)
    for row in rows:
        for obj in row["globals"]:
            used[obj].add(row["function"])
    print(json.dumps(dict(functions=rows, common={k:sorted(v) for k,v in used.items() if len(v)>1}),
                     ensure_ascii=False,indent=2))


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        sys.exit(str(e))
