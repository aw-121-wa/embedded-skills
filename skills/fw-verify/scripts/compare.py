"""Run two isolated native CTest configurations and compare executed names."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

def run(source, out, mode):
    build = out / mode
    report = build / "results.xml"
    commands = [
        ["cmake", "-S", str(source), "-B", str(build), "-G", "Ninja", "-DCMAKE_BUILD_TYPE=" + mode],
        ["cmake", "--build", str(build)],
        ["ctest", "--test-dir", str(build), "--no-tests=error", "--output-on-failure",
         "--timeout", "120", "--output-junit", str(report)],
    ]
    log = out / (mode + ".log")
    with log.open("wb") as stream:
        for cmd in commands:
            stream.write((repr(cmd) + "\n").encode())
            stream.flush()
            if subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT).returncode:
                print(mode, "failed, see", log)
                return []
    cases = ET.parse(report).findall(".//testcase")
    passed = sorted(t.attrib["name"] for t in cases if t.get("status") == "run"
                    and not any(t.find(tag) is not None for tag in ("skipped", "failure", "error")))
    print(mode, len(passed), "/", len(cases))
    return passed if len(passed) == len(cases) else []

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="fw-check-"))
    print(folder, flush=True)
    debug, release = [run(args.source.resolve(), folder, m) for m in ("Debug", "Release")]
    if not debug or debug != release:
        raise SystemExit("Failed, empty, skipped, or different test sets. Inspect logs and XML.")
