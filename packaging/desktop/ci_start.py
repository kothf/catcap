"""CI helper: run the built app with a time limit (macOS has no `timeout`), output to a log.

    python packaging/desktop/ci_start.py <app> <log> [args...]
Exits with the app's status, or 124 when it had to be stopped.
"""

import subprocess
import sys

app, log, *args = sys.argv[1:]
with open(log, "wb") as out:
    try:
        sys.exit(subprocess.run([app, *args], stdout=out, stderr=subprocess.STDOUT, timeout=120).returncode)
    except subprocess.TimeoutExpired:
        out.write(b"\n(stopped after 120 s)\n")
        sys.exit(124)
