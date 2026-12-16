"""Offline regression cases for literal IRQ priority checks."""
from pathlib import Path
import subprocess
import sys
import tempfile

script = Path(__file__).resolve().parent / "skills/fw-review/scripts/irq_check.py"
with tempfile.TemporaryDirectory() as folder:
    src = Path(folder)/"irq.c"
    for expected,code in [
        (0,"HAL_NVIC_SetPriority(A_IRQn, 5U, 0);"),
        (0,"NVIC_SetPriority(A_IRQn,NVIC_EncodePriority(NVIC_GetPriorityGrouping(),6,0));"),
        (1,"NVIC_SetPriority(A_IRQn,4);"),
        (1,"NVIC_SetPriority(A_IRQn,16);"),
        (2,"NVIC_SetPriority(A_IRQn,PRIO);"),
        (2,"// NVIC_SetPriority(A_IRQn,6);"),
        (2,"NVIC_SetPriority(A_IRQn,5); NVIC_SetPriority(A_IRQn,6);"),
        (2,"HAL_NVIC_SetPriority(A_IRQn,5,1);")
    ]:
        src.write_text(code)
        r = subprocess.run([sys.executable,str(script),"--irq","A_IRQn","--bits","4",
                            "--threshold","5","--all-preempt",str(src)],capture_output=True,text=True)
        if r.returncode != expected or [" OK "," RANGE "," UNKNOWN"][expected] not in r.stdout:
            raise RuntimeError((code,r.stdout,r.stderr))
print("IRQ checks 8/8")
