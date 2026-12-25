"""Explicit benchmark process only; the production server remains unchanged."""
import os
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.setswitchinterval(float(os.environ["RHYME_DIAG_SWITCH_INTERVAL"]))
    import server

    server.serve(int(sys.argv[1]))
