"""Small, offline smoke tests. Run python -B tests/test_track.py."""
import json
import tempfile
import unittest
import wave
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "animation"))
from track import compile_track


class TrackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.srt = self.folder / "口播.srt"
        self.srt.write_text(
            "6\n00:00:00,000 --> 00:00:00,400\n第一句\n分行\n\n"
            "8\n00:00:00,600 --> 00:00:01,000\n第二句\n\n"
            "9\n00:00:01,333 --> 00:00:01,767\n第三句\n",
            encoding="utf-8-sig")
        self.beat = dict(first=6, last=8, side="left", lookCue=8)

    def write(self, name, rows):
        path = self.folder / name
        path.write_text(json.dumps(rows), encoding="utf-8")
        return path

    def track(self, rows, **kwargs):
        return compile_track(self.srt, self.write("beats.json", rows), 30, **kwargs)

    def test_silent(self):
        result = self.track([self.beat])
        shot = result["shots"][0]
        self.assertEqual((result["cueCount"], result["lastCueEnd"], result["mode"]), (3, 53, "silent"))
        self.assertEqual((shot["start"], shot["end"], shot["look"], shot["lips"]), (0, 30, 18, []))
        self.assertEqual(self.track([])["shots"], [])

    def test_invalid(self):
        for rows in ([self.beat, self.beat], [dict(self.beat, lookCue=9)],
                     [dict(first=7, side="left")], [dict(self.beat, side="centre")],
                     [dict(self.beat, lookCues=6)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.track(rows)

    def test_cutaway(self):
        a = dict(self.beat, pose="01-present", focus=[0.72, 0.45, 1.6])
        b = dict(first=9, side="left", pose="02-think")
        shots = self.track([a, b])["shots"]
        self.assertEqual(shots[0]["focus"], a["focus"])
        self.assertEqual(shots[0]["end"], 30)
        self.assertEqual(shots[1]["start"], 40)
        self.assertEqual([s["pose"] for s in shots], ["01-present", "02-think"])
        self.assertEqual(self.track([self.beat])["shots"][0]["pose"], "01-present")
        for invalid in [dict(a, pose="../old"), dict(a, nodCue=6), dict(a, focus=[0, 1, 0]),
                        dict(a, focus=[-1, 0, 2]), dict(a, focus=[0, 1]), dict(b, focus=a["focus"])]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.track([invalid])

    def test_no_visible_swap(self):
        self.srt.write_text(self.srt.read_text(encoding="utf-8-sig").replace("01,333", "01,000"),
                            encoding="utf-8")
        b = dict(first=9, side="left")
        self.assertEqual(len(self.track([self.beat, b])["shots"]), 2)
        for pair in ([self.beat, dict(b, pose="03-point")], [self.beat, dict(b, side="right")],
                     [dict(self.beat, focus=[0.4, 0.4, 1.6]), b]):
            with self.subTest(pair=pair), self.assertRaisesRegex(ValueError, "无人物"):
                self.track(pair)

    def test_mouth(self):
        beats = [self.beat, dict(first=9, side="right")]
        event = {"startMs": 800, "endMs": 1500, "open": 0.7, "round": 0.5}
        result = self.track(beats, events=self.write("events.json", [event]))
        a, b = result["shots"]
        self.assertEqual(a["lips"][23], [0, 0])
        self.assertEqual(a["lips"][24:], [[0.7, 0.5]] * 6)
        self.assertEqual(b["lips"][:5], [[0.7, 0.5]] * 5)
        self.assertEqual(b["lips"][5:], [[0, 0]] * 8)
        for events in ([dict(event, open=1.2)], [event, event]):
            with self.assertRaises(ValueError):
                self.track(beats, events=self.write("events.json", events))

    def test_wave(self):
        # A 1/3 s synthetic tone, surrounded by silence. The last shot is past EOF.
        path = self.folder / "voice.wav"
        for channels in (1, 2):
            with wave.open(str(path), "wb") as w:
                w.setparams((channels, 2, 12000, 0, "NONE", ""))
                w.writeframes(b"\0\0" * 4000 * channels +
                              (b"\x00\x10" * channels + b"\x00\xf0" * channels) * 2000)
            a, b = self.track([self.beat, dict(first=9, side="right")], voice=path)["shots"]
            self.assertEqual([i for i, lip in enumerate(a["lips"]) if lip[0]], list(range(10, 20)))
            self.assertEqual(b["lips"], [[0, 0]] * 13)


if __name__ == "__main__":
    unittest.main()
