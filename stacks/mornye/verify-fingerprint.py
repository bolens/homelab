"""Exercise native duplicate detection using disposable generated audio."""
import math
from pathlib import Path
import shutil
import struct
import tempfile
import wave

from mornye.core.audio_fingerprint import (
    can_compare, compute_fingerprint, find_duplicate_groups,
)

assert can_compare(), "Chromaprint CLI and shared library must both be available"
with tempfile.TemporaryDirectory(prefix="mornye-fingerprint-") as scratch:
    first = Path(scratch) / "first.wav"
    second = Path(scratch) / "second.wav"
    rate = 16000
    with wave.open(str(first), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        for second_index in range(14):
            frequency = (220, 330, 440, 550)[second_index % 4]
            audio.writeframes(b"".join(
                struct.pack("<h", int(10000 * math.sin(2 * math.pi * frequency * i / rate)))
                for i in range(rate)
            ))
    shutil.copyfile(first, second)
    fingerprints = [compute_fingerprint(path) for path in (first, second)]
    assert all(fp.raw and fp.duration_s >= 13 for fp in fingerprints)
    groups = find_duplicate_groups(fingerprints)
    assert len(groups) == 1 and set(groups[0]) == {first, second}, groups
print("Native fingerprint generation and duplicate grouping passed")
