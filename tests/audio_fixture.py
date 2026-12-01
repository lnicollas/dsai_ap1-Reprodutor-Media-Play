"""Small synthetic audio files for tag, lyrics and loudness tests."""

import math
from pathlib import Path
import tempfile
import unittest

import soundfile as sf


class AudioFixtures(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def write(self, name, amplitude=0.1, seconds=1, rate=8000):
        path = Path(self.directory.name) / name
        samples = [amplitude * math.sin(2 * math.pi * 440 * i / rate) for i in range(rate * seconds)]
        sf.write(path, samples, rate, format=path.suffix[1:].upper())
        return str(path)
