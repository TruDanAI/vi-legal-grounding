# Cho phep `pytest` chay tu bat ky dau: cac module nam o goc repo.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
