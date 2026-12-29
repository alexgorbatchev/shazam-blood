#!/usr/bin/env python3
"""Test executable that acknowledges a synthetic decode and stalls before exiting."""

import os
from pathlib import Path
import sys
import time

source = Path(sys.argv[sys.argv.index("-i") + 1].removeprefix("file:"))
if not source.read_bytes().startswith(b"RIFF"):
    sys.exit(1)
# Simulate a decoder that closes its output before hanging during shutdown.
os.close(1)
source.with_suffix(".started").touch()
time.sleep(8)
