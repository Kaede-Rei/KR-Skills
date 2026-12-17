"""Local ZipVoice audition, sample-aligned edit, clean WAV and optional lip track."""
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from voice_fx import process, roll, sr, stretch


def mono(path):
    x, rate = sf.read(path)
    if x.ndim != 1 or rate != sr or not np.isfinite(x).all():
        raise ValueError(f"Expected a 24 kHz mono WAV: {path}")
    return x


def engine(model, vocoder, threads=4, guidance=1.0):
    import sherpa_onnx as so
    z = so.OfflineTtsZipvoiceModelConfig(
        tokens=str(model/"tokens.txt"), encoder=str(model/"encoder.int8.onnx"),
        decoder=str(model/"decoder.int8.onnx"), vocoder=str(vocoder),
        data_dir=str(model/"espeak-ng-data"), lexicon=str(model/"lexicon.txt"),
        feat_scale=.1, t_shift=.5, target_rms=.12, guidance_scale=guidance)
    config = so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(
        zipvoice=z, num_threads=threads), max_num_sentences=2)
    return so.OfflineTts(config)


def condition(ref, transcript, speed=.91, steps=8):
    import sherpa_onnx as so
    if not transcript.strip() or speed <= 0 or steps < 1:
        raise ValueError("Check reference transcript, speed and steps")
    cfg = so.GenerationConfig()
    cfg.reference_audio = mono(ref).astype("float32")
    cfg.reference_sample_rate = sr
    cfg.reference_text = transcript.strip()
    cfg.num_steps = steps
    cfg.speed = speed
    return cfg


def synth(args):
    lines = [s.strip() for s in args.lines.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    if not lines:
        raise ValueError("Provide at least one line of speech")
    if args.out.exists():
        raise FileExistsError(args.out)
    cfg = condition(args.ref, args.transcript.read_text(encoding="utf-8-sig"), args.speed, args.steps)
    tts = engine(args.model, args.vocoder, args.threads, args.guidance)
    args.out.mkdir(parents=True)
    for i, line in enumerate(lines, 1):
        v = tts.generate(line, cfg)
        if v.sample_rate != sr or len(v.samples) < 1100:
            raise ValueError(f"Check synthesis at line {i}")
        sf.write(args.out/f"{i:03d}.wav", v.samples, sr, subtype="PCM_16")
        print(i, round(len(v.samples)/sr, 3), flush=True)


def piece(wav, start, end, rate=1, norm=None):
    a, b = round(start*sr), round(end*sr)
    if not 0 <= a < b <= len(wav) or b-a < 1100:
        raise ValueError("Source trim is out of range or too short")
    x = wav[a:b].copy()
    x[:430] *= np.sin(np.linspace(0, np.pi/2, 430))**2
    x[-610:] *= np.cos(np.linspace(0, np.pi/2, 610))**2
    y = stretch(roll(x, 81), rate)
    if norm is not None:
        if norm <= 0 or np.linalg.norm(y) < 1.e-6:
            raise ValueError("Cannot scale an empty clip or use a nonpositive target")
        y *= norm / np.linalg.norm(y)
    return y


def mix(plan, sources):
    x = np.zeros(round(sr * plan["seconds"]))
    last = 0
    if not plan["clips"]:
        raise ValueError("Empty edit")
    for clip in plan["clips"]:
        source = (sources / clip["file"]).resolve()
        if not source.is_relative_to(sources.resolve()):
            raise ValueError("Source outside the chosen directory")
        take = mono(source)
        y = piece(take, clip.get("in", 0), clip.get("out", len(take)/sr),
                  clip.get("rate", 1), clip.get("norm"))
        k = round(clip["at"]*sr)
        if k < last or k + len(y) > len(x):
            raise ValueError(f"Overlap or overshoot at {clip['file']}")
        x[k:k+len(y)] = y
        last = k+len(y)
    return process(x, **plan.get("fx", {}))


def master(args):
    for path in (args.out, args.lips):
        if path and path.exists():
            raise FileExistsError(path)
    if args.lips and args.lips.resolve() == args.out.resolve():
        raise ValueError("Choose distinct paths for master and lip track")
    x = mix(json.loads(args.plan.read_text(encoding="utf-8-sig")), args.sources)
    hi = resample_poly(x, 2, 1, window=("kaiser", 10))
    if np.max(np.abs(hi)) >= 1 or not np.isfinite(hi).all():
        raise ValueError("Invalid or clipping audio")
    sf.write(args.out, hi, 48000, subtype="PCM_24", format="WAV")
    if args.lips:
        sf.write(args.lips, x, sr, subtype="PCM_16", format="WAV")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("synth")
    for field in ("model", "vocoder", "ref", "transcript", "lines", "out"):
        a.add_argument("--"+field, required=True, type=Path)
    a.add_argument("--steps", type=int, default=8)
    a.add_argument("--threads", type=int, default=4)
    a.add_argument("--speed", type=float, default=.91)
    a.add_argument("--guidance", type=float, default=1.)
    m = sub.add_parser("master")
    for field in ("sources", "plan", "out", "lips"):
        m.add_argument("--"+field, required=field!="lips", type=Path)
    args = parser.parse_args()
    if args.command == "synth":
        synth(args)
    else:
        master(args)


if __name__ == "__main__":
    main()
