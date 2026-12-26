"""Create test fixtures in an isolated benchmark directory."""
from pathlib import Path
import sys,shutil

base = Path(sys.argv[1]).resolve()
fixtures = base / "fixtures"
fixtures.mkdir(exist_ok=True, parents=True)
shutil.copy2(Path(__file__).with_name("test_fastmatrixio.m"), base / "test_fastmatrixio.m")
cases = {
    "numbers.csv": "\ufeff 1.5, +2, -3e-2 \r\n\r\n.5, -0, 1E+2",
    "sample data.txt": " 1\t2   3\n 4 5\t6\n",
    "矩阵.txt": "12\n-99\n",
    "empty.txt": "\t \r\n",
    "wide.txt": "1234567890123456 +12.5 1e-12\n",
    "ragged.txt": "12 34 56\n7 8\n",
    "extra.txt": "1 2\n3 4 5\n",
    "bad.csv": "1,2,3\n4,,6\n",
    "trail.csv": "1,2,\n",
    "header.csv": "id,count\n1,2\n",
    "nan.txt": "1 NaN\n",
    "overflow.txt": "1e999\n",
    "suffix.txt": "1 2x\n",
    "nul.txt": "5 6\x00\n",
    "parallel.txt": "1 2 3 4\n"*40000 + "1 2 bad 4\n",
}
for name, content in cases.items():
    (fixtures / name).write_bytes(content.encode("utf-8"))
