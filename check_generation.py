"""Exercise incremental firmware policy checks and asynchronous cancellation."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

base = Path(__file__).resolve().parent/"skills/fw-architecture"
script = base/"scripts/gate.py"
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    core = root/"Core"
    app = root/"App"
    core.mkdir()
    app.mkdir()
    driver = core/"bus.c"
    header = app/"private.h"
    header.write_text("#pragma once")
    irq = core/"irq.c"
    irq.write_text("void UART7_IRQHandler(void) { rx(); }")
    entry = app/"loop.c"
    entry.write_text("void Step(void) { transmit(); }")
    args = [sys.executable,str(script),str(root),"--scope","Core","--scope","App",
            "--periodic","Step","--deny","Core=App"]
    def probe(code, needle, *extra):
        r = subprocess.run(args+list(extra),capture_output=True,text=True)
        if r.returncode != code or needle not in r.stdout+r.stderr:
            raise RuntimeError((code,needle,r.stdout,r.stderr))
    snap = str(root/"before.json")
    existing = "static void parse(void){ HAL_Delay(1); } void rx(void){ parse(); }"
    driver.write_text(existing)
    probe(1,"UART7_IRQHandler -> rx -> parse -> HAL_Delay")
    probe(0,"saved candidates: 1","--save",snap)
    probe(2,"before.json","--save",snap)
    driver.write_text("// shifted lines\n"+existing)
    probe(0,"new=0","--baseline",snap)
    driver.write_text(existing.replace("HAL_Delay(1);","HAL_Delay(1); HAL_Delay(2);"))
    probe(1,"new=1","--baseline",snap)
    driver.write_text("void rx(void){xQueueSendFromISR(q,&m,&w); /* osDelay(2); */}")
    probe(0,"removed=1","--baseline",snap)
    driver.write_text("void rx(void){xQueueSend(q,&m,0);}")
    probe(1,"ISR_TASK_API")
    driver.write_text('void rx(void){printf("osDelay(1)");}\nvoid transmit(void){pvPortMalloc(32);}')
    probe(1,"STEP_HEAP Step -> transmit -> pvPortMalloc")
    driver.write_text("void transmit(void){read(q,portMAX_DELAY);}")
    probe(1,"STEP_UNBOUNDED")
    driver.write_text('#include "private.h"\nvoid callback(void){osDelay(4);}')
    probe(1,"DEPENDENCY App/private.h")
    probe(1,"ISR_WAIT callback","--isr","callback")
    probe(2,"different baseline","--isr","callback","--baseline",snap)
    probe(2,"entry not found","--periodic","Typo")
    probe(2,"outside scope","--scope","..")
    print("Incremental checks 14/14")
    c = root/"test.c"
    c.write_text("""
#include "operation.h"
#define REQUIRE(e) do { if (!(e)) return __LINE__; } while (0)
int main(void) {
    operation a = {0}, b = {0};
    REQUIRE(!op_begin(&a, 0, 0, 0, 4));
    REQUIRE(op_begin(&a, 7, UINT32_MAX-2, 4, 2));
    REQUIRE(op_begin(&b, 8, 0, 4, 1));
    REQUIRE(!op_begin(&a, 9, 0, 5, 1));
    REQUIRE(op_step(&a,0,true,6,false)==OP_NONE);
    REQUIRE(op_step(&a,1,true,7,false)==OP_REQUEST_STOP);
    REQUIRE(op_cancel(&a,1)==OP_NONE);
    REQUIRE(op_step(&a,1,true,7,false)==OP_NONE);
    REQUIRE(op_step(&b,2,true,8,true)==OP_COMPLETE);
    REQUIRE(op_step(&b,3,true,8,true)==OP_NONE);
    REQUIRE(!op_begin(&a, 9, 2, 5, 1));
    REQUIRE(op_step(&a,2,false,6,true)==OP_NONE);
    REQUIRE(op_step(&a,3,false,7,false)==OP_LOCKED);
    REQUIRE(!op_recover(&a,false));
    REQUIRE(!op_begin(&a, 9, 4, 5, 1));
    REQUIRE(op_recover(&a,true));
    REQUIRE(op_begin(&a, 9, 5, 5, 2));
    REQUIRE(op_step(&a,5,true,7,true)==OP_NONE);
    REQUIRE(op_cancel(&a,6)==OP_REQUEST_STOP);
    REQUIRE(op_step(&a,7,false,9,true)==OP_CANCELLED);
    REQUIRE(op_begin(&a, 10, 7, 5, 1));
    REQUIRE(op_step(&a,9,true,10,true)==OP_COMPLETE);
    return 0;
}
""")
    for opt in ("-O0","-O2"):
        t = base/"templates"
        exe = root/"op.exe"
        subprocess.run([os.environ.get("CC","gcc"),"-std=c11","-Wall","-Wextra","-Werror",
                        opt,"-I",str(t),str(c),str(t/"operation.c"),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
        print("Operation",opt,"passed")
