"""CI helper: turn a log file into a GitHub Actions error annotation (readable without the job log).

    python packaging/desktop/ci_report.py "Title" file.log
"""

import sys
from pathlib import Path

title, path = sys.argv[1], Path(sys.argv[2])
text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else "(no output)"
lines = text.splitlines()
failures = [line for line in lines if line.startswith(("FAIL:", "ERROR:", "Traceback"))]
body = "\n".join(failures[:20] + ["..."] + lines[-60:]) if failures else "\n".join(lines[-60:])
body = body.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
print(f"::error title={title}::{body}")
