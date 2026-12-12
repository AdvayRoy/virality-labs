"""Isolated, local transcription. Never download weights during an analysis."""
from pathlib import Path
import sys
import numpy as np
from pywhispercpp.model import Model

samples = np.frombuffer(sys.stdin.buffer.read(),dtype=np.float32).copy()
lang = sys.argv[1].lower()
model = Model(str(Path(__file__).resolve().parents[1]/".runtime"/"ggml-tiny.bin"),
              print_progress=False, print_realtime=False, n_threads=3)
segments = model.transcribe(samples,language=lang if len(lang)==2 else "auto")
print(" ".join(s.text.strip() for s in segments if not s.text.lstrip().startswith(("[","("))))
