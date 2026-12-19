"""Repository locations shared by the CLI and analysis modules."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "results"
BINARY = OUT / "solver"
FIGURES = ROOT / "reports" / "figures"
DEMO = ROOT / "demo"
RAW = ROOT / "raw"
