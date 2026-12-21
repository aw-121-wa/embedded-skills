"""Stream live.py CSV into bounded summaries. No hardware or model calls."""
import argparse
import csv
import json
import math
import sys
from contextlib import nullcontext


def summaries(stream, rules, window, expected):
    reader = csv.reader(stream)
    header = next(reader, [])
    if not header or header[0] != "elapsed_ms" or len(set(header)) != len(header):
        raise ValueError("expected elapsed_ms and unique column names")
    if len(header) < 2 or any(name not in header[1:] for name,_,_ in rules):
        raise ValueError("missing signal column")
    prev = {}
    active = set()
    count = events = 0
    for row in reader:
        if len(row) != len(header):
            raise ValueError("incomplete sample")
        values = dict(zip(header, map(float, row)))
        t = values.pop("elapsed_ms")
        if not math.isfinite(t) or t < 0 or (count and t < last):
            raise ValueError("invalid sample time")
        count += 1
        alarms = set()
        for key, v in values.items():
            if not math.isfinite(v):
                alarms.add((key,"nonfinite"))
        for name, op, limit in rules:
            v = values[name]
            if not math.isfinite(v):
                continue
            if op == "rise" and name in prev and math.isfinite(prev[name]):
                if v != prev[name]:
                    alarms.add((name,"rise" if v > prev[name] else "counter_drop"))
            elif (op == "above" and v > limit) or (op == "below" and v < limit):
                alarms.add((name,op))
        for key, kind in sorted(alarms-active):
            events += 1
            if events <= 10:
                yield dict(event=kind,signal=key,ms=t,before=str(prev.get(key,"unknown")),value=str(values[key]))
        active = alarms
        prev = values
        last = t
        if count % window == 0:
            yield dict(progress=count,ms=t,episodes=events)
    if not count:
        raise ValueError("no samples")
    yield dict(samples=count,ms=last,episodes=events,suppressed=max(0,events-10),
               complete=count==expected if expected else None,
               active=sorted(alarms))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",nargs="?",default="-")
    p.add_argument("--window",type=int,default=600)
    p.add_argument("--expected",type=int)
    for op in ("rise","above","below"):
        p.add_argument("--"+op,action="append",default=[])
    a = p.parse_args()
    if a.window < 1 or (a.expected is not None and a.expected < 1):
        p.error("positive counts required")
    rules = [(k,"rise",0) for k in a.rise]
    for op in ("above","below"):
        for spec in getattr(a,op):
            name,limit = spec.split("=",1)
            if not math.isfinite(float(limit)):
                p.error("finite limit required")
            rules.append((name,op,float(limit)))
    if len({(k,o) for k,o,_ in rules}) != len(rules):
        p.error("duplicate rule")
    with (nullcontext(sys.stdin) if a.csv=="-" else open(a.csv,encoding="utf-8-sig",newline="")) as f:
        for report in summaries(f,rules,a.window,a.expected):
            print(json.dumps(report),flush=True)
    return 2 if report["complete"] is False else int(report["episodes"]>0)


if __name__=="__main__":
    try:
        sys.exit(main())
    except (ValueError,OSError,csv.Error) as exc:
        print("monitor:",exc,file=sys.stderr)
        sys.exit(2)
