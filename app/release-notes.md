## What's new in 1.3

This is a **beta**: new features arrive here first and may have rough edges. Back to the regular version any time:
Settings -> **Version and updates** -> **Updates from: Release**.

- Everything in 1.2, on the beta update channel.
- **Auto prompt (Gemini writes it for you):** an **Auto prompt** button next to Copy the prompt, in the script step, the
  improvement step, quick mode and each Lesson prep ideas prompt. Podcaster sends the prompt to Gemini with your own key
  (the one that makes the audio) and saves the answer: nothing to copy, save or paste. In quick mode (Settings -> **Auto
  prompt**, on by default) a new podcast goes from the file to the MP3 by itself, sending the check's findings back too.
  Copy and paste stays for any other chat. Not yet: the per-chat fix requests of a lesson's ideas.
- **Up to 7 files** for a new podcast (Lesson prep and Find in sources). Before a 4th file Podcaster suggests splitting
  the files into two podcasts, and past 5 it warns that a long podcast's audio may take more than a day on Gemini's free
  plan.
- **Steps as tabs:** a podcast's steps are tabs now, one open at a time; the next one opens by itself when a step ends.
  Lesson prep is the first mode offered.
- **Leading and supporting files in Lesson prep** (their own step, after the files are read): set the file you want to
  understand (a work, the class presentation, the class summary) to Leading, and the podcast is built around it: the other files come in where they matter to it.
  Where a source contradicts the leading file, or is cited for something it says differently, the podcast always talks
  about it. You choose how far it goes into the parts the leading file doesn't touch, from "not at all" to "fully". Keep
  every file on Supporting to give each one equal time, as before.
