# Emulator setup: guiding the user

**Never give setup steps from memory.** Tools, package names and UI menus change. Before telling the user how to install anything:

1. Fetch the official pages **live**, using your web fetch or browser tool:
   - Android Studio download and install: https://developer.android.com/studio/install
   - SDK command-line tools (sdkmanager): https://developer.android.com/tools/sdkmanager
   - Create and manage AVDs: https://developer.android.com/studio/run/managing-avds
   - Emulator from the command line: https://developer.android.com/studio/run/emulator-commandline
   - Hardware acceleration (Windows, Linux): https://developer.android.com/studio/run/emulator-acceleration
   - JDK for Gradle: https://developer.android.com/build/jdks
2. Pull out the current steps for the user's OS. `doctor` prints the OS and the missing pieces.
3. Give the user short, numbered steps and **cite the URL and the date you checked it**.
4. Wait for them to confirm, then re-run `launchkit.py doctor`.

## What the user installs vs what the agent does
| Item | Who | Why |
|---|---|---|
| Android Studio or SDK command-line tools, platform-tools, emulator | **User** | Large system install with licence acceptance |
| A system image (`sdkmanager "system-images;android-XX;google_apis;x86_64"`) | **User**, or the agent with explicit consent | Several GB download plus licence acceptance |
| Hardware acceleration (WHPX, Hyper-V, KVM) | **User** | OS or admin setting |
| Creating AVDs, booting, `wm size`, demo mode | Agent (`launchkit.py emulator ...`) | User-space, reversible |
| Python venv packages and Playwright Chromium | Agent (`launchkit.py install`) | User-space, official sources |

## Profiles the skill creates
`launchkit.py emulator create --profile <p>` picks the newest installed google_apis image and the best device definition available. `prep` then forces the exact capture geometry:

| Profile | Device definition (first one available) | Portrait | Landscape | Density |
|---|---|---|---|---|
| phone | pixel_8 / 7 / 6 / 5 / 4 | 1080×1920 | 1920×1080 | 420 |
| tablet7 | Nexus 7 2013 / Nexus 7 | 1080×1920 | 1920×1080 | 280 (sw ≈ 617dp) |
| tablet10 | pixel_tablet / Nexus 10 / pixel_c | 1440×2560 | 2560×1440 | 320 (sw ≈ 720dp) |

Existing AVDs that the user already has are fine too. Pass `--avd <name>` to `boot`, and `prep` resizes them.

## Common problems
- **The emulator won't start (acceleration):** fetch the acceleration page above live and walk the user through it.
- **Boot timeout:** read `~/.launchkit-emulator-<avd>.log`. Try `--window` to see the screen, or cold-boot with `emulator -avd X -no-snapshot-load`.
- **Screenshots come out black:** the app sets `FLAG_SECURE`. Ask the user whether a capture build without it is OK. Never ship that change.
- **The app's layout looks wrong after `wm size`:** some apps lock orientation. Use the profile's natural orientation, or rotate with the flow `rotate` action.
- Always run `launchkit.py emulator reset --serial S` afterwards to restore the device.
