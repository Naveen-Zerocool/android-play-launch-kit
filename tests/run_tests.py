"""Offline end-to-end tests (no emulator needed).

    python tests/run_tests.py [--keep]

Copies the fixture project to a temp dir, then runs analyze -> options -> render ->
music -> video -> validate against synthetic captures, plus a negative test
that must FAIL validation.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
LK = [sys.executable, str(SKILL / "scripts" / "launchkit.py")]
sys.path.insert(0, str(SKILL / "scripts"))
from lkcommon import ffmpeg_bin, venv_python  # noqa: E402

PASSED, FAILED = [], []


def lk(*args, expect=0):
    p = subprocess.run([*LK, *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = p.returncode == expect
    name = " ".join(map(str, args[:2]))
    (PASSED if ok else FAILED).append(name)
    print(f"{'PASS' if ok else 'FAIL'}  lk {name}  (exit {p.returncode}, expected {expect})")
    if not ok:
        print((p.stdout + p.stderr)[-3000:])
    return p


def synth_png(path: Path, w, h, label, color):
    py = str(venv_python()) if venv_python().exists() else sys.executable
    code = f"""
from PIL import Image, ImageDraw
im = Image.new('RGB', ({w},{h}), {color})
d = ImageDraw.Draw(im)
for i in range(0, {h}, {h}//12):
    d.rectangle([40, i+20, {w}-40, i+{h}//14], fill=(255,255,255))
d.text((60, 60), {label!r}, fill=(0,0,0))
im.save(r'{path}')
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.check_call([py, "-c", code])


def main():
    keep = "--keep" in sys.argv
    tmp = Path(tempfile.mkdtemp(prefix="lk_test_"))
    proj = tmp / "sample-app"
    shutil.copytree(SKILL / "tests" / "fixtures" / "sample-app", proj)
    ad = proj / "play-store-assets"
    print(f"workdir: {tmp}")

    lk("doctor")  # informative only; may exit 1 if SDK missing
    PASSED.append(FAILED.pop()) if FAILED and FAILED[-1] == "doctor" else None

    lk("analyze", "--project", proj)
    prof = json.loads((ad / "app_profile.json").read_text(encoding="utf-8"))
    for k, want in (("app_name", "Plately"), ("application_id", "com.example.plately"), ("version_name", "1.2.0")):
        (PASSED if prof.get(k) == want else FAILED).append(f"analyze:{k}")
    (PASSED if len(prof["screens"]["composable_screens"]) == 3 else FAILED).append("analyze:screens")
    (PASSED if any("Billing" in h["hint"] for h in prof["policy_and_data_safety_hints"]) else FAILED).append("analyze:hints")

    # options gate must block until confirmed
    lk("options", "init", "--project", proj)
    lk("options", "check", "--project", proj, expect=1)
    opts = json.loads((ad / "launchkit-options.json").read_text(encoding="utf-8"))
    opts["confirmed_by_user"] = True
    opts["assets"] = {k: True for k in opts["assets"]}
    opts["screenshots"].update(count_per_device=4, phone_captions=True, orientation_phone="portrait",
                               orientation_tablets="landscape")
    opts["video"].update(background_music=True, music_mood="uplifting", burned_in_captions=True, srt_subtitles=True,
                         voiceover=False, voiceover_engine="none", voiceover_language_voice="none",
                         edge_tts_consent=False,
                         intro_card=True, end_card=True, target_length_seconds=32, orientation="landscape")
    opts["locales"] = ["en-US"]
    (ad / "launchkit-options.json").write_text(json.dumps(opts, indent=2), encoding="utf-8")
    lk("options", "check", "--project", proj)

    # synthetic captures (stand-ins for emulator output)
    cols = ["(255,120,80)", "(80,160,255)", "(90,200,140)", "(200,120,220)"]
    for i in range(4):
        synth_png(ad / "raw" / "phone" / f"0{i + 1}.png", 1080, 1920, f"phone {i + 1}", cols[i])
        synth_png(ad / "raw" / "tablet7" / f"0{i + 1}.png", 1920, 1080, f"tab7 {i + 1}", cols[i])
        synth_png(ad / "raw" / "tablet10" / f"0{i + 1}.png", 2560, 1440, f"tab10 {i + 1}", cols[i])
    synth_png(ad / "raw" / "icon-512.png", 512, 512, "icon", "(255,109,61)")
    shutil.copy(ad / "raw" / "icon-512.png", ad / "icon-512.png")
    ff = ffmpeg_bin("ffmpeg")
    (ad / "raw" / "clips").mkdir(parents=True, exist_ok=True)
    for n, sz in (("phone_a", "1080x1920"), ("phone_b", "1080x1920"), ("tablet10_a", "2560x1440")):
        subprocess.check_call([ff, "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={sz}:rate=30",
                               "-t", "8", "-pix_fmt", "yuv420p", str(ad / "raw" / "clips" / f"{n}.mp4")])

    design = json.loads((SKILL / "templates" / "design.example.json").read_text(encoding="utf-8"))
    design["brand"].update(primary="#FF6D3D", secondary="#E0336B", accent="#FFD166")
    design["feature_graphic"].update(screenshot_1="raw/phone/01.png", screenshot_2="raw/phone/02.png")
    design["thumbnail"].update(screenshot_1="raw/phone/01.png", screenshot_2="raw/phone/03.png")
    design["screenshots"] = {
        "phone": [{"src": f"raw/phone/0{i}.png", "caption": c} for i, c in
                  enumerate(["Your week at a glance", "Shop smarter", "Step-by-step recipes", "Track your habits"], 1)],
        "tablet7": [{"src": f"raw/tablet7/0{i}.png"} for i in range(1, 5)],
        "tablet10": [{"src": f"raw/tablet10/0{i}.png"} for i in range(1, 5)],
    }
    design["cards"] = {"intro": {"headline": "Plately", "subline": "Plan meals in minutes"},
                       "end": {"headline": "Plately", "subline": "Meal planning, simplified"}}
    (ad / "design.json").write_text(json.dumps(design, indent=2), encoding="utf-8")
    lk("render", "all", "--project", proj)

    sb = {"transition": 0.4, "music": "video/music.wav", "segments": [
        {"type": "card", "src": "video/cards/intro.png", "duration": 2.0},
        {"type": "clip", "src": "raw/clips/phone_a.mp4", "start": 0, "end": 7, "caption": "Plan your week in seconds"},
        {"type": "clip", "src": "raw/clips/phone_b.mp4", "start": 0, "end": 7, "caption": "Save recipes you love"},
        {"type": "image", "src": "raw/phone/03.png", "duration": 5, "caption": "Shopping lists build themselves"},
        {"type": "clip", "src": "raw/clips/tablet10_a.mp4", "start": 0, "end": 7, "caption": "Great on tablets"},
        {"type": "card", "src": "video/cards/end.png", "duration": 4.0}]}
    (ad / "video").mkdir(exist_ok=True)
    (ad / "video" / "storyboard.json").write_text(json.dumps(sb, indent=2), encoding="utf-8")
    # TTS gates: voiceover not selected -> refuse; edge-tts without consent -> refuse
    lk("tts", "--project", proj, "--engine", "piper", "--voice", "en_US-lessac-medium", expect=1)
    o2 = json.loads((ad / "launchkit-options.json").read_text(encoding="utf-8"))
    o2["video"]["voiceover"] = True
    (ad / "launchkit-options.json").write_text(json.dumps(o2), encoding="utf-8")
    p = lk("tts", "--project", proj, "--engine", "edge-tts", "--voice", "en-US-AriaNeural", expect=1)
    (PASSED if "not consented" in p.stderr else FAILED).append("tts:edge-consent-gate")
    o2["video"]["voiceover"] = False
    (ad / "launchkit-options.json").write_text(json.dumps(o2), encoding="utf-8")

    lk("music", "--out", ad / "video" / "music.wav", "--seconds", 32, "--mood", "uplifting")
    lk("video", "--project", proj)

    (ad / "play-store-listing-details.md").write_text("""# Listing
<!-- LK:app_name -->
Plately – Meal Planner
<!-- /LK -->
<!-- LK:short_description -->
Plan weekly meals, save recipes and build shopping lists in one place
<!-- /LK -->
<!-- LK:full_description -->
Plately helps busy households plan a week of meals in minutes.

• Weekly planner – drag recipes onto any day.
• Recipe box – save recipes with ingredients and steps.
• Smart shopping list – ingredients are grouped by aisle automatically.

Plately offers an optional subscription for extra planning features. Analytics help us improve the app.
<!-- /LK -->
<!-- LK:category -->
Food & Drink
<!-- /LK -->
<!-- LK:tags -->
Meal planner, Recipes, Shopping list
<!-- /LK -->
""", encoding="utf-8")
    (ad / "youtube-metadata.md").write_text("""# YT
<!-- LK:yt_title -->
Plately – Meal Planner and Recipe Organizer | Android app
<!-- /LK -->
<!-- LK:yt_description -->
Plan a week of meals in minutes with Plately.

00:00 Intro
00:02 Weekly planner
00:15 Shopping list
<!-- /LK -->
<!-- LK:yt_tags -->
meal planner, meal planning app, recipe organizer, plately, android app
<!-- /LK -->
""", encoding="utf-8")
    p = lk("validate", "--project", proj)
    (PASSED if "WARN video" not in p.stdout else FAILED).append("video:length>=30s")

    # ---- negative test: must fail
    (ad / "play-store-listing-details.md").write_text("""<!-- LK:app_name -->
BEST Free Meal Planner App 2026 🎉!!
<!-- /LK -->
<!-- LK:short_description -->
Download now! The #1 top meal app, 50% off today
<!-- /LK -->
<!-- LK:full_description -->
x
<!-- /LK -->
""", encoding="utf-8")
    py = str(venv_python()) if venv_python().exists() else sys.executable
    subprocess.check_call([py, "-c", f"from PIL import Image; Image.new('RGBA',(1080,1920),(1,2,3,128)).save(r'{ad / 'screenshots' / 'phone' / '05.png'}')"])
    p = lk("validate", "--project", proj, expect=1)
    for must in ("emoji", "call-to-action", "prohibited", "alpha", "30 chars"):
        hit = must in p.stdout or (must == "30 chars" and "/30 chars" in p.stdout)
        (PASSED if hit else FAILED).append(f"negative:{must}")

    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    if FAILED:
        print("failed:", FAILED)
    if keep:
        print(f"outputs kept in {ad}")
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
