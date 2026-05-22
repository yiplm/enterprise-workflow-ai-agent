from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_core import SAMPLE_CSV, load_csv


if __name__ == "__main__":
    count = load_csv(SAMPLE_CSV)
    print(f"Loaded {count} sample tickets into SQLite.")
