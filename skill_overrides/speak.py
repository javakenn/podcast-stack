"""
Stage: Speak — Convert the podcast script into audio using Fish Audio TTS.

Takes the conversation script (a list of speaker segments) and turns each
line into speech using Fish Audio's text-to-speech API. Each host gets
their own voice, and all the audio chunks get stitched together into
a single MP3 file.

Think of it like a recording studio session: each host reads their lines,
and the sound engineer edits them together into one smooth episode.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import httpx

# Allow importing utils from the same directory
sys.path.insert(0, str(Path(__file__).parent))
from utils import get_data_dir, load_config, load_env, setup_logging

# Fish Audio REST API endpoint
FISH_AUDIO_TTS_URL = "https://api.fish.audio/v1/tts"


def check_ffmpeg():
    """
    Checks that ffmpeg is installed (required by pydub for audio processing).
    Raises a helpful error if it's missing, with install instructions.
    """
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise FileNotFoundError()
    except FileNotFoundError:
        raise RuntimeError(
            "ffmpeg is not installed but is required for audio processing.\n\n"
            "To install it:\n"
            "  macOS:   brew install ffmpeg\n"
            "  Ubuntu:  sudo apt install ffmpeg\n"
            "  Windows: Download from https://ffmpeg.org/download.html\n\n"
            "After installing, run the pipeline again."
        )


def resolve_next_vol(config, episodes_dir, explicit_vol=None, logger=None):
    """
    Decide the episode number for the new MP3.

    Priority:
      1. explicit_vol (from --vol) — caller knows best, no guessing.
      2. highest Vol.N in the PUBLISHED feed.xml + 1 — the authoritative record
         of what's actually been released.
      3. fallback: highest Vol.N among local ~/podcast/*.mp3 + 1 (offline only).

    The local-glob fallback is what bit us before: this machine only syncs a
    subset of episodes, so it under-counts and collides (e.g. numbered a new
    episode Vol.10 when the feed already had Vol.10). The feed is the truth.
    """
    import re
    if explicit_vol is not None:
        if logger:
            logger.info(f"Episode number set explicitly: Vol.{int(explicit_vol)}")
        return int(explicit_vol)

    # 2. Ask the published feed (source of truth)
    base_url = (config.get("publish", {}) or {}).get("base_url")
    if base_url:
        feed_url = base_url.rstrip("/") + "/feed.xml"
        try:
            with httpx.Client(timeout=15.0) as client:
                feed = client.get(feed_url).text
            vols = [int(n) for n in re.findall(r"/Vol\.(\d+)-", feed)]
            if vols:
                nxt = max(vols) + 1
                if logger:
                    logger.info(
                        f"Next episode from feed: Vol.{nxt} "
                        f"(highest published is Vol.{max(vols)})"
                    )
                return nxt
        except Exception as e:
            if logger:
                logger.warning(
                    f"Couldn't read feed for numbering ({e}); "
                    f"falling back to local files."
                )

    # 3. Offline fallback — local podcast dir (may be incomplete on this machine)
    existing = [int(m.group(1)) for f in episodes_dir.glob("Vol.*-*.mp3")
                if (m := re.match(r"Vol\.(\d+)-", f.name))]
    nxt = max(existing, default=0) + 1
    if logger:
        logger.warning(
            f"Using LOCAL file numbering: Vol.{nxt}. "
            f"Verify against the feed — this machine may not have every episode. "
            f"Pass --vol N to set it explicitly."
        )
    return nxt


def generate_audio(script_segments, config, logger=None, title=None, vol=None):
    """
    Converts script segments into a single MP3 file.

    How it works:
    1. Checks ffmpeg is installed (needed for audio processing)
    2. For each line in the script, calls Fish Audio with the right voice
    3. Collects all the audio chunks
    4. Stitches them together with brief pauses between speakers
    5. Adds a gentle fade-in at the start and fade-out at the end
    6. Saves the final MP3 file

    Args:
        script_segments: List of {"speaker": "A"|"B", "text": "..."} dicts
        config: Your parsed config.yaml
        logger: Logger instance

    Returns:
        Path to the generated MP3 file
    """
    if logger is None:
        logger = setup_logging()

    # Step 1: Make sure ffmpeg is available
    check_ffmpeg()

    # Import audio libraries (pydub needs ffmpeg to work)
    from pydub import AudioSegment

    data_dir = get_data_dir()
    tts_config = config.get("tts", {})

    # Get Fish Audio API key
    api_key_env = tts_config.get("api_key_env", "FISH_API_KEY")
    api_key = os.environ.get(api_key_env)
    if not api_key:
        raise RuntimeError(
            f"Fish Audio API key not found in environment variable '{api_key_env}'.\n"
            f"Make sure it's set in your .env file at ~/.personalized-podcast/.env"
        )

    # Map speakers to Fish Audio voice reference IDs
    voice_map = {
        "A": tts_config.get("host_a_voice_id", ""),
        "B": tts_config.get("host_b_voice_id", ""),
    }

    # Per-speaker speed overrides (1.0 = 正常, 1.2 = 1.2倍速, 0.8 = 0.8倍速)
    speed_map = {
        "A": tts_config.get("host_a_speed"),
        "B": tts_config.get("host_b_speed"),
    }
    # Per-speaker temperature overrides (falls back to global tts.temperature)
    temp_map = {
        "A": tts_config.get("host_a_temperature"),
        "B": tts_config.get("host_b_temperature"),
    }

    # Validate voice IDs are set
    for speaker, voice_id in voice_map.items():
        if not voice_id:
            host_name = "Host A (Alex)" if speaker == "A" else "Host B (Sam)"
            raise RuntimeError(
                f"No voice ID set for {host_name}.\n"
                f"Browse voices at fish.audio/discovery, pick one, and add its "
                f"reference ID to config.yaml under tts.host_{speaker.lower()}_voice_id"
            )

    # Step 2: Generate audio for each segment using the Fish Audio REST API
    # NOTE: The `fishaudio` pip package is for LOCAL GPU inference, not the hosted API.
    # We call the REST API directly with httpx instead.
    logger.info(f"Generating TTS for {len(script_segments)} segments...")
    audio_chunks = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        # Persistent HTTP client — reuses connections and has generous timeout for TTS
        with httpx.Client(timeout=120.0) as client:
            for i, segment in enumerate(script_segments):
                speaker = segment["speaker"]
                text = segment["text"]
                voice_id = voice_map.get(speaker, voice_map["A"])

                speaker_name = "Alex" if speaker == "A" else "Sam"
                preview = text[:60] + "..." if len(text) > 60 else text
                logger.info(f"  Segment {i+1}/{len(script_segments)} ({speaker_name}): {preview}")

                try:
                    # Call Fish Audio REST API (docs: https://docs.fish.audio/api-reference/tts)
                    headers = {
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    }
                    # Optional model/latency tuning via config
                    model = tts_config.get("model")
                    latency = tts_config.get("latency")
                    if model:
                        headers["model"] = model
                    if latency:
                        headers["latency"] = latency

                    payload = {
                        "text": text,
                        "reference_id": voice_id,
                        "format": "mp3",
                        "mp3_bitrate": 128,
                    }
                    # per-speaker temperature beats global; falls back to global; else omit
                    temperature = temp_map.get(speaker)
                    if temperature is None:
                        temperature = tts_config.get("temperature")
                    top_p = tts_config.get("top_p")
                    if temperature is not None:
                        payload["temperature"] = float(temperature)
                    if top_p is not None:
                        payload["top_p"] = float(top_p)
                    # Per-speaker prosody speed
                    speed = speed_map.get(speaker)
                    if speed is not None and float(speed) != 1.0:
                        payload["prosody"] = {"speed": float(speed)}

                    response = client.post(FISH_AUDIO_TTS_URL, headers=headers, json=payload)

                    if response.status_code != 200:
                        error_msg = response.text[:200]
                        logger.error(f"  TTS API returned {response.status_code}: {error_msg}")

                        if "quota" in error_msg.lower() or "limit" in error_msg.lower():
                            logger.warning(
                                f"  Quota/limit hit — stitching {len(audio_chunks)} "
                                f"of {len(script_segments)} segments into a partial episode."
                            )
                            break

                        if "reference not found" in error_msg.lower():
                            raise RuntimeError(
                                f"Voice ID '{voice_id}' not found on Fish Audio.\n"
                                f"Browse https://fish.audio/discovery/ to find valid voices.\n"
                                f"The reference ID is the last part of the URL: fish.audio/m/<id>"
                            )
                        continue

                    # Save the audio chunk to a temp file
                    chunk_path = Path(tmp_dir) / f"chunk_{i:04d}.mp3"
                    chunk_path.write_bytes(response.content)
                    # Track original segment index alongside chunk path for timeline emission
                    audio_chunks.append((i, chunk_path))

                except httpx.HTTPError as e:
                    logger.error(f"  HTTP error for segment {i+1}: {e}")
                    continue
                except RuntimeError:
                    raise  # Re-raise our own RuntimeErrors (e.g. voice not found)
                except Exception as e:
                    logger.error(f"  TTS failed for segment {i+1}: {e}")
                    if "quota" in str(e).lower() or "limit" in str(e).lower():
                        logger.warning(
                            f"  Quota/limit issue — stitching {len(audio_chunks)} "
                            f"of {len(script_segments)} segments into a partial episode."
                        )
                        break
                    raise

        if not audio_chunks:
            raise RuntimeError(
                "No audio segments were generated.\n\n"
                "Common causes:\n"
                "  1. Invalid API key — check FISH_API_KEY in ~/.personalized-podcast/.env\n"
                "  2. Invalid voice IDs — browse fish.audio/discovery and update config.yaml\n"
                "  3. API quota exceeded — wait for reset or upgrade your Fish Audio plan"
            )

        # Step 3: Stitch all chunks together
        logger.info("Stitching audio segments together...")

        # Create silence gap between speakers (300ms of quiet)
        silence = AudioSegment.silent(duration=300)

        # Load and combine all chunks, tracking per-segment timestamps
        combined = AudioSegment.empty()
        timeline = []  # list of {segment_index, speaker, text, start_ms, end_ms}
        for stitch_i, (orig_idx, chunk_path) in enumerate(audio_chunks):
            chunk_audio = AudioSegment.from_mp3(str(chunk_path))
            if stitch_i > 0:
                # Add a brief silence between segments for natural pacing
                combined += silence
            start_ms = len(combined)
            combined += chunk_audio
            end_ms = len(combined)
            timeline.append({
                "segment_index": orig_idx,
                "speaker": script_segments[orig_idx]["speaker"],
                "text": script_segments[orig_idx]["text"],
                "start_ms": start_ms,
                "end_ms": end_ms,
            })

        # Step 4: Add fade effects for a polished feel
        # Gentle fade-in at the start (500ms)
        combined = combined.fade_in(500)
        # Longer fade-out at the end (1000ms) for a smooth finish
        combined = combined.fade_out(1000)

        # Step 5: Export the final MP3
        # Output to ~/podcast/Vol.{N}-{YYYY-MM-DD}[-{title}].mp3
        import re
        episodes_dir = Path.home() / "podcast"
        episodes_dir.mkdir(parents=True, exist_ok=True)
        next_vol = resolve_next_vol(config, episodes_dir, vol, logger)
        date_str = datetime.now().strftime("%Y-%m-%d")
        if title:
            safe_title = re.sub(r"[/\\:*?\"<>|]", "_", title).strip()
            filename = f"Vol.{next_vol}-{date_str}-{safe_title}.mp3"
        else:
            filename = f"Vol.{next_vol}-{date_str}.mp3"
        output_path = episodes_dir / filename

        combined.export(str(output_path), format="mp3", bitrate="128k")

        # Emit per-segment timeline JSON next to the mp3 (for intro generation)
        timeline_path = output_path.with_suffix(".timeline.json")
        timeline_payload = {
            "mp3_filename": output_path.name,
            "title": title,
            "total_duration_ms": len(combined),
            "silence_between_segments_ms": 300,
            "segments": timeline,
        }
        timeline_path.write_text(json.dumps(timeline_payload, ensure_ascii=False, indent=2))

        # Log the results
        duration_seconds = len(combined) / 1000
        duration_min = int(duration_seconds // 60)
        duration_sec = int(duration_seconds % 60)
        file_size_mb = output_path.stat().st_size / (1024 * 1024)

        logger.info(f"Audio saved: {output_path}")
        logger.info(f"Timeline saved: {timeline_path}")
        logger.info(f"Duration: {duration_min}m {duration_sec}s | Size: {file_size_mb:.1f}MB")

        return output_path


if __name__ == "__main__":
    """
    Run this directly to generate audio from a saved script:
      python speak.py --script path/to/script.json
    """
    parser = argparse.ArgumentParser(description="Generate podcast audio from a script JSON file")
    parser.add_argument("--script", required=True, help="Path to the script JSON file")
    parser.add_argument("--title", default=None, help="Optional episode title appended to filename")
    parser.add_argument("--vol", type=int, default=None,
                        help="Explicit episode number; overrides feed-based auto-numbering")
    args = parser.parse_args()

    logger = setup_logging()
    load_env()
    config = load_config()

    with open(args.script, "r") as f:
        script = json.load(f)

    logger.info(f"Loaded script with {len(script)} segments")
    output_path = generate_audio(script, config, logger, title=args.title, vol=args.vol)
    print(f"\nAudio file created: {output_path}")
