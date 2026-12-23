# Code signing policy

Windows builds of Podcaster will be signed for free through the SignPath Foundation, once the project is accepted.
When they are: **Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by
[SignPath Foundation](https://signpath.org/).**

## What is signed
- Only the Windows app built by this repository's GitHub Actions workflow (`.github/workflows/app-build.yml`) from a commit on
  `main`, and published as a GitHub Release (`Podcaster-windows.zip`). Nothing built on a personal computer is signed.
- The app's own programs (`Podcaster.exe`, the `uv.exe` launcher) are built from source in this repository
  (`app/launchers/`). The other programs inside the app are unmodified open-source components, listed with their licences in
  `THIRD-PARTY-NOTICES.md`.

## Team and roles
| Role | Who |
|---|---|
| Committers and reviewers | [edenlavi1-sketch](https://github.com/edenlavi1-sketch) |
| Approvers (each signing request) | [edenlavi1-sketch](https://github.com/edenlavi1-sketch) |

Every team member uses multi-factor authentication for GitHub and for SignPath.

## Privacy
Podcaster runs on the user's PC. It sends data only for these, and says so on its screens:
- **Google Gemini API** (with the user's own key): the podcast's script, to turn it into speech. Google's terms for that key apply;
  on the free tier Google may use the text to improve its products.
- **The project's Google Form**, only if the user leaves the choice on or presses a button: the word "podcast" when a podcast is
  finished (the public counter), a rating with the user's own words, or a problem report the user has read first (no keys
  or file names). With the report's box "Also send the article's text and the script" (on by default, shown with the
  report), the report also carries that podcast's article text and script, so the author can reproduce the problem; they
  go only to the author's private form, never into a GitHub issue. Screenshots the user adds to a report go the same way.
  See `google-form-setup.md`.
- **GitHub**, when the user opens a link (the releases page, or a prefilled issue), and for **updates**: about 20 seconds
  after the start and then every 6 hours, the app asks GitHub for the newest release. The installed app downloads it only
  when the user presses "Update now". Nothing about the user is sent.
- **Hugging Face and GitHub**, only when the user chooses to download the optional extra tools.
- **The internet check:** while the app is open, an empty request to Gemini's, GitHub's and Hugging Face's addresses (at most
  once a minute) to see that they answer, so the app can warn before a step needs them. Nothing about the user is sent.

This program will not transfer any other information to other networked systems unless specifically requested by the user or
the person installing or operating it.
