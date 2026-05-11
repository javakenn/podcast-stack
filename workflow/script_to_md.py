#!/usr/bin/env python3
"""
Inverse of md_to_script.py — convert a speak.py JSON script back to an ob-friendly markdown.
Used for backfilling Vol.2-6 produced before the markdown workflow existed.

Usage:
    script_to_md.py path/to/script.json --title "..." --vol N --date YYYY-MM-DD --out path/to/Vol.N-标题.md
"""

import argparse
import json
from pathlib import Path

DEFAULT_VOICE_MAP = {"A": "K叔", "B": "S姐"}


def build_md(segments, *, title, vol, date, source_notebook=None, status=None, voice_map=None):
    voice_map = voice_map or DEFAULT_VOICE_MAP
    fm = ["---", f"title: {title}", f"vol: {vol}", f"date: {date}"]
    if source_notebook:
        fm.append(f'source_notebook: "{source_notebook}"')
    if status:
        fm.append(f"status: {status}")
    fm.append("voices:")
    fm.append(f'  A: {voice_map["A"]}')
    fm.append(f'  B: {voice_map["B"]}')
    fm.append("---")
    fm.append("")
    body = []
    for seg in segments:
        name = voice_map.get(seg["speaker"], seg["speaker"])
        body.append(f'**{name}**：{seg["text"]}')
        body.append("")
    return "\n".join(fm + body).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json_path")
    ap.add_argument("--title", required=True)
    ap.add_argument("--vol", type=int, required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--source-notebook", default="亲密关系 (NotebookLM)")
    ap.add_argument("--status", default="published")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    segments = json.loads(Path(args.json_path).expanduser().read_text())
    md = build_md(
        segments,
        title=args.title,
        vol=args.vol,
        date=args.date,
        source_notebook=args.source_notebook,
        status=args.status,
    )
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
