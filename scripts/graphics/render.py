"""Render store graphics from HTML templates with headless Chromium (Playwright),
then flatten to Play-compliant files (24-bit PNG / JPEG, no alpha, exact px).

  launchkit.py render --project P all          # everything selected in launchkit-options.json
  launchkit.py render --project P feature      # feature-graphic.png  (1024x500)
  launchkit.py render --project P screenshots  # screenshots/{phone,tablet7,tablet10}/NN.png
  launchkit.py render --project P thumbnail    # youtube-thumbnail.jpg (3840x2160, <=2 MB)
  launchkit.py render --project P cards        # video/cards/{intro,end}.png
  options: --locale xx-YY (uses localized captions; output under screenshots/<locale>/...)

Input: play-store-assets/design.json (copy templates/design.example.json and fill it).
"""
from __future__ import annotations

import argparse
import html
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
from lkcommon import GRAPHIC_TEMPLATES_DIR, asset_dir, die, log, read_json  # noqa: E402
from options import wants  # noqa: E402

FIT_JS = """
() => { for (const el of document.querySelectorAll('.headline, .sub')) {
  const box = el.parentElement; let fs = parseFloat(getComputedStyle(el).fontSize);
  while ((box.scrollHeight > box.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1) && fs > 14) {
    fs -= 2; el.style.fontSize = fs + 'px'; } } }
"""


def esc(s):
    return html.escape(str(s or ""))


def loc_text(v, locale):
    if isinstance(v, dict):
        return v.get(locale) or v.get("default") or next(iter(v.values()), "")
    return v or ""


class Renderer:
    def __init__(self, ad: Path, design: dict):
        from playwright.sync_api import sync_playwright
        self.ad = ad
        self.design = design
        self.tmp = ad / ".render"
        self.tmp.mkdir(exist_ok=True)
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch()
        b = design.get("brand", {})
        font = b.get("font", "Inter")
        self.base_vars = {
            "font": font,
            "font_link": "" if b.get("offline_fonts") else
            f'<link href="https://fonts.googleapis.com/css2?family={font.replace(" ", "+")}:wght@500;700;800&display=block" rel="stylesheet">',
            "primary": b.get("primary", "#3D5AFE"), "secondary": b.get("secondary", "#7C4DFF"),
            "accent": b.get("accent", "#00E5FF"), "text": b.get("text", "#FFFFFF"),
            "angle": str(b.get("gradient_angle", 135)), "radius": "36",
        }

    def img(self, rel):
        if not rel:
            return ""
        p = Path(rel)
        p = p if p.is_absolute() else self.ad / p
        if not p.exists():
            die(f"image not found: {p}")
        return p.resolve().as_uri()

    def render(self, template: str, vars: dict, W: int, H: int, out: Path, scale=1, fmt="png", max_bytes=None):
        v = {**self.base_vars, "W": str(W), "H": str(H), **{k: str(x) for k, x in vars.items()}}
        css = (GRAPHIC_TEMPLATES_DIR / "_base.css").read_text(encoding="utf-8")
        src = (GRAPHIC_TEMPLATES_DIR / template).read_text(encoding="utf-8").replace("{{base_css}}", css)
        for k, x in v.items():
            src = src.replace("{{" + k + "}}", x)
        f = self.tmp / f"{out.stem}.html"
        f.write_text(src, encoding="utf-8")
        page = self.browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=scale)
        try:
            page.goto(f.as_uri(), wait_until="networkidle", timeout=30000)
        except Exception:
            page.goto(f.as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready")
        page.evaluate(FIT_JS)
        png_tmp = self.tmp / f"{out.stem}.raw.png"
        page.screenshot(path=str(png_tmp), full_page=False)
        page.close()
        save_flat(png_tmp, out, fmt, max_bytes)
        return out

    def close(self):
        self.browser.close()
        self._pw.stop()


def save_flat(src: Path, out: Path, fmt="png", max_bytes=None):
    """Flatten to RGB (no alpha) and save as 24-bit PNG or JPEG under max_bytes."""
    from PIL import Image
    im = Image.open(src)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (0, 0, 0))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "jpg":
        q = 92
        while True:
            im.save(out, "JPEG", quality=q, optimize=True, progressive=True)
            if not max_bytes or out.stat().st_size <= max_bytes or q <= 55:
                break
            q -= 6
    else:
        im.save(out, "PNG", optimize=True)
    log(f"  wrote {out} {im.size[0]}x{im.size[1]} ({out.stat().st_size // 1024} KB)")


def shots_for(design, device):
    return design.get("screenshots", {}).get(device, [])


def do_feature(r: Renderer, locale):
    fg = r.design.get("feature_graphic", {})
    phone = shots_for(r.design, "phone")
    s1 = fg.get("screenshot_1") or (phone[0]["src"] if phone else None)
    s2 = fg.get("screenshot_2") or (phone[1]["src"] if len(phone) > 1 else s1)
    if not s1:
        die("feature graphic needs at least one raw phone screenshot")
    head = loc_text(fg.get("headline"), locale)
    r.render("feature_graphic.html", {
        "headline": esc(head), "subline": esc(loc_text(fg.get("subline"), locale)),
        "headline_size": 52 if len(head) < 24 else 44, "shot1": r.img(s1), "shot2": r.img(s2), "radius": "22",
    }, 1024, 500, r.ad / out_name("feature-graphic.png", locale))


