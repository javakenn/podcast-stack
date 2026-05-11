#!/usr/bin/env python3
"""
For old episodes that don't have a real timeline.json (generated before speak.py was patched),
estimate per-segment timestamps from total mp3 duration + per-segment character counts.

Usage:
    estimate_timeline.py --mp3 path/to/Vol.N.mp3 --script path/to/script.json --out path/to/Vol.N.timeline.json

±10 seconds typical accuracy for Chinese TTS at default speed.
"""

import argparse
import json
import subprocess
from pathlib import Path


def ffprobe_duration_ms(mp3_path: Path) -> int:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(mp3_path),
    ]).decode().strip()
    return int(float(out) * 1000)


def estimate(segments, total_ms, *, silence_ms=300, fade_in_ms=500, fade_out_ms=1000):
    n = len(segments)
    # Total silence between adjacent segments = (n-1) * silence_ms
    # Available speech time = total_ms - silence + fade-out is already included in last segment's audio
    silence_total = (n - 1) * silence_ms
    speech_total = max(total_ms - silence_total, 1)
    # Weight by character length (Chinese 1 char ≈ 1 unit; ASCII letter scaled by 0.5)
    def w(text):
        weight = 0.0
        for ch in text:
            if '一' <= ch <= '鿿':
                weight += 1.0  # CJK
            elif ch.isalpha():
                weight += 0.5  # ASCII letters
            elif ch.isdigit():
                weight += 0.5
            elif ch in "，。、；：！？,.!?;:":
                weight += 0.4  # short pause weight
            else:
                weight += 0.2
        return max(weight, 1.0)
    weights = [w(seg["text"]) for seg in segments]
    total_w = sum(weights)
    timeline = []
    cursor = 0
    for i, seg in enumerate(segments):
        speech_ms = int(speech_total * weights[i] / total_w)
        if i > 0:
            cursor += silence_ms
        start_ms = cursor
        cursor += speech_ms
        end_ms = cursor
        timeline.append({
            "segment_index": i,
            "speaker": seg["speaker"],
            "text": seg["text"],
            "start_ms": start_ms,
            "end_ms": end_ms,
        })
    return timeline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp3", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    mp3 = Path(args.mp3).expanduser()
    segments = json.loads(Path(args.script).expanduser().read_text())
    total_ms = ffprobe_duration_ms(mp3)
    timeline = estimate(segments, total_ms)
    payload = {
        "mp3_filename": mp3.name,
        "total_duration_ms": total_ms,
        "silence_between_segments_ms": 300,
        "estimated": True,
        "segments": timeline,
    }
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"Estimated {len(timeline)} segments → {out}")


if __name__ == "__main__":
    main()
