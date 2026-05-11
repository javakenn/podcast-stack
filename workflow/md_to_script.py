#!/usr/bin/env python3
"""
Convert an Obsidian-friendly markdown script into the JSON format speak.py expects.

Markdown format:

    ---
    title: ...
    vol: 6
    date: 2026-05-08
    voices:
      A: K叔
      B: S姐
    ---

    **K叔**：开场白...

    **S姐**：回应...

Usage:
    md_to_script.py path/to/Vol.6-标题.md  [--out path/to/output.json]

If --out omitted, prints JSON to stdout.
"""

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_VOICE_MAP = {"K叔": "A", "S姐": "B"}


def parse_frontmatter(text):
    """Parse YAML-ish frontmatter (very loose); returns (meta_dict, body_text)."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    fm_text = text[3:end].strip()
    body = text[end + 4 :].lstrip("\n")
    meta = {}
    in_voices = False
    voices = {}
    for line in fm_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped == "voices:":
            in_voices = True
            continue
        if in_voices and line.startswith((" ", "\t")):
            m = re.match(r"\s*([AB])\s*:\s*(.+)", line)
            if m:
                voices[m.group(1)] = m.group(2).strip().strip('"').strip("'")
            continue
        in_voices = False
        m = re.match(r"([\w-]+)\s*:\s*(.*)", stripped)
        if m:
            key, val = m.group(1), m.group(2).strip().strip('"').strip("'")
            meta[key] = val
    if voices:
        meta["voices"] = voices
    return meta, body


def parse_dialogue(body, voice_map):
    """Extract dialogue segments. Reverse mapping name → A/B."""
    name_to_speaker = {name: speaker for speaker, name in voice_map.items()}
    segments = []
    # Match lines like **K叔**：text or **K叔**:text (colon either CJK or ASCII)
    pattern = re.compile(r"^\*\*([^*]+)\*\*\s*(?::|：)\s*(.+?)\s*$", re.MULTILINE)
    for m in pattern.finditer(body):
        name, text = m.group(1).strip(), m.group(2).strip()
        speaker = name_to_speaker.get(name)
        if speaker is None:
            print(f"WARN: unknown speaker '{name}', skipping", file=sys.stderr)
            continue
        segments.append({"speaker": speaker, "text": text})
    return segments


def md_to_script_json(md_path: Path):
    text = md_path.read_text()
    meta, body = parse_frontmatter(text)
    voice_map = meta.get("voices") or DEFAULT_VOICE_MAP
    segments = parse_dialogue(body, voice_map)
    return meta, segments


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md_path")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    md = Path(args.md_path).expanduser()
    meta, segments = md_to_script_json(md)
    if not segments:
        print("ERROR: no dialogue segments parsed", file=sys.stderr)
        sys.exit(1)
    js = json.dumps(segments, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).expanduser().write_text(js)
        print(f"Wrote {len(segments)} segments to {args.out}")
    else:
        print(js)


if __name__ == "__main__":
    main()
