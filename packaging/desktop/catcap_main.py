"""Entry point of the bundled macOS and Windows builds."""

import os
import sys

# A windowed Windows build has no console: give print() and argparse somewhere to write.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")  # noqa: SIM115
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")  # noqa: SIM115

from catcap.cli import main  # noqa: E402

sys.exit(main())
