# Instructions for Claude

- Answer concisely.
- **This repository is public.** Before every commit, check that nothing sensitive goes in:
  - no names, emails or other details of real people (the author included), and no quotes that say something personal about them;
  - no keys, tokens or passwords: they live in `.env` (never committed) or the app's settings;
  - no personal notes, private source texts, local paths with a user name, or details of anyone's PC or home;
  - rules learned from the author's feedback are written as plain rules, not as personal quotes.
  Private notes go outside the repo (`CLAUDE.local.md` says where, when it exists). Commits use the GitHub noreply address.
  The pre-push hook (`.githooks/pre-push`, on with `git config core.hooksPath .githooks`) also stops a push that carries a key,
  a real email in a commit, or any word listed in `.git/info/private-words` (a local file, never committed).
- Every download (package, model, binary, venv) goes in `downloads.md` before or right after it lands: what, where, size, why, and its status
  (used by the repo / test only, remove / rejected, with the reason). Keep `requirements.md` in step for anything the repo's tools use.
- Large downloads (models, venvs, binaries) wait for the author's go: queue them in `downloads.md` ("Queued downloads") first.
- When a subject, tool or approach is dropped or parked, record why in `decisions.md` (date, reason, what would bring it back).