def out_name(name, locale):
    return name if not locale else f"{locale}/{name}"


def do_screens(r: Renderer, opts, locale):
    from PIL import Image
    sc = opts.get("screenshots", {}) if opts else {}
    for device, key in (("phone", "phone_screenshots"), ("tablet7", "tablet7_screenshots"),
                        ("tablet10", "tablet10_screenshots")):
        if opts and not wants(opts, f"assets.{key}"):
            log(f"skip {device} screenshots (not selected)")
            continue
        items = shots_for(r.design, device)
        if not items:
            log(f"no {device} screenshots listed in design.json — skipped")
            continue
        base = r.ad / "screenshots" / (locale or "") / device
        if base.exists():
            shutil.rmtree(base)
        captions = device == "phone" and (not opts or wants(opts, "screenshots.phone_captions"))
        for i, it in enumerate(items[:8], 1):
            src = Path(it["src"]) if Path(it["src"]).is_absolute() else r.ad / it["src"]
            if not src.exists():
                die(f"screenshot not found: {src}")
            out = base / f"{i:02d}.png"
            cap = loc_text(it.get("caption"), locale)
            if not captions or not cap:
                save_flat(src, out)  # raw real UI, exact device geometry from `emulator prep`
                continue
            w, h = Image.open(src).size
            W, H = (1080, 1920) if h >= w else (1920, 1080)
            band = int(H * 0.19)
            shot_h = H - band - (40 if h >= w else 60)
            shot_w = int(shot_h * w / h)
            if shot_w > W - 80:
                shot_w = W - 80
                shot_h = int(shot_w * h / w)
            sub = loc_text(it.get("sub"), locale)
            r.render("screenshot_frame.html", {
                "caption": esc(cap), "sub_html": f'<div class="sub">{esc(sub)}</div>' if sub else "",
                "band_h": band, "pad": 70, "caption_size": 76 if h >= w else 64, "sub_size": 38,
                "shot_top": band + 10, "shot_w": shot_w, "shot_h": shot_h, "shot": src.resolve().as_uri(),
                "radius": "44",
            }, W, H, out)


def do_thumb(r: Renderer, locale):
    th = r.design.get("thumbnail", {})
    phone = shots_for(r.design, "phone")
    s1 = th.get("screenshot_1") or (phone[0]["src"] if phone else None)
    s2 = th.get("screenshot_2") or (phone[1]["src"] if len(phone) > 1 else s1)
    if not s1:
        die("thumbnail needs a phone screenshot")
    icon = r.design.get("brand", {}).get("icon")
    r.render("yt_thumbnail.html", {
        "headline": esc(loc_text(th.get("headline"), locale)), "subline": esc(loc_text(th.get("subline"), locale)),
        "headline_size": 130, "shot1": r.img(s1), "shot2": r.img(s2), "radius": "40",
        "icon_html": f'<img class="icon" src="{r.img(icon)}">' if icon else "",
    }, 1920, 1080, r.ad / out_name("youtube-thumbnail.jpg", locale), scale=2, fmt="jpg", max_bytes=2_000_000)


def do_cards(r: Renderer, opts, locale):
    cards = r.design.get("cards", {})
    portrait = opts and opts.get("video", {}).get("orientation") == "portrait"
    W, H = (1080, 1920) if portrait else (1920, 1080)
    icon = r.design.get("brand", {}).get("icon")
    for name, key in (("intro", "video.intro_card"), ("end", "video.end_card")):
        if opts and not wants(opts, key):
            log(f"skip {name} card (not selected)")
            continue
        c = cards.get(name)
        if not c:
            continue
        r.render("title_card.html", {
            "headline": esc(loc_text(c.get("headline"), locale)), "subline": esc(loc_text(c.get("subline"), locale)),
            "headline_size": 110, "sub_size": 48, "icon_size": 220,
            "icon_html": f'<img class="icon" src="{r.img(icon)}">' if icon else "",
        }, W, H, r.ad / "video" / "cards" / (locale or "") / f"{name}.png")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["all", "feature", "screenshots", "thumbnail", "cards"])
    ap.add_argument("--project", required=True)
    ap.add_argument("--locale")
    ap.add_argument("--design", help="defaults to play-store-assets/design.json")
    a = ap.parse_args()
    ad = asset_dir(a.project)
    design = read_json(a.design or ad / "design.json")
    if not design:
        die(f"design.json missing — copy templates/design.example.json to {ad / 'design.json'} and fill it")
    opts = read_json(ad / "launchkit-options.json")
    if opts is None:
        die("launchkit-options.json missing — run the options gate first (launchkit.py options init)")
    if opts.get("confirmed_by_user") is not True:
        die("options not confirmed by user — run `launchkit.py options check`")
    r = Renderer(ad, design)
    try:
        if a.what in ("all", "feature") and wants(opts, "assets.feature_graphic"):
            do_feature(r, a.locale)
        if a.what in ("all", "screenshots"):
            do_screens(r, opts, a.locale)
        if a.what in ("all", "thumbnail") and wants(opts, "assets.youtube_thumbnail"):
            do_thumb(r, a.locale)
        if a.what in ("all", "cards") and wants(opts, "assets.promo_video"):
            do_cards(r, opts, a.locale)
    finally:
        r.close()
    log("render done — now LOOK at every output image and fix anything off, then run validate.")


if __name__ == "__main__":
    main()
