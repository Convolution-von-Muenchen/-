"""Build the 64-bit Windows BEX plugin. No write access to the SDK is needed."""

import argparse
import subprocess
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
FLAGS = ["-DIDXTYPEWIDTH=64", "-DREALTYPEWIDTH=32"]
DEPS = {
    "METIS-v5.2.1.zip": (
        "https://codeload.github.com/KarypisLab/METIS/zip/refs/tags/v5.2.1",
        "2d0250d1e8697a99b4bfe266296781c8be595f13be0774e5fc8961f770662d92",
    ),
    "GKlib-804361c.zip": (
        "https://codeload.github.com/KarypisLab/GKlib/zip/804361cce8dbf2459863d329498dbe0f2d34d68e",
        "38cf6b2f6bfa9f5336b32fc01e8741c35163c8e8d730f404d488b0728569d33b",
    ),
}


def unpack(name, tmp, download):
    url, expected = DEPS[name]
    archive = BUILD / name
    if not archive.is_file():
        if not download:
            raise FileNotFoundError(f"Place {name} in {BUILD} or pass --download")
        with urlopen(url, timeout=90) as response:
            content = response.read()
        if sha256(content).hexdigest() != expected:
            raise ValueError(f"Unexpected download for {name}")
        archive.write_bytes(content)
    if sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Unexpected archive: {archive}")
    with zipfile.ZipFile(archive) as package:
        package.extractall(tmp)
        return tmp / package.namelist()[0].split("/")[0]


def run(*args):
    subprocess.run(list(map(str, args)), check=True)


def build(sdk, tmp, download):
    metis = unpack("METIS-v5.2.1.zip", tmp, download)
    gk = unpack("GKlib-804361c.zip", tmp, download)
    names = "blas error gk_util mcore memory random sort timers".split()
    sources = [("gk", gk / (name + ".c")) for name in names]
    sources.append(("host", ROOT / "src/memory_only.c"))
    sources += [
        ("metis", f)
        for f in sorted((metis / "libmetis").glob("*.c"))
        if f.stem not in {"frename", "parmetis", "meshpart", "mesh"}
    ]

    def compile_unit(pair):
        kind, source = pair
        obj = tmp / f"{kind}_{source.stem}.o"
        run(
            "gcc",
            "-std=gnu99",
            "-O2",
            "-fno-strict-aliasing",
            "-DNDEBUG",
            "-DNDEBUG2",
            "-DUSE_GKREGEX",
            "-DUSE_GKRAND",
            *FLAGS,
            "-I",
            gk,
            "-I",
            metis / "include",
            "-I",
            metis / "libmetis",
            "-c",
            source,
            "-o",
            obj,
        )
        return obj

    with ThreadPoolExecutor(max_workers=4) as pool:
        objects = list(pool.map(compile_unit, sources))
    lib = tmp / "libfcmetis.a"
    run("ar", "rcs", lib, *objects)
    run(
        "g++",
        "-std=c++17",
        "-O3",
        "-Wall",
        "-Wextra",
        "-shared",
        "-static",
        "-s",
        *FLAGS,
        "-I",
        metis / "include",
        "-I",
        sdk / "include",
        ROOT / "src/flowcut.cpp",
        ROOT / "src/bt_metis.cpp",
        ROOT / "src/bt_neighbors.cpp",
        ROOT / "src/bt_local.cpp",
        lib,
        sdk / "lib/libbex.dll",
        "-o",
        tmp / "main.dll",
    )
    binary = ROOT / "main.dll"
    (tmp / "main.dll").replace(binary)
    print(binary, sha256(binary.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--baltam", type=Path, required=True, help="Baltamatica 2026 root")
    cli.add_argument("--download", action="store_true", help="Fetch missing pinned sources")
    args = cli.parse_args()
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        build(args.baltam.resolve(), Path(folder), args.download)
