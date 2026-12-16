"""Exercise the runner with tiny temporary CTest projects."""
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
runner = root / "skills/fw-verify/scripts/compare.py"
for case, extra in {
    "pass": "add_test(NAME ok COMMAND cmake -E true)",
    "failure": "add_test(NAME bad COMMAND cmake -E false)",
    "skip": "add_test(NAME skip COMMAND cmake -E true)\nset_tests_properties(skip PROPERTIES DISABLED TRUE)",
    "different": "add_test(NAME ${CMAKE_BUILD_TYPE} COMMAND cmake -E true)",
    "empty": "",
}.items():
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "CMakeLists.txt"
        src.write_text("cmake_minimum_required(VERSION 3.22)\nproject(probe NONE)\nenable_testing()\n" + extra)
        result = subprocess.run([sys.executable, str(runner), tmp], capture_output=True, text=True)
        if (result.returncode == 0) != (case == "pass") or (case != "pass" and "Inspect logs" not in result.stderr):
            raise SystemExit((case, result.stdout, result.stderr))
        print(case, "OK")
