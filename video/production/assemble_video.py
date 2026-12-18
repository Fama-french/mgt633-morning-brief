"""Assemble the final Morning Brief demo video from real narration audio,
a real Playwright-recorded app walkthrough, and HTML/CSS title-card graphics.
No invented footage, no invented numbers. Produces video/Morning_Brief_Demo.mp4
and video/Morning_Brief_Demo.srt.
"""
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
AUDIO_DIR = HERE / "audio"
ASSETS = HERE / "assets"
WORK = HERE / "work"
WORK.mkdir(exist_ok=True)
CAPTURE = next((HERE / "captures").glob("*.webm"))
W, H, FPS = 1920, 1080, 30

manifest = json.loads((HERE / "voiceover_manifest.json").read_text())
durations = {s["id"]: s["duration_s"] for s in manifest["scenes"]}
marks = json.loads((HERE / "captures" / "marks.json").read_text())
from script import SCENES
texts = {s["id"]: s["text"] for s in SCENES}


def run(cmd):
    r = subprocess.run([FFMPEG, "-y", *cmd], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {' '.join(cmd)}\n{r.stderr[-3000:]}")


def image_clip(path, duration, out):
    run(["-loop", "1", "-i", str(path), "-t", f"{duration:.3f}",
         "-vf", f"scale={W}:{H},fps={FPS}", "-pix_fmt", "yuv420p", str(out)])


def video_subclip(start, end, out, hold_to=None, hold="end"):
    """Extract [start,end] from the real capture; optionally pad by freezing
    the first/last frame so the clip reaches hold_to seconds total."""
    raw = WORK / f"raw_{out.stem}.mp4"
    run(["-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(CAPTURE),
         "-vf", f"scale={W}:{H},fps={FPS}", "-pix_fmt", "yuv420p", str(raw)])
    if hold_to is None:
        raw.rename(out)
        return
    pad = max(0.0, hold_to - (end - start))
    if pad <= 0.01:
        raw.rename(out)
        return
    if hold == "end":
        run(["-i", str(raw), "-vf", f"tpad=stop_mode=clone:stop_duration={pad:.3f}", str(out)])
    else:
        run(["-i", str(raw), "-vf", f"tpad=start_mode=clone:start_duration={pad:.3f}", str(out)])
    raw.unlink()


def concat_videos(paths, out):
    listfile = WORK / f"{out.stem}_list.txt"
    listfile.write_text("".join(f"file '{p.resolve()}'\n" for p in paths))
    run(["-f", "concat", "-safe", "0", "-i", str(listfile), "-c", "copy", str(out)])


def mux(video, audio, out):
    run(["-i", str(video), "-i", str(audio), "-c:v", "libx264", "-preset", "medium",
         "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-shortest",
         "-pix_fmt", "yuv420p", str(out)])


# ---- Scene 1: The problem — cover card, then real app load, held ----
d = durations["01_problem"]
image_clip(ASSETS / "s_cover.png", 4.0, WORK / "s1_a.mp4")
video_subclip(marks["app_loaded"], marks["daniel_default_seen"], WORK / "s1_b.mp4", hold_to=d - 4.0)
concat_videos([WORK / "s1_a.mp4", WORK / "s1_b.mp4"], WORK / "s1_video.mp4")

# ---- Scene 2: How it works — pipeline diagram, static ----
d = durations["02_how_it_works"]
image_clip(ASSETS / "s_pipeline.png", d, WORK / "s2_video.mp4")

# ---- Scene 3: The signature moment — Maya, the real switch, Daniel ----
d = durations["03_signature_moment"]
maya_hold, transition_hold, daniel_hold = 27.0, 10.0, d - 27.0 - 10.0
video_subclip(marks["maya_switched"], marks["maya_sources_visible"], WORK / "s3_a.mp4", hold_to=maya_hold, hold="end")
video_subclip(marks["maya_sources_visible"], marks["daniel_switched_back"], WORK / "s3_b.mp4", hold_to=transition_hold, hold="end")
video_subclip(marks["daniel_switched_back"], marks["daniel_top_story_visible"], WORK / "s3_c.mp4", hold_to=daniel_hold, hold="end")
concat_videos([WORK / "s3_a.mp4", WORK / "s3_b.mp4", WORK / "s3_c.mp4"], WORK / "s3_video.mp4")

# ---- Scene 4: Trust and safety — explainer card, then real review queue ----
d = durations["04_trust_and_safety"]
card_hold = 20.0
video_hold = d - card_hold
image_clip(ASSETS / "s_defense.png", card_hold, WORK / "s4_a.mp4")
video_subclip(marks["review_queue_start"], marks["review_detail_visible"], WORK / "s4_b.mp4", hold_to=video_hold, hold="end")
concat_videos([WORK / "s4_a.mp4", WORK / "s4_b.mp4"], WORK / "s4_video.mp4")

# ---- Scene 5: A real failure, measured — before/after card, static ----
d = durations["05_real_failure"]
image_clip(ASSETS / "s_before_after.png", d, WORK / "s5_video.mp4")

# ---- Scene 6: Economics — cost card, static ----
d = durations["06_economics"]
image_clip(ASSETS / "s_economics.png", d, WORK / "s6_video.mp4")

# ---- Scene 7: Limits and conclusion — profile, behind the scenes, outro card ----
d = durations["07_limits_and_conclusion"]
profile_hold, bts_hold = 8.0, 10.0
outro_hold = d - profile_hold - bts_hold - 0.0
video_subclip(marks["profile_visible"], marks["profile_visible"] + 0.2, WORK / "s7_a.mp4", hold_to=profile_hold, hold="end")  # near-static hold on My Profile
video_subclip(marks["profile_visible"], marks["behind_scenes_visible"], WORK / "s7_b.mp4", hold_to=bts_hold, hold="end")
image_clip(ASSETS / "s_outro.png", outro_hold, WORK / "s7_c.mp4")
concat_videos([WORK / "s7_a.mp4", WORK / "s7_b.mp4", WORK / "s7_c.mp4"], WORK / "s7_video.mp4")

# ---- Mux each scene's video with its narration, then concat the whole film ----
scene_ids = ["01_problem", "02_how_it_works", "03_signature_moment", "04_trust_and_safety",
             "05_real_failure", "06_economics", "07_limits_and_conclusion"]
final_clips = []
srt_lines = []
t_cursor = 0.0


def fmt_ts(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int((s - int(s)) * 1000):03d}"


def split_caption(text, duration, max_chars=84):
    words = text.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(" ".join(cur)) > max_chars:
            chunks.append(" ".join(cur[:-1]))
            cur = [w]
    if cur:
        chunks.append(" ".join(cur))
    per = duration / len(chunks)
    return [(c, per) for c in chunks]


idx = 1
for sid in scene_ids:
    scene_num = {"01_problem": 1, "02_how_it_works": 2, "03_signature_moment": 3,
                 "04_trust_and_safety": 4, "05_real_failure": 5, "06_economics": 6,
                 "07_limits_and_conclusion": 7}[sid]
    video_path = WORK / f"s{scene_num}_video.mp4"
    audio_path = AUDIO_DIR / f"{sid}.wav"
    out_path = WORK / f"final_{sid}.mp4"
    mux(video_path, audio_path, out_path)
    final_clips.append(out_path)

    for caption, dur in split_caption(texts[sid], durations[sid]):
        srt_lines.append(f"{idx}\n{fmt_ts(t_cursor)} --> {fmt_ts(t_cursor + dur)}\n{caption}\n")
        t_cursor += dur
        idx += 1

concat_videos(final_clips, HERE.parent / "Morning_Brief_Demo.mp4")
(HERE.parent / "Morning_Brief_Demo.srt").write_text("\n".join(srt_lines))

total = sum(durations.values())
print(f"Assembled video/Morning_Brief_Demo.mp4 — narration total {total:.2f}s ({total/60:.2f} min)")
