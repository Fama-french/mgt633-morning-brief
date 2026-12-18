"""Generate per-scene narration audio with macOS `say` (Ava, Enhanced quality), convert
to WAV, measure duration via the ffmpeg binary bundled by imageio-ffmpeg. No network, no cost.

Usage: .venv/bin/python video/production/generate_voiceover.py
"""
import json
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

from script import SCENES

ROOT = Path(__file__).resolve().parents[2]
AUDIO_DIR = Path(__file__).resolve().parent / "audio"
AUDIO_DIR.mkdir(exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "Ava (Enhanced)"
RATE = 88  # calibrated empirically to ~140 actual wpm with this voice/engine


def ffmpeg_duration(path: Path) -> float:
    r = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        raise RuntimeError(f"could not parse duration for {path}:\n{r.stderr}")
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def main():
    manifest = []
    total = 0.0
    for scene in SCENES:
        aiff = AUDIO_DIR / f"{scene['id']}.aiff"
        wav = AUDIO_DIR / f"{scene['id']}.wav"
        subprocess.run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(aiff), scene["text"]], check=True)
        subprocess.run([FFMPEG, "-y", "-i", str(aiff), "-ar", "44100", "-ac", "1", str(wav)],
                       check=True, capture_output=True)
        dur = ffmpeg_duration(wav)
        words = len(scene["text"].split())
        wpm = words / (dur / 60)
        manifest.append({"id": scene["id"], "label": scene["label"], "wav": str(wav.relative_to(ROOT)),
                          "duration_s": round(dur, 2), "words": words, "wpm": round(wpm, 1)})
        total += dur
        print(f"{scene['id']:30s} {dur:6.2f}s  {words:4d} words  {wpm:6.1f} wpm")

    print(f"\nTOTAL narration: {total:.2f}s ({total/60:.2f} min)")
    (Path(__file__).resolve().parent / "voiceover_manifest.json").write_text(
        json.dumps({"scenes": manifest, "total_s": round(total, 2)}, indent=2)
    )


if __name__ == "__main__":
    main()
