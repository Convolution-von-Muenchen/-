"""Make disposable timing copies of the taxi scripts. Never edit the originals."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys


def instrument(source, tag):
    """Keep the original read/normalize order, timing the six reads individually."""
    lines = source.read_text(encoding="utf-8-sig").splitlines()
    out = [f"function stats=phase_{tag}()", "tic;"]
    reads = []
    for i, line in enumerate(lines[1:], 1):
        if line.startswith("function "):
            out.extend(lines[i:])
            break
        reading = "=matrix_file(" in line
        if reading:
            before = f"in{len(reads)}"
            after = f"out{len(reads)}"
            out.append(before + "=toc;")
            reads.append(f"({after}-{before})")
        if line.startswith(("handle=fopen('tmp/bt_trace", "write_matrix([prefix 'trace")):
            out.append("searched=toc;")
        out.append(line)
        if reading:
            out.append(after + "=toc;")
        if line.startswith("[~,index]=min(scores)"):
            out.append("selected_at=toc;")
        if line.startswith("disp('REFINE"):
            out.extend([
                "elapsed=toc;",
                "input_s=" + "+".join(reads) + ";",
                "stats=[input_s out5-input_s selected_at-out5 searched-selected_at "
                "elapsed-searched searched-out5 elapsed " + " ".join(reads) + "];",
            ])
    assert len(reads) == 6
    for event in ["selected_at=toc;", "searched=toc;", "elapsed=toc;"]:
        assert out.count(event) == 1, "Unexpected solver layout, review timing boundaries"
    return "\n".join(out) + "\n"


def prepare(repo, target):
    if target == repo or (target.exists() and any(target.iterdir())):
        raise SystemExit("Choose an empty working directory separate from the repository root.")
    target.mkdir(parents=True, exist_ok=True)
    manifest = {}

    def record(name):
        source = repo / name
        manifest[name] = sha256(source.read_bytes()).hexdigest()
        return source

    files = ["data/adj.txt", "extensions/data/baltamatica_trace.txt",
             "extensions/data/baltamatica_neighborhood.txt"]
    files.extend(f"tmp/{stem}.txt" for stem in ("mass", "duration", "flows", "months", "seeds"))
    for name in files:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(record(name), target / name)
    for plugin in ("FastMatrixIO", "FlowCut"):
        for component in ("config.json", "main.dll"):
            record(f"plugins/{plugin}/{component}")
    record("plugins/FlowCut/scripts/flowcut_district.m")
    original = instrument(record("extensions/refine.m"), "original")
    plugin = instrument(record("extensions/refine_flowcut.m"), "plugin")
    fast = plugin.replace("phase_plugin()", "phase_fast()")
    fast = fast.replace("prefix='tmp/flowcut_'", "prefix='tmp/fastio_'")
    fast = fast[:fast.index("function values=matrix_file")] + fast[fast.index("function write_matrix"):]
    fast = fast.replace("=matrix_file(", "=fastreadmatrix(")
    assert fast.count("=fastreadmatrix(") == 6 and "prefix='tmp/fastio_'" in fast
    for tag, script in [("original", original), ("plugin", plugin), ("fast", fast)]:
        (target / f"phase_{tag}.m").write_text(script, encoding="utf8")
    shutil.copy2(Path(__file__).with_name("benchmark_fastio.m"), target)
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
