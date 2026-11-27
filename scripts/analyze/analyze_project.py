"""Static analysis of an Android project -> play-store-assets/app_profile.json.

Extracts: app module, applicationId, versions, SDK levels, signing config
presence, dependencies (+ data-safety / content hints), manifest permissions,
activities, launcher icon, strings (all locales), brand colours (XML + Compose),
screen candidates (Activities, Fragments, @Composable *Screen, nav routes),
and README excerpt. The agent reads this AND the key source files to form
its understanding of the app — this file is a starting point, not the answer.

    launchkit.py analyze --project <android-project-root>
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import asset_dir, die, log, write_json  # noqa: E402

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
SKIP_DIRS = {"build", ".gradle", ".git", ".idea", "node_modules", "play-store-assets", ".cxx", "intermediates"}

DEP_HINTS = {
    "com.android.billingclient": ("monetization", "In-app purchases / subscriptions (Play Billing)"),
    "play-services-ads": ("ads", "Contains ads (AdMob) — declare 'Contains ads' and data collection for ads"),
    "com.google.android.ump": ("ads", "User Messaging Platform consent (GDPR) present"),
    "applovin": ("ads", "AppLovin ads SDK"), "unity3d.ads": ("ads", "Unity Ads SDK"),
    "facebook": ("data", "Meta SDK — check data-safety (device IDs, analytics)"),
    "firebase-analytics": ("data", "Firebase Analytics — app interactions / device IDs collected"),
    "firebase-crashlytics": ("data", "Crashlytics — crash logs / diagnostics collected"),
    "firebase-auth": ("data", "Firebase Auth — account info (email/name) collected; needs account deletion path"),
    "firebase-firestore": ("data", "Cloud Firestore — user content stored server-side"),
    "firebase-messaging": ("feature", "Push notifications (FCM)"),
    "play-services-location": ("data", "Location — declare precise/approximate location"),
    "camera": ("feature", "Camera features (CameraX)"),
    "androidx.room": ("feature", "Local database (Room) — data stays on device"),
    "datastore": ("feature", "Local preferences (DataStore)"),
    "work-runtime": ("feature", "Background work (WorkManager) — reminders/sync"),
    "androidx.glance": ("feature", "Home-screen widgets (Glance)"),
    "health": ("data", "Health Connect / health data — sensitive, needs declaration"),
    "biometric": ("feature", "Biometric lock"),
    "retrofit": ("data", "Network API client — data may leave device"),
    "okhttp": ("data", "Network client"),
    "mlkit": ("feature", "On-device ML (ML Kit)"),
    "generativeai": ("feature", "Generative AI features — Play AI-generated content policy applies"),
    "firebase-vertexai": ("feature", "Generative AI (Vertex AI in Firebase) — AI content policy applies"),
    "firebase-ai": ("feature", "Generative AI (Firebase AI Logic) — AI content policy applies"),
    "wear": ("feature", "Wear OS support"),
}
SENSITIVE_PERMS = {
    "ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "ACCESS_BACKGROUND_LOCATION", "CAMERA",
    "RECORD_AUDIO", "READ_CONTACTS", "READ_SMS", "SEND_SMS", "READ_CALL_LOG", "READ_PHONE_STATE",
    "READ_MEDIA_IMAGES", "READ_MEDIA_VIDEO", "READ_EXTERNAL_STORAGE", "MANAGE_EXTERNAL_STORAGE",
    "QUERY_ALL_PACKAGES", "REQUEST_INSTALL_PACKAGES", "BODY_SENSORS", "POST_NOTIFICATIONS",
    "SCHEDULE_EXACT_ALARM", "USE_EXACT_ALARM", "FOREGROUND_SERVICE", "SYSTEM_ALERT_WINDOW",
    "ACCESS_MEDIA_LOCATION", "BLUETOOTH_SCAN", "NEARBY_WIFI_DEVICES",
}


def walk(root: Path, patterns):
    for p in root.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file() and any(p.match(pt) for pt in patterns):
            yield p


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def gval(text: str, key: str):
    m = re.search(rf"\b{key}\s*(?:=|\s)\s*[\"']?([\w.\-]+)[\"']?", text)
    return m.group(1) if m else None


def find_app_module(root: Path):
    for f in walk(root, ["build.gradle", "build.gradle.kts"]):
        t = read(f)
        if re.search(r"com\.android\.application|android\.application\)|alias\(libs\.plugins\.android\.application\)", t):
            return f.parent, f
    return None, None


def parse_strings(res: Path):
    out = {}
    for f in res.glob("values*/strings.xml"):
        loc = f.parent.name.replace("values", "").lstrip("-") or "default"
        try:
            tree = ET.parse(f)
        except ET.ParseError:
            continue
        d = {}
        for s in tree.getroot().findall("string"):
            if s.get("translatable") == "false" and s.get("name") != "app_name":
                continue
            d[s.get("name")] = "".join(s.itertext()).strip().replace("\\'", "'")
        out[loc] = d
    return out


def parse_colors(module: Path):
    colors = {}
    for f in walk(module, ["colors.xml", "themes.xml"]):
        try:
            for c in ET.parse(f).getroot().iter("color"):
                if c.text and c.text.strip().startswith("#"):
                    colors[c.get("name")] = c.text.strip()
        except ET.ParseError:
            pass
    for f in walk(module, ["*.kt"]):
        for m in re.finditer(r"val\s+(\w+)\s*=\s*Color\(\s*0x([0-9A-Fa-f]{8})\s*\)", read(f)):
            colors[m.group(1)] = "#" + m.group(2)[2:].upper()
    return colors


def find_icon(module: Path):
    cands = list(module.glob("src/main/ic_launcher-playstore.png"))
    for dens in ("xxxhdpi", "xxhdpi", "xhdpi"):
        for ext in ("png", "webp"):
            cands += list(module.glob(f"src/main/res/mipmap-{dens}/ic_launcher.{ext}"))
            cands += list(module.glob(f"src/main/res/mipmap-{dens}/ic_launcher_foreground.{ext}"))
    adaptive = list(module.glob("src/main/res/mipmap-anydpi*/ic_launcher.xml"))
    return {"best_raster": str(cands[0]) if cands else None,
            "adaptive_xml": str(adaptive[0]) if adaptive else None,
            "note": "Play icon must be 512x512 32-bit PNG <=1MB and a higher-res version of the launcher icon."}


def screens(module: Path):
    out = {"activities": [], "fragments": [], "composable_screens": [], "nav_routes": []}
    for f in walk(module, ["*.kt", "*.java"]):
        t = read(f)
        rel = str(f.relative_to(module))
        for m in re.finditer(r"class\s+(\w+)\s*(?:\([^)]*\))?\s*:\s*\w*(?:Activity|AppCompatActivity|ComponentActivity)\b", t):
            out["activities"].append({"name": m.group(1), "file": rel})
        for m in re.finditer(r"class\s+(\w+Fragment)\b", t):
            out["fragments"].append({"name": m.group(1), "file": rel})
        for m in re.finditer(r"@Composable\s+(?:\w+\s+)*fun\s+(\w+(?:Screen|Page|Route))\s*\(", t):
            out["composable_screens"].append({"name": m.group(1), "file": rel})
        for m in re.finditer(r"composable\s*(?:<[\w.]+>)?\s*\(\s*(?:route\s*=\s*)?\"?([\w/{}.\-]+)\"?", t):
            out["nav_routes"].append(m.group(1))
    out["nav_routes"] = sorted(set(out["nav_routes"]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    root = Path(a.project).resolve()
    if not root.is_dir():
        die(f"not a directory: {root}")
    module, gradle = find_app_module(root)
    if not module:
        die("no Android application module found (no build.gradle[.kts] applying com.android.application)")
    g = read(gradle)
    manifest = module / "src" / "main" / "AndroidManifest.xml"
    perms, acts, launcher, label, mpkg = [], [], None, None, None
    if manifest.exists():
        mr = ET.parse(manifest).getroot()
        mpkg = mr.get("package")
        for p in mr.iter("uses-permission"):
            perms.append(p.get(f"{ANDROID_NS}name", "").split(".")[-1])
        app = mr.find("application")
        if app is not None:
            label = app.get(f"{ANDROID_NS}label")
            for act in app.iter("activity"):
                n = act.get(f"{ANDROID_NS}name")
                acts.append(n)
                for f in act.iter("intent-filter"):
                    if any(c.get(f"{ANDROID_NS}name") == "android.intent.category.LAUNCHER" for c in f.iter("category")):
                        launcher = n
    strings = parse_strings(module / "src" / "main" / "res")
    deps = sorted(set(re.findall(r"(?:implementation|api|ksp|kapt)\s*\(?\s*[\"']([^\"']+)[\"']", g)))
    deps += sorted(set(re.findall(r"(?:implementation|api)\s*\(\s*libs\.([\w.]+)", g)))
    toml = root / "gradle" / "libs.versions.toml"
    toml_txt = read(toml) if toml.exists() else ""
    hint_src = " ".join(deps) + " " + toml_txt
    hints = [{"type": t, "hint": h} for key, (t, h) in DEP_HINTS.items() if key in hint_src]
    readme = next((p for p in [root / "README.md", root / "readme.md", root / "README"] if p.exists()), None)
    app_name = strings.get("default", {}).get("app_name") or (label if label and not label.startswith("@") else None)

    profile = {
        "project_root": str(root),
        "app_module": str(module.relative_to(root)) or ".",
        "gradle_file": str(gradle.relative_to(root)),
        "app_name": app_name,
        "application_id": gval(g, "applicationId") or mpkg,
        "namespace": gval(g, "namespace"),
        "version_name": gval(g, "versionName"),
        "version_code": gval(g, "versionCode"),
        "min_sdk": gval(g, "minSdk") or gval(g, "minSdkVersion"),
        "target_sdk": gval(g, "targetSdk") or gval(g, "targetSdkVersion"),
        "compile_sdk": gval(g, "compileSdk") or gval(g, "compileSdkVersion"),
        "release_signing_configured": bool(re.search(r"signingConfigs\s*\{[\s\S]*?release", g)) or "signingConfig" in g,
        "uses_compose": "compose" in hint_src.lower(),
        "manifest": {"launcher_activity": launcher, "activities": acts, "permissions": sorted(set(perms)),
                     "sensitive_permissions": sorted(set(perms) & SENSITIVE_PERMS)},
        "dependencies": deps[:200],
        "policy_and_data_safety_hints": hints,
        "icon": find_icon(module),
        "brand_colors": parse_colors(module),
        "locales": sorted(strings.keys()),
        "strings": {k: dict(list(v.items())[:400]) for k, v in strings.items()},
        "screens": screens(module),
        "readme_excerpt": read(readme)[:4000] if readme else None,
        "_next": "Agent: read key screens/viewmodels + README, then write understanding-summary.md and ASK the user to confirm.",
    }
    out = asset_dir(root) / "app_profile.json"
    write_json(out, profile)
    log(f"wrote {out}")
    log(f"app={profile['app_name']} id={profile['application_id']} v{profile['version_name']} "
        f"screens={sum(len(v) for v in profile['screens'].values())} colors={len(profile['brand_colors'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
