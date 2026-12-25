"""Compile selected SRT cues into a frame-addressable Remotion presenter track."""
import argparse
import json
import math
import re
import sys
import wave
from array import array
from pathlib import Path

STAMP = r"\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3}"
TIMES = re.compile(rf"({STAMP})\s*-->\s*({STAMP})(?:\s+.*)?")
KEYS = {"first", "last", "side", "pose", "focus", "lookCue", "mood"}
DEFAULT_POSE = "01-present"


def check(condition, why):
    if not condition:
        raise ValueError(why)


def milliseconds(stamp):
    h, m, s, ms = map(int, re.split(r"[:,.]", stamp))
    return ((60 * h + m) * 60 + s) * 1000 + ms


def frame(ms, fps):
    # SRT is rounded to milliseconds. Recover the nearest source frame.
    return (ms * fps + 500) // 1000


def read_srt(path, fps):
    cues = {}
    text = path.read_text(encoding="utf-8-sig").strip()
    end = 0
    for block in re.split(r"\n[ \t]*\n+", text):
        lines = block.strip().splitlines()
        check(len(lines) >= 3 and lines[0].strip().isdigit(), "SRT 需要编号、时间和正文")
        key = int(lines[0])
        match = TIMES.fullmatch(lines[1].strip())
        check(match and key not in cues, f"字幕 {key} 时间格式错误或编号重复")
        a, b = [frame(milliseconds(t), fps) for t in match.groups()]
        check(end <= a < b, f"字幕 {key} 重叠、倒序或短于可显示时间，请使用单一旁白轨")
        cues[key] = (a, b)
        end = b
    return cues


def read_list(path):
    items = json.loads(path.read_text(encoding="utf-8-sig"))
    check(isinstance(items, list) and all(isinstance(i, dict) for i in items),
          f"{path.name} 需要 JSON 对象数组")
    return items


def plan(cues, beats):
    shots = []
    end = 0
    for i, row in enumerate(beats, 1):
        check("nodCue" not in row, f"第 {i} 段请移除 nodCue，固定立绘只驱动眼睛和嘴巴")
        check(not row.keys() - KEYS, f"第 {i} 段有未知字段 {row.keys() - KEYS}")
        first = row.get("first")
        last = row.get("last", first)
        for key in (first, last, row.get("lookCue", first)):
            check(type(key) is int and key in cues, f"第 {i} 段字幕编号无效 {key}")
        a, b = cues[first][0], cues[last][1]
        check(end <= a < b, f"第 {i} 段出镜倒序或重叠")
        side = row.get("side")
        mood = row.get("mood", "neutral")
        check(side in ("left", "right"), f"第 {i} 段需指定 left 或 right")
        check(mood in ("neutral", "curious", "warm"), f"第 {i} 段表情无效")
        pose = row.get("pose", DEFAULT_POSE)
        check(isinstance(pose, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", pose),
              f"第 {i} 段 pose 应为立绘编号，不含目录和扩展名")
        if shots and a == end:
            prev = shots[-1]
            check((prev["pose"], prev["side"]) == (pose, side) and "focus" not in prev,
                  f"第 {i} 段前需留出无人物的讲解镜头，不能直接换立绘或站位")
        shot = dict(first=first, last=last, start=a, end=b, side=side, mood=mood, pose=pose)
        if "lookCue" in row:
            look = cues[row["lookCue"]][0]
            check(a <= look < b, f"第 {i} 段 lookCue 超出镜头范围")
            shot["look"] = look
        if "focus" in row:
            focus = row["focus"]
            check(isinstance(focus, list) and len(focus) == 3
                  and all(type(v) in (int, float) and math.isfinite(v) for v in focus)
                  and 0 <= focus[0] <= 1 and 0 <= focus[1] <= 1 and focus[2] > 1,
                  f"第 {i} 段 focus 需要 [横坐标比例, 纵坐标比例, 放大倍数]，坐标在 0 到 1 之间，倍数大于 1")
            shot["focus"] = focus
        shots.append(shot)
        end = b
    if shots and "focus" in shots[-1]:
        check(end < max(b for _, b in cues.values()), "末段 focus 后需留出讲解时间")
    return shots


def apply_events(shots, events, fps):
    """Shape intervals are global, on the composition clock. Gaps close the lips."""
    last = 0
    idx = 0
    for i, event in enumerate(events, 1):
        check({"startMs", "endMs", "open"} <= event.keys() <= {"startMs", "endMs", "open", "round"},
              f"口型 {i} 字段有误")
        a, b = event["startMs"], event["endMs"]
        check(type(a) is int and type(b) is int and last <= a < b, f"口型 {i} 时间无效或重叠")
        last = b
        opening, roundness = event["open"], event.get("round", 0)
        check(all(type(v) in (int, float) and 0 <= v <= 1 for v in (opening, roundness)),
              f"口型 {i} 需要 0 到 1 的幅度")
        a, b = frame(a, fps), frame(b, fps)
        while idx < len(shots) and shots[idx]["end"] <= a:
            idx += 1
        for j in range(idx, len(shots)):
            shot = shots[j]
            if shot["start"] >= b:
                break
            for f in range(max(a, shot["start"]), min(b, shot["end"])):
                shot["lips"][f - shot["start"]] = [opening, roundness if opening else 0]


def apply_voice(shots, path, fps):
    """Use RMS from isolated speech only. No background music or speech inference."""
    with wave.open(str(path), "rb") as src:
        rate, channels = src.getframerate(), src.getnchannels()
        check(src.getsampwidth() == 2 and channels in (1, 2) and rate >= fps,
              "需要 16 位 PCM 单声道或双声道 WAV")
        for shot in shots:
            start = shot["start"] * rate // fps
            if start >= src.getnframes():
                continue
            src.setpos(start)
            for f in range(shot["start"], shot["end"]):
                samples = array("h", src.readframes((f + 1) * rate // fps - f * rate // fps))
                if not samples:
                    break
                if sys.byteorder != "little":
                    samples.byteswap()
                level = math.sqrt(sum(v*v for v in samples) / len(samples)) / 32768
                strength = max(0, min(1, (level - 0.008) / 0.15))
                shot["lips"][f - shot["start"]] = [round(strength ** 0.65, 4), 0]


def compile_track(srt, beats, fps, voice=None, events=None):
    check(type(fps) is int and 1 <= fps <= 240, "帧率应为 1 到 240 的整数")
    check(not (voice and events), "人声和口型事件二选一")
    cues = read_srt(srt, fps)
    shots = plan(cues, read_list(beats))
    for shot in shots:
        shot["lips"] = [[0, 0]] * (shot["end"] - shot["start"]) if voice or events else []
    if events:
        apply_events(shots, read_list(events), fps)
    elif voice:
        apply_voice(shots, voice, fps)
    return dict(version=1, fps=fps, cueCount=len(cues), lastCueEnd=max(b for _, b in cues.values()),
                mode="events" if events else "envelope" if voice else "silent", shots=shots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("srt", "beats", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--fps", type=int, required=True)
    audio = parser.add_mutually_exclusive_group()
    audio.add_argument("--voice", type=Path)
    audio.add_argument("--events", type=Path)
    args = parser.parse_args()
    try:
        result = compile_track(args.srt, args.beats, args.fps, args.voice, args.events)
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        print(f"{result['cueCount']} cues, {len(result['shots'])} shots, {result['mode']}")
    except (ValueError, OSError, EOFError, wave.Error) as err:
        parser.error(str(err) or "音频或输入文件不完整")


if __name__ == "__main__":
    main()
