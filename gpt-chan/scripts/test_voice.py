"""Regression tests using generated waveforms. No pretrained model needed."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
import soundfile as sf
from voice import master, mix, piece
from voice_fx import process, sr


class SpeechTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        t = np.arange(sr) / sr
        self.x = .31*np.sin(2*np.pi*237*t) + .08*np.sin(2*np.pi*9500*t)
        sf.write(self.folder/'in.wav', self.x, sr)
        self.plan = dict(seconds=1.5, clips=[dict(file='in.wav', at=.2, rate=.9)])

    def test_stretch(self):
        y = piece(self.x, 0, .9, .9)
        self.assertEqual(len(y), sr)
        self.assertLessEqual(abs(np.argmax(abs(np.fft.rfft(y))) - 237), 1)
        with self.assertRaises(ValueError):
            piece(self.x, .05, .5, .1)

    def test_band(self):
        y = process(self.x)
        ratio = np.abs(np.fft.rfft(y)[[237, 9500]]) / np.abs(np.fft.rfft(self.x)[[237, 9500]])
        self.assertGreater(ratio[0], .8)
        self.assertLess(ratio[1], .6)

    def test_bad_edits(self):
        for clip in (dict(file='in.wav', at=.5), dict(file='in.wav', at=1.4),
                     dict(file='../test.wav', at=1.4)):
            with self.assertRaises(ValueError):
                mix(dict(self.plan, clips=self.plan['clips']+[clip]), self.folder)
        with self.assertRaises(ValueError):
            process(self.x, spots=[[0, .2, .3, 2.2, 5000, 500, 2]])

    def test_exports(self):
        args = SimpleNamespace(plan=self.folder/'plan.json', out=self.folder/'master.wav',
                               lips=self.folder/'lip.wav', sources=self.folder)
        args.plan.write_text(json.dumps(self.plan), encoding='utf8')
        master(args)
        for file, rate, bits in [(args.out, 48000, 'PCM_24'), (args.lips, 24000, 'PCM_16')]:
            a, s = sf.read(file)
            self.assertEqual((s, len(a), sf.info(file).subtype), (rate, rate*3//2, bits))
            self.assertLess(abs(a[:s//10]).max(), 1e-5)
            self.assertGreater(abs(a[s//2:s]).max(), .15)
        with self.assertRaises(FileExistsError):
            master(args)


if __name__ == '__main__':
    unittest.main()
