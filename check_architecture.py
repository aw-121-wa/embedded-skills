"""Test firmware architecture triage and execute the C transaction example."""
from pathlib import Path
import subprocess
import sys
import tempfile

skill = Path(__file__).resolve().parent / "skills/fw-architecture"
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    app = root / "App"
    app.mkdir()
    drivers = root / "Drivers"
    drivers.mkdir()
    header = drivers / "io.h"
    header.write_text("#pragma once\n")
    unit = app / "main.c"

    def check(rc, expected, *flags):
        p = subprocess.run([sys.executable, str(skill/"scripts/scan.py"), str(root), *flags],
                           capture_output=True, text=True)
        if p.returncode != rc or expected not in p.stdout+p.stderr:
            raise RuntimeError((flags,p.returncode,p.stdout,p.stderr))

    unit.write_text('#include "io.h"\nvoid UART7_IRQHandler(void){ /* HAL_Delay(2); */ puts("osDelay(1)"); }')
    check(0,"resolved=1","--deny","Drivers=App")
    check(1,"App/main.c:1 DEPENDENCY Drivers/io.h","--deny","App=Drivers")
    unit.write_text('void UART7_IRQHandler(void) { if (ready) {\n HAL_Delay(1); } }')
    check(1,"main.c:2 IRQ_WAIT UART7_IRQHandler -> HAL_Delay")
    unit.write_text('void UART7_IRQHandler(void) { HAL_UART_Transmit_DMA(a,b,c); }')
    check(0,"candidates=0")
    header.write_text('#include "other.h"')
    check(1,"UNRESOLVED other.h","--strict-includes")
    (drivers/"other.h").write_text('#include "io.h"')
    check(1,"CYCLE Drivers/io.h -> Drivers/other.h -> Drivers/io.h")
    header.write_text('#include "io.h"')
    check(1,"CYCLE Drivers/io.h -> Drivers/io.h")
    check(2,"expected FROM=TO","--deny","bad")
    print("Source checks 8/8")
    unit.write_text("""
#include "transaction.h"
#define REQUIRE(e) do { if (!(e)) return __LINE__; } while (0)
int main(void) {
    fw_txn t = {0};
    REQUIRE(!fw_begin(&t,1,0,0));
    REQUIRE(fw_begin(&t,1,100,5));
    REQUIRE(!fw_begin(&t,2,101,4));
    REQUIRE(fw_poll(&t,101,true,2)==FW_WAIT);
    REQUIRE(fw_poll(&t,102,false,1)==FW_WAIT);
    REQUIRE(fw_poll(&t,104,true,1)==FW_DONE);
    REQUIRE(fw_poll(&t,104,true,1)==FW_IDLE);
    REQUIRE(fw_begin(&t,2,UINT32_MAX-1,4));
    REQUIRE(fw_poll(&t,1,true,1)==FW_WAIT);
    REQUIRE(fw_poll(&t,2,true,2)==FW_TIMEOUT);
    REQUIRE(fw_begin(&t,3,3,10));
    REQUIRE(fw_poll(&t,4,true,2)==FW_WAIT);
    REQUIRE(fw_poll(&t,5,true,3)==FW_DONE);
    return 0;
}
""")
    for opt in ("-O0","-O2"):
        exe = root/"transaction.exe"
        subprocess.run(["gcc","-std=c11","-Wall","-Wextra","-Werror",opt,
                        "-I",str(skill/"templates"),str(unit),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],check=True)
        print("Transaction",opt,"passed")
