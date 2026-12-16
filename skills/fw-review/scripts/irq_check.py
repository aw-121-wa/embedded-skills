"""Check literal STM32 IRQ priorities for explicitly selected FreeRTOS callers."""
import argparse
import re
from pathlib import Path

def audit(files, irqs, threshold, bits):
    if not (1 <= bits <= 8 and 0 < threshold < 2**bits):
        raise ValueError("invalid logical priority threshold or bit count")
    values = {irq: [] for irq in irqs}
    pattern = re.compile(
        r'\b(HAL_NVIC_SetPriority|NVIC_SetPriority)\s*\(\s*(\w+)\s*,'
        r'\s*([^;]+?)\s*\)\s*;')
    for path in files:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        text = re.sub(r'/\*.*?\*/|//[^\n]*',lambda m:'\n'*m[0].count('\n'),text,flags=re.S)
        for m in pattern.finditer(text):
            api, irq, arg = m.groups()
            if irq not in values:
                continue
            arg = re.sub(r'\s+', '', arg)
            literal = r'(0|[1-9]\d*)[uU]?'
            forms = [literal+',0[uU]?'] if api.startswith('HAL') else [
                literal, r'NVIC_EncodePriority\(NVIC_GetPriorityGrouping\(\),'+literal+r',0[uU]?\)']
            match = next((x for f in forms if (x := re.fullmatch(f,arg))),None)
            values[irq].append((path, text.count('\n',0,m.start())+1, int(match[1]) if match else None))
    result = 0
    for irq, hits in values.items():
        n = hits[0][2] if len(hits)==1 else None
        status = 2 if n is None else int(n < threshold or n >= 2**bits)
        print(irq, ['OK','RANGE','UNKNOWN'][status], *(f'{p}:{line}={v}' for p,line,v in hits))
        result = max(status,result)
    return result

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files",nargs="+",type=Path)
    p.add_argument("--irq",action="append",required=True)
    p.add_argument("--threshold",type=int,required=True,help="unshifted library threshold")
    p.add_argument("--bits",type=int,required=True)
    p.add_argument("--all-preempt",action="store_true",required=True,help="confirm no subpriority bits")
    a = p.parse_args()
    try:
        raise SystemExit(audit(a.files,a.irq,a.threshold,a.bits))
    except (ValueError,OSError) as e:
        p.error(str(e))
