# Checklists

Two lists: one before every push, one every so often (things outside the repo that can change without notice).

## 1. Before every push

### Automatic (`.githooks/pre-push`)
Turned on once per clone: `git config core.hooksPath .githooks` (done on the author's PC, 2026-12-22). It stops the
push when a step fails. Skip it once with `git push --no-verify` (not recommended).

1. No Gemini key (`AIza...`) in the tracked files (the tests' fake keys are left out).
2. The page's JavaScript parses (`node --check app/ui/*.js`; skipped when Node isn't installed).
3. Every test passes (`python -m unittest discover tests`, about 1-2 min). Set `PYTHON` to use another Python.

### By hand
- [ ] New downloads are in `downloads.md`, and `requirements.md` matches what the tools use (`CLAUDE.md`).
- [ ] Anything dropped or parked has its row in `decisions.md` (date, reason, what would bring it back).
- [ ] New screen words exist in every screen language (`app/ui/app.js`: en, he, ar).
- [ ] `tbd.md` holds only what is still to add: done items leave it, new ideas go in its table.
- [ ] A change to `tools/` was approved (`changes-needed-in-code.md`): the app runs the tools unchanged.

## Releasing a new version
Every push to `main` that touches `app/`, `tools/`, `skills/` or `tests/` builds and publishes a release
(`.github/workflows/app-build.yml`): pushing is releasing. The version is `MAJOR.MINOR` from `app/VERSION`, then the
build's run number (1.0.57). Installed apps update to any higher version.
- [ ] Work on a branch; merge into `main` only what should ship.
- [ ] `app/VERSION`: raise MINOR for new features (1.0 -> 1.1), MAJOR for a big change (1.4 -> 2.0). A fix-only push may keep
  it: the run number still makes the version new.
- [ ] `app/release-notes.md`: its first heading is "What's new in MAJOR.MINOR" (a test checks it matches `app/VERSION`),
  with what users will notice, in plain words.
- [ ] Section 1 above, and section 2 when the last run of it is over a month old.
- [ ] Click through the screens that changed (a throwaway copy of the app with its own settings, fake keys and no form).
- [ ] After the push: the build on GitHub is green and the release has the installer, the zip and the update feed.

### A beta (since 2026-12-23)
Pushing to the `beta` branch builds a **pre-release** on Velopack's `beta` channel: version `MAJOR.MINOR.RUN-beta`,
files `Podcaster-Beta-Setup.exe` and `Podcaster-Beta-windows.zip`, never marked "latest". Apps set to **Updates from: Beta**
(Settings), or installed from a beta, update to it; apps on Release don't see it. Features still in beta show only there
(`beta_features()` in `app/server.py`; `PODCASTER_BETA=1` in a dev copy).
- [ ] Merge `main` into `beta` first, so a beta is never behind the release.
- [ ] `app/VERSION` on `beta`: the next MINOR (1.1 released -> 1.2 on beta), and its "What's new" in `app/release-notes.md`.
- [ ] A feature graduates by merging it to `main` and removing its `beta_features()` check.
- [ ] Run the tests with TMP/TEMP on a short 8.3 path at least once before a push that changes paths: GitHub's runner has one
  (`RUNNER~1`), and a resolved path compared with an unresolved one fails only there (the 1.1 build, 2026-12-23).

## 2. Every so often (monthly, and before sharing a new build)
By hand for now. Running these by themselves is in `tbd.md` (periodic check).

**Gemini (the voices)**
- [ ] The model the tools use (`gemini-3.8-flash-tts`, `tools/render_gemini.py`) still has a free tier on Google's pricing
  page (ai.google.dev/gemini-api/docs/pricing) and no shutdown date on the deprecations page
  (ai.google.dev/gemini-api/docs/deprecations). Price changes on the paid tier (like the one on 2027-01-01) don't affect
  us. If the free tier ends or shrinks, move M4 in `tbd.md` (local voice AI) up and update the key panel's note (`gemini_policy`).
- [ ] The free daily limit is still about 10 audio requests (the app's texts `free_note`, `key_free`, `q_audio`).
- [ ] The key test still works (`/api/keys/test` calls `generativelanguage.googleapis.com/v1beta/models`).

**Links the app opens**
- [ ] The key video still plays and still matches AI Studio's screens (`KEY_VIDEO` in `app/ui/app.js`, YouTube `JdKcFCLotZY`).
- [ ] aistudio.google.com/apikey is still where keys are made.
- [ ] The chat links open: claude.ai/new, chatgpt.com, gemini.google.com/app.
- [ ] The "Report on GitHub" link opens a new issue (`app/server.py`, `issues/new`).
- [ ] The Google Form takes a test row (the counter and the ratings, `app/counter.json`, `google-form-setup.md`).

**Downloads the app offers (Extras)**
- [ ] The audio.cpp release zip and the Hugging Face model files still download (`app/extras.py`), with the same sha256.

**The build**
- [ ] The app build on GitHub (`.github/workflows/app-build.yml`) is green on `main`.
- [ ] Security advisories for the pinned packages (`requirements.md`, `app/requirements-app.txt`).
