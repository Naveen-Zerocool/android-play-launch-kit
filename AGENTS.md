# AGENTS.md: android-play-launch-kit

This folder is an **agent skill** that creates Google Play launch assets for Android apps. It works with any coding agent: Claude Code, Codex, Cursor, Gemini CLI, Copilot, Aider and others. Everything runs through plain Python CLIs, with no vendor-specific tools.

## Instructions for any agent
1. When the user asks for Play Store / Google Play launch assets, store screenshots, a feature graphic, a promo video, a YouTube thumbnail or metadata, or ASO listing copy for an Android app, **read [SKILL.md](SKILL.md) in full and follow its workflow exactly.** It is the single source of truth.
2. The entry point is `python <this-folder>/scripts/launchkit.py <command>`. Run `help` to list commands.
3. Non-negotiables, repeated here in case you skim:
   - **Check policy live.** Fetch the URLs in `scripts/policy/policy_sources.json` on every run.
   - **Gate 1:** present your understanding of the app (`understanding-summary.md`) and wait for the user's approval.
   - **Gate 2:** ask which assets and features to generate (`launchkit-options.json`), and generate only those.
   - Use real UI only, from a fresh release build on an emulator. No device frames, no promo, ranking or price words, no CTAs, no badges.
   - Only install user-space dependencies (`launchkit.py install`). For system tools, fetch the official docs live and guide the user.
   - Never upload or publish anything. The user does the uploads.
   - **Accuracy over persuasion (Deceptive Behavior policy).** Every claim in all copy, captions and video text must be visible to a brand-new user of the submitted build. Build `claims.json` from the code, trace every copy unit to a claim (`launchkit.py claims extract` / `check`), disclose ads, in-app purchases, account and internet needs, and label limited features where they're mentioned. Unproven claims go to the user, who keeps or drops them.
   - **Gate 3:** self-review with `claims review` (in a fresh-context subagent if you can), show the user `policy-review.md`, and run `claims approve` only after they explicitly approve. `validate` fails until then.
4. Ask questions with whatever mechanism your agent has. If it has none, ask in chat and wait.

## Using this skill from another project
- **Claude Code:** copy or symlink this folder to `~/.claude/skills/android-play-launch-kit/` (personal) or `<project>/.claude/skills/android-play-launch-kit/` (project). Claude Code discovers it through `SKILL.md`.
- **Codex, Cursor, Gemini CLI and others:** add this line to the target project's `AGENTS.md` (or `GEMINI.md`, or `.cursor/rules`):
  > For Google Play launch assets, read and follow `<absolute path>/android-play-launch-kit/SKILL.md`.
