import numpy as np
import time
from pathlib import Path

def stream_ims(data_dir, channel_idx, delay=0.2):
    files = sorted(Path(data_dir).iterdir())

    for f in files:
        data = np.loadtxt(f)
        signal = data[:, channel_idx]
        yield f.name, signal
        time.sleep(delay)