- **From a first full Lesson prep run** (a course work and four articles, to a finished 45-minute podcast):
  - **One fix request per chat:** each ideas prompt with findings has its own fix request in its box, with the findings
    named by file and paragraph (D4-P6). The chat may send back only the records it corrected; Podcaster puts them in
    place.
  - **Minutes in Hebrew and Arabic:** times were counted at the English pace. A Hebrew word carries its prefixes, so
    Hebrew is slower in words a minute: the audio's minutes and the check's minutes now follow the podcast's language.
  - **Hebrew terms in the checks:** a term with a prefix, the article or a plural ending ("סקירת ההיקף" for "סקירת
    היקף") now counts as the term, both in the ideas check and in "heard before it is explained".
  - **Lost the chat?** Under the improvement request, save the prompt and the script as files and attach both in a new
    chat with the request.
  - **Long scripts:** the chat may write a long script over several replies; paste them all into the box, in order.
  - **Translated terms in Lesson prep:** the choice is asked on the page before the audio (the audio step asked for it,
    but the page showed no box).
  - **Clearer prompts:** the ideas prompts no longer name command-line files, and say how to write several terms, what
    to do with a paragraph with no facts, and how to judge a source cited for a wider group than it studied.
  - **Fix requests** say to fix every case of a kind, not only the 15 listed, and repeat the rules a rewrite must keep.
  - **Settings:** adding a key that is already saved now says so.
- **Find in sources** (new mode): add 1-7 files and ask one question, for example "what do these say about loneliness in
  men?". Every paragraph is read for it by meaning, not by keyword, so a paragraph about widowers or fathers counts too.
  You get a short answer, the key points with where each came from, and each file's paragraphs with a quote. Paragraphs
  that only touch the question are marked "partly", for you to decide. Podcaster checks that no paragraph was skipped
  and that every quote is word for word. Ask another question of the same files at any time.
- **The podcasts page** now says what Podcaster makes: a podcast, a lesson prep or a summary to read (it named only the
  two-host podcast).
- **Summary check:** a summary is checked as text to read: contractions, a question at the end and long sentences are no
  longer counted. Arabic question marks and commas are read, a translated summary is marked as such, and a section for
  a part the article doesn't have is a clear finding instead of an error.
- **Chapters:** a finished podcast has a chapter per part, named by its ideas. Podcast players on the phone show them, and
  the player in Podcaster has a "Jump to a part" list.
- **Network drops while the audio is made:** a lost connection or a slow answer is tried again (up to 5 times) instead
  of stopping the audio step.

## What was new in 1.2

- **Modes for a new podcast:** add 1-4 files, then pick:
  - **Single file podcast:** as before.
  - **Lesson prep:** one podcast from 2-4 sources of a lesson. Give the course and the lesson's name, and the hosts say
    them and tie points to them where the sources allow.
  - **Summary:** a short text to read, keeping the article's ideas, in the podcast's language. Each paragraph ends with
    where it came from, for example "(page 8, paragraphs 5-8)", and a term the article leaves unexplained gets a short
    explanation marked as added by Podcaster.
- **My world:** a few words about your life (work, hobbies, places, family), in setup and in Settings. Now and then the
  hosts take an everyday example from them, so the podcast feels closer to you. A light touch: a few examples per podcast
  at most, never facts about you, never in a summary.
- **Translate terms?** For a podcast in another language than its article, choose once per language pair, before the
  first audio. Off (the default): the hosts say the article's own term (for example בידוד חברתי), with the translation
  in brackets the first time. On: terms are translated. Change it any time in Settings.
- **Semesters:** a sidebar on the podcasts page, with the current semester named by date (for example "Fall semester
  2026") and renamable. Courses belong to their semester, and new podcasts go into the semester you're looking at.
  Podcasts made earlier are placed by the date they were made.
- **Screenshots in problem reports:** add or paste up to 3 (Win+Shift+S, then Ctrl+V). They go only to the author.
- **Script check:** when only suggestions are left after the improvement rounds, the app no longer says "Still not fixed"
  and asks for a report: suggestions never hold the audio back, so go on to step 4.

## What was new in 1.1

- **Beta versions:** Settings -> **Version and updates** -> **Updates from: Beta** gets new features before everyone else
  (they may have rough edges). Back to **Release** installs the latest release.
- **Updates are easier to find:** "Update now" sits right beside the green bar's words, an **⬆ Update** button shows at the
  top of every screen, and Settings opens with the version and updates.
- **Setup without a key:** "Skip for now" on the key page. Reading, prompts and script checks work without a key; only a
  podcast's audio needs one, and it can be added any time in Settings.
- **Problem reports can include the article's text and the script** (a box, on by default), so the problem can be
  reproduced. They go only to the author, never into a public GitHub issue.
- **Improving the script no longer goes round in circles.** The check's findings are listed: **must fix** (the audio
  waits for these) and **should fix** (you can go on without them). A finding that comes back after the chat's fix is
  marked, the same script pasted twice is caught, and after 3 rounds Podcaster suggests sending a report and lets you
  make the podcast as it is. Fixed: a short script could never pass the closing summary's length check.
- **Requests before the audio:** the audio step shows how many requests the podcast needs and how many are left today.
  Too many? **Make what fits today** makes whole parts now, to listen to, and the rest by itself after Google's reset.
- **Closing Podcaster while the audio is made** no longer loses it: the next start goes on where it stopped (the parts
  already made are kept).
- **Time left** while the audio is made, on every screen. It learns how long a request takes on your PC.
- **Read the text** (scans and Hebrew PDFs): the page beside the text the OCR read, with the doubtful words marked;
  a "wrong -> right" table fixes them without reading the file again.
- A prompt too long to paste: **Save as a file** comes first.
- Fixed: "Try again" after a failed audio step showed "network error".
- Hebrew: the language setting says ממשק.

## What was new in 1.0

- **Podcasts in Arabic** (new and untested: please rate each Arabic podcast and say how the Arabic sounded).
- **Sources in any language.** The prompt names the podcast's language at the top and again at the end, so the script
  comes back in Hebrew, English or Arabic whatever the article's language; a translated script isn't faulted for quotes.
- **PowerPoint files** (.pptx): the slides' text and speaker notes.
- **Save the prompt as a file** to attach in a new chat (one new conversation per podcast; the improvement
  requests go in that same conversation). A prompt over 32,000 characters is too long to paste (chats cut it
  there), so it goes as a file. The prompt itself is about a fifth shorter.
- **A short script is warned about once**: make the podcast as it is, or ask the chat for a longer one. A check that finds
  things to fix no longer looks like an error.
- **Delete** an unfinished podcast from its card on the main page, or with the red button beside its title (it goes to the bin).
- **Requests used today** next to each Gemini key in Settings.
- **Ideas and requests**: a box at the bottom of the main page sends your words to the author.
- Setup: after the first key, the button says "Test and save (additional key)" and Next stands out.

## Install (Windows 10 or 11, 64-bit; no programming needed)

1. Download **Podcaster-Setup.exe** below and open it. It installs for your user only (no admin needed) and adds Podcaster
   to the Start menu and the desktop.
2. Windows may say "Windows protected your PC", because the app isn't signed yet: click **More info**, then **Run anyway**.
3. The app opens in your browser and walks you through a short setup, including a free Gemini key for the voices.

**Updates:** the installed app checks for a new version by itself and offers **Update now**; it updates and reopens.
Your settings and podcasts are kept. **Remove it:** Windows Settings -> Apps -> Podcaster -> Uninstall.

**No installer?** Download **Podcaster-windows.zip** instead (about 150 MB): right-click it, **Extract All...**, then open
**Podcaster.exe** in the new folder. The zip doesn't update itself: the app tells you when a new version is out, with a link.

The app is free and open source: the code is MIT, and the bundle as a whole is AGPL-3.0, with this repository as its source
(see THIRD-PARTY-NOTICES.md inside the app folder).

Code signing: Podcaster has applied to the [SignPath Foundation](https://signpath.org/) for free code signing of open-source
projects; once accepted, the app is signed by them. Code signing and privacy policy:
https://github.com/edenlavi1-sketch/podcaster/blob/main/CODE_SIGNING_POLICY.md
