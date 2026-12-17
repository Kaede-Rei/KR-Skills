"""Small, offline smoke tests. Run python -B scripts/test_track.py."""
import json
import tempfile
import unittest
import wave
from pathlib import Path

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
