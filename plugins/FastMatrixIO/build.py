"""Build the x64 BEX module with a C++17 MinGW-w64 POSIX toolchain."""
from pathlib import Path
import argparse
import subprocess

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--baltam", type=Path, required=True)
sdk = parser.parse_args().baltam.resolve()
binary = root / "build/main.dll"
binary.parent.mkdir(exist_ok=True)
subprocess.run(["g++", "-std=c++17", "-O3", "-Wall", "-Wextra", "-pthread",
                "-static", "-shared", "-s", "-I", sdk / "include", root / "src/reader.cpp",
                sdk / "lib/libbex.dll", "-o", binary], check=True)
print(binary.replace(root / "main.dll"))
