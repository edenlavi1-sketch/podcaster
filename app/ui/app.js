// Podcaster UI (design-ui.md sections 1 and 8). Plain JavaScript, no build step, nothing downloaded.
// Every action calls the local server (app/server.py), which runs the repo's tools unchanged.
"use strict";

const HASH = new URLSearchParams(location.hash.slice(1));   // #t=TOKEN[&w=podcast][&v=settings|setup]
const TOKEN = HASH.get("t") || sessionStorage.getItem("podcaster-token") || "";
if (TOKEN) { sessionStorage.setItem("podcaster-token", TOKEN); history.replaceState(null, "", location.pathname); }

// Google Cloud's own video "Get Your Gemini API Key in Google AI Studio" (1:33). START/END in seconds pick the part to play.
const KEY_VIDEO = { id: "JdKcFCLotZY", start: 0, end: 93 };
// The author's "Buy me a coffee" page. Empty: the button stays hidden.
const COFFEE_URL = "";

// ------------------------------------------------------------------ words (English, Hebrew)
const WORDS = {
  en: {
    nav_home: "Podcasts", nav_settings: "Settings", save: "Save", cancel: "Cancel", job_log: "Details", back: "Back", next: "Next", skip: "Skip",
    home_title: "Your podcasts", home_sub: "Turn 1-7 lesson files into a checked podcast, a lesson prep or a summary to read.",
    home_sub_beta: "Turn 1-7 lesson files into a checked podcast, a lesson prep, a summary to read, or everything they say on one question.",
    no_works: "No podcasts yet. Start with a file above.",
    pill_text: "Text", pill_script: "Script", pill_ready: "Checked", pill_audio: "Audio",
    s1: "Text in", s2: "Write the script", s3: "Improve the script", s4: "Audio",
    st_todo: "Not started", st_done: "Done", st_attention: "Can be better", st_wait: "After the step before", st_running: "Working…",
    pdf_pages: "Pages (e.g. 2-13; empty = all)", pdf_lang: "Language of the document", lang_he: "Hebrew", lang_en: "English", lang_ar: "Arabic (new)",
    pdf_repair: "Repair common OCR mistakes (recommended)", pdf_scan: "This PDF is a scan: its text will be read by OCR, which can take a few minutes.",
    pdf_hebrew_note: "Hebrew PDFs are read page by page by OCR (more reliable than their text layer).",
    import: "Import", paragraphs: (p, b) => `${p} paragraphs in ${b} part(s).`, show_text: "Show the text", hide_text: "Hide the text",
    rv_open: (n) => (n ? `Read the text: ${n} place${n === 1 ? "" : "s"} to check` : "Read the text"),
    rv_open_sub: "Optional: the page beside the text read from it, with the words the OCR is unsure of. Best done before you write the script.",
    rv_title: "Read the text", rv_back: "Back to the podcast",
    rv_sub: "The page as the OCR saw it, beside the text it read. Words the OCR is unsure of are marked. Click a wrong word to add it to the corrections, type the right one, then save: the text is tidied again from what the OCR already read (no new OCR, a few seconds).",
    rv_sub_he: "Marked: Latin letters inside Hebrew text (usually a Hebrew word read wrongly). A correction replaces that exact text everywhere it appears: for a short word, take the word next to it too.",
    rv_page_opt: (n, k) => `Page ${n}${k ? ` · ${k} to check` : ""}`, rv_prev: "Previous page", rv_next: "Next page",
    rv_printed: (p) => `printed page ${p}`, rv_doubts: "Words the OCR is unsure of on this page:", rv_no_doubts: "Nothing doubtful on this page.",
    rv_flagged: "Paragraphs to check on this page:",
    rv_flags: { fragment: "a very short piece", cut: "does not end like a sentence (the text may be cut)", mid: "starts in the middle of a sentence (text before it is missing or out of place)",
      junk: "broken characters", unknown: (p) => `${p} unknown words` },
    rv_click_hint: "Click a word to correct it, or select several words and press “Add the selection”.",
    rv_fixes: "Corrections", rv_wrong: "Wrong", rv_right: "Right", rv_add: "Add a row", rv_add_sel: "Add the selection", rv_remove: "Remove",
    rv_right_ph: "the right text", rv_skip_note: "A row with no right text is not saved.",
    rv_save: "Save and read again", rv_save_note: "Only the tidying and the prompt run again: the pages are not read by OCR again. It takes a few seconds.",
    rv_saved: "Corrections saved, and the text was read again.",
    rv_found: "fixed", rv_found_n: (n) => `fixed in ${n} place${n === 1 ? "" : "s"}`, rv_not_found: "not found in the text: check the spelling",
    rv_locked: "The script was already written from this text, so the text can't change now (it would change the paragraph numbers the script points to). To use corrections, make another podcast from this article.",
    rv_noocr: "This document's OCR isn't all kept, so it can't be read again without a new OCR.",
    rv_noreview: "Nothing to review: this text didn't come from OCR.",
    rv_auto: (n) => `Changed automatically (${n})`, rv_auto_sub: "Spelling mistakes the tidying fixed by itself, for you to know.",
    rv_notes: (n) => `What the automatic repairs changed (${n})`, rv_no_pic: "No picture for this page.", rv_zoom: "Click the picture to zoom in or out",
    open_folder: "Open folder",
    copy_big: "Copy the prompt", copy_sub: "Then paste it into a new AI chat and send it.", new_chat: "Start a new chat for each podcast: paste the prompt, or attach the saved file, as the first message of a new conversation, so nothing from an earlier chat mixes in. Then send the improvement requests in that same conversation.", save_prompt: "Save as a file", save_sub: "Or save it and attach the file in a new chat.", long_prompt: (n) => `This prompt is long (${n} characters): pasting can cut it short. Save it as a file and attach the file in the chat instead.`, no_paste: (n) => `This prompt is too long to paste (${n} characters; chats cut pasted text at 32,000). Save it as a file and attach the file in the chat.`, no_paste_btn: "Too long to paste: save it as a file",
    copied: "Copied. Paste it into the chat (Ctrl+V) and send.", chats: "Open a chat:",
    paste_answer: "Paste the AI's whole answer here (written in several replies? paste them all, in order)", save_answer: "Save and check",
    script_saved: (n, title) => `Script saved: ${n} turns${title ? ` · “${title}”` : ""}.`, new_answer: "Paste a new answer instead",
    empty_answer: "Paste the AI's answer first.",
    imp_ready: "Your script is ready: it passed every check.",
    must_title: "Must fix before the audio", should_title: "Should fix (you can go on to the audio without them)",
    again_n: (n) => `found ${n} times in a row`, rounds_note: (n, lim) => `Improvement round ${n} of ${lim}.`,
    same_script: "The chat sent back the same script, word for word: nothing changed. If you pasted its newest answer, the chat can't fix what's listed: see the list.",
    should_repeat: "The chat didn't manage these suggestions. That's fine: go on to the audio (step 4).",
    stuck_title: (n) => `Still not fixed after ${n} rounds`,
    stuck_sub: "By now the chat should have fixed these, so the problem is most likely in Podcaster's check, not in your script or the chat. Please send a report: it holds only the check's findings (no names, quotes or text from the article). Then you can make the podcast as it is.",
    imp_found: (n) => `We found ${n} way${n === 1 ? "" : "s"} to make your script better.`,
    imp_must: (m) => `${m} of them must be fixed before the audio.`, imp_optional: "All of them are optional: you can make the audio now.",
    imp_copy: "Copy the improvement request", imp_how: "Paste it into the same conversation as the first prompt, then paste the improved script below.", imp_same_chat: "Important: send this request in the same chat conversation where you sent the first prompt (pasted, or attached as a file), not in a new chat. Only that conversation has the article and the rules the script was written from.", imp_lost: "Lost that chat? Start a new one: attach both files below (the prompt and the script as it is now), then paste the request in the same message.", save_script: "Save the script",
    imp_paste: "Paste the improved script here", imp_save: "Save and check again", imp_waiting: "The script is checked as soon as you save it.",
    check_again: "Check again",
    nokey: "Add a Gemini key first: it makes the voices.", add_key: "Add a key",
    est: (min, req) => `About ${min} min of audio, about ${req} audio request${req === 1 ? "" : "s"} to Gemini.`,
    free_note: "Free Google accounts get about 10 audio requests a day.",
    level_note: (m) => `Each turn is levelled with CrisperWhisper (adds about ${m} min).`,
    listen_check: (m) => `Also listen back and list skipped or changed words (about ${m} min more)`,
    audio_all: "Make the podcast", sample_btn: "Listen to a sample",
    sample_note: (m) => `A sample is a short piece of the full podcast: its opening and first part (about ${m} min), made with 2 of the day's requests, so you can hear the voices before making the whole podcast.`,
    sample_file: "Your sample",
    count_label: "Add my finished podcasts to the project's public counter",
    count_note: "Only the word “podcast” is sent, once per finished podcast: nothing about you, the article or the script.", audio_note: "Each part is saved as it's made: running again only makes what changed.",
    final_file: "Your podcast", test_file: "Earlier files", jump_to: (n) => `Jump to a part (${n})`, jump_est: "~ about there",
    rename: "Rename", rename_save: "Save the name", renamed: "Renamed.",
    finished_title: "This podcast is finished.", another: "Make another podcast from this article",
    rate_q: "How was this podcast?", rate_thanks: (s) => `Thanks! You rated it ${s} of 5.`, rate_change: "Change",
    rate_low: "What could be better? A few words help the author improve Podcaster.", rate_low_ph: "What was missing, wrong, or hard to follow?",
    rate_send: "Send", rate_skip: "Send without words", rate_sent_note: "Sent to the author: the stars and your words, nothing else.",
    rate_saved_note: "Saved on this PC (the author's form isn't set up yet).",
    req_title: "An idea or a request?", req_sub: "A feature you miss, a kind of file, a language, something that got in your way: write it here.", req_ph: "What would make Podcaster better for you?", req_send: "Send to the author", req_note: "Only these words are sent: no name, no files, no lesson text.", req_sent: "Sent. Thank you!",
    del_btn: "Delete…", del_card: "Delete", del_confirm: (x) => `Delete "${x}"? It goes to the bin, where you can restore it.`, del_confirm_stop: (x) => `"${x}" is being made right now. Stop it and delete it? It goes to the bin, where you can restore it.`, del_title: "Delete", del_has: "This podcast so far (all of it goes to the bin):", del_stop: "Stop the running step and delete", del_check_n: (n) => `${n} to fix`, del_audio: "Delete the audio only",
    del_audio_sub: "The audio goes to the bin; the podcast and its script stay. Restore it from the bin, or make it again (that uses the day's requests again).",
    del_all: "Delete this podcast", del_all_sub: "The podcast goes to the bin, where it can be restored. The article's text is kept either way, so the same file next time isn't read again.",
    del_done: "Moved to the bin.", pill_sample: "Sample",
    q_name: "⚡ I trust you, Podcaster", q_steps: ["Reading", "Your AI chat", "Checking", "Audio", "Done"],
    q_reading: "Reading your file…", q_turn: "Your turn: copy the prompt (or save it as a file), paste or attach it in a new AI chat and send it. Then paste its whole answer below.",
    q_checking: "Checking the script…", q_fix: (m) => `The check found ${m} thing${m === 1 ? "" : "s"} that must be fixed. Copy this request into the same conversation as the first prompt, then paste the new script below.`,
    q_anyway: "Make the podcast anyway", q_short: (m, lo) => `The script is shorter than the usual minimum: about ${m} min, where this text usually gets at least ${lo} min. A short podcast leaves ideas out. You can make it as it is, or ask the chat for a longer one.`, q_short_ok: "Make it as it is", q_short_more: "Copy a request for a longer script", short_note: (m, lo) => `Short script: about ${m} min (this text usually gets at least ${lo} min).`, q_key: "Last thing: the voices come from Google's Gemini, which needs your own free key.",
    q_audio: (min, req) => `Making the audio: about ${min} min of podcast, ${req} of today's ~10 free requests.`,
    show_steps: "Show every step", quick_on: "Turn on quick mode for this podcast",
    set_voice: "How the hosts think and talk", vs_author: "The author's voice (recommended)", vs_author_sub: "Direct, sorts the options, doubts every side including itself; calm and alive, never over-acted.", vs_plain: "Plain", vs_plain_sub: "Only the standard dialogue rules.", vs_note: "Kept for every podcast until you change it.",
    set_quick: "Quick mode for new podcasts: only what needs you is shown; reading, checking and the audio run by themselves (the long listening check is skipped).",
    auto_btn: "Auto prompt", auto_info: "Podcaster sends the prompt to Gemini for you and saves the answer: nothing to copy, save or paste. It uses your Gemini key, the same one that makes the audio. On a paid key it is billed to the same account.", set_auto: "Auto prompt in quick mode: new podcasts are written by Gemini with your key, and the check's findings go back to it, up to 3 rounds. Off: you copy the prompt into a chat yourself.", auto_noprompt: "The prompt isn't ready yet.", auto_noimprove: "There is nothing to fix.",
    su_voice_sub: "Pick the two hosts' voices. A sample is made once per voice (one of today's free requests) and kept.",
    host_a: "Host A", host_b: "Host B", play_sample: "▶ Sample", make_sample: "▶ Make a sample (1 request)",
    more_voices: "More voices", fewer_voices: "Fewer voices", sample_making: "Making the sample…", voices_differ: "Pick two different voices.",
    set_voices: "The two voices",
    quota_wait: (x) => `Today's free requests are used up. Podcaster finishes this podcast by itself after ${x}, when Google resets the limit, if it's open then; otherwise the next time you open it.`,
    plan_line: (need, made, left) => `This podcast needs ${need} audio request${need === 1 ? "" : "s"}${made ? ` (${made} already made)` : ""}. Requests left today: ${left}.`,
    plan_made: "All of its audio is made already: no requests needed.", plan_over: "That's more than today's requests left.",
    plan_none_left: "Today's free requests are used up.",
    fit_btn: (min, k, n) => `Make what fits today (about ${min} min, ${k} of ${n} parts)`, all_later: "Make all of it (finishes after the reset)",
    fit_sub: "Whole parts that fit in today's requests are made now, so you can start listening. Podcaster makes the rest by itself after Google resets the limit (midnight in California), if it's open then; otherwise the next time you open it.",
    part_title: (k, n, min) => `Made so far: ${k} of ${n} parts (about ${min} min)`,
    part_wait: (x) => `Podcaster makes the rest by itself after ${x}, when Google resets the limit, if it's open then; otherwise the next time you open it.`,
    resumed: "Podcaster was closed while making this audio, so it picked up where it stopped: the parts already made were kept.",
    quit_audio: "The audio is still being made. If you quit now, Podcaster goes on with it the next time you open it (the piece being made right now is made again). Quit anyway?",
    q_failed: "Quick mode stopped here.", q_retry: "Try again",
    listened: "Listened", search_ph: "Search titles, courses, tags and scripts", all_courses: "All", unlistened: "Not listened yet",
    course: "Course", tags: "Tags (comma-separated)", organise: "Course and tags", no_course: "No course",
    sem_title: "Semesters", sem_all: "All semesters", sem_now: "now", sem_add: "+ Add a semester", sem_rename: "Rename",
    sem_rename_ph: "Semester name (empty: the default name)", semester: "Semester",
    sem_default: (term, y) => ({ a: `Fall semester ${y}`, b: `Spring semester ${y}`, summer: `Summer semester ${y}` }[term] || `${y}`),
    set_copy: "Also copy finished podcasts to a folder", copy_none: "No copy", copy_drive: (x) => `Google Drive: ${x}`,
    copy_other: "Another folder:", copy_note: "Google Drive for desktop (or OneDrive) syncs this folder, so finished podcasts reach your phone's Drive app.",
    copied_to: "Also copied to:",
    set_phone: "Use from your phone", phone_on: "Turn on", phone_off: "Turn off",
    phone_sub: "On the same Wi-Fi: scan the code with the phone's camera. The phone gets its own link, which stops working when you turn this off or quit Podcaster. Windows may ask once to allow Podcaster on private networks: allow it.",
    phone_sub_mac: "On the same Wi-Fi: scan the code with the phone's camera. The phone gets its own link, which stops working when you turn this off or quit Podcaster. macOS may ask once whether Python may accept incoming network connections: allow it.",
    nav_bin: "Bin", bin_title: "Bin", bin_sub: "What you deleted. Restore it, or delete it forever (Windows' Recycle Bin still gets it).",
    bin_sub_mac: "What you deleted. Restore it, or delete it forever (the Mac's Trash still gets it).",
    bin_empty_list: "The bin is empty.", bin_podcast: "Podcast", bin_audio: "Audio of", bin_restore: "Restore", bin_forever: "Delete forever",
    bin_empty: "Empty the bin", bin_confirm: "Delete everything in the bin forever?", bin_restored: "Restored.",
    dl_running: (p) => `Downloading the extra tools${p}`, dl_go_on: "You can go on: the download continues in the background.",
    dl_done: "The extra tools are installed.", dl_failed: "The extra tools' download stopped. Try again from Settings.",
    dl_check_wait: (p) => `The check waits for the extra tools: they're still downloading${p}. The check tests them too, so it runs once they're installed. You can start using Podcaster now and run the check later from Settings.`,
    dl_start_now: "Start using Podcaster now", dl_check_busy: "Available once the extra tools are installed.",
    same_deleted: (x) => `You made a podcast from this exact file before (“${x}”, since deleted). Its text is still here.`,
    another_sub: "Uses the text already read from this article: no reading or OCR again. A new script and new audio.",
    unlock: "Change something in this podcast",
    same_title: (x) => `You imported this exact file before, as “${x}”.`, same_sub: "Its text is already read. Use it, or read the file again?",
    same_use: "Use the text already read", same_again: "Read it again",
    err_title: (x) => `Something went wrong while ${x.toLowerCase()}.`, err_sub: "A self-check often shows why. If it keeps happening, report it.",
    err_check: "Run the self-check", err_report: "Report the problem", err_details: "Show what happened", err_close: "Close",
    rep_title: "What the report contains", rep_sub: "Only this is sent: what failed, the Windows version, and this PC's processor, memory and graphics. No lesson text, no script, no keys, no file names. Nothing leaves this PC until you press a button below.",
    rep_sub_mac: "Only this is sent: what failed, the macOS version, and this Mac's processor, memory and graphics. No lesson text, no script, no keys, no file names. Nothing leaves this Mac until you press a button below.",
    rep_attach: (n) => `Also send the article's text and the script (${n} characters), so the author can reproduce the problem. Only to the author, never in a GitHub issue.`,
    shot_add: "📷 Add a screenshot", shot_bad: "That file isn't a picture.", shot_max: "Up to 3 screenshots.",
    shot_hint: "Or paste one (Win+Shift+S, then Ctrl+V). Check it shows nothing private, like a key. Only to the author, never in a GitHub issue.",
    rep_send: "Send to the author", rep_sent: "Sent. Thank you!", rep_not_sent: "It couldn't be sent from here: copy the report instead.",
    rep_copy: "Copy the report", rep_github: "Open a GitHub issue with it", rep_copied: "Copied. Paste it into an email or a message to the author.",
    set_theme: "Theme", theme_system: "Like Windows", theme_system_mac: "Like macOS", theme_light: "Light", theme_dark: "Dark",
    errors_first: "The audio waits for the must-fix items in step 3, or the audio would read mistakes.",
    terms_title: (pair) => `Translate terms? (${pair})`, terms_switch: "Translate terms", terms_save: "Save and go on",
    world_title: "My world (optional)", world_ph: "e.g. nursing, football, Haifa, raising kids", world_add: "Add",
    world_sub: "A few words about your life: work, hobbies, places, family. Now and then the hosts pick an everyday example from them, so the podcast feels closer to you. They go only into the prompt you copy to the chat, never into a summary.",
    terms_sub: "A term translated word by word can miss what it means. Off: the podcast says the article's own term, with the translation in brackets the first time. On: terms are translated. Chosen once for this language pair; change it any time in Settings.",
    terms_first: "First choose whether to translate terms (step 4).", set_terms: "Terms in translated podcasts",
    terms_none: "This script has no list of its terms (it was written before this option), so its terms stay as written.",
    set_terms_none: "No language pair chosen yet: you'll be asked before the first audio.",
    // settings
    set_title: "Settings", set_ui: "Language of the app's screens", set_podcast: "Language of the podcasts",
    set_podcast_note: "The podcasts stay in this language whatever the screens or the document are in.",
    ar_untested: "Arabic podcasts are new and untested: no Arabic speaker has reviewed one yet. Please rate each Arabic podcast and say in a few words how the Arabic sounded (wording, pronunciation, voices). Your review decides what gets fixed.",
    ar_rate_ask: "Arabic podcasts are new and untested: please rate this one and say how the Arabic sounded.",
    set_out: "Where your podcasts go", set_keys: "Gemini keys (for the voices)", keys_none: "No key yet.",
    key_free: "Free Google accounts can make the audio at no cost, within a daily limit: about 10 audio requests a day (Google's free tier; a 20-minute podcast takes about 5). A paid key lifts the limit.",
    key_guide: ["Open Google AI Studio and sign in with your Google account.", "Press “Create API key” (pick the project offered, or create one).",
      "Press “Copy” next to the new key, come back here and paste it below."],
    key_video: "Watch how (1 min)", key_open: "Open Google AI Studio", key_paste: "Paste your key here", key_add: "Test and save", key_use: (u, l, p) => `${u} of ${l} requests used today (${p}%)`, key_use_full: "today's requests are used up (100%)", key_use_over: (u, l) => `${u} requests today (over the free ${l}: a paid key?)`, key_use_note: "Counted by Podcaster on this PC: requests made with the same key elsewhere aren't seen. The count starts again at midnight California time, when Google resets the limit.", key_add_more: "Test and save (additional key)", key_next: "Your key is saved. Press Next to go on; a second key is optional.",
    key_ok: "Your key works and is saved on this PC only (Windows Credential Manager).", key_dup: "This key is already saved: nothing was added. A second key must be a different one (from another Google account or project).",
    key_ok_mac: "Your key works and is saved on this Mac only (in the Keychain).",
    key_bad: { invalid: "That key doesn't work: copy it again, whole.", region: "Gemini isn't available in your country for this key.",
      offline: "No internet connection.", other: "The key couldn't be tested" },
    key_second: "A second key adds requests only if it comes from another Google project.", remove: "Remove",
    key_privacy: "On the free tier, Google may use the text it receives to improve its products.",
    set_extras: "Extra tools", set_check: "Self-check", run_check: "Run the self-check", rerun_setup: "Run the setup again",
    quit: "Quit Podcaster", quit_done: "Podcaster has stopped. You can close this tab.", saved_settings: "Saved.",
    busy: "Wait for the running job to finish.", failed: "It stopped with an error.", finished: "Done.",
    folder_docs: "Documents\\Podcaster (recommended)", folder_desk: "Desktop\\Podcaster",
    folder_docs_mac: "Documents/Podcaster (recommended)", folder_desk_mac: "Desktop/Podcaster", folder_other: "Another folder:",
    // setup
    su_title: "Welcome to Podcaster", su_steps: ["Languages", "Gemini key", "Voices", "Folder", "Extra tools", "Check"],
    su_lang_sub: "Choose the language of the screens and of the podcasts you'll make.",
    su_key_sub: "The voices come from Google's Gemini. Each person uses their own free key.",
    skip_now: "Skip for now", su_key_skip: "No key yet? Skip it for now: reading the article, the prompts, the script check and summaries all work without one. Only a podcast's audio needs the key, and you can add it any time in Settings.",
    su_folder_sub: "Your podcasts, their scripts and audio are kept in this folder.",
    su_extras_sub: "Optional and large. The app works without them; they make the audio more even and can check it by listening.",
    su_extras_find: "Use files already on this PC", su_extras_get: "Download the chosen tools",
    su_extras_none: "Nothing chosen: you can add them later in Settings.", su_installed: "Installed", su_unavailable: "Windows only for now", su_licence: "Choosing it means you accept its licence:",
    su_check_sub: "A last check that everything works on this PC. It runs these steps:",
    su_check_run: "Run the check", su_total: (s) => `About ${s < 60 ? s + " seconds" : Math.round(s / 60) + " min"} in all.`,
    su_done: "Start using Podcaster", su_failed: "Some steps failed. You can still start, and run the check again from Settings.",
    checks: { python: "Python runs", packages: "The tools' packages load", https: "Secure connections work (for Gemini)",
      ffmpeg: "The audio encoder runs (ffmpeg)", tesseract: "Text recognition is ready (Tesseract: English, Hebrew)",
      ocr: "Reads a test page (OCR)", uv: "The tool launcher works", startup: "Tools start correctly (Hebrew output)",
      toolrun: "Imports a test lesson", voice: "Makes a test sentence with Windows' own voice", voice_mac: "Makes a test sentence with the Mac's own voice",
      crisperwhisper: "CrisperWhisper hears the test sentence", canary: "Canary hears the test sentence",
      internet: "Reaches Gemini over the internet" },
    net: { offline: "No internet connection. Podcasts are made online, with Gemini: connect to the internet, and this message goes away by itself.",
      timeout: "The internet is too slow, or something quietly blocks Gemini. Check the connection: this message goes away by itself once Gemini answers.",
      tls: "Secure connections to Google are being changed on the way: usually an antivirus that inspects HTTPS, a work or school network, or a wrong date and time on this PC.",
      blocked: "A firewall stops Podcaster from reaching Google. Allow Podcaster in the firewall, or try another network.",
      error: "Gemini can't be reached right now." },
    net_retry: "Check again",
    upd_ready: (v, mb) => `Podcaster ${v} is ready (${mb} MB).`, upd_now: "Update now", upd_manual: (v) => `A new version of Podcaster (${v}) is out.`,
    upd_get: "Download it", upd_dl: (p) => `Downloading the update… ${p}%`, upd_restart: "Installing the update: Podcaster restarts in a new tab. You can close this one.",
    upd_busy: "Wait for the running step to finish, then update.", set_version: "Version", upd_check: "Check for updates",
    upd_none: "You have the latest version.", upd_err: "Couldn't check for updates (no internet?).", upd_dev: "a development copy (no updates)",
    set_updates: "Version and updates", upd_channel: "Updates from", ch_release: "Release (recommended)",
    ch_beta: "Beta: new features first, may have rough edges",
    ch_note: "Beta gets new features before everyone else. Switching back to Release installs the latest release, even if its number is lower than your beta's.",
    upd_badge: "⬆ Update",
    seconds: (s) => `~${s} s`,
    machine_title: "This PC", machine_wait: "Looking at this PC…", machine_nogpu: "no graphics card found",
    machine_cpu: (n, c, th) => `Processor: ${n} (${c} cores, ${th} threads)`, machine_ram: (x) => `Memory: ${x}`,
    machine_gpu: (x) => `Graphics: ${x}`, machine_note: "Kept on this PC: it tells which local voice tools this PC could run.",
    made_title: "Your podcast is being made", made_time: (m) => `It takes about ${m} min. You can keep using the PC meanwhile.`,
    eta_left: (s) => (s < 60 ? "less than a minute left" : `about ${Math.round(s / 60)} min left`),
    made_ask: "After you listen, please rate it and say what could be better: every answer helps improve Podcaster.", made_ok: "OK",
    gemini_policy: "Podcaster uses Gemini's free plan, which Google can change at any time. If it does, Podcaster will switch to voice AI that runs on your own PC. Podcaster runs locally, so your PC only handles your own podcasts.",
    coffee: "☕ Buy me a coffee", coffee_sub: "Podcaster is free. If it helps you, you can thank the author with a coffee.",
    // the modes (beta, design-ui.md section 11)
    md_drop: "Drop 1 to 7 files here (.pdf, .docx, .pptx, .txt)", md_choose: "Choose files", md_max: "Up to 7 files: the first ones were added.",
    md_new_title: "What should Podcaster make?", md_files: "Your files", md_add: "＋ Add files", md_remove: "Remove",
    md_drop_more: (n, max) => `Drop more files here (${n} of up to ${max} added)`,
    md_files_note: "Up to 7 files, of the same kinds as always (.pdf, .docx, .pptx, .txt).",
    md_single: "Single file podcast", md_single_sub: "Two hosts talk one file through: the usual podcast.",
    md_lesson: "Lesson prep", md_lesson_sub: "One podcast from 2-7 files for one class: every idea of every file, and what ties them together.",
    md_summary: "Summary", md_summary_sub: "A short written summary of one file, to read: its main ideas, each with where it came from.",
    md_suggested: "Suggested", md_beta: "Beta", md_lesson_why: "Lesson prep needs 2-7 files: add another file to use it.",
    md_single_why: "With several files, use Lesson prep: one podcast from all of them.",
    md_summary_why: "A summary is made from one file: remove the others to use it.",
    md_kind_new: "Mode not picked yet", md_pill_summary: "Summary", md_pill_ready: "Ready",
    md_l_s1: "The files", md_l_s5: "An idea per paragraph",
    md_l_names: "How the hosts call each file (a short name, such as the author's surname)",
    md_l_course: "Course (optional)", md_l_lesson: "Lesson (optional)",
    md_l_course_sub: "The hosts say which course and lesson this is, and tie a few points to them where the files allow. Nothing about the course is made up.",
    md_l_lang: "Language of this PDF", md_l_read: "Read the files", md_l_reread: "Change the names or read the files again",
    md_l_doc: (id, name, p) => `${id} · ${name}: ${p} paragraphs`,
    md_l_locked: "The script cites these files' paragraphs, so they can't be read again now. To change them, make another podcast.",
    md_l_ideas_intro: "First the chat writes one idea for each paragraph of each file. Podcaster checks them, then makes the prompt for the script.",
    md_l_prompt_n: (i, n) => `Ideas prompt ${i} of ${n}`, md_l_all_docs: "all the files", md_l_saved: "Answer saved",
    md_l_paste: "Paste the chat's whole ideas answer here", md_l_save: "Save the ideas",
    md_l_saved_next: "Saved. Paste the next answer: the ideas are checked once all of them are in.",
    md_l_new_chat: "Paste each prompt as the first message of a new chat. The prompt for the script comes once the ideas are checked.",
    md_l_check: "Check the ideas", md_l_ok: "The ideas passed the check. The prompt for the script is ready in the next step.",
    md_l_found: (n) => `The check found ${n} thing${n === 1 ? "" : "s"} to fix in the ideas.`,
    md_l_fix_copy: "Copy the fix request", md_l_fix_this: (k) => `Copy this chat's fix request (${k})`, md_l_fix_how_this: "Paste it into the chat that answered this prompt, then paste its answer (only the corrected records is fine) into this box.", md_l_fix_each: "Each prompt with findings has its own fix request in its box above: send each to the chat that answered that prompt.", md_l_fix_how: "Paste it into the chat that wrote those ideas, then paste its corrected answer into that prompt's box above.",
    md_l_no_ideas: "That answer has no idea records ([D1-P1|S] ...): paste the chat's whole answer.",
    md_l_none: "Every file has its ideas already.", md_l_newideas: "Paste corrected ideas",
    md_l_count: "Lesson prep takes 2 to 7 files.",
    md_r_title: "Leading and supporting", md_r_go: "Make the ideas prompt", md_r_change: "Change the roles",
    md_r_all_sup: "Every file is Supporting: each one gets equal time.",
    md_l_roles_intro: "First the leading file, then each source in its own new chat, one at a time. Each source's prompt brings the leading file's subjects, so the chat knows what to look for.",
    md_l_lead_prompt: "The leading file", md_l_src_prompt: "Source",
    md_l_focus: (ids) => `The leading file names this source in ${ids}: the chat starts there.`,
    md_l_focus_none: "The leading file doesn't name this source: the chat reads it for the leading file's subjects.",
    md_l_next: "Next:", md_l_after_lead: "after the leading file's ideas are checked",
    md_r_role: "Role", md_r_sup: "Supporting", md_r_lead: "Leading",
    md_r_note: "All files start as Supporting: Podcaster then talks about each one equally (good for several articles on one subject). If one file is the one you want to understand (a work, the class presentation, the class summary), set it to Leading: the podcast is built around it, and the other files come in where they matter to it.",
    md_r_kind: "What are the leading files?", md_r_k_work: "A work to study in depth", md_r_k_presentation: "Class presentation",
    md_r_k_summary: "Class summary", md_r_k_other: "Other",
    md_r_depth: "Parts of the supporting files that the leading files don't touch:",
    md_r_d_none: "Not at all", md_r_d_mention: "A mention", md_r_d_short: "Short", md_r_d_full: "Fully",
    md_r_always: "Where a supporting file contradicts a leading one, or is cited for something it says differently, the podcast always talks about it. The aim is to learn critically, not to grade.",
    md_r_reask: "Changing the roles asks the chat for the ideas again.",
    md_r_report: "How the supporting files relate to the leading ones",
    md_r_counts: (u, c, x, p, n) => `used ${u} · contradicts ${c} · cited differently ${x} · partly ${p} · unrelated ${n} (paragraphs)`,
    md_r_unrel: "Unrelated:", md_r_v_CONTRA: "Contradicts", md_r_v_CITED: "Cited differently",
    md_r_depth_now: "How far the script goes into the unrelated parts:", md_r_apply: "Apply",
    md_r_all_related: "Every paragraph relates to the leading files.",
    md_warn_split: "4 files or more make a long podcast that is harder to follow. Consider splitting the files into two podcasts.",
    md_warn_quota: "More than 5 files make a long podcast, and its audio takes many requests. On Gemini's free plan (about 10 audio requests a day) it may take more than a day to finish.",
    md_warn_go: "Add the files anyway?",
    md_s_s2: "Write the summary", md_s_s3: "Check the summary", md_s_paste_answer: "Paste the AI's whole answer (the summary) here",
    md_s_saved: (n, title) => `Summary saved: ${n} words${title ? ` · “${title}”` : ""}.`, md_s_show: "Show the summary", md_s_hide: "Hide the summary",
    md_s_imp_ready: "Your summary passed the check: it's ready to read below.",
    md_s_imp_found: (n) => `We found ${n} way${n === 1 ? "" : "s"} to make your summary better.`,
    md_s_imp_must: (m) => `${m} of them must be fixed before it's ready.`, md_s_imp_optional: "All of them are optional: the summary is ready to read.",
    md_s_imp_how: "Paste it into the same conversation as the first prompt, then paste the improved summary below.",
    md_s_imp_same_chat: "Important: send this request in the same chat conversation where you sent the first prompt, not in a new chat. Only that conversation has the article and the rules the summary was written from.",
    md_s_imp_paste: "Paste the improved summary here", md_s_imp_waiting: "The summary is checked as soon as you save it.",
    md_s_must_title: "Must fix before the summary is ready", md_s_should_title: "Should fix (the summary is ready without them)",
    md_s_q_anyway: "Use the summary as it is",
    md_s_stuck_sub: "By now the chat should have fixed these, so the problem is most likely in Podcaster's check, not in your summary or the chat. Please send a report: it holds only the check's findings (no names, quotes or text from the article). Then you can use the summary as it is.",
    md_s_should_repeat: "The chat didn't manage these suggestions. That's fine: the summary is ready.",
    md_s_done_title: "Your summary", md_s_copy: "Copy the summary", md_s_save: "Save as a file", md_s_another: "Make another from this article",
    md_s_places: "Each paragraph ends with where it came from in the source. A scan's page is the PDF's page, which can differ from the number printed on it.",
    md_s_nosections: "That answer has no [B0], [B1]... sections: paste the chat's whole answer.", md_speech: "for listening only",
    // Find in sources (beta, design-find-mode.md)
    md_find: "Find in sources", md_find_sub: "Ask one question of 1-7 files: every paragraph is read for it, by meaning, not by keyword. You get the key points, each with where it came from.",
    md_pill_find: "Findings", md_f_beta: "Find in sources is in the beta: to use it, pick Beta in Settings -> Version and updates -> Updates from.", md_f_s1: "Your question and files", md_f_s2: "Find it", md_f_s3: "Check the findings",
    md_f_question: "What should Podcaster find?", md_f_question_ph: "For example: what do these say about loneliness in men?",
    md_f_question_sub: "Ask about meaning, not words: “loneliness in men” also finds widowers, fathers and masculine norms. One question per search.",
    md_f_names: "A short name for each file (shown next to every finding)", md_f_read: "Read the files and make the prompt",
    md_f_asked: "The question:", md_f_change: "Ask another question", md_f_change_save: "Make the prompt for this question",
    md_f_change_note: "The findings for the current question are put aside: the chat answers the new question from the start.",
    md_f_paste_answer: "Paste the AI's whole answer (the findings) here",
    md_f_saved: (title) => `Findings saved${title ? ` · “${title}”` : ""}.`, md_f_show: "Show the findings", md_f_hide: "Hide the findings",
    md_f_imp_ready: "The findings passed the check: every paragraph was judged, and every finding matches its source. Ready to read below.",
    md_f_imp_found: (n) => `We found ${n} thing${n === 1 ? "" : "s"} to fix in the findings.`,
    md_f_imp_must: (m) => `${m} of them must be fixed before the findings are ready.`, md_f_imp_optional: "All of them are optional: the findings are ready to read.",
    md_f_imp_how: "Paste it into the same conversation as the first prompt, then paste the corrected answer below.",
    md_f_imp_same_chat: "Important: send this request in the same chat conversation where you sent the first prompt, not in a new chat. Only that conversation has the files and the rules the findings were written from.",
    md_f_imp_paste: "Paste the corrected answer here", md_f_imp_waiting: "The findings are checked as soon as you save them.",
    md_f_must_title: "Must fix before the findings are ready", md_f_should_title: "Should fix (the findings are ready without them)",
    md_f_q_anyway: "Use the findings as they are",
    md_f_stuck_sub: "By now the chat should have fixed these, so the problem is most likely in Podcaster's check, not in your files or the chat. Please send a report: it holds only the check's findings (no names, quotes or text from the files). Then you can use the findings as they are.",
    md_f_should_repeat: "The chat didn't manage these suggestions. That's fine: the findings are ready.",
    md_f_done_title: "Your findings", md_f_copy: "Copy the findings", md_f_another: "Ask another question of these files",
    md_f_places: "Each finding says where it came from: the file, the page and the paragraph. A scan's page is the PDF's page, which can differ from the number printed on it. “Partly” marks a paragraph that only touches the question: read it and decide.",
    md_f_noverdicts: "That answer has no [VERDICTS] section: paste the chat's whole answer.", md_f_question_err: "Write the question first (at most 500 characters).",
  },
  he: {
    nav_home: "פודקאסטים", nav_settings: "הגדרות", save: "שמירה", cancel: "ביטול", job_log: "פרטים", back: "חזרה", next: "הבא", skip: "דילוג",
    home_title: "הפודקאסטים שלך", home_sub: "1-7 קבצים של שיעור הופכים לפודקאסט בדוק, להכנה לשיעור או לסיכום לקריאה.",
    home_sub_beta: "1-7 קבצים של שיעור הופכים לפודקאסט בדוק, להכנה לשיעור, לסיכום לקריאה, או לכל מה שהם אומרים על שאלה אחת.",
    no_works: "עוד אין פודקאסטים. מתחילים עם קובץ למעלה.",
    pill_text: "טקסט", pill_script: "תסריט", pill_ready: "נבדק", pill_audio: "שמע",
    s1: "הכנסת הטקסט", s2: "כתיבת התסריט", s3: "שיפור התסריט", s4: "שמע",
    st_todo: "עוד לא התחיל", st_done: "הושלם", st_attention: "אפשר לשפר", st_wait: "אחרי השלב הקודם", st_running: "בעבודה…",
    pdf_pages: "עמודים (למשל 2-13; ריק = הכול)", pdf_lang: "שפת המסמך", lang_he: "עברית", lang_en: "אנגלית", lang_ar: "ערבית (חדש)",
    pdf_repair: "תיקון טעויות OCR נפוצות (מומלץ)", pdf_scan: "ה-PDF הזה סרוק: הטקסט ייקרא ב-OCR, וזה יכול לקחת כמה דקות.",
    pdf_hebrew_note: "קובצי PDF בעברית נקראים עמוד אחר עמוד ב-OCR (אמין יותר משכבת הטקסט שלהם).",
    import: "ייבוא", paragraphs: (p, b) => `${p} פסקאות ב-${b} חלקים.`, show_text: "הצגת הטקסט", hide_text: "הסתרת הטקסט",
    rv_open: (n) => (n ? `קריאת הטקסט: ${n} מקומות לבדיקה` : "קריאת הטקסט"),
    rv_open_sub: "לא חובה: העמוד לצד הטקסט שנקרא ממנו, עם המילים שה-OCR לא בטוח בהן. כדאי לעשות את זה לפני כתיבת התסריט.",
    rv_title: "קריאת הטקסט", rv_back: "חזרה לפודקאסט",
    rv_sub: "העמוד כפי שה-OCR ראה אותו, לצד הטקסט שהוא קרא. מילים שה-OCR לא בטוח בהן מסומנות. לחצו על מילה שגויה כדי להוסיף אותה לתיקונים, כתבו את הנכונה ושמרו: הטקסט מסודר מחדש ממה שה-OCR כבר קרא (בלי OCR חדש, כמה שניות).",
    rv_sub_he: "מסומנות: אותיות לטיניות בתוך טקסט עברי (בדרך כלל מילה עברית שנקראה לא נכון). תיקון מחליף את הטקסט המדויק הזה בכל מקום שהוא מופיע: למילה קצרה, קחו גם את המילה שלידה.",
    rv_page_opt: (n, k) => `עמוד ${n}${k ? ` · ${k} לבדיקה` : ""}`, rv_prev: "העמוד הקודם", rv_next: "העמוד הבא",
    rv_printed: (p) => `עמוד מודפס ${p}`, rv_doubts: "מילים שה-OCR לא בטוח בהן בעמוד הזה:", rv_no_doubts: "אין בעמוד הזה מילים מסופקות.",
    rv_flagged: "פסקאות לבדיקה בעמוד הזה:",
    rv_flags: { fragment: "קטע קצר מאוד", cut: "לא נגמרת כמו משפט (ייתכן שהטקסט נקטע)", mid: "מתחילה באמצע משפט (טקסט לפניה חסר או לא במקומו)",
      junk: "תווים משובשים", unknown: (p) => `${p} מילים לא מוכרות` },
    rv_click_hint: "לחצו על מילה כדי לתקן אותה, או סמנו כמה מילים ולחצו „הוספת הסימון”.",
    rv_fixes: "תיקונים", rv_wrong: "שגוי", rv_right: "נכון", rv_add: "הוספת שורה", rv_add_sel: "הוספת הסימון", rv_remove: "הסרה",
    rv_right_ph: "הטקסט הנכון", rv_skip_note: "שורה בלי טקסט נכון לא נשמרת.",
    rv_save: "שמירה וקריאה מחדש", rv_save_note: "רק הסידור וההנחיה רצים מחדש: העמודים לא עוברים OCR שוב. זה לוקח כמה שניות.",
    rv_saved: "התיקונים נשמרו והטקסט נקרא מחדש.",
    rv_found: "תוקן", rv_found_n: (n) => `תוקן ב-${n} מקומות`, rv_not_found: "לא נמצא בטקסט: בדקו את הכתיב",
    rv_locked: "התסריט כבר נכתב מהטקסט הזה, ולכן אי אפשר לשנות אותו עכשיו (זה היה משנה את מספרי הפסקאות שהתסריט מפנה אליהן). כדי להשתמש בתיקונים, צרו פודקאסט נוסף מהמאמר הזה.",
    rv_noocr: "ה-OCR של המסמך הזה לא נשמר במלואו, ולכן אי אפשר לקרוא אותו מחדש בלי OCR חדש.",
    rv_noreview: "אין כאן מה לבדוק: הטקסט הזה לא הגיע מ-OCR.",
    rv_auto: (n) => `שונה אוטומטית (${n})`, rv_auto_sub: "שגיאות כתיב שהסידור תיקן בעצמו, לידיעתכם.",
    rv_notes: (n) => `מה התיקונים האוטומטיים שינו (${n})`, rv_no_pic: "אין תמונה לעמוד הזה.", rv_zoom: "לחצו על התמונה כדי להגדיל או להקטין",
    open_folder: "פתיחת התיקייה",
    copy_big: "העתקת הפרומפט", copy_sub: "אחר כך מדביקים אותו בצ'אט חדש ושולחים.", new_chat: "פותחים צ'אט חדש לכל פודקאסט: מדביקים את הפרומפט, או מצרפים את הקובץ השמור, כהודעה הראשונה בשיחה חדשה, כדי ששום דבר משיחה קודמת לא יתערבב. את בקשות השיפור שולחים אחר כך באותה שיחה.", save_prompt: "שמירה כקובץ", save_sub: "או שומרים אותו ומצרפים את הקובץ בצ'אט חדש.", long_prompt: (n) => `הפרומפט ארוך (${n} תווים): הדבקה עלולה לקטוע אותו. עדיף לשמור אותו כקובץ ולצרף את הקובץ בצ'אט.`, no_paste: (n) => `הפרומפט ארוך מדי להדבקה (${n} תווים; צ'אטים קוטעים טקסט מודבק אחרי 32,000). שומרים אותו כקובץ ומצרפים את הקובץ בצ'אט.`, no_paste_btn: "ארוך מדי להדבקה: שמרו כקובץ",
    copied: "הועתק. מדביקים בצ'אט (Ctrl+V) ושולחים.", chats: "פתיחת צ'אט:",
    paste_answer: "כאן מדביקים את כל התשובה של ה-AI (נכתבה בכמה תשובות? מדביקים את כולן, לפי הסדר)", save_answer: "שמירה ובדיקה",
    script_saved: (n, title) => `התסריט נשמר: ${n} תורות${title ? ` · „${title}”` : ""}.`, new_answer: "הדבקת תשובה חדשה במקומו",
    empty_answer: "קודם מדביקים את התשובה של ה-AI.",
    imp_ready: "התסריט מוכן: הוא עבר את כל הבדיקות.",
    must_title: "חייב תיקון לפני השמע", should_title: "כדאי לתקן (אפשר להמשיך לשמע גם בלי)",
    again_n: (n) => `נמצא ${n} פעמים ברצף`, rounds_note: (n, lim) => `סבב שיפור ${n} מתוך ${lim}.`,
    same_script: "הצ'אט החזיר את אותו תסריט בדיוק: שום דבר לא השתנה. אם הדבקתם את התשובה האחרונה שלו, הצ'אט לא מצליח לתקן את מה שברשימה: ראו את הרשימה.",
    should_repeat: "הצ'אט לא הצליח לטפל בהצעות האלה. זה בסדר: אפשר להמשיך לשמע (שלב 4).",
    stuck_title: (n) => `עדיין לא תוקן אחרי ${n} סבבים`,
    stuck_sub: "עד עכשיו הצ'אט היה אמור לתקן את זה, אז כנראה הבעיה בבדיקה של Podcaster, לא בתסריט שלך או בצ'אט. נשמח לדיווח: יש בו רק את ממצאי הבדיקה (בלי שמות, ציטוטים או טקסט מהמאמר). אחר כך אפשר להפיק את הפודקאסט כמו שהוא.",
    imp_found: (n) => (n === 1 ? "מצאנו דרך אחת לשפר את התסריט." : `מצאנו ${n} דרכים לשפר את התסריט.`),
    imp_must: (m) => `${m} מהן חייבות תיקון לפני השמע.`, imp_optional: "כולן רשות: אפשר להפיק את השמע כבר עכשיו.",
    imp_copy: "העתקת בקשת השיפור", imp_how: "מדביקים אותה באותה שיחה שאליה נשלח הפרומפט הראשון, ואת התסריט המשופר מדביקים למטה.", imp_same_chat: "חשוב: שולחים את הבקשה הזו באותה שיחה בצ'אט שאליה נשלח הפרומפט הראשון (הודבק או צורף כקובץ), לא בצ'אט חדש. רק בשיחה ההיא יש את המאמר ואת הכללים שלפיהם נכתב התסריט.", imp_lost: "השיחה ההיא אבדה? פותחים צ'אט חדש, מצרפים את שני הקבצים שלמטה (הפרומפט והתסריט כפי שהוא עכשיו), ומדביקים את הבקשה באותה הודעה.", save_script: "שמירת התסריט",
    imp_paste: "כאן מדביקים את התסריט המשופר", imp_save: "שמירה ובדיקה חוזרת", imp_waiting: "התסריט נבדק מיד כשהוא נשמר.",
    check_again: "בדיקה חוזרת",
    nokey: "קודם מוסיפים מפתח Gemini: הוא מייצר את הקולות.", add_key: "הוספת מפתח",
    est: (min, req) => `בערך ${min} דקות שמע, בערך ${req} בקשות שמע ל-Gemini.`,
    free_note: "חשבון Google חינמי מקבל בערך 10 בקשות שמע ביום.",
    level_note: (m) => `כל תור מאוזן בעוצמה עם CrisperWhisper (מוסיף בערך ${m} דקות).`,
    listen_check: (m) => `גם להאזין לשמע ולרשום מילים שהושמטו או השתנו (עוד בערך ${m} דקות)`,
    audio_all: "הפקת הפודקאסט", sample_btn: "האזנה לדוגמה",
    sample_note: (m) => `דוגמה היא קטע קצר מהפודקאסט המלא: הפתיחה והחלק הראשון (בערך ${m} דקות), ב-2 מבקשות היום, כדי לשמוע את הקולות לפני שמפיקים את כל הפודקאסט.`,
    sample_file: "הדוגמה שלך",
    count_label: "להוסיף את הפודקאסטים שלי למונה הציבורי של הפרויקט",
    count_note: "נשלחת רק המילה „podcast”, פעם אחת לכל פודקאסט שהושלם: שום דבר עליך, על המאמר או על התסריט.", audio_note: "כל חלק נשמר כשהוא מוכן: הפעלה חוזרת מייצרת רק את מה שהשתנה.",
    final_file: "הפודקאסט שלך", test_file: "קבצים קודמים", jump_to: (n) => `מעבר לחלק (${n})`, jump_est: "~ בערך שם",
    rename: "שינוי שם", rename_save: "שמירת השם", renamed: "השם שונה.",
    finished_title: "הפודקאסט הזה הושלם.", another: "פודקאסט נוסף מאותו מאמר",
    rate_q: "איך היה הפודקאסט?", rate_thanks: (s) => `תודה! דירגת ${s} מתוך 5.`, rate_change: "שינוי",
    rate_low: "מה היה אפשר לשפר? כמה מילים עוזרות למפתח לשפר את Podcaster.", rate_low_ph: "מה היה חסר, שגוי או קשה לעקוב אחריו?",
    rate_send: "שליחה", rate_skip: "שליחה בלי מילים", rate_sent_note: "נשלח למפתח: הכוכבים והמילים שלך, ותו לא.",
    rate_saved_note: "נשמר במחשב הזה (הטופס של המפתח עוד לא הוגדר).",
    req_title: "יש לכם רעיון או בקשה?", req_sub: "תכונה שחסרה, סוג קובץ, שפה, משהו שהפריע: כתבו כאן.", req_ph: "מה יהפוך את Podcaster לטוב יותר בשבילכם?", req_send: "שליחה למפתח", req_note: "נשלחות רק המילים האלה: בלי שם, בלי קבצים, בלי טקסט מהשיעור.", req_sent: "נשלח. תודה!",
    del_btn: "מחיקה…", del_card: "מחיקה", del_confirm: (x) => `למחוק את "${x}"? הוא עובר לפח, ואפשר לשחזר אותו משם.`, del_confirm_stop: (x) => `"${x}" נמצא עכשיו בהפקה. לעצור ולמחוק? הוא עובר לפח, ואפשר לשחזר אותו משם.`, del_title: "מחיקה", del_has: "מה יש בפודקאסט עד עכשיו (הכול עובר לפח):", del_stop: "עצירת השלב שרץ ומחיקה", del_check_n: (n) => `${n} לתיקון`, del_audio: "מחיקת השמע בלבד",
    del_audio_sub: "השמע עובר לפח; הפודקאסט והתסריט נשארים. אפשר לשחזר אותו מהפח, או להפיק שוב (זה שוב משתמש בבקשות של היום).",
    del_all: "מחיקת הפודקאסט", del_all_sub: "הפודקאסט עובר לפח, ואפשר לשחזר אותו משם. הטקסט של המאמר נשמר בכל מקרה, כך שבפעם הבאה אותו קובץ לא ייקרא מחדש.",
    del_done: "הועבר לפח.", pill_sample: "דוגמה",
    q_name: "⚡ אני סומך/ת עליך, Podcaster", q_steps: ["קריאה", "הצ'אט שלך", "בדיקה", "שמע", "מוכן"],
    q_reading: "קוראים את הקובץ…", q_turn: "תורך: מעתיקים את הפרומפט (או שומרים אותו כקובץ), מדביקים או מצרפים אותו בצ'אט חדש ושולחים. אחר כך מדביקים למטה את כל התשובה.",
    q_checking: "בודקים את התסריט…", q_fix: (m) => (m === 1 ? "הבדיקה מצאה דבר אחד שחייב תיקון." : `הבדיקה מצאה ${m} דברים שחייבים תיקון.`) + " מעתיקים את הבקשה הזו לאותה שיחה שאליה נשלח הפרומפט הראשון, ומדביקים למטה את התסריט החדש.",
    q_anyway: "להפיק בכל זאת", q_short: (m, lo) => `התסריט קצר מהמינימום הרגיל: כ-${m} דקות, כשלטקסט הזה מתאימות בדרך כלל לפחות ${lo} דקות. פודקאסט קצר משאיר רעיונות בחוץ. אפשר להפיק אותו כמו שהוא, או לבקש מהצ'אט תסריט ארוך יותר.`, q_short_ok: "להפיק כמו שהוא", q_short_more: "העתקת בקשה לתסריט ארוך יותר", short_note: (m, lo) => `תסריט קצר: כ-${m} דקות (לטקסט הזה מתאימות בדרך כלל לפחות ${lo} דקות).`, q_key: "דבר אחרון: הקולות מגיעים מ-Gemini של Google, שצריך מפתח חינמי משלך.",
    q_audio: (min, req) => `מפיקים את השמע: בערך ${min} דקות פודקאסט, ${req} מתוך כ-10 הבקשות החינמיות של היום.`,
    show_steps: "הצגת כל השלבים", quick_on: "מצב מהיר לפודקאסט הזה",
    set_voice: "איך המנחים חושבים ומדברים", vs_author: "הקול של המפתח (מומלץ)", vs_author_sub: "ישיר, ממיין את האפשרויות, מטיל ספק בכל צד וגם בעצמו; רגוע וחי, בלי משחק מוגזם.", vs_plain: "פשוט", vs_plain_sub: "רק כללי הדיאלוג הרגילים.", vs_note: "נשמר לכל הפודקאסטים עד שמשנים.",
    set_quick: "מצב מהיר לפודקאסטים חדשים: מוצג רק מה שצריך אותך; הקריאה, הבדיקה והשמע רצים לבד (בדיקת ההאזנה הארוכה מדולגת).",
    auto_btn: "פרומפט אוטומטי", auto_info: "Podcaster שולח את הפרומפט ל-Gemini בשבילך ושומר את התשובה: אין מה להעתיק, לשמור או להדביק. הוא משתמש במפתח ה-Gemini שלך, אותו מפתח שמפיק את השמע. במפתח בתשלום, החיוב הוא באותו חשבון.", set_auto: "פרומפט אוטומטי במצב מהיר: פודקאסטים חדשים נכתבים ב-Gemini עם המפתח שלך, וממצאי הבדיקה נשלחים אליו בחזרה, עד 3 סבבים. כבוי: מעתיקים את הפרומפט לצ'אט בעצמך.", auto_noprompt: "הפרומפט עוד לא מוכן.", auto_noimprove: "אין מה לתקן.",
    su_voice_sub: "בוחרים את הקולות של שני המנחים. דוגמה נוצרת פעם אחת לכל קול (בקשה אחת מהבקשות החינמיות של היום) ונשמרת.",
    host_a: "מנחה A", host_b: "מנחה B", play_sample: "▶ דוגמה", make_sample: "▶ יצירת דוגמה (בקשה אחת)",
    more_voices: "עוד קולות", fewer_voices: "פחות קולות", sample_making: "יוצרים את הדוגמה…", voices_differ: "בוחרים שני קולות שונים.",
    set_voices: "שני הקולות",
    quota_wait: (x) => `הבקשות החינמיות של היום נגמרו. Podcaster יסיים את הפודקאסט הזה לבד אחרי ${x}, כש-Google מאפסת את המגבלה, אם הוא פתוח אז; אחרת בפעם הבאה שתפתחו אותו.`,
    plan_line: (need, made, left) => `הפודקאסט הזה צריך ${need === 1 ? "בקשת שמע אחת" : `${need} בקשות שמע`}${made ? ` (${made} כבר מוכנות)` : ""}. בקשות שנשארו היום: ${left}.`,
    plan_made: "כל השמע שלו כבר מוכן: לא צריך בקשות.", plan_over: "זה יותר מהבקשות שנשארו היום.",
    plan_none_left: "הבקשות החינמיות של היום נגמרו.",
    fit_btn: (min, k, n) => `הפקת מה שנכנס היום (בערך ${min} דקות, ${k} מתוך ${n} חלקים)`, all_later: "הפקת הכול (יסתיים אחרי האיפוס)",
    fit_sub: "חלקים שלמים שנכנסים בבקשות של היום מופקים עכשיו, כדי שאפשר יהיה להתחיל להאזין. את השאר Podcaster מפיק לבד אחרי ש-Google מאפסת את המגבלה (בחצות לפי שעון קליפורניה), אם הוא פתוח אז; אחרת בפעם הבאה שתפתחו אותו.",
    part_title: (k, n, min) => `מוכן עד עכשיו: ${k} מתוך ${n} חלקים (בערך ${min} דקות)`,
    part_wait: (x) => `את השאר Podcaster יפיק לבד אחרי ${x}, כש-Google מאפסת את המגבלה, אם הוא פתוח אז; אחרת בפעם הבאה שתפתחו אותו.`,
    resumed: "Podcaster נסגר בזמן שהשמע הזה הופק, ולכן הוא ממשיך מהמקום שבו עצר: החלקים שכבר הופקו נשמרו.",
    quit_audio: "השמע עדיין בהפקה. אם יוצאים עכשיו, Podcaster ימשיך בה בפעם הבאה שתפתחו אותו (הקטע שמופק ברגע זה יופק מחדש). לצאת בכל זאת?",
    q_failed: "המצב המהיר נעצר כאן.", q_retry: "ניסיון חוזר",
    listened: "הושמע", search_ph: "חיפוש בכותרות, קורסים, תגיות ותסריטים", all_courses: "הכול", unlistened: "עוד לא הושמעו",
    course: "קורס", tags: "תגיות (מופרדות בפסיק)", organise: "קורס ותגיות", no_course: "בלי קורס",
    sem_title: "סמסטרים", sem_all: "כל הסמסטרים", sem_now: "עכשיו", sem_add: "+ הוספת סמסטר", sem_rename: "שינוי שם",
    sem_rename_ph: "שם הסמסטר (ריק: שם ברירת המחדל)", semester: "סמסטר",
    sem_default: (term, y) => ({ a: `סמסטר א' ${y}`, b: `סמסטר ב' ${y}`, summer: `סמסטר קיץ ${y}` }[term] || `${y}`),
    set_copy: "להעתיק פודקאסטים מוכנים גם לתיקייה", copy_none: "בלי העתקה", copy_drive: (x) => `Google Drive: ${x}`,
    copy_other: "תיקייה אחרת:", copy_note: "Google Drive למחשב (או OneDrive) מסנכרן את התיקייה, כך שהפודקאסטים המוכנים מגיעים לאפליקציית Drive בטלפון.",
    copied_to: "הועתק גם אל:",
    set_phone: "שימוש מהטלפון", phone_on: "הפעלה", phone_off: "כיבוי",
    phone_sub: "באותה רשת Wi-Fi: סורקים את הקוד במצלמת הטלפון. הטלפון מקבל קישור משלו, שמפסיק לעבוד כשמכבים את זה או סוגרים את Podcaster. ‏Windows עשוי לשאול פעם אחת אם לאפשר ל-Podcaster רשתות פרטיות: מאשרים.",
    phone_sub_mac: "באותה רשת Wi-Fi: סורקים את הקוד במצלמת הטלפון. הטלפון מקבל קישור משלו, שמפסיק לעבוד כשמכבים את זה או סוגרים את Podcaster. ‏macOS עשוי לשאול פעם אחת אם לאפשר ל-Python לקבל חיבורי רשת נכנסים: מאשרים.",
    nav_bin: "פח", bin_title: "פח", bin_sub: "מה שמחקת. אפשר לשחזר, או למחוק לצמיתות (וזה עדיין עובר לסל המיחזור של Windows).",
    bin_sub_mac: "מה שמחקת. אפשר לשחזר, או למחוק לצמיתות (וזה עדיין עובר לפח של ה-Mac).",
    bin_empty_list: "הפח ריק.", bin_podcast: "פודקאסט", bin_audio: "השמע של", bin_restore: "שחזור", bin_forever: "מחיקה לצמיתות",
    bin_empty: "ריקון הפח", bin_confirm: "למחוק לצמיתות את כל מה שבפח?", bin_restored: "שוחזר.",
    dl_running: (p) => `מורידים את הכלים הנוספים${p}`, dl_go_on: "אפשר להמשיך: ההורדה ממשיכה ברקע.",
    dl_done: "הכלים הנוספים הותקנו.", dl_failed: "ההורדה של הכלים הנוספים נעצרה. אפשר לנסות שוב מההגדרות.",
    dl_check_wait: (p) => `הבדיקה מחכה לכלים הנוספים: הם עדיין יורדים${p}. הבדיקה בודקת גם אותם, ולכן תרוץ כשיותקנו. אפשר להתחיל לעבוד כבר עכשיו ולהריץ את הבדיקה אחר כך מההגדרות.`,
    dl_start_now: "מתחילים לעבוד עכשיו", dl_check_busy: "זמין אחרי שהכלים הנוספים יותקנו.",
    same_deleted: (x) => `כבר הפקת פודקאסט מהקובץ הזה בדיוק („${x}”, שנמחק). הטקסט שלו עדיין כאן.`,
    another_sub: "משתמש בטקסט שכבר נקרא מהמאמר: בלי קריאה או OCR מחדש. תסריט חדש ושמע חדש.",
    unlock: "לשנות משהו בפודקאסט הזה",
    same_title: (x) => `הקובץ הזה בדיוק כבר יובא בעבר, בשם „${x}”.`, same_sub: "הטקסט שלו כבר נקרא. להשתמש בו, או לקרוא את הקובץ מחדש?",
    same_use: "שימוש בטקסט שכבר נקרא", same_again: "קריאה מחדש",
    err_title: (x) => `משהו השתבש בזמן: ${x}.`, err_sub: "בדיקה עצמית מראה לרוב למה. אם זה חוזר, מדווחים.",
    err_check: "הרצת בדיקה עצמית", err_report: "דיווח על הבעיה", err_details: "מה קרה", err_close: "סגירה",
    rep_title: "מה הדיווח כולל", rep_sub: "רק זה נשלח: מה נכשל, גרסת Windows, והמעבד, הזיכרון והגרפיקה של המחשב. בלי טקסט מהשיעור, בלי התסריט, בלי מפתחות ובלי שמות קבצים. שום דבר לא יוצא מהמחשב עד שלוחצים על כפתור למטה.",
    rep_sub_mac: "רק זה נשלח: מה נכשל, גרסת macOS, והמעבד, הזיכרון והגרפיקה של ה-Mac. בלי טקסט מהשיעור, בלי התסריט, בלי מפתחות ובלי שמות קבצים. שום דבר לא יוצא מה-Mac עד שלוחצים על כפתור למטה.",
    rep_attach: (n) => `לשלוח גם את טקסט המאמר ואת התסריט (${n} תווים), כדי שאפשר יהיה לשחזר את הבעיה. רק למפתח, אף פעם לא בדיווח ב-GitHub.`,
    shot_add: "📷 הוספת צילום מסך", shot_bad: "הקובץ הזה אינו תמונה.", shot_max: "עד 3 צילומי מסך.",
    shot_hint: "או מדביקים (Win+Shift+S ואז Ctrl+V). כדאי לוודא שלא רואים בו משהו פרטי, כמו מפתח. רק למפתח, אף פעם לא בדיווח ב-GitHub.",
    rep_send: "שליחה למפתח", rep_sent: "נשלח. תודה!", rep_not_sent: "אי אפשר לשלוח מכאן: מעתיקים את הדיווח במקום.",
    rep_copy: "העתקת הדיווח", rep_github: "פתיחת דיווח ב-GitHub", rep_copied: "הועתק. מדביקים במייל או בהודעה למפתח.",
    set_theme: "מראה", theme_system: "כמו ב-Windows", theme_system_mac: "כמו ב-macOS", theme_light: "בהיר", theme_dark: "כהה",
    errors_first: "השמע מחכה לתיקון מה שחייב תיקון בשלב 3, אחרת הוא יקריא טעויות.",
    terms_title: (pair) => `לתרגם מונחים? (${pair})`, terms_switch: "תרגום מונחים", terms_save: "שמירה והמשך",
    world_title: "העולם שלי (רשות)", world_ph: "למשל: סיעוד, כדורגל, חיפה, הורות", world_add: "הוספה",
    world_sub: "כמה מילים על החיים שלך: עבודה, תחביבים, מקומות, משפחה. מדי פעם המנחים בוחרים מהן דוגמה יומיומית, כדי שהפודקאסט ירגיש קרוב אליך. הן נכנסות רק לפרומפט שמעתיקים לצ'אט, אף פעם לא לסיכום.",
    terms_sub: "מונח שמתורגם מילה במילה עלול לפספס את המשמעות שלו. כבוי: הפודקאסט אומר את המונח כפי שהוא במאמר, עם התרגום בסוגריים בפעם הראשונה. דלוק: המונחים מתורגמים. בוחרים פעם אחת לכל צמד שפות; אפשר לשנות בכל זמן בהגדרות.",
    terms_first: "קודם בוחרים אם לתרגם מונחים (שלב 4).", set_terms: "מונחים בפודקאסטים מתורגמים",
    terms_none: "לתסריט הזה אין רשימת מונחים (הוא נכתב לפני האפשרות הזו), ולכן המונחים נשארים כפי שנכתבו.",
    set_terms_none: "עוד לא נבחר צמד שפות: השאלה תופיע לפני השמע הראשון.",
    set_title: "הגדרות", set_ui: "שפת הממשק של האפליקציה", set_podcast: "שפת הפודקאסטים",
    set_podcast_note: "הפודקאסטים נשארים בשפה הזו, בלי קשר לשפת הממשק או המסמך.",
    ar_untested: "פודקאסטים בערבית הם חדשים ועוד לא נבדקו: אף דובר ערבית לא סקר עדיין אף אחד מהם. נשמח שתדרגו כל פודקאסט בערבית ותכתבו בכמה מילים איך נשמעה הערבית (ניסוח, הגייה, קולות). הביקורת שלכם קובעת מה יתוקן.",
    ar_rate_ask: "פודקאסטים בערבית הם חדשים ועוד לא נבדקו: נשמח לדירוג ולכמה מילים על איך נשמעה הערבית.",
    set_out: "לאן הפודקאסטים נשמרים", set_keys: "מפתחות Gemini (בשביל הקולות)", keys_none: "עוד אין מפתח.",
    key_free: "חשבון Google חינמי מפיק את השמע בלי תשלום, עד מגבלה יומית: בערך 10 בקשות שמע ביום (המסלול החינמי של Google; פודקאסט של 20 דקות לוקח בערך 5). מפתח בתשלום מסיר את המגבלה.",
    key_guide: ["פותחים את Google AI Studio ונכנסים עם חשבון Google.", "לוחצים \"Create API key\" (בוחרים את הפרויקט המוצע, או יוצרים אחד).",
      "לוחצים \"Copy\" ליד המפתח החדש, חוזרים לכאן ומדביקים למטה."],
    key_video: "סרטון קצר: איך עושים את זה", key_open: "פתיחת Google AI Studio", key_paste: "כאן מדביקים את המפתח", key_add: "בדיקה ושמירה", key_use: (u, l, p) => `נוצלו היום ${u} מתוך ${l} בקשות (${p}%)`, key_use_full: "הבקשות של היום נוצלו (100%)", key_use_over: (u, l) => `${u} בקשות היום (יותר מ-${l} החינמיות: מפתח בתשלום?)`, key_use_note: "נספר על ידי Podcaster במחשב הזה: בקשות שנשלחו עם אותו מפתח ממקום אחר לא נספרות. הספירה מתחילה מחדש בחצות לפי שעון קליפורניה, כש-Google מאפס את המכסה.", key_add_more: "בדיקה ושמירה (מפתח נוסף)", key_next: "המפתח נשמר. לחצו על \"הבא\" כדי להמשיך; מפתח שני הוא רשות.",
    key_ok: "המפתח עובד ונשמר רק במחשב הזה (מנהל האישורים של Windows).", key_dup: "המפתח הזה כבר שמור, ולכן לא נוסף דבר. מפתח נוסף צריך להיות מפתח אחר (מחשבון Google או מפרויקט אחר).",
    key_ok_mac: "המפתח עובד ונשמר רק ב-Mac הזה (במחזיק המפתחות, Keychain).",
    key_bad: { invalid: "המפתח הזה לא עובד: מעתיקים אותו שוב, בשלמותו.", region: "Gemini לא זמין במדינה שלך עם המפתח הזה.",
      offline: "אין חיבור לאינטרנט.", other: "לא הצלחנו לבדוק את המפתח" },
    key_second: "מפתח שני מוסיף בקשות רק אם הוא מפרויקט Google אחר.", remove: "הסרה",
    key_privacy: "במסלול החינמי Google עשויה להשתמש בטקסט שהיא מקבלת כדי לשפר את המוצרים שלה.",
    set_extras: "כלים נוספים", set_check: "בדיקה עצמית", run_check: "הרצת בדיקה עצמית", rerun_setup: "הרצת ההגדרה הראשונית מחדש",
    quit: "יציאה מ-Podcaster", quit_done: "Podcaster נעצר. אפשר לסגור את הלשונית.", saved_settings: "נשמר.",
    busy: "מחכים שהמשימה הנוכחית תסתיים.", failed: "נעצר עם שגיאה.", finished: "הסתיים.",
    folder_docs: "מסמכים\\Podcaster (מומלץ)", folder_desk: "שולחן העבודה\\Podcaster",
    folder_docs_mac: "מסמכים/Podcaster (מומלץ)", folder_desk_mac: "שולחן העבודה/Podcaster", folder_other: "תיקייה אחרת:",
    su_title: "ברוכים הבאים ל-Podcaster", su_steps: ["שפות", "מפתח Gemini", "קולות", "תיקייה", "כלים נוספים", "בדיקה"],
    su_lang_sub: "בוחרים את שפת הממשק ואת שפת הפודקאסטים שתפיקו.",
    su_key_sub: "הקולות מגיעים מ-Gemini של Google. כל אחד משתמש במפתח חינמי משלו.",
    skip_now: "דילוג בינתיים", su_key_skip: "אין עדיין מפתח? אפשר לדלג בינתיים: קריאת המאמר, הפרומפטים, בדיקת התסריט וסיכומים עובדים בלעדיו. רק השמע של פודקאסט צריך את המפתח, ואפשר להוסיף אותו בכל זמן בהגדרות.",
    su_folder_sub: "הפודקאסטים, התסריטים והשמע נשמרים בתיקייה הזו.",
    su_extras_sub: "רשות, וגדולים. האפליקציה עובדת גם בלעדיהם; הם הופכים את השמע לאחיד יותר ויכולים לבדוק אותו בהאזנה.",
    su_extras_find: "שימוש בקבצים שכבר במחשב", su_extras_get: "הורדת הכלים שנבחרו",
    su_extras_none: "לא נבחר דבר: אפשר להוסיף אותם אחר כך בהגדרות.", su_installed: "מותקן", su_unavailable: "בינתיים רק ב-Windows", su_licence: "בחירה בו היא הסכמה לרישיון שלו:",
    su_check_sub: "בדיקה אחרונה שהכול עובד במחשב הזה. אלה השלבים שלה:",
    su_check_run: "הרצת הבדיקה", su_total: (s) => `בסך הכול ${s < 60 ? "בערך " + s + " שניות" : "בערך " + Math.round(s / 60) + " דקות"}.`,
    su_done: "מתחילים לעבוד", su_failed: "חלק מהשלבים נכשלו. אפשר להתחיל בכל זאת, ולהריץ את הבדיקה שוב מההגדרות.",
    checks: { python: "Python פועל", packages: "החבילות של הכלים נטענות", https: "חיבור מאובטח עובד (בשביל Gemini)",
      ffmpeg: "מקודד השמע פועל (ffmpeg)", tesseract: "זיהוי טקסט מוכן (Tesseract: אנגלית, עברית)",
      ocr: "קורא עמוד ניסיון (OCR)", uv: "מפעיל הכלים עובד", startup: "הכלים עולים כמו שצריך (פלט בעברית)",
      toolrun: "מייבא שיעור ניסיון", voice: "מפיק משפט ניסיון בקול של Windows", voice_mac: "מפיק משפט ניסיון בקול של ה-Mac",
      crisperwhisper: "CrisperWhisper שומע את משפט הניסיון", canary: "Canary שומע את משפט הניסיון",
      internet: "מגיע ל-Gemini דרך האינטרנט" },
    net: { offline: "אין חיבור לאינטרנט. הפודקאסטים נוצרים ברשת, בעזרת Gemini: מתחברים לאינטרנט, וההודעה תיעלם מעצמה.",
      timeout: "האינטרנט איטי מדי, או שמשהו חוסם את Gemini בשקט. בודקים את החיבור: ההודעה תיעלם מעצמה כש-Gemini יענה.",
      tls: "החיבור המאובטח ל-Google משתנה בדרך: בדרך כלל אנטי-וירוס שבודק HTTPS, רשת של עבודה או של מוסד לימודים, או תאריך ושעה שגויים במחשב.",
      blocked: "חומת אש מונעת מ-Podcaster להגיע ל-Google. מאשרים את Podcaster בחומת האש, או מנסים רשת אחרת.",
      error: "אי אפשר להגיע ל-Gemini כרגע." },
    net_retry: "לבדוק שוב",
    upd_ready: (v, mb) => `גרסה ${v} של Podcaster מוכנה (${mb} MB).`, upd_now: "לעדכן עכשיו", upd_manual: (v) => `יצאה גרסה חדשה של Podcaster (${v}).`,
    upd_get: "להורדה", upd_dl: (p) => `העדכון יורד… ${p}%`, upd_restart: "העדכון מותקן: Podcaster ייפתח מחדש בלשונית חדשה. אפשר לסגור את הלשונית הזו.",
    upd_busy: "מחכים שהשלב הנוכחי יסתיים, ואז מעדכנים.", set_version: "גרסה", upd_check: "בדיקת עדכונים",
    upd_none: "יש לך את הגרסה האחרונה.", upd_err: "לא הצלחנו לבדוק עדכונים (אין אינטרנט?).", upd_dev: "עותק פיתוח (בלי עדכונים)",
    set_updates: "גרסה ועדכונים", upd_channel: "עדכונים מ־", ch_release: "גרסה יציבה (מומלץ)",
    ch_beta: "בטא: פיצ'רים חדשים קודם, אולי עם תקלות",
    ch_note: "בבטא מקבלים פיצ'רים חדשים לפני כולם. חזרה לגרסה היציבה מתקינה את הגרסה היציבה האחרונה, גם אם המספר שלה נמוך מזה של הבטא שלך.",
    upd_badge: "⬆ עדכון",
    seconds: (s) => `~${s} שנ'`,
    machine_title: "המחשב הזה", machine_wait: "בודקים את המחשב…", machine_nogpu: "לא נמצא כרטיס גרפי",
    machine_cpu: (n, c, th) => `מעבד: ${n} (${c} ליבות, ${th} תהליכונים)`, machine_ram: (x) => `זיכרון: ${x}`,
    machine_gpu: (x) => `גרפיקה: ${x}`, machine_note: "נשמר במחשב הזה: לפיו יודעים אילו כלי קול מקומיים המחשב יכול להריץ.",
    made_title: "הפודקאסט שלך בהפקה", made_time: (m) => `זה לוקח בערך ${m} דקות. אפשר להמשיך להשתמש במחשב בינתיים.`,
    eta_left: (s) => (s < 60 ? "נשארה פחות מדקה" : `נשארו בערך ${Math.round(s / 60)} דקות`),
    made_ask: "אחרי ההאזנה, נשמח לדירוג ולכמה מילים על מה אפשר לשפר: כל תשובה עוזרת לשפר את Podcaster.", made_ok: "הבנתי",
    gemini_policy: "Podcaster משתמש בתוכנית החינמית של Gemini, ו-Google יכולה לשנות אותה בכל עת. אם זה יקרה, Podcaster יעבור לבינה מלאכותית קולית שרצה במחשב שלך. Podcaster רץ אצלך, ולכן המחשב שלך מטפל רק בפודקאסטים שלך.",
    coffee: "☕ קנו לי קפה", coffee_sub: "Podcaster חינמי. אם הוא עוזר לך, אפשר להודות ליוצר בקפה.",
    jobs: { "Importing the text": "ייבוא הטקסט", "Fixing the text": "תיקון הטקסט", "Reading the Hebrew PDF (OCR)": "קריאת ה-PDF העברי (OCR)",
      "Reading the scan (OCR)": "קריאת הסריקה (OCR)", "Making the prompt": "הכנת הפרומפט", "Checking the script": "בדיקת התסריט",
      "Making the audio": "הפקת השמע", "Writing with Gemini": "כתיבה עם Gemini", "Self-check": "בדיקה עצמית", "Downloading the extra tools": "הורדת הכלים הנוספים",
      "Looking for the extra tools on this PC": "חיפוש הכלים הנוספים במחשב",
      "Reading the lesson files": "קריאת קבצי השיעור", "Checking the ideas": "בדיקת הרעיונות", "Checking the summary": "בדיקת הסיכום",
      "Reading the files": "קריאת הקבצים", "Checking the findings": "בדיקת הממצאים" },
    // the modes (beta)
    md_drop: "גררו לכאן 1 עד 7 קבצים (‎.pdf, .docx, .pptx, .txt‎)", md_choose: "בחירת קבצים", md_max: "עד 7 קבצים: נוספו הראשונים.",
    md_new_title: "מה Podcaster יכין?", md_files: "הקבצים שלך", md_add: "＋ הוספת קבצים", md_remove: "הסרה",
    md_drop_more: (n, max) => `גררו לכאן עוד קבצים (נוספו ${n} מתוך ${max} לכל היותר)`,
    md_files_note: "עד 7 קבצים, מאותם סוגים כמו תמיד (‎.pdf, .docx, .pptx, .txt‎).",
    md_single: "פודקאסט מקובץ אחד", md_single_sub: "שני מנחים משוחחים על קובץ אחד: הפודקאסט הרגיל.",
    md_lesson: "הכנה לשיעור", md_lesson_sub: "פודקאסט אחד מ-2 עד 7 קבצים לשיעור אחד: כל רעיון מכל קובץ, ומה שמחבר ביניהם.",
    md_summary: "סיכום", md_summary_sub: "סיכום כתוב וקצר של קובץ אחד, לקריאה: הרעיונות המרכזיים, ולצד כל אחד מאיפה הוא לקוח.",
    md_suggested: "מומלץ", md_beta: "בטא", md_lesson_why: "הכנה לשיעור צריכה 2 עד 7 קבצים: הוסיפו עוד קובץ כדי להשתמש בה.",
    md_single_why: "כשיש כמה קבצים, השתמשו בהכנה לשיעור: פודקאסט אחד מכולם.",
    md_summary_why: "סיכום נעשה מקובץ אחד: הסירו את האחרים כדי להשתמש בו.",
    md_kind_new: "עוד לא נבחר סוג", md_pill_summary: "סיכום", md_pill_ready: "מוכן",
    md_l_s1: "הקבצים", md_l_s5: "רעיון לכל פסקה",
    md_l_names: "איך המנחים יקראו לכל קובץ (שם קצר, למשל שם המשפחה של הכותב)",
    md_l_course: "קורס (לא חובה)", md_l_lesson: "שיעור (לא חובה)",
    md_l_course_sub: "המנחים יאמרו באיזה קורס ושיעור מדובר, ויקשרו אליהם כמה נקודות במקומות שהקבצים מאפשרים. שום דבר על הקורס לא מומצא.",
    md_l_lang: "שפת ה-PDF הזה", md_l_read: "קריאת הקבצים", md_l_reread: "שינוי השמות או קריאה מחדש של הקבצים",
    md_l_doc: (id, name, p) => `${id} · ${name}: ${p} פסקאות`,
    md_l_locked: "התסריט מפנה לפסקאות של הקבצים האלה, ולכן אי אפשר לקרוא אותם מחדש עכשיו. כדי לשנות אותם, צרו פודקאסט נוסף.",
    md_l_ideas_intro: "קודם הצ'אט כותב רעיון אחד לכל פסקה בכל קובץ. Podcaster בודק אותם, ואז מכין את הפרומפט לתסריט.",
    md_l_prompt_n: (i, n) => `פרומפט רעיונות ${i} מתוך ${n}`, md_l_all_docs: "כל הקבצים", md_l_saved: "התשובה נשמרה",
    md_l_paste: "הדביקו כאן את כל תשובת הרעיונות של הצ'אט", md_l_save: "שמירת הרעיונות",
    md_l_saved_next: "נשמר. הדביקו את התשובה הבאה: הרעיונות נבדקים כשכל התשובות נמצאות.",
    md_l_new_chat: "הדביקו כל פרומפט כהודעה הראשונה של צ'אט חדש. הפרומפט לתסריט מגיע אחרי שהרעיונות נבדקו.",
    md_l_check: "בדיקת הרעיונות", md_l_ok: "הרעיונות עברו את הבדיקה. הפרומפט לתסריט מוכן בשלב הבא.",
    md_l_found: (n) => (n === 1 ? "הבדיקה מצאה דבר אחד לתקן ברעיונות." : `הבדיקה מצאה ${n} דברים לתקן ברעיונות.`),
    md_l_fix_copy: "העתקת בקשת התיקון", md_l_fix_this: (k) => `העתקת בקשת התיקון לצ'אט הזה (${k})`, md_l_fix_how_this: "הדביקו אותה בצ'אט שענה על הפרומפט הזה, ואז הדביקו את התשובה שלו (מספיקות הרשומות שתוקנו) בתיבה הזו.", md_l_fix_each: "לכל פרומפט עם ממצאים יש בקשת תיקון משלו בתיבה שלו למעלה: שלחו כל אחת לצ'אט שענה על אותו פרומפט.", md_l_fix_how: "הדביקו אותה בצ'אט שכתב את הרעיונות האלה, ואז הדביקו את התשובה המתוקנת שלו בתיבה של אותו פרומפט למעלה.",
    md_l_no_ideas: "אין בתשובה הזו רשומות רעיונות (‎[D1-P1|S] ...‎): הדביקו את כל תשובת הצ'אט.",
    md_l_none: "לכל הקבצים כבר יש רעיונות.", md_l_newideas: "הדבקת רעיונות מתוקנים",
    md_l_count: "הכנה לשיעור מקבלת 2 עד 7 קבצים.",
    md_r_title: "קבצים מובילים ותומכים", md_r_go: "הכנת פרומפט הרעיונות", md_r_change: "שינוי התפקידים",
    md_r_all_sup: "כל הקבצים תומכים: כל אחד מקבל זמן שווה.",
    md_l_roles_intro: "קודם הקובץ המוביל, ואז כל מקור בצ'אט חדש משלו, אחד אחרי השני. הפרומפט של כל מקור מביא איתו את הנושאים של הקובץ המוביל, כך שהצ'אט יודע מה לחפש.",
    md_l_lead_prompt: "הקובץ המוביל", md_l_src_prompt: "מקור",
    md_l_focus: (ids) => `הקובץ המוביל מזכיר את המקור הזה ב-${ids}: הצ'אט מתחיל משם.`,
    md_l_focus_none: "הקובץ המוביל לא מזכיר את המקור הזה בשמו: הצ'אט קורא אותו לפי הנושאים של הקובץ המוביל.",
    md_l_next: "הבא:", md_l_after_lead: "אחרי שהרעיונות של הקובץ המוביל נבדקו",
    md_r_role: "תפקיד", md_r_sup: "תומך", md_r_lead: "מוביל",
    md_r_note: "כל הקבצים מתחילים כתומכים: Podcaster מדבר על כל אחד מהם במידה שווה (טוב לכמה מאמרים על נושא אחד). אם יש קובץ שאותו רוצים להבין (עבודה, מצגת השיעור, סיכום השיעור), סמנו אותו כמוביל: הפודקאסט נבנה סביבו, ושאר הקבצים נכנסים במקומות שבהם הם חשובים לו.",
    md_r_kind: "מה הם הקבצים המובילים?", md_r_k_work: "עבודה ללמוד לעומק", md_r_k_presentation: "מצגת השיעור",
    md_r_k_summary: "סיכום השיעור", md_r_k_other: "אחר",
    md_r_depth: "חלקים בקבצים התומכים שהקבצים המובילים לא נוגעים בהם:",
    md_r_d_none: "בכלל לא", md_r_d_mention: "אזכור", md_r_d_short: "בקצרה", md_r_d_full: "במלואם",
    md_r_always: "כשקובץ תומך סותר קובץ מוביל, או מצוטט על משהו שהוא אומר אחרת, הפודקאסט תמיד מדבר על זה. המטרה היא ללמוד באופן ביקורתי, לא לתת ציון.",
    md_r_reask: "שינוי התפקידים יבקש מהצ'אט את הרעיונות מחדש.",
    md_r_report: "איך הקבצים התומכים קשורים לקבצים המובילים",
    md_r_counts: (u, c, x, p, n) => `בשימוש ${u} · סותר ${c} · מצוטט אחרת ${x} · חלקית ${p} · לא קשור ${n} (פסקאות)`,
    md_r_unrel: "לא קשור:", md_r_v_CONTRA: "סותר", md_r_v_CITED: "מצוטט אחרת",
    md_r_depth_now: "עד כמה התסריט נכנס לחלקים שלא קשורים:", md_r_apply: "החלה",
    md_r_all_related: "כל הפסקאות קשורות לקבצים המובילים.",
    md_warn_split: "4 קבצים ומעלה יוצרים פודקאסט ארוך שקשה יותר לעקוב אחריו. כדאי לשקול לפצל את הקבצים לשני פודקאסטים.",
    md_warn_quota: "יותר מ-5 קבצים יוצרים פודקאסט ארוך, והשמע שלו דורש הרבה בקשות. במסלול החינמי של Gemini (בערך 10 בקשות שמע ביום) ייתכן שיידרש יותר מיום אחד כדי לסיים אותו.",
    md_warn_go: "להוסיף את הקבצים בכל זאת?",
    md_s_s2: "כתיבת הסיכום", md_s_s3: "בדיקת הסיכום", md_s_paste_answer: "הדביקו כאן את כל תשובת הבינה המלאכותית (הסיכום)",
    md_s_saved: (n, title) => `הסיכום נשמר: ${n} מילים${title ? ` · „${title}”` : ""}.`, md_s_show: "הצגת הסיכום", md_s_hide: "הסתרת הסיכום",
    md_s_imp_ready: "הסיכום עבר את הבדיקה: הוא מוכן לקריאה למטה.",
    md_s_imp_found: (n) => (n === 1 ? "מצאנו דרך אחת לשפר את הסיכום." : `מצאנו ${n} דרכים לשפר את הסיכום.`),
    md_s_imp_must: (m) => `${m} מהן חייבות תיקון לפני שהסיכום מוכן.`, md_s_imp_optional: "כולן לא חובה: הסיכום מוכן לקריאה.",
    md_s_imp_how: "הדביקו אותה באותה שיחה של הפרומפט הראשון, ואז הדביקו למטה את הסיכום המשופר.",
    md_s_imp_same_chat: "חשוב: שלחו את הבקשה באותה שיחה בצ'אט שבה שלחתם את הפרומפט הראשון, לא בצ'אט חדש. רק בשיחה הזו יש את המאמר ואת הכללים שלפיהם נכתב הסיכום.",
    md_s_imp_paste: "הדביקו כאן את הסיכום המשופר", md_s_imp_waiting: "הסיכום נבדק מיד כשהוא נשמר.",
    md_s_must_title: "חייב תיקון לפני שהסיכום מוכן", md_s_should_title: "כדאי לתקן (הסיכום מוכן גם בלי)",
    md_s_q_anyway: "להשתמש בסיכום כמו שהוא",
    md_s_stuck_sub: "בשלב הזה הצ'אט היה אמור לתקן את אלה, ולכן הבעיה כנראה בבדיקה של Podcaster, לא בסיכום שלך או בצ'אט. נשמח לדיווח: יש בו רק את ממצאי הבדיקה (בלי שמות, ציטוטים או טקסט מהמאמר). אחר כך אפשר להשתמש בסיכום כמו שהוא.",
    md_s_should_repeat: "הצ'אט לא הצליח עם ההצעות האלה. זה בסדר: הסיכום מוכן.",
    md_s_done_title: "הסיכום שלך", md_s_copy: "העתקת הסיכום", md_s_save: "שמירה כקובץ", md_s_another: "עוד אחד מהמאמר הזה",
    md_s_places: "כל פסקה מסתיימת במקום שממנו היא לקוחה במקור. בסריקה, העמוד הוא העמוד בקובץ ה-PDF, שיכול להיות שונה מהמספר המודפס עליו.",
    md_s_nosections: "אין בתשובה הזו קטעי ‎[B0], [B1]...‎: הדביקו את כל תשובת הצ'אט.", md_speech: "רלוונטי רק להאזנה",
    md_find: "חיפוש במקורות", md_find_sub: "שאלה אחת על 1 עד 7 קבצים: כל פסקה נקראת בשבילה, לפי המשמעות ולא לפי מילות מפתח. מקבלים את הנקודות המרכזיות, ולצד כל אחת מאיפה היא לקוחה.",
    md_pill_find: "ממצאים", md_f_beta: "חיפוש במקורות נמצא בבטא: כדי להשתמש בו, בהגדרות -> גרסה ועדכונים -> עדכונים מ־ בחרו בטא.", md_f_s1: "השאלה והקבצים", md_f_s2: "החיפוש", md_f_s3: "בדיקת הממצאים",
    md_f_question: "מה Podcaster צריך למצוא?", md_f_question_ph: "למשל: מה כתוב כאן על בדידות אצל גברים?",
    md_f_question_sub: "שאלו על משמעות, לא על מילים: „בדידות אצל גברים” מוצאת גם אלמנים, אבות ונורמות של גבריות. שאלה אחת בכל חיפוש.",
    md_f_names: "שם קצר לכל קובץ (מופיע ליד כל ממצא)", md_f_read: "קריאת הקבצים והכנת הפרומפט",
    md_f_asked: "השאלה:", md_f_change: "לשאול שאלה אחרת", md_f_change_save: "הכנת פרומפט לשאלה הזאת",
    md_f_change_note: "הממצאים של השאלה הנוכחית נשמרים בצד: הצ'אט עונה על השאלה החדשה מההתחלה.",
    md_f_paste_answer: "הדביקו כאן את כל תשובת הבינה המלאכותית (הממצאים)",
    md_f_saved: (title) => `הממצאים נשמרו${title ? ` · „${title}”` : ""}.`, md_f_show: "הצגת הממצאים", md_f_hide: "הסתרת הממצאים",
    md_f_imp_ready: "הממצאים עברו את הבדיקה: כל פסקה נבדקה, וכל ממצא תואם את המקור שלו. מוכן לקריאה למטה.",
    md_f_imp_found: (n) => (n === 1 ? "מצאנו דבר אחד לתקן בממצאים." : `מצאנו ${n} דברים לתקן בממצאים.`),
    md_f_imp_must: (m) => `${m} מהם חייבים תיקון לפני שהממצאים מוכנים.`, md_f_imp_optional: "כולם לא חובה: הממצאים מוכנים לקריאה.",
    md_f_imp_how: "הדביקו אותה באותה שיחה של הפרומפט הראשון, ואז הדביקו למטה את התשובה המתוקנת.",
    md_f_imp_same_chat: "חשוב: שלחו את הבקשה באותה שיחה בצ'אט שבה שלחתם את הפרומפט הראשון, לא בצ'אט חדש. רק בשיחה הזו יש את הקבצים ואת הכללים שלפיהם נכתבו הממצאים.",
    md_f_imp_paste: "הדביקו כאן את התשובה המתוקנת", md_f_imp_waiting: "הממצאים נבדקים מיד כשהם נשמרים.",
    md_f_must_title: "חייב תיקון לפני שהממצאים מוכנים", md_f_should_title: "כדאי לתקן (הממצאים מוכנים גם בלי)",
    md_f_q_anyway: "להשתמש בממצאים כמו שהם",
    md_f_stuck_sub: "בשלב הזה הצ'אט היה אמור לתקן את אלה, ולכן הבעיה כנראה בבדיקה של Podcaster, לא בקבצים שלך או בצ'אט. נשמח לדיווח: יש בו רק את ממצאי הבדיקה (בלי שמות, ציטוטים או טקסט מהקבצים). אחר כך אפשר להשתמש בממצאים כמו שהם.",
    md_f_should_repeat: "הצ'אט לא הצליח עם ההצעות האלה. זה בסדר: הממצאים מוכנים.",
    md_f_done_title: "הממצאים שלך", md_f_copy: "העתקת הממצאים", md_f_another: "שאלה נוספת על הקבצים האלה",
    md_f_places: "ליד כל ממצא כתוב מאיפה הוא לקוח: הקובץ, העמוד והפסקה. בסריקה, העמוד הוא העמוד בקובץ ה-PDF, שיכול להיות שונה מהמספר המודפס עליו. „חלקית” מסמן פסקה שרק נוגעת בשאלה: קראו אותה והחליטו.",
    md_f_noverdicts: "אין בתשובה הזו קטע ‎[VERDICTS]‎: הדביקו את כל תשובת הצ'אט.", md_f_question_err: "כתבו קודם את השאלה (עד 500 תווים).",
  },
  ar: {
    nav_home: "البودكاست", nav_settings: "الإعدادات", save: "حفظ", cancel: "إلغاء", job_log: "التفاصيل", back: "رجوع", next: "التالي", skip: "تخطٍّ",
    home_title: "حلقات البودكاست الخاصة بك", home_sub: "حوّل من ملف واحد إلى 7 ملفات درس إلى بودكاست مُدقَّق، أو تحضير للدرس، أو ملخّص للقراءة.",
    home_sub_beta: "حوّل من ملف واحد إلى 7 ملفات درس إلى بودكاست مُدقَّق، أو تحضير للدرس، أو ملخّص للقراءة، أو كل ما تقوله عن سؤال واحد.",
    no_works: "لا توجد حلقات بعد. ابدأ بملف من الأعلى.",
    pill_text: "النص", pill_script: "النص الحواري", pill_ready: "مُدقَّق", pill_audio: "الصوت",
    s1: "إدخال النص", s2: "كتابة النص الحواري", s3: "تحسين النص الحواري", s4: "الصوت",
    st_todo: "لم يبدأ", st_done: "اكتمل", st_attention: "يمكن تحسينه", st_wait: "بعد الخطوة السابقة", st_running: "قيد العمل…",
    pdf_pages: "الصفحات (مثلًا 2-13؛ فارغ = الكل)", pdf_lang: "لغة المستند", lang_he: "العبرية", lang_en: "الإنجليزية", lang_ar: "العربية (جديدة)",
    pdf_repair: "إصلاح أخطاء التعرّف الضوئي الشائعة (مُستحسن)", pdf_scan: "ملف PDF هذا ممسوح ضوئيًا: سيُقرأ نصّه بالتعرّف الضوئي، وقد يستغرق ذلك بضع دقائق.",
    pdf_hebrew_note: "تُقرأ ملفات PDF العبرية صفحةً صفحة بالتعرّف الضوئي (أدقّ من طبقة النص فيها).",
    import: "استيراد", paragraphs: (p, b) => `${p} فقرة في ${b} أجزاء.`, show_text: "عرض النص", hide_text: "إخفاء النص",
    rv_open: (n) => (n ? `قراءة النص: ${n} مواضع للتدقيق` : "قراءة النص"),
    rv_open_sub: "اختياري: الصفحة بجانب النص المقروء منها، مع الكلمات التي لا يثق بها التعرّف الضوئي. يُستحسن ذلك قبل كتابة النص الحواري.",
    rv_title: "قراءة النص", rv_back: "العودة إلى البودكاست",
    rv_sub: "الصفحة كما رآها التعرّف الضوئي، بجانب النص الذي قرأه. الكلمات غير المؤكدة مُعلَّمة. انقر على كلمة خاطئة لإضافتها إلى التصحيحات، واكتب الصحيحة ثم احفظ: يُرتَّب النص من جديد مما قُرئ (دون تعرّف ضوئي جديد، بضع ثوانٍ).",
    rv_sub_he: "المُعلَّم: حروف لاتينية داخل نص عبري (عادةً كلمة عبرية قُرئت خطأً). التصحيح يستبدل هذا النص نفسه في كل مكان يظهر فيه: للكلمة القصيرة خذ الكلمة المجاورة لها أيضًا.",
    rv_page_opt: (n, k) => `صفحة ${n}${k ? ` · ${k} للتدقيق` : ""}`, rv_prev: "الصفحة السابقة", rv_next: "الصفحة التالية",
    rv_printed: (p) => `الصفحة المطبوعة ${p}`, rv_doubts: "كلمات غير مؤكدة في هذه الصفحة:", rv_no_doubts: "لا شيء مشكوك فيه في هذه الصفحة.",
    rv_flagged: "فقرات للتدقيق في هذه الصفحة:",
    rv_flags: { fragment: "مقطع قصير جدًا", cut: "لا تنتهي كجملة (ربما قُطع النص)", mid: "تبدأ في منتصف جملة (نص قبلها ناقص أو في غير مكانه)",
      junk: "رموز مشوّهة", unknown: (p) => `${p} كلمات غير معروفة` },
    rv_click_hint: "انقر على كلمة لتصحيحها، أو حدّد عدة كلمات واضغط «إضافة التحديد».",
    rv_fixes: "التصحيحات", rv_wrong: "الخطأ", rv_right: "الصحيح", rv_add: "إضافة سطر", rv_add_sel: "إضافة التحديد", rv_remove: "حذف",
    rv_right_ph: "النص الصحيح", rv_skip_note: "السطر الذي لا نص صحيح فيه لا يُحفظ.",
    rv_save: "حفظ وإعادة القراءة", rv_save_note: "يُعاد الترتيب والموجِّه فقط: لا تمر الصفحات بالتعرّف الضوئي مرة أخرى. يستغرق ذلك بضع ثوانٍ.",
    rv_saved: "حُفظت التصحيحات وأُعيدت قراءة النص.",
    rv_found: "صُحِّح", rv_found_n: (n) => `صُحِّح في ${n} مواضع`, rv_not_found: "غير موجود في النص: تحقق من الإملاء",
    rv_locked: "كُتب النص الحواري من هذا النص، لذا لا يمكن تغييره الآن (سيغيّر ذلك أرقام الفقرات التي يشير إليها). لاستخدام التصحيحات، أنشئ بودكاست آخر من هذا المقال.",
    rv_noocr: "لم يُحفظ التعرّف الضوئي لهذا المستند كاملًا، لذا لا يمكن إعادة قراءته دون تعرّف ضوئي جديد.",
    rv_noreview: "لا شيء للتدقيق: هذا النص لم يأتِ من التعرّف الضوئي.",
    rv_auto: (n) => `تغييرات تلقائية (${n})`, rv_auto_sub: "أخطاء إملائية صحّحها الترتيب بنفسه، للعلم.",
    rv_notes: (n) => `ما غيّرته الإصلاحات التلقائية (${n})`, rv_no_pic: "لا صورة لهذه الصفحة.", rv_zoom: "انقر على الصورة للتكبير أو التصغير",
    open_folder: "فتح المجلد",
    copy_big: "نسخ الموجِّه", copy_sub: "ثم الصقه في محادثة جديدة مع الذكاء الاصطناعي وأرسله.", new_chat: "ابدأ محادثة جديدة لكل بودكاست: الصق الموجِّه، أو أرفق الملف المحفوظ، كأول رسالة في محادثة جديدة، كي لا يختلط به شيء من محادثة سابقة. ثم أرسل طلبات التحسين في المحادثة نفسها.", save_prompt: "حفظ كملف", save_sub: "أو احفظه وأرفق الملف في محادثة جديدة.", long_prompt: (n) => `الموجِّه طويل (${n} حرفًا): قد يقطعه اللصق. الأفضل حفظه كملف وإرفاق الملف في المحادثة.`, no_paste: (n) => `الموجِّه أطول من أن يُلصق (${n} حرفًا؛ المحادثات تقطع النص الملصق عند 32,000). احفظه كملف وأرفق الملف في المحادثة.`, no_paste_btn: "أطول من أن يُلصق: احفظه كملف",
    copied: "تم النسخ. الصقه في المحادثة (Ctrl+V) وأرسله.", chats: "فتح محادثة:",
    paste_answer: "الصق هنا إجابة الذكاء الاصطناعي كاملة (كُتبت في عدة ردود؟ الصقها كلها بالترتيب)", save_answer: "حفظ وتدقيق",
    script_saved: (n, title) => `تم حفظ النص الحواري: ${n} مداخلة${title ? ` · «${title}»` : ""}.`, new_answer: "لصق إجابة جديدة بدلًا منه",
    empty_answer: "الصق إجابة الذكاء الاصطناعي أولًا.",
    imp_ready: "النص الحواري جاهز: اجتاز كل الفحوص.",
    must_title: "يجب إصلاحه قبل الصوت", should_title: "يُستحسن إصلاحه (يمكنك المتابعة إلى الصوت من دونه)",
    again_n: (n) => `وُجد ${n} مرات متتالية`, rounds_note: (n, lim) => `جولة التحسين ${n} من ${lim}.`,
    same_script: "أعادت المحادثة النص نفسه حرفيًا: لم يتغير شيء. إن كنت قد لصقت أحدث إجابة لها، فهي لا تستطيع إصلاح ما في القائمة: انظر القائمة.",
    should_repeat: "لم تتمكن المحادثة من تطبيق هذه الاقتراحات. لا بأس: تابع إلى الصوت (الخطوة 4).",
    stuck_title: (n) => `لم يُصلَح بعد ${n} جولات`,
    stuck_sub: "كان ينبغي أن تصلح المحادثة هذا حتى الآن، فالمشكلة على الأرجح في تدقيق Podcaster، لا في نصك أو في المحادثة. نرجو إرسال بلاغ: فيه نتائج التدقيق فقط (بلا أسماء أو اقتباسات أو نص من المقال). بعدها يمكنك إنتاج البودكاست كما هو.",
    imp_found: (n) => (n === 1 ? "وجدنا طريقة واحدة لتحسين النص الحواري." : `وجدنا ${n} طرق لتحسين النص الحواري.`),
    imp_must: (m) => `${m} منها يجب إصلاحها قبل الصوت.`, imp_optional: "كلها اختيارية: يمكنك إنتاج الصوت الآن.",
    imp_copy: "نسخ طلب التحسين", imp_how: "الصقه في المحادثة نفسها التي أرسلت فيها الموجِّه الأول، ثم الصق النص المحسَّن في الأسفل.", imp_same_chat: "مهم: أرسل هذا الطلب في محادثة الدردشة نفسها التي أرسلت فيها الموجِّه الأول (ملصقًا أو مرفقًا كملف)، لا في محادثة جديدة. تلك المحادثة وحدها فيها المقال والقواعد التي كُتب النص وفقها.", imp_lost: "فقدت تلك المحادثة؟ افتح محادثة جديدة، وأرفق الملفين أدناه (الموجِّه والنص كما هو الآن)، ثم الصق الطلب في الرسالة نفسها.", save_script: "حفظ النص",
    imp_paste: "الصق النص المحسَّن هنا", imp_save: "حفظ وتدقيق من جديد", imp_waiting: "يُدقَّق النص فور حفظه.",
    check_again: "تدقيق من جديد",
    nokey: "أضف مفتاح Gemini أولًا: فهو الذي يصنع الأصوات.", add_key: "إضافة مفتاح",
    est: (min, req) => `نحو ${min} دقيقة من الصوت، ونحو ${req} طلبات صوت إلى Gemini.`,
    free_note: "تحصل حسابات Google المجانية على نحو 10 طلبات صوت يوميًا.",
    level_note: (m) => `تُوازَن كل مداخلة بواسطة CrisperWhisper (يضيف نحو ${m} دقيقة).`,
    listen_check: (m) => `الاستماع أيضًا وتسجيل الكلمات المحذوفة أو المتغيّرة (نحو ${m} دقيقة إضافية)`,
    audio_all: "إنتاج البودكاست", sample_btn: "الاستماع إلى عيّنة",
    sample_note: (m) => `العيّنة مقطع قصير من البودكاست الكامل: افتتاحيته وجزؤه الأول (نحو ${m} دقيقة)، تُصنع بطلبين من طلبات اليوم، لتسمع الأصوات قبل إنتاج البودكاست كله.`,
    sample_file: "عيّنتك",
    count_label: "إضافة حلقاتي المكتملة إلى العدّاد العام للمشروع",
    count_note: "تُرسَل كلمة «podcast» فقط، مرة واحدة لكل حلقة مكتملة: لا شيء عنك أو عن المقال أو النص.", audio_note: "يُحفظ كل جزء عند صنعه: إعادة التشغيل تصنع ما تغيّر فقط.",
    final_file: "البودكاست الخاص بك", test_file: "ملفات سابقة", jump_to: (n) => `الانتقال إلى جزء (${n})`, jump_est: "~ تقريبًا هناك",
    rename: "إعادة التسمية", rename_save: "حفظ الاسم", renamed: "تمت إعادة التسمية.",
    finished_title: "اكتمل هذا البودكاست.", another: "بودكاست آخر من المقال نفسه",
    rate_q: "كيف كان هذا البودكاست؟", rate_thanks: (s) => `شكرًا! قيّمته بـ ${s} من 5.`, rate_change: "تغيير",
    rate_low: "ما الذي يمكن تحسينه؟ بضع كلمات تساعد المطوّر على تحسين Podcaster.", rate_low_ph: "ما الذي كان ناقصًا أو خاطئًا أو صعب المتابعة؟",
    rate_send: "إرسال", rate_skip: "إرسال دون كلمات", rate_sent_note: "أُرسِل إلى المطوّر: النجوم وكلماتك، ولا شيء غير ذلك.",
    rate_saved_note: "حُفظ على هذا الحاسوب (نموذج المطوّر لم يُعدّ بعد).",
    req_title: "لديك فكرة أو طلب؟", req_sub: "ميزة تفتقدها، نوع ملف، لغة، شيء أعاقك: اكتبه هنا.", req_ph: "ما الذي يجعل Podcaster أفضل لك؟", req_send: "إرسال إلى المطوّر", req_note: "تُرسل هذه الكلمات فقط: بلا اسم ولا ملفات ولا نص من الدرس.", req_sent: "أُرسل. شكرًا!",
    del_btn: "حذف…", del_card: "حذف", del_confirm: (x) => `حذف "${x}"؟ ينتقل إلى السلة، ويمكن استعادته منها.`, del_confirm_stop: (x) => `"${x}" قيد الإنتاج الآن. إيقافه وحذفه؟ ينتقل إلى السلة، ويمكن استعادته منها.`, del_title: "حذف", del_has: "ما في هذا البودكاست حتى الآن (ينتقل كله إلى السلة):", del_stop: "إيقاف الخطوة الجارية والحذف", del_check_n: (n) => `${n} للإصلاح`, del_audio: "حذف الصوت فقط",
    del_audio_sub: "ينتقل الصوت إلى السلة؛ ويبقى البودكاست ونصه. استعده من السلة، أو أنتجه من جديد (وهذا يستهلك طلبات اليوم مرة أخرى).",
    del_all: "حذف هذا البودكاست", del_all_sub: "ينتقل البودكاست إلى السلة، ويمكن استعادته منها. ويُحفظ نص المقال في كل الأحوال، فلا يُقرأ الملف نفسه من جديد في المرة القادمة.",
    del_done: "نُقل إلى السلة.", pill_sample: "عيّنة",
    q_name: "⚡ أثق بك يا Podcaster", q_steps: ["القراءة", "محادثتك", "التدقيق", "الصوت", "جاهز"],
    q_reading: "نقرأ ملفك…", q_turn: "دورك: انسخ الموجِّه (أو احفظه كملف)، والصقه أو أرفقه في محادثة جديدة مع الذكاء الاصطناعي وأرسله. ثم الصق إجابته كاملة في الأسفل.",
    q_checking: "ندقّق النص…", q_fix: (m) => (m === 1 ? "وجد التدقيق أمرًا واحدًا يجب إصلاحه." : `وجد التدقيق ${m} أمور يجب إصلاحها.`) + " انسخ هذا الطلب إلى المحادثة نفسها التي أرسلت فيها الموجِّه الأول، ثم الصق النص الجديد في الأسفل.",
    q_anyway: "إنتاج البودكاست على أي حال", q_short: (m, lo) => `النص أقصر من الحد الأدنى المعتاد: نحو ${m} دقيقة، بينما يناسب هذا النص عادةً ${lo} دقيقة على الأقل. الحلقة القصيرة تُسقط بعض الأفكار. يمكنك إنتاجها كما هي، أو طلب نص أطول من المحادثة.`, q_short_ok: "إنتاجها كما هي", q_short_more: "نسخ طلب لنص أطول", short_note: (m, lo) => `نص قصير: نحو ${m} دقيقة (يناسب هذا النص عادةً ${lo} دقيقة على الأقل).`, q_key: "أمر أخير: الأصوات تأتي من Gemini من Google، ويحتاج إلى مفتاحك المجاني.",
    q_audio: (min, req) => `ننتج الصوت: نحو ${min} دقيقة من البودكاست، ${req} من نحو 10 طلبات مجانية اليوم.`,
    show_steps: "عرض كل الخطوات", quick_on: "الوضع السريع لهذا البودكاست",
    set_voice: "كيف يفكّر المقدّمان ويتحدّثان", vs_author: "صوت المطوّر (موصى به)", vs_author_sub: "مباشر، يرتّب الخيارات، يشكّ في كل طرف وفي نفسه أيضًا؛ هادئ وحيّ، دون مبالغة في الأداء.", vs_plain: "بسيط", vs_plain_sub: "قواعد الحوار المعتادة فقط.", vs_note: "يُحفَظ لكل الحلقات حتى تغيّره.",
    set_quick: "الوضع السريع للحلقات الجديدة: يُعرض فقط ما يحتاج إليك؛ القراءة والتدقيق والصوت تعمل وحدها (ويُتخطّى فحص الاستماع الطويل).",
    auto_btn: "موجِّه تلقائي", auto_info: "يرسل Podcaster الموجِّه إلى Gemini نيابةً عنك ويحفظ الإجابة: لا شيء لتنسخه أو تحفظه أو تلصقه. يستخدم مفتاح Gemini الخاص بك، المفتاح نفسه الذي يُنتج الصوت. مع مفتاح مدفوع، تُحتسب التكلفة على الحساب نفسه.", set_auto: "الموجِّه التلقائي في الوضع السريع: تُكتب الحلقات الجديدة بواسطة Gemini بمفتاحك، وتُرسل إليه ملاحظات التدقيق، حتى 3 جولات. عند الإيقاف: تنسخ الموجِّه إلى محادثة بنفسك.", auto_noprompt: "الموجِّه ليس جاهزًا بعد.", auto_noimprove: "لا شيء لإصلاحه.",
    su_voice_sub: "اختر صوتي المقدّمَين. تُصنع العيّنة مرة واحدة لكل صوت (طلب واحد من طلبات اليوم المجانية) وتُحفظ.",
    host_a: "المقدّم A", host_b: "المقدّم B", play_sample: "▶ عيّنة", make_sample: "▶ صنع عيّنة (طلب واحد)",
    more_voices: "أصوات أكثر", fewer_voices: "أصوات أقل", sample_making: "نصنع العيّنة…", voices_differ: "اختر صوتين مختلفين.",
    set_voices: "الصوتان",
    quota_wait: (x) => `نفدت طلبات اليوم المجانية. سينهي Podcaster هذا البودكاست وحده بعد ${x}، عندما تعيد Google ضبط الحد، إن كان مفتوحًا حينها؛ وإلا ففي المرة القادمة التي تفتحه فيها.`,
    plan_line: (need, made, left) => `يحتاج هذا البودكاست إلى ${need} من طلبات الصوت${made ? ` (${made} جاهزة بالفعل)` : ""}. الطلبات المتبقية اليوم: ${left}.`,
    plan_made: "صوته كله جاهز بالفعل: لا حاجة إلى طلبات.", plan_over: "هذا أكثر من الطلبات المتبقية اليوم.",
    plan_none_left: "نفدت طلبات اليوم المجانية.",
    fit_btn: (min, k, n) => `إنتاج ما يتسع له اليوم (نحو ${min} دقيقة، ${k} من ${n} أجزاء)`, all_later: "إنتاج الكل (يكتمل بعد إعادة الضبط)",
    fit_sub: "تُنتَج الآن الأجزاء الكاملة التي تتسع لها طلبات اليوم، لتبدأ الاستماع. وينتج Podcaster الباقي وحده بعد أن تعيد Google ضبط الحد (منتصف الليل بتوقيت كاليفورنيا)، إن كان مفتوحًا حينها؛ وإلا ففي المرة القادمة التي تفتحه فيها.",
    part_title: (k, n, min) => `جاهز حتى الآن: ${k} من ${n} أجزاء (نحو ${min} دقيقة)`,
    part_wait: (x) => `سينتج Podcaster الباقي وحده بعد ${x}، عندما تعيد Google ضبط الحد، إن كان مفتوحًا حينها؛ وإلا ففي المرة القادمة التي تفتحه فيها.`,
    resumed: "أُغلق Podcaster أثناء إنتاج هذا الصوت، فتابع من حيث توقف: احتُفظ بالأجزاء التي أُنتجت.",
    quit_audio: "ما زال الصوت قيد الإنتاج. إن خرجت الآن فسيتابعه Podcaster في المرة القادمة التي تفتحه فيها (يُعاد إنتاج المقطع الجاري الآن). هل تخرج رغم ذلك؟",
    q_failed: "توقّف الوضع السريع هنا.", q_retry: "إعادة المحاولة",
    listened: "تم الاستماع", search_ph: "البحث في العناوين والمساقات والوسوم والنصوص", all_courses: "الكل", unlistened: "لم يُستمع إليها بعد",
    course: "المساق", tags: "الوسوم (مفصولة بفواصل)", organise: "المساق والوسوم", no_course: "دون مساق",
    sem_title: "الفصول الدراسية", sem_all: "كل الفصول", sem_now: "الآن", sem_add: "+ إضافة فصل", sem_rename: "إعادة التسمية",
    sem_rename_ph: "اسم الفصل (فارغ: الاسم الافتراضي)", semester: "الفصل الدراسي",
    sem_default: (term, y) => ({ a: `الفصل الأول ${y}`, b: `الفصل الثاني ${y}`, summer: `الفصل الصيفي ${y}` }[term] || `${y}`),
    set_copy: "نسخ الحلقات المكتملة إلى مجلد أيضًا", copy_none: "دون نسخ", copy_drive: (x) => `Google Drive: ${x}`,
    copy_other: "مجلد آخر:", copy_note: "يزامن Google Drive لسطح المكتب (أو OneDrive) هذا المجلد، فتصل الحلقات المكتملة إلى تطبيق Drive في هاتفك.",
    copied_to: "نُسخ أيضًا إلى:",
    set_phone: "الاستخدام من الهاتف", phone_on: "تشغيل", phone_off: "إيقاف",
    phone_sub: "على شبكة Wi-Fi نفسها: امسح الرمز بكاميرا الهاتف. يحصل الهاتف على رابط خاص به يتوقف عن العمل عند إيقاف هذا الخيار أو إنهاء Podcaster. قد يسأل Windows مرة واحدة عن السماح لـ Podcaster على الشبكات الخاصة: اسمح بذلك.",
    phone_sub_mac: "على شبكة Wi-Fi نفسها: امسح الرمز بكاميرا الهاتف. يحصل الهاتف على رابط خاص به يتوقف عن العمل عند إيقاف هذا الخيار أو إنهاء Podcaster. قد يسأل macOS مرة واحدة عن السماح لـ Python بقبول اتصالات الشبكة الواردة: اسمح بذلك.",
    nav_bin: "السلة", bin_title: "السلة", bin_sub: "ما حذفته. استعده، أو احذفه نهائيًا (ويصل مع ذلك إلى سلة محذوفات Windows).",
    bin_sub_mac: "ما حذفته. استعده، أو احذفه نهائيًا (ويصل مع ذلك إلى سلة المهملات في Mac).",
    bin_empty_list: "السلة فارغة.", bin_podcast: "بودكاست", bin_audio: "صوت", bin_restore: "استعادة", bin_forever: "حذف نهائي",
    bin_empty: "إفراغ السلة", bin_confirm: "حذف كل ما في السلة نهائيًا؟", bin_restored: "تمت الاستعادة.",
    dl_running: (p) => `جارٍ تنزيل الأدوات الإضافية${p}`, dl_go_on: "يمكنك المتابعة: التنزيل مستمر في الخلفية.",
    dl_done: "تم تثبيت الأدوات الإضافية.", dl_failed: "توقّف تنزيل الأدوات الإضافية. حاول من جديد من الإعدادات.",
    dl_check_wait: (p) => `ينتظر الفحص الأدوات الإضافية: ما زالت تُنزَّل${p}. يفحصها الفحص أيضًا، لذا يعمل بعد تثبيتها. يمكنك البدء باستخدام Podcaster الآن وتشغيل الفحص لاحقًا من الإعدادات.`,
    dl_start_now: "ابدأ باستخدام Podcaster الآن", dl_check_busy: "متاح بعد تثبيت الأدوات الإضافية.",
    same_deleted: (x) => `صنعت سابقًا بودكاست من هذا الملف نفسه («${x}»، وقد حُذف). نصّه ما زال هنا.`,
    another_sub: "يستخدم النص المقروء من هذا المقال: لا قراءة ولا تعرّف ضوئي من جديد. نص حواري جديد وصوت جديد.",
    unlock: "تغيير شيء في هذا البودكاست",
    same_title: (x) => `استوردت هذا الملف نفسه من قبل، باسم «${x}».`, same_sub: "نصّه مقروء بالفعل. هل تستخدمه، أم تقرأ الملف من جديد؟",
    same_use: "استخدام النص المقروء", same_again: "القراءة من جديد",
    err_title: (x) => `حدث خطأ أثناء: ${x}.`, err_sub: "غالبًا ما يُظهر الفحص الذاتي السبب. إن تكرّر الأمر، أبلِغ عنه.",
    err_check: "تشغيل الفحص الذاتي", err_report: "الإبلاغ عن المشكلة", err_details: "ماذا حدث", err_close: "إغلاق",
    rep_title: "ما يتضمنه البلاغ", rep_sub: "يُرسَل هذا فقط: ما الذي فشل، وإصدار Windows، ومعالج هذا الحاسوب وذاكرته ورسومياته. لا نص من الدرس، ولا النص الحواري، ولا مفاتيح، ولا أسماء ملفات. لا يغادر شيء هذا الحاسوب حتى تضغط زرًا في الأسفل.",
    rep_sub_mac: "يُرسَل هذا فقط: ما الذي فشل، وإصدار macOS، ومعالج جهاز Mac هذا وذاكرته ورسومياته. لا نص من الدرس، ولا النص الحواري، ولا مفاتيح، ولا أسماء ملفات. لا يغادر شيء جهاز Mac هذا حتى تضغط زرًا في الأسفل.",
    rep_attach: (n) => `أرسل أيضًا نص المقال والنص الحواري (${n} حرفًا)، ليتمكن المطوّر من إعادة إنتاج المشكلة. إلى المطوّر فقط، ولا يظهر أبدًا في بلاغ GitHub.`,
    shot_add: "📷 إضافة لقطة شاشة", shot_bad: "هذا الملف ليس صورة.", shot_max: "حتى 3 لقطات شاشة.",
    shot_hint: "أو الصقها (Win+Shift+S ثم Ctrl+V). تأكد أنها لا تُظهر شيئًا خاصًا، كالمفتاح. إلى المطوّر فقط، ولا تظهر أبدًا في بلاغ GitHub.",
    rep_send: "إرسال إلى المطوّر", rep_sent: "أُرسل. شكرًا!", rep_not_sent: "تعذّر الإرسال من هنا: انسخ البلاغ بدلًا من ذلك.",
    rep_copy: "نسخ البلاغ", rep_github: "فتح بلاغ في GitHub", rep_copied: "تم النسخ. الصقه في رسالة بريد أو رسالة إلى المطوّر.",
    set_theme: "المظهر", theme_system: "مثل Windows", theme_system_mac: "مثل macOS", theme_light: "فاتح", theme_dark: "داكن",
    errors_first: "ينتظر الصوت إصلاح ما يجب إصلاحه في الخطوة 3، وإلا فسيقرأ أخطاء.",
    terms_title: (pair) => `ترجمة المصطلحات؟ (${pair})`, terms_switch: "ترجمة المصطلحات", terms_save: "حفظ ومتابعة",
    world_title: "عالمي (اختياري)", world_ph: "مثلًا: التمريض، كرة القدم، حيفا، تربية الأطفال", world_add: "إضافة",
    world_sub: "بضع كلمات عن حياتك: العمل، الهوايات، الأماكن، العائلة. يختار المقدّمان منها مثالًا يوميًا بين الحين والآخر، ليبدو البودكاست أقرب إليك. تدخل فقط في الموجِّه الذي تنسخه إلى المحادثة، ولا تدخل أبدًا في الملخص.",
    terms_sub: "قد تُفقِد ترجمةُ المصطلح كلمةً بكلمة معناه. مُطفأ: يقول البودكاست المصطلح كما ورد في المقال، مع الترجمة بين قوسين في المرة الأولى. مُشغَّل: تُترجَم المصطلحات. يُختار مرة واحدة لكل زوج لغات، ويمكن تغييره في أي وقت من الإعدادات.",
    terms_first: "اختر أولًا هل تُترجَم المصطلحات (الخطوة 4).", set_terms: "المصطلحات في البودكاست المترجم",
    terms_none: "ليس لهذا النص قائمة بمصطلحاته (كُتب قبل هذا الخيار)، لذا تبقى المصطلحات كما كُتبت.",
    set_terms_none: "لم يُختر زوج لغات بعد: سيُطرح السؤال قبل أول صوت.",
    set_title: "الإعدادات", set_ui: "لغة شاشات التطبيق", set_podcast: "لغة البودكاست",
    set_podcast_note: "تبقى الحلقات بهذه اللغة مهما كانت لغة الشاشات أو المستند.",
    ar_untested: "الحلقات بالعربية جديدة ولم تُختبر بعد: لم يراجع أيّ متحدث بالعربية أيًّا منها حتى الآن. يُرجى تقييم كل حلقة بالعربية وكتابة بضع كلمات عن العربية فيها (الصياغة والنطق والأصوات). مراجعتك تحدّد ما سيُصلَح.",
    ar_rate_ask: "الحلقات بالعربية جديدة ولم تُختبر بعد: يُرجى تقييم هذه الحلقة وكتابة رأيك في العربية فيها.",
    set_out: "أين تُحفظ حلقاتك", set_keys: "مفاتيح Gemini (للأصوات)", keys_none: "لا يوجد مفتاح بعد.",
    key_free: "تستطيع حسابات Google المجانية إنتاج الصوت دون تكلفة، ضمن حدّ يومي: نحو 10 طلبات صوت يوميًا (الخطة المجانية من Google؛ بودكاست مدته 20 دقيقة يستهلك نحو 5). المفتاح المدفوع يرفع الحد.",
    key_guide: ["افتح Google AI Studio وسجّل الدخول بحساب Google.", "اضغط \"Create API key\" (اختر المشروع المقترح، أو أنشئ واحدًا).",
      "اضغط \"Copy\" بجانب المفتاح الجديد، ثم عُد إلى هنا والصقه في الأسفل."],
    key_video: "شاهد كيف (دقيقة واحدة)", key_open: "فتح Google AI Studio", key_paste: "الصق مفتاحك هنا", key_add: "اختبار وحفظ", key_use: (u, l, p) => `استُخدم اليوم ${u} من ${l} طلبات (${p}%)`, key_use_full: "استُنفدت طلبات اليوم (100%)", key_use_over: (u, l) => `${u} طلبًا اليوم (أكثر من ${l} المجانية: مفتاح مدفوع؟)`, key_use_note: "يحسبها Podcaster على هذا الحاسوب: الطلبات المرسلة بالمفتاح نفسه من مكان آخر لا تُحسب. يبدأ العدّ من جديد عند منتصف الليل بتوقيت كاليفورنيا، حين تعيد Google ضبط الحد.", key_add_more: "اختبار وحفظ (مفتاح إضافي)", key_next: "حُفظ مفتاحك. اضغط \"التالي\" للمتابعة؛ المفتاح الثاني اختياري.",
    key_ok: "مفتاحك يعمل وقد حُفظ على هذا الحاسوب فقط (مدير بيانات الاعتماد في Windows).", key_dup: "هذا المفتاح محفوظ بالفعل، فلم يُضف شيء. يجب أن يكون المفتاح الإضافي مفتاحًا آخر (من حساب Google أو مشروع آخر).",
    key_ok_mac: "مفتاحك يعمل وقد حُفظ على جهاز Mac هذا فقط (في سلسلة المفاتيح Keychain).",
    key_bad: { invalid: "هذا المفتاح لا يعمل: انسخه من جديد، كاملًا.", region: "Gemini غير متاح في بلدك بهذا المفتاح.",
      offline: "لا يوجد اتصال بالإنترنت.", other: "تعذّر اختبار المفتاح" },
    key_second: "المفتاح الثاني يضيف طلبات فقط إذا كان من مشروع Google آخر.", remove: "إزالة",
    key_privacy: "في الخطة المجانية، قد تستخدم Google النص الذي تتلقاه لتحسين منتجاتها.",
    set_extras: "أدوات إضافية", set_check: "الفحص الذاتي", run_check: "تشغيل الفحص الذاتي", rerun_setup: "إعادة الإعداد الأولي",
    quit: "إنهاء Podcaster", quit_done: "توقّف Podcaster. يمكنك إغلاق هذا التبويب.", saved_settings: "تم الحفظ.",
    busy: "انتظر حتى تنتهي المهمة الجارية.", failed: "توقّف بسبب خطأ.", finished: "اكتمل.",
    folder_docs: "المستندات\\Podcaster (مُستحسن)", folder_desk: "سطح المكتب\\Podcaster",
    folder_docs_mac: "المستندات/Podcaster (مُستحسن)", folder_desk_mac: "سطح المكتب/Podcaster", folder_other: "مجلد آخر:",
    su_title: "مرحبًا بك في Podcaster", su_steps: ["اللغات", "مفتاح Gemini", "الأصوات", "المجلد", "أدوات إضافية", "الفحص"],
    su_lang_sub: "اختر لغة الشاشات ولغة الحلقات التي ستنتجها.",
    su_key_sub: "الأصوات تأتي من Gemini من Google. يستخدم كل شخص مفتاحه المجاني الخاص.",
    skip_now: "تخطٍّ الآن", su_key_skip: "لا مفتاح بعد؟ تخطَّ هذه الخطوة الآن: قراءة المقال والموجِّهات وتدقيق النص والملخصات تعمل كلها بدونه. صوت البودكاست وحده يحتاج إلى المفتاح، ويمكنك إضافته في أي وقت من الإعدادات.",
    su_folder_sub: "تُحفظ حلقاتك ونصوصها وأصواتها في هذا المجلد.",
    su_extras_sub: "اختيارية وكبيرة الحجم. يعمل التطبيق بدونها؛ وهي تجعل الصوت أكثر توازنًا ويمكنها فحصه بالاستماع.",
    su_extras_find: "استخدام ملفات موجودة على هذا الحاسوب", su_extras_get: "تنزيل الأدوات المختارة",
    su_extras_none: "لم يُختر شيء: يمكنك إضافتها لاحقًا من الإعدادات.", su_installed: "مثبّتة", su_unavailable: "على Windows فقط حاليًا", su_licence: "اختيارها يعني قبول ترخيصها:",
    su_check_sub: "فحص أخير للتأكد من أن كل شيء يعمل على هذا الحاسوب. يشمل هذه الخطوات:",
    su_check_run: "تشغيل الفحص", su_total: (s) => `${s < 60 ? "نحو " + s + " ثانية" : "نحو " + Math.round(s / 60) + " دقيقة"} في المجموع.`,
    su_done: "ابدأ باستخدام Podcaster", su_failed: "فشلت بعض الخطوات. يمكنك البدء مع ذلك، وتشغيل الفحص من جديد من الإعدادات.",
    checks: { python: "Python يعمل", packages: "حزم الأدوات تُحمَّل", https: "الاتصالات الآمنة تعمل (لـ Gemini)",
      ffmpeg: "مُرمّز الصوت يعمل (ffmpeg)", tesseract: "التعرّف على النص جاهز (Tesseract: الإنجليزية، العبرية)",
      ocr: "يقرأ صفحة اختبار (التعرّف الضوئي)", uv: "مُشغّل الأدوات يعمل", startup: "الأدوات تبدأ بشكل صحيح (مخرجات بالعبرية)",
      toolrun: "يستورد درس اختبار", voice: "يصنع جملة اختبار بصوت Windows نفسه", voice_mac: "يصنع جملة اختبار بصوت Mac نفسه",
      crisperwhisper: "CrisperWhisper يسمع جملة الاختبار", canary: "Canary يسمع جملة الاختبار",
      internet: "يصل إلى Gemini عبر الإنترنت" },
    net: { offline: "لا يوجد اتصال بالإنترنت. تُصنع البودكاستات عبر الإنترنت بواسطة Gemini: اتصل بالإنترنت، وستختفي هذه الرسالة تلقائيًا.",
      timeout: "الإنترنت بطيء جدًا، أو أن شيئًا ما يحجب Gemini بصمت. تحقّق من الاتصال: ستختفي الرسالة تلقائيًا عندما يستجيب Gemini.",
      tls: "الاتصالات الآمنة مع Google تُعدَّل في الطريق: غالبًا برنامج مكافحة فيروسات يفحص HTTPS، أو شبكة عمل أو جامعة، أو تاريخ ووقت خاطئان في هذا الحاسوب.",
      blocked: "جدار حماية يمنع Podcaster من الوصول إلى Google. اسمح لـ Podcaster في جدار الحماية، أو جرّب شبكة أخرى.",
      error: "لا يمكن الوصول إلى Gemini الآن." },
    net_retry: "تحقّق مرة أخرى",
    upd_ready: (v, mb) => `الإصدار ${v} من Podcaster جاهز (${mb} MB).`, upd_now: "التحديث الآن", upd_manual: (v) => `صدر إصدار جديد من Podcaster (${v}).`,
    upd_get: "تنزيله", upd_dl: (p) => `جارٍ تنزيل التحديث… ${p}%`, upd_restart: "يجري تثبيت التحديث: سيُفتح Podcaster من جديد في علامة تبويب جديدة. يمكنك إغلاق هذه.",
    upd_busy: "انتظر حتى تنتهي الخطوة الجارية، ثم حدّث.", set_version: "الإصدار", upd_check: "التحقق من التحديثات",
    upd_none: "لديك أحدث إصدار.", upd_err: "تعذّر التحقق من التحديثات (لا يوجد إنترنت؟).", upd_dev: "نسخة تطوير (بلا تحديثات)",
    set_updates: "الإصدار والتحديثات", upd_channel: "التحديثات من", ch_release: "الإصدار المستقر (موصى به)",
    ch_beta: "تجريبي: ميزات جديدة أولًا، وقد تكون فيها أعطال",
    ch_note: "في الإصدار التجريبي تصلك الميزات الجديدة قبل الجميع. العودة إلى الإصدار المستقر تثبّت أحدث إصدار مستقر، حتى لو كان رقمه أقل من رقم نسختك التجريبية.",
    upd_badge: "⬆ تحديث",
    seconds: (s) => `~${s} ث`,
    machine_title: "هذا الحاسوب", machine_wait: "نفحص هذا الحاسوب…", machine_nogpu: "لم يُعثر على بطاقة رسوميات",
    machine_cpu: (n, c, th) => `المعالج: ${n} (${c} أنوية، ${th} خيوط)`, machine_ram: (x) => `الذاكرة: ${x}`,
    machine_gpu: (x) => `الرسوميات: ${x}`, machine_note: "يُحفظ على هذا الحاسوب: يبيّن أيّ أدوات الصوت المحلية يمكن لهذا الحاسوب تشغيلها.",
    made_title: "يجري إنتاج البودكاست", made_time: (m) => `يستغرق ذلك نحو ${m} دقيقة. يمكنك مواصلة استخدام الحاسوب في هذه الأثناء.`,
    eta_left: (s) => (s < 60 ? "بقيت أقل من دقيقة" : `بقي نحو ${Math.round(s / 60)} دقيقة`),
    made_ask: "بعد الاستماع، يُرجى تقييمه وكتابة ما يمكن تحسينه: كل إجابة تساعد على تحسين Podcaster.", made_ok: "حسنًا",
    gemini_policy: "يستخدم Podcaster الخطة المجانية من Gemini، ويمكن لـ Google تغييرها في أي وقت. إذا حدث ذلك، سينتقل Podcaster إلى ذكاء اصطناعي صوتي يعمل على حاسوبك. يعمل Podcaster محليًا، لذا يعالج حاسوبك حلقاتك أنت فقط.",
    coffee: "☕ اشترِ لي قهوة", coffee_sub: "Podcaster مجاني. إن كان يساعدك، يمكنك شكر المؤلف بفنجان قهوة.",
    jobs: { "Importing the text": "استيراد النص", "Fixing the text": "تصحيح النص", "Reading the Hebrew PDF (OCR)": "قراءة ملف PDF العبري (تعرّف ضوئي)",
      "Reading the scan (OCR)": "قراءة المسح الضوئي (تعرّف ضوئي)", "Making the prompt": "إعداد الموجِّه", "Checking the script": "تدقيق النص الحواري",
      "Making the audio": "إنتاج الصوت", "Writing with Gemini": "الكتابة مع Gemini", "Self-check": "الفحص الذاتي", "Downloading the extra tools": "تنزيل الأدوات الإضافية",
      "Looking for the extra tools on this PC": "البحث عن الأدوات الإضافية على هذا الحاسوب",
      "Reading the lesson files": "قراءة ملفات الدرس", "Checking the ideas": "تدقيق الأفكار", "Checking the summary": "تدقيق الملخّص",
      "Reading the files": "قراءة الملفات", "Checking the findings": "تدقيق النتائج" },
    // the modes (beta)
    md_drop: "اسحب إلى هنا من ملف واحد إلى 7 ملفات (‎.pdf, .docx, .pptx, .txt‎)", md_choose: "اختيار ملفات", md_max: "حتى 7 ملفات: أُضيفت الملفات الأولى.",
    md_new_title: "ماذا يُعِدّ Podcaster؟", md_files: "ملفاتك", md_add: "＋ إضافة ملفات", md_remove: "إزالة",
    md_drop_more: (n, max) => `اسحب إلى هنا ملفات أخرى (أُضيف ${n} من ${max} كحدّ أقصى)`,
    md_files_note: "حتى 7 ملفات، من الأنواع نفسها كالمعتاد (‎.pdf, .docx, .pptx, .txt‎).",
    md_single: "بودكاست من ملف واحد", md_single_sub: "مقدّمان يتحاوران حول ملف واحد: البودكاست المعتاد.",
    md_lesson: "التحضير للدرس", md_lesson_sub: "بودكاست واحد من 2 إلى 7 ملفات لدرس واحد: كل فكرة من كل ملف، وما يربط بينها.",
    md_summary: "ملخّص", md_summary_sub: "ملخّص مكتوب وقصير لملف واحد، للقراءة: أفكاره الرئيسية، ومع كل منها موضعها في المصدر.",
    md_suggested: "مُقترَح", md_beta: "تجريبي", md_lesson_why: "التحضير للدرس يحتاج إلى 2 إلى 7 ملفات: أضف ملفًا آخر لاستخدامه.",
    md_single_why: "مع عدة ملفات، استخدم التحضير للدرس: بودكاست واحد منها كلها.",
    md_summary_why: "الملخّص يُعَدّ من ملف واحد: أزل الملفات الأخرى لاستخدامه.",
    md_kind_new: "لم يُختَر النوع بعد", md_pill_summary: "الملخّص", md_pill_ready: "جاهز",
    md_l_s1: "الملفات", md_l_s5: "فكرة لكل فقرة",
    md_l_names: "كيف يسمّي المقدّمان كل ملف (اسم قصير، مثل اسم عائلة المؤلف)",
    md_l_course: "المساق (اختياري)", md_l_lesson: "الدرس (اختياري)",
    md_l_course_sub: "يذكر المقدّمان المساق والدرس، ويربطان بهما بعض النقاط حيث تسمح الملفات. لا يُختلَق شيء عن المساق.",
    md_l_lang: "لغة ملف PDF هذا", md_l_read: "قراءة الملفات", md_l_reread: "تغيير الأسماء أو قراءة الملفات من جديد",
    md_l_doc: (id, name, p) => `${id} · ${name}: ${p} فقرة`,
    md_l_locked: "النص الحواري يشير إلى فقرات هذه الملفات، لذا لا يمكن قراءتها من جديد الآن. لتغييرها، أنشئ بودكاست آخر.",
    md_l_ideas_intro: "أولًا تكتب المحادثة فكرة واحدة لكل فقرة من كل ملف. يدقّقها Podcaster، ثم يُعِدّ الموجِّه للنص الحواري.",
    md_l_prompt_n: (i, n) => `موجِّه الأفكار ${i} من ${n}`, md_l_all_docs: "كل الملفات", md_l_saved: "حُفظت الإجابة",
    md_l_paste: "الصق هنا إجابة الأفكار كاملة من المحادثة", md_l_save: "حفظ الأفكار",
    md_l_saved_next: "تم الحفظ. الصق الإجابة التالية: تُدقَّق الأفكار عندما تكتمل الإجابات كلها.",
    md_l_new_chat: "الصق كل موجِّه كأول رسالة في محادثة جديدة. يأتي موجِّه النص الحواري بعد تدقيق الأفكار.",
    md_l_check: "تدقيق الأفكار", md_l_ok: "اجتازت الأفكار التدقيق. موجِّه النص الحواري جاهز في الخطوة التالية.",
    md_l_found: (n) => (n === 1 ? "وجد التدقيق أمرًا واحدًا يجب إصلاحه في الأفكار." : `وجد التدقيق ${n} أمور يجب إصلاحها في الأفكار.`),
    md_l_fix_copy: "نسخ طلب الإصلاح", md_l_fix_this: (k) => `نسخ طلب الإصلاح لهذه المحادثة (${k})`, md_l_fix_how_this: "الصقه في المحادثة التي أجابت عن هذا الموجِّه، ثم الصق إجابتها (تكفي السجلات المصحّحة) في هذه الخانة.", md_l_fix_each: "لكل موجِّه فيه ملاحظات طلب إصلاح خاص به في خانته أعلاه: أرسل كل طلب إلى المحادثة التي أجابت عن ذلك الموجِّه.", md_l_fix_how: "الصقه في المحادثة التي كتبت تلك الأفكار، ثم الصق إجابتها المصحّحة في خانة ذلك الموجِّه أعلاه.",
    md_l_no_ideas: "لا توجد في هذه الإجابة سجلات أفكار (‎[D1-P1|S] ...‎): الصق إجابة المحادثة كاملة.",
    md_l_none: "لكل الملفات أفكارها بالفعل.", md_l_newideas: "لصق أفكار مصحّحة",
    md_l_count: "التحضير للدرس يأخذ من 2 إلى 7 ملفات.",
    md_r_title: "الملفات الرئيسية والداعمة", md_r_go: "إعداد موجِّه الأفكار", md_r_change: "تغيير الأدوار",
    md_r_all_sup: "كل الملفات داعمة: يحصل كل منها على وقت متساوٍ.",
    md_l_roles_intro: "أولًا الملف الرئيسي، ثم كل مصدر في محادثة جديدة خاصة به، واحدًا تلو الآخر. يحمل موجِّه كل مصدر مواضيع الملف الرئيسي، فتعرف المحادثة ما الذي تبحث عنه.",
    md_l_lead_prompt: "الملف الرئيسي", md_l_src_prompt: "مصدر",
    md_l_focus: (ids) => `يذكر الملف الرئيسي هذا المصدر في ${ids}: تبدأ المحادثة من هناك.`,
    md_l_focus_none: "لا يذكر الملف الرئيسي هذا المصدر باسمه: تقرؤه المحادثة بحسب مواضيع الملف الرئيسي.",
    md_l_next: "التالي:", md_l_after_lead: "بعد تدقيق أفكار الملف الرئيسي",
    md_r_role: "الدور", md_r_sup: "داعم", md_r_lead: "رئيسي",
    md_r_note: "تبدأ كل الملفات داعمةً: يتحدث Podcaster عن كل ملف بالقدر نفسه (مناسب لعدة مقالات عن موضوع واحد). إن كان هناك ملف تريد فهمه (عمل، عرض الدرس، ملخّص الدرس)، فاجعله رئيسيًا: يُبنى البودكاست حوله، وتدخل الملفات الأخرى حيث تهمّه.",
    md_r_kind: "ما الملفات الرئيسية؟", md_r_k_work: "عمل لدراسته بعمق", md_r_k_presentation: "عرض الدرس",
    md_r_k_summary: "ملخّص الدرس", md_r_k_other: "غير ذلك",
    md_r_depth: "أجزاء الملفات الداعمة التي لا تتناولها الملفات الرئيسية:",
    md_r_d_none: "إطلاقًا", md_r_d_mention: "إشارة", md_r_d_short: "باختصار", md_r_d_full: "بالكامل",
    md_r_always: "حين يناقض ملف داعم ملفًا رئيسيًا، أو يُستشهد به على شيء يقوله بشكل مختلف، يتحدث البودكاست عن ذلك دائمًا. الهدف هو التعلّم النقدي، لا التقييم.",
    md_r_reask: "تغيير الأدوار يطلب الأفكار من المحادثة من جديد.",
    md_r_report: "كيف ترتبط الملفات الداعمة بالملفات الرئيسية",
    md_r_counts: (u, c, x, p, n) => `مستخدَم ${u} · يناقض ${c} · مستشهَد به بشكل مختلف ${x} · جزئيًا ${p} · غير مرتبط ${n} (فقرات)`,
    md_r_unrel: "غير مرتبط:", md_r_v_CONTRA: "يناقض", md_r_v_CITED: "مستشهَد به بشكل مختلف",
    md_r_depth_now: "إلى أي حد يتناول النص الحواري الأجزاء غير المرتبطة:", md_r_apply: "تطبيق",
    md_r_all_related: "كل الفقرات مرتبطة بالملفات الرئيسية.",
    md_warn_split: "4 ملفات أو أكثر تصنع بودكاستًا طويلًا يصعب تتبّعه. فكّر في تقسيم الملفات إلى بودكاستين.",
    md_warn_quota: "أكثر من 5 ملفات تصنع بودكاستًا طويلًا، ويحتاج صوته إلى طلبات كثيرة. في الخطة المجانية من Gemini (نحو 10 طلبات صوت يوميًا) قد يستغرق إنهاؤه أكثر من يوم.",
    md_warn_go: "هل تريد إضافة الملفات على أي حال؟",
    md_s_s2: "كتابة الملخّص", md_s_s3: "تدقيق الملخّص", md_s_paste_answer: "الصق هنا إجابة الذكاء الاصطناعي كاملة (الملخّص)",
    md_s_saved: (n, title) => `تم حفظ الملخّص: ${n} كلمة${title ? ` · «${title}»` : ""}.`, md_s_show: "عرض الملخّص", md_s_hide: "إخفاء الملخّص",
    md_s_imp_ready: "اجتاز ملخّصك التدقيق: إنه جاهز للقراءة أدناه.",
    md_s_imp_found: (n) => (n === 1 ? "وجدنا طريقة واحدة لتحسين الملخّص." : `وجدنا ${n} طرق لتحسين الملخّص.`),
    md_s_imp_must: (m) => `${m} منها يجب إصلاحه قبل أن يصبح جاهزًا.`, md_s_imp_optional: "كلها اختيارية: الملخّص جاهز للقراءة.",
    md_s_imp_how: "الصقه في المحادثة نفسها التي أرسلت فيها الموجِّه الأول، ثم الصق الملخّص المحسَّن أدناه.",
    md_s_imp_same_chat: "مهم: أرسل هذا الطلب في محادثة الدردشة نفسها التي أرسلت فيها الموجِّه الأول، لا في محادثة جديدة. هذه المحادثة وحدها فيها المقال والقواعد التي كُتب الملخّص وفقها.",
    md_s_imp_paste: "الصق الملخّص المحسَّن هنا", md_s_imp_waiting: "يُدقَّق الملخّص فور حفظه.",
    md_s_must_title: "يجب إصلاحه قبل أن يصبح الملخّص جاهزًا", md_s_should_title: "يُستحسن إصلاحه (الملخّص جاهز من دونه)",
    md_s_q_anyway: "استخدام الملخّص كما هو",
    md_s_stuck_sub: "كان على المحادثة أن تصلح هذه الأمور حتى الآن، لذا فالمشكلة على الأرجح في تدقيق Podcaster، لا في ملخّصك أو في المحادثة. أرسل بلاغًا من فضلك: لا يحوي إلا نتائج التدقيق (بلا أسماء أو اقتباسات أو نص من المقال). بعد ذلك يمكنك استخدام الملخّص كما هو.",
    md_s_should_repeat: "لم تنجح المحادثة في هذه الاقتراحات. لا بأس: الملخّص جاهز.",
    md_s_done_title: "ملخّصك", md_s_copy: "نسخ الملخّص", md_s_save: "حفظ كملف", md_s_another: "إعداد آخر من هذا المقال",
    md_s_places: "تنتهي كل فقرة بموضعها في المصدر. في الملف الممسوح ضوئيًا، الصفحة هي صفحة ملف PDF، وقد تختلف عن الرقم المطبوع عليها.",
    md_s_nosections: "لا توجد في هذه الإجابة أقسام ‎[B0], [B1]...‎: الصق إجابة المحادثة كاملة.", md_speech: "يخصّ الاستماع فقط",
    md_find: "البحث في المصادر", md_find_sub: "سؤال واحد عن 1 إلى 7 ملفات: تُقرأ كل فقرة من أجله، بحسب المعنى لا الكلمات المفتاحية. تحصل على النقاط الرئيسية، ومع كل منها موضعها في المصدر.",
    md_pill_find: "النتائج", md_f_beta: "البحث في المصادر في النسخة التجريبية: لاستخدامه اختر في الإعدادات -> الإصدار والتحديثات -> التحديثات من: تجريبي.", md_f_s1: "سؤالك والملفات", md_f_s2: "البحث", md_f_s3: "تدقيق النتائج",
    md_f_question: "ماذا يجب أن يجد Podcaster؟", md_f_question_ph: "مثلًا: ماذا تقول هذه الملفات عن الوحدة لدى الرجال؟",
    md_f_question_sub: "اسأل عن المعنى لا عن الكلمات: «الوحدة لدى الرجال» تجد أيضًا الأرامل والآباء ومعايير الرجولة. سؤال واحد في كل بحث.",
    md_f_names: "اسم قصير لكل ملف (يظهر بجانب كل نتيجة)", md_f_read: "قراءة الملفات وإعداد الموجِّه",
    md_f_asked: "السؤال:", md_f_change: "طرح سؤال آخر", md_f_change_save: "إعداد الموجِّه لهذا السؤال",
    md_f_change_note: "تُحفَظ نتائج السؤال الحالي جانبًا: تجيب المحادثة عن السؤال الجديد من البداية.",
    md_f_paste_answer: "الصق هنا إجابة الذكاء الاصطناعي كاملة (النتائج)",
    md_f_saved: (title) => `تم حفظ النتائج${title ? ` · «${title}»` : ""}.`, md_f_show: "عرض النتائج", md_f_hide: "إخفاء النتائج",
    md_f_imp_ready: "اجتازت النتائج التدقيق: فُحصت كل فقرة، وكل نتيجة تطابق مصدرها. جاهزة للقراءة أدناه.",
    md_f_imp_found: (n) => (n === 1 ? "وجدنا أمرًا واحدًا يجب إصلاحه في النتائج." : `وجدنا ${n} أمور يجب إصلاحها في النتائج.`),
    md_f_imp_must: (m) => `${m} منها يجب إصلاحه قبل أن تصبح النتائج جاهزة.`, md_f_imp_optional: "كلها اختيارية: النتائج جاهزة للقراءة.",
    md_f_imp_how: "الصقه في المحادثة نفسها التي أرسلت فيها الموجِّه الأول، ثم الصق الإجابة المصحَّحة أدناه.",
    md_f_imp_same_chat: "مهم: أرسل هذا الطلب في محادثة الدردشة نفسها التي أرسلت فيها الموجِّه الأول، لا في محادثة جديدة. هذه المحادثة وحدها فيها الملفات والقواعد التي كُتبت النتائج وفقها.",
    md_f_imp_paste: "الصق الإجابة المصحَّحة هنا", md_f_imp_waiting: "تُدقَّق النتائج فور حفظها.",
    md_f_must_title: "يجب إصلاحه قبل أن تصبح النتائج جاهزة", md_f_should_title: "يُستحسن إصلاحه (النتائج جاهزة من دونه)",
    md_f_q_anyway: "استخدام النتائج كما هي",
    md_f_stuck_sub: "كان على المحادثة أن تصلح هذه الأمور حتى الآن، لذا فالمشكلة على الأرجح في تدقيق Podcaster، لا في ملفاتك أو في المحادثة. أرسل بلاغًا من فضلك: لا يحوي إلا نتائج التدقيق (بلا أسماء أو اقتباسات أو نص من الملفات). بعد ذلك يمكنك استخدام النتائج كما هي.",
    md_f_should_repeat: "لم تنجح المحادثة في هذه الاقتراحات. لا بأس: النتائج جاهزة.",
    md_f_done_title: "نتائجك", md_f_copy: "نسخ النتائج", md_f_another: "سؤال آخر عن هذه الملفات",
    md_f_places: "بجانب كل نتيجة موضعها: الملف والصفحة والفقرة. في الملف الممسوح ضوئيًا، الصفحة هي صفحة ملف PDF، وقد تختلف عن الرقم المطبوع عليها. «جزئيًا» تعني فقرة تمسّ السؤال فقط: اقرأها وقرّر.",
    md_f_noverdicts: "لا يوجد في هذه الإجابة قسم ‎[VERDICTS]‎: الصق إجابة المحادثة كاملة.", md_f_question_err: "اكتب السؤال أولًا (500 حرف على الأكثر).",
  },
};
let LANG = "en";
let OS = "windows";   // from /api/state: "windows", "mac" or "linux". On a Mac, a word with a KEY_mac form uses that form
const word = (k) => (WORDS[LANG] && WORDS[LANG][k]) ?? WORDS.en[k];
const t = (k, ...a) => { const v = (OS === "mac" && word(k + "_mac")) || word(k); return typeof v === "function" ? v(...a) : v; };

// ------------------------------------------------------------------ helpers
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
async function api(path, body, opts = {}) {
  const r = await fetch(path, {
    method: body === undefined && !opts.raw ? "GET" : "POST",
    headers: { "X-Token": TOKEN, ...(opts.raw ? opts.headers : { "Content-Type": "application/json" }) },
    body: opts.raw ? body : body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(data.error || r.statusText); e.status = r.status; e.data = data; throw e; }
  return data;
}
let toastTimer;
function toast(msg, bad = false) {
  const el = $("#toast"); el.textContent = msg; el.className = "toast" + (bad ? " bad" : ""); el.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => (el.hidden = true), 4500);
}
function fail(e) { toast(e.status === 409 ? t("busy") : e.message, true); }
const turnCount = (text) => (text.match(/^\s*[AB]\s*:/gm) || []).length;
// the prompt as a file to attach in the chat (2026-12-23: a 49,000-character prompt reached three chats cut at 32,000
// characters after copy and paste); suggested first when the prompt is long
// Over NO_PASTE characters Copy is off: every chat tried cut the pasted text there (Gemini, Claude, ChatGPT)
const LONG_PROMPT = 30000, NO_PASTE = 32000;
const noPaste = (d) => d.has_prompt && d.prompt_chars > NO_PASTE;
// Auto prompt (design-embedded-ai.md): Gemini writes it with the user's own key (the audio's); the answer is saved by
// itself. The (i) says whose key it uses. Copy and paste stays beside it for any other chat.
const autoBtn = (id, dis, attrs = "") => `<span class="autowrap"><button class="big primary" ${id ? `id="${id}"` : ""} ${attrs} type="button" ${dis}>✦ ${t("auto_btn")}</button>`
  + `<span class="autoinfo" tabindex="0" role="img" title="${esc(t("auto_info"))}" aria-label="${esc(t("auto_info"))}">ⓘ</span></span>`;
const copyBtn = (d, id, big = true) => noPaste(d)
  ? `<button class="${big ? "big" : ""}" id="${id}" type="button" disabled title="${t("no_paste_btn")}">⧉ ${t("copy_big")}</button>`
  : `<button class="${big ? "big" : ""}" id="${id}" type="button" ${d.has_prompt ? "" : "disabled"}>⧉ ${t("copy_big")}</button>`;
const promptFile = (d, W, big = false) => d.has_prompt ? `<a class="fakebtn ${big ? "big" : d.prompt_chars > LONG_PROMPT ? "primary" : ""}" id="saveprompt"
  href="/api/work/${W}/prompt.txt?t=${TOKEN}" download>⇩ ${t("save_prompt")}</a>` : "";
// the prompt's two ways out, in order: a prompt too long to paste goes as a file, so that button comes first and big
const promptButtons = (d, W, id) => (noPaste(d) ? `${promptFile(d, W, true)}${copyBtn(d, id, false)}` : `${copyBtn(d, id)}${promptFile(d, W)}`);
const longNote = (d) => !d.has_prompt || d.prompt_chars <= LONG_PROMPT ? ""
  : `<p class="note">${t(noPaste(d) ? "no_paste" : "long_prompt", d.prompt_chars.toLocaleString(LOCALE[LANG]))}</p>`;

// a Hebrew or Arabic script reads right to left as a whole (its lines start with "A:", which would make each line left to right)
const scriptDir = () => (["he", "ar"].includes(S.settings.podcast_lang) ? "rtl" : "ltr");
// Arabic podcasts (added 2026-12-23) are untested: the setup, the settings and each finished podcast ask for a review
const arNote = () => (S.settings.podcast_lang === "ar" ? `<p class="note">${t("ar_untested")}</p>` : "");
const fmtTime = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch { const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select();
    const ok = document.execCommand("copy"); ta.remove(); return ok; }
}

// ------------------------------------------------------------------ state, language
const S = { settings: {}, keys: [], works: [], extras: [], plan: [], route: HASH.get("v") || (HASH.get("w") ? "work" : "home"),
  work: HASH.get("w"), setupStep: +(HASH.get("s") || 0), open: {} };
async function refresh() {
  const st = await api("/api/state");
  Object.assign(S, { settings: st.settings, keys: st.keys, keyUsage: st.key_usage || [], works: st.works, extras: st.extras, plan: st.plan, layout: st.layout,
    channel: st.channel || "release", beta: !!st.beta,   // beta: features still in beta (the modes) are shown
    sems: st.semesters || null,   // beta: the semesters (app/semesters.py), newest first
    folders: st.folders, drive: st.drive, phone: st.phone });
  OS = st.os || "windows";
  if (!S.voices) { try { S.voices = await api("/api/voices"); } catch { S.voices = { voices: [], featured: 8 }; } }
  setLang(st.settings.ui_lang); setTheme(st.settings.theme);
  if (!st.settings.setup_done && S.route !== "setup") S.route = "setup";
  if (st.job && st.job.running && !JOB.id) follow(st.job, null, st.job.where || {});
  if (st.download && st.download.running && !DL.running) followDownload(st.download);
  S.binCount = st.bin || 0;
  const nb = $("#navbin"); if (nb) nb.textContent = `🗑 ${t("nav_bin")}${S.binCount ? ` (${S.binCount})` : ""}`;
  // a job that failed before this page loaded still shows its problem panel, in its own step
  if (st.job && !st.job.running && st.job.code && !st.job.cancelled && S.dismissed !== st.job.id && !S.failed)
    S.failed = { id: st.job.id, title: st.job.title, step: (st.job.where || {}).step, work: (st.job.where || {}).work };
  checkNet();   // not awaited: the page never waits for it
  await checkUpdate();   // local only (the server checks GitHub in the background): fast
}

// ------------------------------------------------------------------ can this PC reach Gemini? (/api/net; a bar under the top)
// On every refresh (the server keeps the answer a minute, 15 s when it failed, so this costs nothing), when Windows says the
// connection came back or went away, and every 20 s while the bar shows, so it goes away by itself.
const NET = { busy: false, timer: null, why: "" };
async function checkNet(again = false) {
  if (NET.busy) return; NET.busy = true;
  let r; try { r = await api(`/api/net${again ? "?again=1" : ""}`); } catch { r = null; } finally { NET.busy = false; }
  if (!r) return;   // the local server itself didn't answer: not an internet problem
  NET.why = r.ok ? "" : r.why || "error";
  paintNet();
  clearTimeout(NET.timer); if (NET.why) NET.timer = setTimeout(() => checkNet(true), 20000);
}
function paintNet() {
  const bar = $("#netbar"); if (!bar) return;
  bar.hidden = !NET.why;
  if (NET.why) { $("#nettext").textContent = t("net")[NET.why] || t("net").error; $("#netretry").textContent = t("net_retry"); }
}
$("#netretry").onclick = () => checkNet(true);
window.addEventListener("online", () => checkNet(true));

// ------------------------------------------------------------------ a newer version (/api/update; the server checks GitHub every 6 h)
// Installed with Podcaster-Setup.exe: "Update now" downloads it here and restarts the app. The zip: a link to the download.
const UPD = { s: {}, timer: null };
async function checkUpdate() {
  try { UPD.s = await api("/api/update"); } catch { return; }
  paintUpdate();
  clearTimeout(UPD.timer);
  if (UPD.s.status === "downloading") UPD.timer = setTimeout(checkUpdate, 1000);
}
// The green bar (under the top) has its button right beside the words; the top's "⬆ Update" badge shows on every screen;
// Settings has the same button in its first panel (2026-12-23: the button was hard to find).
const updOffered = () => UPD.s.status === "available" || UPD.s.status === "manual";
function paintUpdate() {
  const bar = $("#updbar"), s = UPD.s, btn = $("#updbtn"); if (!bar) return;
  const text = { available: () => t("upd_ready", s.version, s.mb), manual: () => t("upd_manual", s.version),
    downloading: () => t("upd_dl", s.percent || 0), restarting: () => t("upd_restart") }[s.status];
  const badge = $("#updbadge");
  if (badge) { badge.hidden = !updOffered(); badge.textContent = t("upd_badge"); }
  bar.hidden = !text; if (!text) return;
  $("#updtext").textContent = text();
  btn.hidden = !updOffered();
  btn.textContent = s.status === "manual" ? t("upd_get") : t("upd_now");
}
async function applyUpdate() {
  if (UPD.s.status === "manual") return window.open(UPD.s.url, "_blank", "noopener");
  try { UPD.s = await api("/api/update/apply", {}); paintUpdate(); checkUpdate(); }
  catch (e) { toast(e.status === 409 ? t("upd_busy") : e.message, true); }
}
$("#updbtn").onclick = applyUpdate;
$("#updbadge").onclick = applyUpdate;
window.addEventListener("offline", () => { NET.why = "offline"; paintNet(); clearTimeout(NET.timer); NET.timer = setTimeout(() => checkNet(true), 20000); });
function setTheme(v) {
  if (v === "light" || v === "dark") document.documentElement.dataset.theme = v; else delete document.documentElement.dataset.theme;
}
const RTL = new Set(["he", "ar"]);
const LOCALE = { en: undefined, he: "he-IL", ar: "ar" };
// a job's name from the server (English) in the screens' language
const jt = (title) => (WORDS[LANG] && WORDS[LANG].jobs && WORDS[LANG].jobs[title]) || title;
function setLang(l) {
  LANG = WORDS[l] ? l : "en";
  document.documentElement.lang = LANG; document.documentElement.dir = RTL.has(LANG) ? "rtl" : "ltr";
  document.querySelectorAll("[data-t]").forEach((el) => (el.textContent = t(el.dataset.t)));
  paintNet(); paintUpdate();
}

// ------------------------------------------------------------------ the running job: top bar, the step's own card, bottom bar
const JOB = { id: null, next: 0, done: null, timer: null, lines: [], title: "", seconds: 0, step: null, work: null };
function follow(state, done, where = {}, quiet = false) {
  Object.assign(JOB, { id: state.id, next: 0, done, lines: [], title: state.title, seconds: 0, step: where.step ?? null, work: where.work ?? S.work });
  document.body.classList.add("busy");
  $("#jobbar").hidden = false; $("#jobbar").classList.remove("finished");
  $("#jobtitle").textContent = jt(state.title); $("#joblog").textContent = ""; $("#jobcancel").hidden = false;
  clearInterval(JOB.timer); JOB.timer = setInterval(poll, 600); poll(); if (!quiet) render();
}
async function poll() {
  if (!JOB.id) return;
  let s; try { s = await api(`/api/job/${JOB.id}?since=${JOB.next}`); } catch { return; }
  JOB.next = s.next; JOB.seconds = s.seconds; JOB.eta = s.eta; JOB.lines = JOB.lines.concat(s.lines);
  const log = $("#joblog"); log.textContent += s.lines.map((l) => l + "\n").join(""); log.scrollTop = log.scrollHeight;
  $("#jobtime").textContent = fmtTime(s.seconds) + etaText(s.running && s.eta);
  const live = $("#live"); if (live) { live.querySelector(".t").textContent = fmtTime(s.seconds) + etaText(s.eta); live.querySelector(".last").textContent = lastLine(); }
  if (JOB.onLines) JOB.onLines(JOB.lines);
  if (!s.running) {
    clearInterval(JOB.timer); document.body.classList.remove("busy");
    $("#jobbar").classList.add("finished"); $("#jobcancel").hidden = true;
    const ok = s.code === 0;
    $("#jobtitle").textContent = `${jt(s.title)}: ${ok ? t("finished") : s.cancelled ? t("cancel") : t("failed")}`;
    setTimeout(() => { if (!JOB.id) $("#jobbar").hidden = true; }, ok ? 2500 : 15000);
    const done = JOB.done, lines = JOB.lines;
    S.failed = !ok && !s.cancelled ? { id: JOB.id, title: s.title, step: JOB.step, work: JOB.work } : null;
    Object.assign(JOB, { id: null, step: null, onLines: null });
    if (done) await done(ok, lines, s);
    await refresh(); render();
  }
}
// the last line worth showing: progress of a download, a request, a section
function lastLine() {
  for (let i = JOB.lines.length - 1; i >= 0; i--) {
    const l = JOB.lines[i].trim();
    const m = l.match(/^PROGRESS (\S+) (\d+) (\d+)/);
    if (m) return `${m[1]}: ${(m[2] / 2 ** 20).toFixed(0)} / ${(m[3] / 2 ** 20).toFixed(0)} MB (${Math.round((100 * m[2]) / m[3])}%)`;
    if (l && !l.startsWith("$ ") && !l.startsWith("info")) return l.length > 140 ? l.slice(0, 140) + "…" : l;
  }
  return "";
}
$("#jobtoggle").onclick = () => ($("#joblog").hidden = !$("#joblog").hidden);
$("#jobcancel").onclick = () => JOB.id && api(`/api/job/${JOB.id}/cancel`, {});
async function run(path, body, done, where) {
  try { const s = await api(path, body); follow(s, done, where); return s; }
  catch (e) { if (e.data && e.data.error === "nokey") toast(t("nokey"), true); else if (e.data && e.data.error === "empty") toast(t("empty_answer"), true);
    else if (e.data && e.data.error === "same") { toast(t("same_script"), true); render(); }
    else if (e.data && e.data.error === "terms") { toast(t("terms_first"), true); render(); }
    else if (e.data && MODE_ERRORS[e.data.error]) toast(t(MODE_ERRORS[e.data.error]), true); else fail(e); }
}
const MODE_ERRORS = { noprompt: "auto_noprompt", noimprove: "auto_noimprove", beta: "md_f_beta", nosections: "md_s_nosections", noideas: "md_l_no_ideas", locked: "md_l_locked", count: "md_l_count",
  noverdicts: "md_f_noverdicts", question: "md_f_question_err" };   // the modes
const runningHere = (step) => JOB.id && JOB.step === step && JOB.work === S.work;
const failedHere = (step) => S.failed && S.failed.step === step && (typeof step !== "number" || S.failed.work === S.work);
// a job that stopped with an error: say so in its own step, offer the self-check and a report (design-ui.md section 10)
function problemBox() {
  const f = S.failed;
  return `<div class="problem"><strong>${esc(t("err_title", LANG === "en" ? f.title : jt(f.title)))}</strong><div class="small">${t("err_sub")}</div>
    <div class="row" style="margin-top:8px"><button id="errcheck" type="button">${t("err_check")}</button>
      <button id="errreport" type="button">${t("err_report")}</button><button id="errdetails" type="button" class="ghost">${t("err_details")}</button>
      <button id="errclose" type="button" class="ghost">${t("err_close")}</button></div>
    <div id="reportbox" hidden></div></div>`;
}
function wireProblem() {
  const f = S.failed; if (!f || !$("#errcheck")) return;
  $("#errcheck").onclick = () => { S.dismissed = f.id; S.failed = null; run("/api/doctor", {}, null, { step: "check" }); S.route = "settings"; render(); };
  $("#errdetails").onclick = () => { $("#jobbar").hidden = false; $("#joblog").hidden = false; };
  $("#errclose").onclick = () => { S.dismissed = f.id; S.failed = null; render(); };
  $("#errreport").onclick = () => showReport($("#reportbox"), () => api(`/api/job/${f.id}/report`, { step: String(f.step) }),
    (attach, images) => api(`/api/job/${f.id}/report/send`, { step: String(f.step), attach, images }));
}
// Screenshots in a report (2026-12-23): picked or pasted, shrunk here to at most 1600 px as JPEG (so a few form rows carry
// one), at most 3, shown as thumbnails; they go with "Send to the author" only.
const SHOTS = { list: [] };
function shrinkPicture(file) {
  return new Promise((ok, bad) => {
    const url = URL.createObjectURL(file), img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      let scale = Math.min(1, 1600 / Math.max(img.width, img.height)), q = 0.72, data = "";
      for (let tries = 0; tries < 5; tries++) {
        const c = document.createElement("canvas");
        c.width = Math.round(img.width * scale); c.height = Math.round(img.height * scale);
        const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
        data = c.toDataURL("image/jpeg", q);
        if (data.length < 900000) break;   // about 650 KB: the server takes up to 700 KB
        q = Math.max(0.45, q - 0.1); scale *= 0.8;
      }
      ok(data);
    };
    img.onerror = () => { URL.revokeObjectURL(url); bad(new Error("notimage")); };
    img.src = url;
  });
}
function shotsHtml() {
  return `<div class="shots">${SHOTS.list.map((d, i) => `<span class="shot"><img src="${d}" alt=""><button type="button" class="linkish" data-shotdel="${i}" aria-label="×">×</button></span>`).join("")}</div>`;
}
function wireShots(box) {
  const paint = () => { box.querySelector(".shots").outerHTML = shotsHtml(); wireDel(); };
  const wireDel = () => box.querySelectorAll("[data-shotdel]").forEach((b) => (b.onclick = () => { SHOTS.list.splice(+b.dataset.shotdel, 1); paint(); }));
  const take = async (files) => {
    for (const f of files) {
      if (SHOTS.list.length >= 3) { toast(t("shot_max"), true); break; }
      if (!f.type.startsWith("image/")) { toast(t("shot_bad"), true); continue; }
      try { SHOTS.list.push(await shrinkPicture(f)); } catch { toast(t("shot_bad"), true); }
    }
    paint();
  };
  const input = box.querySelector("#shotfile");
  box.querySelector("#shotadd").onclick = () => input.click();
  input.onchange = () => { take([...input.files]); input.value = ""; };
  document.onpaste = (e) => {   // a pasted picture while a report box is open
    if (!document.body.contains(box) || box.hidden) return;
    const files = [...(e.clipboardData ? e.clipboardData.files : [])].filter((f) => f.type.startsWith("image/"));
    if (files.length) { e.preventDefault(); take(files); }
  };
  wireDel();
}

async function showReport(box, get, sendIt) {
  let r; try { r = await get(); } catch (e) { return fail(e); }
  box.innerHTML = `<div class="small" style="margin-top:10px"><strong>${t("rep_title")}</strong><br>${t("rep_sub")}</div>
    <pre class="report" dir="ltr">${esc(r.text)}</pre>
    ${r.can_send && r.attach_chars ? `<label class="row small"><input type="checkbox" id="repattach" checked> ${t("rep_attach", r.attach_chars.toLocaleString(LOCALE[LANG]))}</label>` : ""}
    ${r.can_send ? `<div class="shotbox"><div class="row"><button type="button" id="shotadd" class="ghost">${t("shot_add")}</button>
      <input type="file" id="shotfile" accept="image/*" multiple hidden><span class="small muted">${t("shot_hint")}</span></div>${shotsHtml()}</div>` : ""}
    <div class="row">${r.can_send ? `<button id="repsend" type="button" class="primary">${t("rep_send")}</button>` : ""}
      <button id="repcopy" type="button" class="${r.can_send ? "" : "primary"}">${t("rep_copy")}</button>
      <a class="fakebtn" href="${esc(r.issue_url)}" target="_blank" rel="noopener">${t("rep_github")}</a></div>`;
  box.hidden = false;
  SHOTS.list = [];
  if (r.can_send) { box.querySelector(".shots").outerHTML = shotsHtml(); wireShots(box); }
  $("#repcopy").onclick = async () => { if (await copyText(r.text)) toast(t("rep_copied")); };
  const send = $("#repsend");
  if (send) send.onclick = async () => {
    send.disabled = true;
    try { const s = await sendIt(!!$("#repattach")?.checked, SHOTS.list.map((d) => d.split(",")[1])); toast(s.sent ? t("rep_sent") : t("rep_not_sent"), !s.sent); }
    catch (e) { send.disabled = false; fail(e); }
  };
}

// ------------------------------------------------------------------ the script check's findings (the improvement loop, 2026-12-23)
// Must fix (the checker's errors) holds the audio back; should fix (warnings) doesn't. A finding found again after the chat's fix
// is marked; after round_limit rounds the app stops asking: a report (the findings only), and "make it as it is".
function findingsHtml(check, T = t) {   // T: the words of the mode (a summary says "summary", not "script")
  const items = check.items || [];
  const li = (i) => { const [first, ...rest] = i.text.split("\n");
    return `<li><span dir="auto">${esc(first)}</span>${i.rounds > 1 ? ` <span class="pill again">${t("again_n", i.rounds)}</span>` : ""}${i.speech ? ` <span class="pill">${t("md_speech")}</span>` : ""}
      ${rest.length ? `<div class="small muted" dir="auto">${rest.slice(0, 6).map(esc).join("<br>")}</div>` : ""}</li>`; };
  const must = items.filter((i) => i.level === "ERROR"), should = items.filter((i) => i.level !== "ERROR");
  return `${must.length ? `<div class="findings must"><strong>${T("must_title")}</strong><ul>${must.map(li).join("")}</ul></div>` : ""}
    ${should.length ? `<div class="findings should"><strong>${T("should_title")}</strong><ul>${should.map(li).join("")}</ul></div>` : ""}`;
}
// stuck: must-fix items left after round_limit rounds. Suggestions alone never hold the audio back, so they are not a loop
// to report (2026-12-23 report: one new suggestion, a [KEYS] a word short, after round 3 showed "Still not fixed").
const stuckLoop = (d) => !!(d.check && d.check.errors && d.rounds >= d.round_limit);
function loopNotes(d, T = t) {
  const c = d.check, repeated = !c.errors && (c.items.some((i) => i.rounds > 1) || d.rounds >= d.round_limit);
  return `${repeated && !stuckLoop(d) ? `<p class="note">${T("should_repeat")}</p>` : ""}
    ${stuckLoop(d) ? `<div class="problem"><strong>${t("stuck_title", d.rounds)}</strong><div class="small">${T("stuck_sub")}</div>
      <div class="row" style="margin-top:8px"><button id="stuckreport" type="button">${t("err_report")}</button>
        ${c.errors && !d.anyway ? `<button class="primary" id="stuckanyway" type="button">${T("q_anyway")}</button>` : ""}</div>
      <div id="stuckbox" hidden></div></div>` : ""}
    ${d.rounds && !stuckLoop(d) ? `<p class="small muted">${t("rounds_note", d.rounds, d.round_limit)}</p>` : ""}`;
}
function wireLoop(W) {
  const r = $("#stuckreport");
  if (r) r.onclick = () => showReport($("#stuckbox"), () => api(`/api/work/${W}/check_report`, {}),
    (attach, images) => api(`/api/work/${W}/check_report`, { send: true, attach, images }));
  const a = $("#stuckanyway");
  if (a) a.onclick = () => api(`/api/work/${W}/anyway`, {}).then(() => setTimeout(render, 400)).catch(fail);
}
const etaText = (eta) => (eta ? ` · ${t("eta_left", eta)}` : "");   // an audio job's time left (the server's estimate)
const liveBox = () => `<div class="live" id="live"><span class="spinner"></span><strong>${esc(jt(JOB.title))}</strong>
  <span class="t muted">${fmtTime(JOB.seconds)}${etaText(JOB.eta)}</span><div class="last muted small" dir="auto">${esc(lastLine())}</div></div>`;

// ------------------------------------------------------------------ the extra tools' download, in the background
const DL = { id: null, next: 0, lines: [], timer: null, running: false, progress: "" };
function followDownload(state) {
  Object.assign(DL, { id: state.id, next: 0, lines: [], running: true });
  clearInterval(DL.timer); DL.timer = setInterval(pollDownload, 1000); pollDownload();
}
async function pollDownload() {
  let s; try { s = await api(`/api/job/${DL.id}?since=${DL.next}`); } catch { return; }
  DL.next = s.next; DL.lines = DL.lines.concat(s.lines);
  const m = [...DL.lines].reverse().map((l) => l.match(/^PROGRESS (\S+) (\d+) (\d+)/)).find(Boolean);
  DL.progress = m ? ` (${m[1]}: ${Math.round((100 * m[2]) / m[3])}%, ${(m[2] / 2 ** 20).toFixed(0)} / ${(m[3] / 2 ** 20).toFixed(0)} MB)` : "";
  paintDownload();
  if (!s.running) {
    clearInterval(DL.timer); DL.running = false;
    toast(s.code === 0 ? t("dl_done") : t("dl_failed"), s.code !== 0);
    await refresh(); render();
  }
}
function paintDownload() {
  const b = $("#dlbadge");
  b.hidden = !DL.running; b.textContent = "⬇ " + t("dl_running", DL.progress);
  document.querySelectorAll(".dlprogress").forEach((el) => (el.textContent = t("dl_running", DL.progress)));
  document.querySelectorAll(".dlwait").forEach((el) => (el.textContent = t("dl_check_wait", DL.progress)));
}
const dlBox = () => `<div class="live"><span class="spinner"></span><strong class="dlprogress">${t("dl_running", DL.progress)}</strong>
  <div class="last small muted">${t("dl_go_on")}</div></div>`;

// ------------------------------------------------------------------ router
document.addEventListener("click", (ev) => {
  const go = ev.target.closest("[data-go]"); if (!go) return;
  S.route = go.dataset.go; S.work = go.dataset.work || null; render();
});
async function render() {
  const v = $("#view");
  $("#topnav").hidden = S.route === "setup";
  v.classList.toggle("wide", S.route === "review");   // the page beside its text needs the room
  if (S.route === "setup") return renderSetup(v);
  if (S.route === "review" && S.work) return renderReview(v, S.work);
  if (S.route === "settings") return renderSettings(v);
  if (S.route === "bin") return renderBin(v);
  if (S.route === "work" && S.work) return renderWork(v, S.work);
  return renderHome(v);
}

// ------------------------------------------------------------------ home
// ------------------------------------------------------------------ semesters (beta): a sidebar of semesters, courses in each
// A semester's default name follows the interface language (סמסטר א' 2026, Fall semester 2026); the user may rename it.
// The semester picked here is the one shown, and new podcasts go into it (the server keeps it).
const semName = (s) => (s ? s.name || t("sem_default", s.term, s.year) : "");
const semById = (id) => (S.sems ? S.sems.semesters.find((s) => s.id === id) : null);
function semSide() {
  const G = S.sems, act = G.active, ren = S.open.semren;
  const item = (s) => ren === s.id
    ? `<div class="semren"><input id="semname" dir="auto" value="${esc(s.name || "")}" placeholder="${esc(t("sem_default", s.term, s.year))}" title="${t("sem_rename_ph")}">
        <div class="row"><button class="primary small" id="semsave" type="button">${t("save")}</button><button class="ghost small" id="semcancel" type="button">${t("cancel")}</button></div></div>`
    : `<div class="semitem"><button type="button" data-sem="${esc(s.id)}" class="${act === s.id ? "on" : ""}"><span dir="auto">${esc(semName(s))}</span>
        ${s.id === G.current ? `<span class="pill now">${t("sem_now")}</span>` : ""}<span class="count">${s.count}</span></button>
        ${act === s.id ? `<button type="button" class="ghost small" data-semren="${esc(s.id)}" title="${t("sem_rename")}" aria-label="${t("sem_rename")}">✎</button>` : ""}</div>`;
  return `<aside class="semside" aria-label="${t("sem_title")}"><div class="semhead">${t("sem_title")}</div>
    <div class="semitem"><button type="button" data-sem="" class="${!act ? "on" : ""}"><span>${t("sem_all")}</span><span class="count">${S.works.length}</span></button></div>
    ${G.semesters.map(item).join("")}
    <button type="button" class="linkish small" id="semadd">${t("sem_add")}</button></aside>`;
}
function wireSemesters() {
  const pick = async (body, path) => { try { S.sems = await api(path, body); if (S.filter) S.filter.course = ""; render(); } catch (e) { fail(e); } };
  document.querySelectorAll("[data-sem]").forEach((b) => (b.onclick = () => pick({ id: b.dataset.sem }, "/api/semesters/select")));
  document.querySelectorAll("[data-semren]").forEach((b) => (b.onclick = () => { S.open.semren = b.dataset.semren; render(); }));
  const add = $("#semadd"); if (add) add.onclick = () => pick({}, "/api/semesters/add");
  const save = $("#semsave");
  if (save) {
    const id = S.open.semren, go = () => { S.open.semren = null; pick({ id, name: $("#semname").value }, "/api/semesters/rename"); };
    save.onclick = go;
    $("#semname").onkeydown = (e) => { if (e.key === "Enter") go(); if (e.key === "Escape") { S.open.semren = null; render(); } };
    $("#semcancel").onclick = () => { S.open.semren = null; render(); };
    $("#semname").focus();
  }
}

function renderHome(v) {
  const F = S.filter || (S.filter = { q: "", course: "", unl: false, hits: null });
  const semOn = !!S.sems, act = semOn ? S.sems.active : "";
  const inSem = (w) => !act || w.semester === act;
  const courses = act && semById(act) ? semById(act).courses : [...new Set(S.works.map((w) => w.course).filter(Boolean))].sort();
  const shown = S.works.filter((w) => inSem(w) && (!F.course || w.course === F.course) && (!F.unl || !w.listened)
    && (!F.q || (F.hits ? F.hits.includes(w.name) : true)));
  const cards = shown.map((w) => `<div class="cardwrap">
    <button class="card ${w.final ? "" : "deletable"}" data-go="work" data-work="${esc(w.name)}" type="button">
      <div class="name" dir="auto">${esc(w.title || w.name)}${w.listened ? ` <span class="okmark" title="${t("listened")}">✓</span>` : ""}</div>
      ${w.course || (w.tags && w.tags.length) || (semOn && !act) ? `<div class="small muted" dir="auto">${semOn && !act ? esc(semName(semById(w.semester))) + (w.course ? " · " : "") : ""}${esc(w.course || "")}${w.tags && w.tags.length ? " · " + esc(w.tags.join(", ")) : ""}</div>` : ""}
      <div class="muted small">${new Date(w.modified * 1000).toLocaleString(LOCALE[LANG])}</div>
      <div class="pills"><span class="pill kind">${t(w.kind === "new" ? "md_kind_new" : "md_" + w.kind)}</span>
        ${w.kind === "new" ? "" : `<span class="pill ${(w.kind === "lesson" || w.kind === "find" ? w.lesson_read : w.has_text) ? "done" : ""}">${t("pill_text")}</span><span class="pill ${w.has_dialogue ? "done" : ""}">${t(w.kind === "summary" ? "md_pill_summary" : w.kind === "find" ? "md_pill_find" : "pill_script")}</span>
        <span class="pill ${w.check && !w.check.errors ? "done" : ""}">${t("pill_ready")}</span>${w.kind === "summary" || w.kind === "find" ? `<span class="pill ${w.final ? "done" : ""}">${t("md_pill_ready")}</span>`
          : `<span class="pill ${w.final || w.audio.length ? "done" : ""}">${t("pill_audio")}</span>`}`}
        ${w.sample && !w.final ? `<span class="pill sample">▶ ${t("pill_sample")}</span>` : ""}${w.rating ? starsHtml(w.rating, false) : ""}
      </div></button>${w.final ? "" : `<button class="dangerbtn small carddel" type="button" data-del="${esc(w.name)}" data-title="${esc(w.title || w.name)}">🗑 ${t("del_card")}</button>`}</div>`).join("");
  const main = `<h1>${act ? esc(semName(semById(act))) : t("home_title")}</h1><div class="muted">${t(S.beta ? "home_sub_beta" : "home_sub")}</div>
    <label class="drop" id="drop"><div>${t("md_drop")}</div><div style="margin-top:12px"><span class="fakebtn primary">${t("md_choose")}</span></div>
      <input type="file" id="file" accept=".pdf,.docx,.pptx,.txt" multiple hidden></label>
    ${S.works.length ? `<div class="filters"><input id="search" type="search" dir="auto" placeholder="${t("search_ph")}" value="${esc(F.q)}">
        <div class="chips"><button type="button" data-course="" class="${!F.course ? "on" : ""}">${t("all_courses")}</button>
          ${courses.map((c) => `<button type="button" data-course="${esc(c)}" class="${F.course === c ? "on" : ""}" dir="auto">${esc(c)}</button>`).join("")}
          <label class="small"><input type="checkbox" id="unl" ${F.unl ? "checked" : ""}> ${t("unlistened")}</label></div></div>
      <div class="cards">${cards}</div>` : `<p class="muted">${t("no_works")}</p>`}
    <details class="panel requests" ${S.open.request ? "open" : ""}><summary><strong>💡 ${t("req_title")}</strong></summary>
      <p class="small muted">${t("req_sub")}</p>
      <textarea id="reqtext" rows="4" dir="auto" maxlength="2000" placeholder="${t("req_ph")}">${esc(S.requestDraft || "")}</textarea>
      <div class="row"><button class="primary" id="reqsend" type="button">${t("req_send")}</button><span class="small muted">${t("req_note")}</span></div></details>`;
  v.innerHTML = semOn ? `<div class="homegrid">${semSide()}<div class="homemain">${main}</div></div>` : main;
  if (semOn) wireSemesters();
  const rq = $(".requests"); rq.ontoggle = () => { S.open.request = rq.open; };
  $("#reqtext").oninput = (e) => { S.requestDraft = e.target.value; };
  $("#reqsend").onclick = async () => {
    const text = $("#reqtext").value.trim(); if (!text) return $("#reqtext").focus();
    try { const r = await api("/api/request", { text }); S.requestDraft = ""; S.open.request = false;
      toast(r.sent ? t("req_sent") : t("rate_saved_note")); render(); } catch (e) { fail(e); }
  };
  document.querySelectorAll("[data-course]").forEach((b) => (b.onclick = () => { F.course = b.dataset.course; render(); }));
  document.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => {
    const name = b.dataset.del, running = !!JOB.id && JOB.work === name;
    if (!confirm(t(running ? "del_confirm_stop" : "del_confirm", b.dataset.title))) return;
    try { await api(`/api/work/${encodeURIComponent(name)}/delete`, { what: "podcast", stop: running }); toast(t("del_done")); await refresh(); render(); }
    catch (e) { fail(e); }
  }));
  const u = $("#unl"); if (u) u.onchange = () => { F.unl = u.checked; render(); };
  const sb = $("#search");
  if (sb) sb.oninput = () => { F.q = sb.value; clearTimeout(S.searchTimer);
    S.searchTimer = setTimeout(async () => { F.hits = F.q.trim() ? (await api(`/api/search?q=${encodeURIComponent(F.q.trim())}`)).names : null;
      render(); const s2 = $("#search"); if (s2) { s2.focus(); s2.setSelectionRange(s2.value.length, s2.value.length); } }, 300); };
  wireDrop($("#drop"), $("#file"), (files) => uploadMany(files));
}
// A box to drop files on (or click to choose them): the home page's, and a new podcast's for adding more files
function wireDrop(drop, input, onFiles) {
  if (!drop) return;
  ["dragenter", "dragover"].forEach((e) => drop.addEventListener(e, (ev) => { ev.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((e) => drop.addEventListener(e, (ev) => { ev.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (ev) => ev.dataTransfer.files[0] && onFiles(ev.dataTransfer.files));
  input.onchange = (ev) => ev.target.files[0] && onFiles(ev.target.files);
}
// the modes: 1-7 files make one new podcast (the first file starts it, the others join it); the mode is picked after.
// HAVE: the files the podcast WORK already has (adding to it from its page). Before the files go up, a warning when they
// make the 4th file (consider splitting) and when they pass 5 (the audio's requests on Gemini's free plan); one question.
const MAX_FILES = 7;
async function uploadMany(list, work = null, have = 0) {
  let files = [...list];
  if (files.length > MAX_FILES - have) { toast(t("md_max"), true); files = files.slice(0, Math.max(0, MAX_FILES - have)); }
  if (!files.length) return;
  const total = have + files.length, warn = [];
  if (have < 4 && total >= 4) warn.push(t("md_warn_split"));
  if (have <= 5 && total > 5) warn.push(t("md_warn_quota"));
  if (warn.length && !confirm([...warn, t("md_warn_go")].join("\n\n"))) return;
  let d = null;
  try {
    for (const f of files) {
      const to = work || (d && d.name);
      d = await api("/api/upload", f, { raw: true, headers: { "X-Filename": encodeURIComponent(f.name), ...(to ? { "X-Work": encodeURIComponent(to) } : {}) } });
    }
  } catch (e) { fail(e); }
  if (!d) return;
  await refresh(); S.route = "work"; S.work = d.name; render();
}

// ------------------------------------------------------------------ one podcast
async function renderWork(v, name) {
  let d; try { d = await api(`/api/work/${encodeURIComponent(name)}`); } catch (e) { S.route = "home"; return render(); }
  // a step the server started by itself (quick mode, audio resumed after a close): follow it here, with its timer,
  // without waiting for the next full refresh (2026-12-23: the timer showed only after reopening the podcast)
  if (d.job_running && !JOB.id) { await refresh(); if (JOB.id) return; }
  if (d.kind === "new") return renderNew(v, d, name);   // the modes (beta): the files are in, the mode is picked next
  if (d.mode === "quick" && !d.final && d.kind === "single") return renderQuick(v, d, name);
  const W = encodeURIComponent(name);
  // the modes (beta): a lesson has its files and ideas steps first; a summary is read, so its last step is the reading card
  // Find in sources (beta): the question and files first, then the prompt, the answer and its check; read, no audio
  const kind = d.kind, L = kind === "lesson" ? d.lesson : null, summ = kind === "summary", fnd = kind === "find" ? d.find : null;
  const R = fnd ? "md_f_" : "md_s_";   // the words of a text to read: a summary's or the findings'
  const T = (k, ...a) => ((summ || fnd) && WORDS.en[R + k] !== undefined ? t(R + k, ...a) : t(k, ...a));
  const check = d.check, found = check ? check.errors + check.warnings : null;
  const st = (n, done, attention, locked) => runningHere(n) ? ["running", t("st_running")] : done ? ["done", t("st_done")] :
    attention ? ["attention", t("st_attention")] : locked ? ["locked", t("st_wait")] : ["", t("st_todo")];
  const ic = L && L.check, ideasOk = !!(L && L.ideas_done && ic && !ic.errors);
  const s1 = st(1, L ? L.read : fnd ? fnd.read && d.has_prompt : d.has_text), s2 = st(2, d.has_dialogue, false, L || fnd ? !d.has_prompt : !d.has_text),
    s3 = st(3, check && found === 0, check && found > 0, !d.has_dialogue), s4 = st(4, !!d.final, false, !d.has_dialogue),
    s5 = L ? st(5, ideasOk && d.has_prompt, !!(ic && ic.errors), !L.roles_set) : null,
    s6 = L ? st(6, L.roles_set, false, !L.read) : null;
  const busy = !!JOB.id;
  const dis = busy ? "disabled" : "";
  const jobHere = busy && JOB.work === name;   // a step of this podcast is running (deleting it stops the step first)
  // a finished podcast: its steps are greyed out and closed, unless the user asks to change something
  const finished = !!d.final && !S.open[name + ":unlock"] && !runningHere(4) && !((summ || fnd) && runningHere(3));
  const quickDone = finished && d.mode === "quick" && kind === "single";   // quick mode: the finished card only, no steps
  const step = (n, title, s, body, shown = n) => `<section class="step ${s[0]} ${finished ? "past" : ""}" id="step${n}"><div class="head"><span class="num">${s[0] === "done" ? "✓" : s[0] === "running" ? '<span class="spinner"></span>' : shown}</span>
      <h2>${title}</h2><span class="state">${s[1]}</span></div><div class="body">${runningHere(n) ? liveBox() : ""}${failedHere(n) ? problemBox() : ""}${s[0] === "locked" || finished ? "" : body}</div></section>`;

  // 1. text in (a lesson: its files, the names the hosts use, the course and the lesson)
  let b1;
  if (L) {
    b1 = runningHere(1) ? "" : lessonFiles(d, name, dis);
  } else if (fnd) {
    b1 = runningHere(1) ? "" : findFiles(d, name, dis);
  } else if (!d.has_text && d.upload && d.same_as && !S.open[name + ":again"] && !runningHere(1)) {
    b1 = `<div class="same"><strong>${esc(d.same_as.deleted ? t("same_deleted", d.same_as.title) : t("same_title", d.same_as.title))}</strong><div class="small">${t("same_sub")}</div>
      <div class="row" style="margin-top:8px"><button class="primary" id="sameuse" type="button" ${dis}>${t("same_use")}</button>
        <button id="sameagain" type="button" class="ghost">${t("same_again")}</button></div></div>`;
  } else if (!d.has_text && d.upload) {
    const pdf = d.pdf, heb = pdf && pdf.hebrew_text;
    b1 = runningHere(1) ? "" : `<div class="muted small" dir="auto">${esc(d.upload)}</div>
      ${pdf ? `<div class="field"><label>${t("pdf_lang")}</label><select id="doclang"><option value="en" ${heb ? "" : "selected"}>${t("lang_en")}</option>
          <option value="he" ${heb ? "selected" : ""}>${t("lang_he")}</option></select></div>
        <div class="field"><label>${t("pdf_pages")}</label><input id="pages" placeholder="${pdf.pages ? "1-" + pdf.pages : ""}" style="max-width:200px"></div>
        <label class="row small"><input type="checkbox" id="repair" checked> ${t("pdf_repair")}</label>
        ${pdf.scan ? `<p class="small">${t("pdf_scan")}</p>` : ""}<p class="small muted" id="hebnote" ${heb ? "" : "hidden"}>${t("pdf_hebrew_note")}</p>` : ""}
      <div class="row" style="margin-top:12px"><button class="primary" id="doimport" type="button" ${dis}>${t("import")}</button></div>`;
  } else {
    const open = S.open[name + ":text"];
    b1 = `<div>${t("paragraphs", d.paragraphs, d.batches)}</div>
      <div class="row" style="margin-top:8px"><button id="toggletext" type="button" class="ghost">${open ? t("hide_text") : t("show_text")}</button>
        <button id="openfolder" type="button" class="ghost">${t("open_folder")}</button></div>
      ${open ? `<div class="preview" dir="auto">${esc(d.source_preview) || "…"}</div>` : ""}
      ${d.review && !runningHere(1) ? `<div class="row" style="margin-top:10px"><button id="openreview" type="button" data-go="review" data-work="${esc(name)}">${t("rv_open", d.review.doubts + d.review.flagged)}</button></div>
        <p class="small muted">${t("rv_open_sub")}</p>` : ""}`;
  }

  // 2. write: one big copy button, the chats, the answer
  const pasteBox = (id, placeholder, button) => `<textarea id="${id}" class="script" rows="7" dir="${scriptDir()}" placeholder="${placeholder}"></textarea>
    <div class="row" style="margin-top:8px"><button class="primary" id="${id}-save" type="button" ${dis}>${button}</button></div>`;
  const showAnswerBox = !d.has_dialogue || S.open[name + ":answer"];
  const showSumm = (summ || fnd) && d.has_dialogue && S.open[name + ":summ"];
  const saved = !d.has_dialogue ? "" : fnd ? t("md_f_saved", d.title) : summ ? t("md_s_saved", (d.summary_text.match(/\S+/g) || []).length, d.title)
    : t("script_saved", turnCount(d.dialogue), d.title);
  const b2 = (L || fnd ? !d.has_prompt : !d.has_text) || runningHere(2) ? "" : `
    <div class="copyrow">${d.has_prompt ? autoBtn("autoprompt", dis) : ""}${promptButtons(d, W, "copyprompt")}
      <span class="small muted">${t("copy_sub")} ${t("save_sub")}</span></div>${longNote(d)}
    <p class="small"><strong>${t("new_chat")}</strong></p>
    <div class="chatlinks small">${t("chats")} <a href="https://claude.ai/new" target="_blank" rel="noopener">Claude</a>
      <a href="https://chatgpt.com/" target="_blank" rel="noopener">ChatGPT</a><a href="https://gemini.google.com/app" target="_blank" rel="noopener">Gemini</a></div>
    ${d.has_dialogue ? `<p>${saved} ${showAnswerBox ? "" : `<button class="linkish" id="newanswer" type="button">${t("new_answer")}</button>`}
      ${summ || fnd ? `<button class="linkish" id="togglesumm" type="button">${showSumm ? t(R + "hide") : t(R + "show")}</button>` : ""}</p>` : ""}
    ${showSumm ? `<div class="reading" dir="${scriptDir()}">${fnd ? esc(d.find_text) : summaryHtml(d)}</div>` : ""}
    ${showAnswerBox ? pasteBox("answer", T("paste_answer"), t("save_answer")) : ""}`;

  // a lesson's ideas (shown second): the ideas prompt(s), the answers, the check; then the script's prompt is made
  const b5 = L && L.roles_set && !runningHere(5) ? lessonIdeas(d, name, W, dis) : "";
  const b6 = L && L.read && !runningHere(6) ? lessonRoles(d, name, dis) : "";

  // 3. improve: a number, the list (must fix / should fix), and one request to paste back
  let b3 = "";
  if (d.has_dialogue && !runningHere(3)) {
    if (!check) b3 = `<p class="muted small">${T("imp_waiting")}</p><button id="docheck" type="button" ${dis}>${t("check_again")}</button>`;
    else if (found === 0) b3 = `<p class="good">✓ ${T("imp_ready")}</p>`;
    else b3 = `<p class="headline">${T("imp_found", found)}</p>
      <p class="small ${check.errors ? "warn" : "muted"}">${check.errors ? T("imp_must", check.errors) : T("imp_optional")}</p>
      ${findingsHtml(check, T)}${loopNotes(d, T)}
      <div class="copyrow">${autoBtn("autoimprove", dis)}<button class="big" id="copyimprove" type="button">⧉ ${t("imp_copy")}</button><span class="small muted">${T("imp_how")}</span></div>
      <p class="note">${T("imp_same_chat")}</p>
      ${["single", "lesson"].includes(d.kind) ? `<p class="small muted">${t("imp_lost")}</p><div class="row">${promptFile(d, W)}
        <a class="fakebtn" href="/api/work/${W}/script.txt?t=${TOKEN}" download>⇩ ${t("save_script")}</a></div>` : ""}
      ${pasteBox("improved", T("imp_paste"), t("imp_save"))}`;
  }

  // 4. audio
  const est = d.estimate || { minutes: 0, requests: 0 };
  const ex = Object.fromEntries(S.extras.map((x) => [x.id, x.installed]));
  const lang = S.settings.podcast_lang;
  const canLevel = ex.audiocpp && ex.crisperwhisper;
  const canListen = ex.audiocpp && (lang === "en" ? ex.canary : ex.crisperwhisper);
  const finalSrc = d.final ? `/api/audio/${W}/${encodeURIComponent(d.final)}?t=${TOKEN}` : null;
  const plan = d.audio_plan, fitOk = canFit(plan), over = !!(plan && !plan.fits);
  const held = !!(check && check.errors && !d.anyway) || termsUnset(d);   // must-fix items left, or no choice on terms yet
  const resumedNote = d.audio_resumed && d.audio_running ? `<p class="note">${t("resumed")}</p>` : "";
  const b4 = !d.has_dialogue ? "" : runningHere(4) ? resumedNote : `${resumedNote}${S.keys.length ? "" : `<p>${t("nokey")} <button data-go="settings" type="button">${t("add_key")}</button></p>`}
    ${termsBox(d)}
    ${check && check.errors && !d.anyway ? `<p class="small warn">${t("errors_first")}</p>` : ""}
    ${check && check.short ? `<p class="small warn">${t("short_note", check.short.minutes, check.short.min)}</p>` : ""}
    <p class="small">${t("est", Math.max(1, Math.round(est.minutes)), est.requests)} <span class="muted">${t("free_note")}</span></p>
    ${planHtml(d)}
    ${canLevel ? `<p class="small muted">${t("level_note", Math.max(1, Math.round(est.minutes * 0.65)))}</p>` : ""}
    ${canListen ? `<label class="row small"><input type="checkbox" id="listen"> ${t("listen_check", Math.max(1, Math.round(est.minutes * (lang === "en" ? 0.3 : 1.6))))}</label>` : ""}
    <div class="row" style="margin-top:10px"><button id="audiosample" type="button" ${S.keys.length && !busy && !held ? "" : "disabled"}>▶ ${t("sample_btn")}</button>
      ${fitOk ? `<button class="primary" id="audiofit" type="button" ${busy || held ? "disabled" : ""}>${t("fit_btn", Math.max(1, Math.round(plan.part_minutes)), plan.part_sections, plan.all_sections)}</button>` : ""}
      <button class="${fitOk ? "" : "primary"}" id="audioall" type="button" ${S.keys.length && !busy && !held ? "" : "disabled"}>${t(over ? "all_later" : "audio_all")}</button>
      <button id="openaudio" type="button" class="ghost" ${d.final || d.audio.length ? "" : "hidden"}>${t("open_folder")}</button></div>
    ${over ? `<p class="small muted">${t("fit_sub")}</p>` : ""}
    <p class="small muted">${t("sample_note", Math.max(1, Math.round(est.sample_minutes || 1)))} ${t("audio_note")}</p>
    ${partHtml(d, W, name)}
    ${d.quota_until && !d.final && !d.part ? `<p class="note">${t("quota_wait", untilText(d.quota_until))}</p>` : ""}
    ${d.sample && !d.final ? `<div class="final"><div><strong>${t("sample_file")}</strong></div>
      ${playerHtml(`/api/audio/${W}/${encodeURIComponent(d.sample)}?t=${TOKEN}`, name + "/sample")}</div>` : ""}
    ${d.audio.length ? `<details class="small"><summary>${t("test_file")}</summary>${d.audio.map((a) => `<div class="audio-item"><div dir="auto">${esc(a)}</div>
      <audio controls preload="none" src="/api/audio/${W}/${encodeURIComponent(a)}?t=${TOKEN}"></audio></div>`).join("")}</details>` : ""}`;

  const renaming = S.open[name + ":rename"];
  const head = renaming ? `<div class="row"><input id="newtitle" dir="auto" value="${esc(d.title || name)}" style="flex:1;min-width:240px;font-size:20px">
      <button class="primary" id="savetitle" type="button">${t("rename_save")}</button><button class="ghost" id="canceltitle" type="button">${t("cancel")}</button></div>`
    : `<div class="row"><h1 dir="auto">${esc(d.title || name)}</h1><button class="ghost small" id="renamebtn" type="button" title="${t("rename")}">✎ ${t("rename")}</button>
      <button class="dangerbtn small" id="delbtn" type="button">🗑 ${t("del_card")}</button>
      <span class="spacer"></span><button data-go="home" type="button">${RTL.has(LANG) ? "→" : "←"} ${t("nav_home")}</button></div>
      ${organiseLine(d, name)}
      ${S.open[name + ":delete"] ? `<div class="panel delete"><h2>${t("del_title")}</h2>
        <div class="small">${t("del_has")}</div>
        <div class="pills" style="margin:6px 0 10px"><span class="pill ${d.has_text ? "done" : ""}">${t("pill_text")}</span><span class="pill ${d.has_dialogue ? "done" : ""}">${t("pill_script")}</span>
          <span class="pill ${check && !check.errors ? "done" : ""}">${t("pill_ready")}${check && check.errors ? ` (${t("del_check_n", check.errors)})` : ""}</span>${d.sample ? `<span class="pill done">${t("pill_sample")}</span>` : ""}<span class="pill ${d.final || d.audio.length ? "done" : ""}">${t("pill_audio")}</span>
          ${jobHere ? `<span class="pill sample"><span class="spinner"></span> ${esc(jt(JOB.title || ""))}</span>` : ""}</div>
        ${!summ && (d.final || d.audio.length || d.sample) ? `<div class="row"><button id="delaudio" type="button" ${jobHere ? "disabled" : ""}>${t("del_audio")}</button><span class="small muted">${t("del_audio_sub")}</span></div>` : ""}
        <div class="row" style="margin-top:8px"><button id="delall" type="button" class="dangerbtn">${t(jobHere ? "del_stop" : "del_all")}</button><span class="small muted">${t("del_all_sub")}</span></div>
        <div class="row" style="margin-top:8px"><button id="delcancel" type="button" class="ghost">${t("cancel")}</button></div></div>` : ""}`;
  const rated = d.rating && !S.open[name + ":rerate"];
  const askWords = (v) => v < 4 || lang === "ar";   // an Arabic podcast always asks how the Arabic sounded
  const pending = S.rating && S.rating.work === name ? S.rating.v : null;
  const rateBox = rated ? `<div class="rate"><span>${t("rate_thanks", d.rating)}</span> ${starsHtml(d.rating, false)}
      <button class="linkish small" id="rerate" type="button">${t("rate_change")}</button></div>`
    : `${lang === "ar" ? `<p class="note">${t("ar_rate_ask")}</p>` : ""}<div class="rate"><strong>${t("rate_q")}</strong> ${starsHtml(pending || 0, true)}</div>
      ${pending && askWords(pending) ? `<div class="ratelow"><div class="small">${t("rate_low")}</div>
        <textarea id="ratecomment" rows="3" dir="auto" placeholder="${t("rate_low_ph")}"></textarea>
        <div class="row"><button class="primary" id="ratesend" type="button">${t("rate_send")}</button><button class="ghost" id="rateskip" type="button">${t("rate_skip")}</button></div></div>` : ""}`;
  // a summary is read: the text itself, with where each paragraph came from, to copy or save (no player, no rating)
  const summaryCard = !d.final ? "" : `<section class="step finalcard"><div class="head"><span class="num">✓</span><h2>${t("md_s_done_title")}</h2></div>
    <div class="body"><div class="reading" dir="${scriptDir()}">${summaryHtml(d)}</div>
      <p class="small muted">${t("md_s_places")}</p>
      <div class="row"><button class="big" id="sumcopy" type="button">⧉ ${t("md_s_copy")}</button>
        <a class="fakebtn" href="/api/work/${W}/summary.txt?t=${TOKEN}" download>⇩ ${t("md_s_save")}</a>
        <button id="openaudio2" type="button" class="ghost">${t("open_folder")}</button></div>
      ${d.copied_to ? `<div class="small muted">${t("copied_to")} <bdi dir="ltr">${esc(d.copied_to)}</bdi></div>` : ""}
      <div class="row" style="margin-top:10px"><button id="another" type="button" ${dis}>＋ ${t("md_s_another")}</button></div>
      ${finished ? `<button class="linkish small" id="unlock" type="button">${t("unlock")}</button>` : ""}</div></section>`;
  // the findings: read like a summary (the question, the answer, the points, each file's places), to copy or save
  const findCard = !d.final ? "" : `<section class="step finalcard"><div class="head"><span class="num">✓</span><h2>${t("md_f_done_title")}</h2></div>
    <div class="body"><div class="reading" dir="${scriptDir()}">${esc(d.find_text)}</div>
      <p class="small muted">${t("md_f_places")}</p>
      <div class="row"><button class="big" id="findcopy" type="button">⧉ ${t("md_f_copy")}</button>
        <a class="fakebtn" href="/api/work/${W}/find.txt?t=${TOKEN}" download>⇩ ${t("md_s_save")}</a>
        <button id="openaudio2" type="button" class="ghost">${t("open_folder")}</button></div>
      ${d.copied_to ? `<div class="small muted">${t("copied_to")} <bdi dir="ltr">${esc(d.copied_to)}</bdi></div>` : ""}
      <div class="row" style="margin-top:10px"><button id="another" type="button" ${dis}>＋ ${t("md_f_another")}</button></div>
      ${finished ? `<button class="linkish small" id="unlock" type="button">${t("unlock")}</button>` : ""}</div></section>`;
  const finalCard = summ ? summaryCard : fnd ? findCard : !d.final ? "" : `<section class="step finalcard"><div class="head"><span class="num">♪</span><h2>${t("finished_title")}</h2></div>
    <div class="body"><div class="final"><div><strong>${t("final_file")}:</strong> <bdi dir="auto">${esc(d.final.replace(/\.mp3$/i, ""))}</bdi> <span class="muted small">MP3</span></div>
      ${playerHtml(finalSrc, name + "/" + d.final, d.chapters || [])}
      ${d.copied_to ? `<div class="small muted">${t("copied_to")} <bdi dir="ltr">${esc(d.copied_to)}</bdi></div>` : ""}</div>
      <div class="row"><button class="big" id="another" type="button" ${dis}>＋ ${t("another")}</button>
        <button id="openaudio2" type="button" class="ghost">${t("open_folder")}</button></div>
      <p class="small muted">${t("another_sub")}</p>
      ${rateBox}${coffeeBox()}
      ${finished ? `<button class="linkish small" id="unlock" type="button">${t("unlock")}</button>` : ""}</div></section>`;
  const modeLink = d.mode === "quick" ? `<button class="linkish small" id="tosteps" type="button">${t("show_steps")}</button>`
    : `<button class="linkish small" id="toquick" type="button">${t("quick_on")}</button>`;
  // the steps as tabs, one shown at a time (2026-12-24: one long page got confusing once a lesson had roles and rounds)
  const specs = (L ? [[1, t("md_l_s1"), s1, b1], [6, t("md_r_title"), s6, b6], [5, t("md_l_s5"), s5, b5], [2, t("s2"), s2, b2],
      [3, t("s3"), s3, b3], [4, t("s4"), s4, b4]]
    : summ ? [[1, t("s1"), s1, b1], [2, t("md_s_s2"), s2, b2], [3, t("md_s_s3"), s3, b3]]
    : fnd ? [[1, t("md_f_s1"), s1, b1], [2, t("md_f_s2"), s2, b2], [3, t("md_f_s3"), s3, b3]]
    : [[1, t("s1"), s1, b1], [2, t("s2"), s2, b2], [3, t("s3"), s3, b3], [4, t("s4"), s4, b4]])
    .map(([n, title, s, body], i) => ({ n, title, s, body, shown: i + 1 }));
  const steps = stepTabs(name, specs, step);
  v.innerHTML = quickDone ? `${head}${finalCard}<div class="row">${modeLink}</div>` : `${head}${finished ? finalCard : ""}
    ${steps}${finished ? "" : finalCard}
    ${kind === "single" ? `<div class="row">${modeLink}</div>` : ""}`;
  wireProblem(); wireOrganise(W, name); wireLoop(W); wireTerms(d);
  document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { S.tabs[name] = +b.dataset.tab; render(); }));
  wirePlayers(() => api(`/api/work/${W}/listened`, { value: true }).catch(() => null));

  const on = (id, fn) => { const el = $("#" + id); if (el) el.onclick = fn; };
  const dl = $("#doclang"); if (dl) dl.onchange = () => ($("#hebnote").hidden = dl.value !== "he");
  on("doimport", () => run(`/api/work/${W}/import`, { pages: $("#pages")?.value.trim() || "", repair: $("#repair")?.checked ?? false,
    doc_lang: $("#doclang")?.value || "en" }, null, { step: 1 }));
  on("toggletext", () => { S.open[name + ":text"] = !S.open[name + ":text"]; render(); });
  on("openfolder", () => api("/api/open", { work: name }).catch(fail));
  on("openaudio", () => api("/api/open", { work: name }).catch(fail));
  on("newanswer", () => { S.open[name + ":answer"] = true; render(); });
  on("autoprompt", () => run(`/api/work/${W}/auto`, { what: "script" }, null, { step: 2 }));
  on("autoimprove", () => run(`/api/work/${W}/auto`, { what: "improve" }, null, { step: 3 }));
  on("copyprompt", async () => {
    try { const p = await api(`/api/work/${W}/prompt`); if (await copyText(p.text)) toast(t("copied")); } catch (e) { fail(e); }
  });
  on("copyimprove", async () => {
    try { const p = await api(`/api/work/${W}/improve`); if (await copyText(p.text)) toast(t("copied")); } catch (e) { fail(e); }
  });
  const saveFrom = (id, stepNo) => on(id + "-save", () => {
    const text = $("#" + id).value;
    if (!text.trim()) return toast(t("empty_answer"), true);
    S.open[name + ":answer"] = false;
    run(`/api/work/${W}/save`, { text }, null, { step: 3 });
  });
  saveFrom("answer", 2); saveFrom("improved", 3);
  on("docheck", () => run(`/api/work/${W}/check`, {}, null, { step: 3 }));
  const listen = () => !!$("#listen")?.checked;
  on("tosteps", () => { S.open[name + ":unlock"] = true; api(`/api/work/${W}/mode`, { mode: "detailed" }).then(render).catch(fail); });
  on("toquick", () => api(`/api/work/${W}/mode`, { mode: "quick" }).then(render).catch(fail));
  on("renamebtn", () => { S.open[name + ":rename"] = true; render(); });
  on("canceltitle", () => { S.open[name + ":rename"] = false; render(); });
  on("savetitle", async () => {
    try { await api(`/api/work/${W}/rename`, { title: $("#newtitle").value }); S.open[name + ":rename"] = false; await refresh(); toast(t("renamed")); render(); }
    catch (e) { fail(e); }
  });
  on("sameuse", () => run(`/api/work/${W}/reuse_from`, { source: d.same_as.name }, null, { step: 1 }));
  on("sameagain", () => { S.open[name + ":again"] = true; render(); });
  on("unlock", () => { S.open[name + ":unlock"] = true; render(); });
  on("openaudio2", () => api("/api/open", { work: name }).catch(fail));
  on("another", async () => {
    try { const s = await api(`/api/work/${W}/another`, {}); await refresh(); S.work = s.work; S.route = "work"; follow(s, null, { step: 2, work: s.work }); }
    catch (e) { fail(e); }
  });
  on("audioall", async () => { if (await run(`/api/work/${W}/audio`, { listen_check: listen() }, null, { step: 4 })) madeDialog(name, plan && plan.eta ? plan.eta / 60 : est.minutes); });
  on("audiofit", async () => { if (await run(`/api/work/${W}/audio`, { fit: true, listen_check: listen() }, null, { step: 4 })) madeDialog(name, plan.part_eta / 60); });
  // delete
  on("delbtn", () => { S.open[name + ":delete"] = !S.open[name + ":delete"]; render(); });
  on("delcancel", () => { S.open[name + ":delete"] = false; render(); });
  on("delaudio", async () => {
    try { await api(`/api/work/${W}/delete`, { what: "audio" }); S.open[name + ":delete"] = false; toast(t("del_done")); await refresh(); render(); } catch (e) { fail(e); }
  });
  on("delall", async () => {
    try { await api(`/api/work/${W}/delete`, { what: "podcast", stop: jobHere }); toast(t("del_done")); await refresh(); S.route = "home"; S.work = null; render(); } catch (e) { fail(e); }
  });
  // rating: a click on a half star; 4 and up is sent at once, under 4 asks for a few words first
  const sendRating = async (v, comment) => {
    try { const r = await api(`/api/work/${W}/rate`, { stars: v, comment }); S.rating = null; S.open[name + ":rerate"] = false;
      toast(r.sent ? t("rate_sent_note") : t("rate_saved_note")); render(); } catch (e) { fail(e); }
  };
  const pick = document.querySelector(".stars.pick");
  if (pick) {
    pick.querySelectorAll("button").forEach((b) => {
      b.onmouseenter = () => paintStars(pick, +b.dataset.v);
      b.onfocus = () => paintStars(pick, +b.dataset.v);
      b.onclick = () => { const v = +b.dataset.v; if (!askWords(v)) return sendRating(v, ""); S.rating = { work: name, v }; render(); };
    });
    pick.onmouseleave = () => paintStars(pick, pending || 0);
  }
  on("ratesend", () => sendRating(pending, $("#ratecomment").value.trim()));
  on("rateskip", () => sendRating(pending, ""));
  on("rerate", () => { S.open[name + ":rerate"] = true; render(); });
  on("audiosample", () => run(`/api/work/${W}/audio`, { sections: kind === "lesson" ? "T0,T1" : "B0,B1", listen_check: listen() }, null, { step: 4 }));
  // the modes (beta)
  on("togglesumm", () => { S.open[name + ":summ"] = !S.open[name + ":summ"]; render(); });
  on("sumcopy", async () => { if (await copyText(d.summary_text)) toast(t("copied")); });
  if (L) wireLesson(d, name, W);
  if (fnd) wireFind(d, name, W);
}

// ------------------------------------------------------------------ the modes (beta, design-ui.md section 11)
// A new podcast: its 1-7 files, then the tiles; on beta a fourth, Find in sources (1-7 files, so always open; marked Beta). One file: Single file podcast or Summary (Lesson prep grey: it needs 2-7).
// Two or more: Lesson prep green (suggested); Single file podcast and Summary grey, each saying why when pointed at.
function renderNew(v, d, name) {
  const W = encodeURIComponent(name), files = d.files || [], n = files.length, one = n === 1;
  const tile = (k, ok, suggest, why, beta) => `<button type="button" class="tile ${ok ? "" : "off"} ${suggest ? "suggest" : ""}" data-kind="${k}"
      ${ok ? "" : 'aria-disabled="true"'} title="${esc(why)}"><span class="tilehead"><strong>${t("md_" + k)}</strong>${suggest ? `<span class="pill done">${t("md_suggested")}</span>` : ""}${beta ? `<span class="pill">${t("md_beta")}</span>` : ""}</span>
      <span class="small">${t("md_" + k + "_sub")}</span>${why ? `<span class="why small">${esc(why)}</span>` : ""}</button>`;
  v.innerHTML = `<div class="row"><h1 dir="auto">${esc(d.title || name)}</h1>
      <button class="dangerbtn small" id="delnew" type="button">🗑 ${t("del_card")}</button><span class="spacer"></span>
      <button data-go="home" type="button">${RTL.has(LANG) ? "→" : "←"} ${t("nav_home")}</button></div>
    <section class="panel"><h2>${t("md_files")}</h2>
      <ol class="filelist">${files.map((f) => `<li><bdi dir="auto">${esc(f)}</bdi>${n > 1 ? ` <button class="ghost small" type="button" data-unup="${esc(f)}">${t("md_remove")}</button>` : ""}</li>`).join("")}</ol>
      ${n < MAX_FILES ? `<label class="drop small-drop" id="adddrop"><div>${t("md_drop_more", n, MAX_FILES)}</div>
        <div style="margin-top:10px"><span class="fakebtn">${t("md_add")}</span></div>
        <input type="file" id="addfile" accept=".pdf,.docx,.pptx,.txt" multiple hidden></label>` : ""}
      <p class="small muted">${t("md_files_note")}</p></section>
    <h2>${t("md_new_title")}</h2>
    <div class="tiles">${tile("lesson", !one, !one, one ? t("md_lesson_why") : "")}${tile("single", one, false, one ? "" : t("md_single_why"))}${tile("summary", one, false, one ? "" : t("md_summary_why"))}${S.beta ? tile("find", true, false, "", true) : ""}</div>`;
  document.querySelectorAll("[data-kind]").forEach((b) => (b.onclick = async () => {
    if (b.getAttribute("aria-disabled") === "true") return toast(b.title);
    try { await api(`/api/work/${W}/kind`, { kind: b.dataset.kind }); await refresh(); render(); } catch (e) { fail(e); }
  }));
  document.querySelectorAll("[data-unup]").forEach((b) => (b.onclick = async () => {
    try { await api(`/api/work/${W}/unupload`, { file: b.dataset.unup }); render(); } catch (e) { fail(e); }
  }));
  wireDrop($("#adddrop"), $("#addfile"), (list) => uploadMany(list, name, n));
  $("#delnew").onclick = async () => {
    if (!confirm(t("del_confirm", d.title || name))) return;
    try { await api(`/api/work/${W}/delete`, { what: "podcast" }); toast(t("del_done")); await refresh(); S.route = "home"; S.work = null; render(); }
    catch (e) { fail(e); }
  };
}
// a summary to read: the explanations Podcaster added (terms the source leaves unexplained) set off from the source's text
function summaryHtml(d) {
  let h = esc(d.summary_text);
  for (const n of new Set(d.summary_notes || [])) h = h.split(esc(n)).join(`<span class="addnote">${esc(n)}</span>`);
  return h;
}
// Find in sources, step 1: the question, a short name for each file and a PDF's language; then "Read the files" (import-multi
// --find, then find.py prompt). Once read: the files, the question, and "Ask another question" (find_ask: the prompt again).
function findFiles(d, name, dis) {
  const F = d.find, info = d.files_info || [];
  const qbox = (v) => `<textarea id="fquestion" class="script" rows="2" dir="auto" maxlength="500" placeholder="${t("md_f_question_ph")}">${esc(v || "")}</textarea>`;
  if (F.read && !S.open[name + ":reread"]) {
    const asking = S.open[name + ":ask"];
    return `<ul class="doclist">${F.docs.map((x) => `<li dir="auto">${esc(t("md_l_doc", x.id, x.name, x.paragraphs))}</li>`).join("")}</ul>
      <p dir="auto"><strong>${t("md_f_asked")}</strong> ${esc(F.question)}</p>
      ${asking ? `${qbox(F.question)}${d.has_dialogue ? `<p class="small muted">${t("md_f_change_note")}</p>` : ""}
        <div class="row" style="margin-top:8px"><button class="primary" id="findask" type="button" ${dis}>${t("md_f_change_save")}</button>
          <button class="ghost" id="findaskcancel" type="button">${t("cancel")}</button></div>`
      : `<div class="row"><button id="findaskopen" type="button" class="ghost">${t("md_f_change")}</button>
          <button id="openfolder" type="button" class="ghost">${t("open_folder")}</button>
          ${d.has_dialogue ? "" : `<button id="reread" type="button" class="ghost">${t("md_l_reread")}</button>`}</div>`}`;
  }
  const stem = (f) => f.replace(/\.[^.]+$/, "");
  return `<p><strong>${t("md_f_question")}</strong></p>${qbox(F.question)}
    <p class="small muted">${t("md_f_question_sub")}</p>
    <p class="small"><strong>${t("md_f_names")}</strong></p>
    ${info.map((f, i) => `<div class="docrow"><span class="pill">D${i + 1}</span><bdi dir="auto" class="small">${esc(f.name)}</bdi>
      <input class="docname" data-i="${i}" dir="auto" maxlength="60" value="${esc(F.names[i] || stem(f.name))}">
      ${f.pdf ? `<label class="small">${t("md_l_lang")} <select class="doclang" data-f="${esc(f.name)}"><option value="en" ${f.pdf.hebrew_text ? "" : "selected"}>${t("lang_en")}</option>
        <option value="he" ${f.pdf.hebrew_text ? "selected" : ""}>${t("lang_he")}</option></select></label>` : ""}</div>`).join("")}
    <div class="row" style="margin-top:10px"><button class="primary" id="findread" type="button" ${dis}>${t("md_f_read")}</button></div>`;
}
function wireFind(d, name, W) {
  const on = (id, fn) => { const el = $("#" + id); if (el) el.onclick = fn; };
  const question = () => ($("#fquestion")?.value || "").trim();
  on("reread", () => { S.open[name + ":reread"] = true; render(); });
  on("findread", () => {
    const q = question();
    if (!q) return toast(t("md_f_question_err"), true);
    const names = [...document.querySelectorAll(".docname")].map((x) => x.value.trim());
    const langs = Object.fromEntries([...document.querySelectorAll(".doclang")].map((x) => [x.dataset.f, x.value]));
    S.open[name + ":reread"] = false;
    run(`/api/work/${W}/find_read`, { question: q, names, langs }, null, { step: 1 });
  });
  on("findaskopen", () => { S.open[name + ":ask"] = true; render(); });
  on("findaskcancel", () => { S.open[name + ":ask"] = false; render(); });
  on("findask", () => {
    const q = question();
    if (!q) return toast(t("md_f_question_err"), true);
    S.open[name + ":ask"] = false;
    run(`/api/work/${W}/find_ask`, { question: q }, null, { step: 1 });
  });
  on("findcopy", async () => { if (await copyText(d.find_text)) toast(t("copied")); });
}
// The steps of a podcast as tabs: the tab bar (each step's number or ✓, its title; a step that waits for an earlier one
// is greyed), then the open step. Open: the running step, else the one the user picked, else the first step not done.
// While a step runs, the pick is dropped, so the next step opens by itself when it ends.
function stepTabs(name, specs, step) {
  S.tabs = S.tabs || {};
  const running = specs.find((x) => runningHere(x.n)), failed = specs.find((x) => failedHere(x.n));
  if (running) delete S.tabs[name];
  const picked = specs.find((x) => x.n === S.tabs[name] && x.s[0] !== "locked");
  const open = running || picked || failed || specs.find((x) => x.s[0] !== "done" && x.s[0] !== "locked") || specs[specs.length - 1];
  const bar = specs.map((x) => `<button type="button" role="tab" class="tab ${x.s[0]} ${x === open ? "active" : ""}" data-tab="${x.n}"
      aria-selected="${x === open}" ${x.s[0] === "locked" ? "disabled" : ""}><span class="tnum">${x.s[0] === "done" ? "✓" : x.s[0] === "running" ? '<span class="spinner"></span>' : x.shown}</span>${esc(x.title)}</button>`).join("");
  return `<div class="tabs" role="tablist">${bar}</div>${step(open.n, open.title, open.s, open.body, open.shown)}`;
}
// Lesson prep, step 1: the files (D1-D7 in the order added), the name the hosts use for each, a PDF's language, the
// course and the lesson; then "Read the files" (import-multi). Once read: the documents. Their roles are the next step.
const DEPTH_OF = (kind) => (kind === "work" ? "none" : "mention");   // tools/multi.py default_depth
function lessonFiles(d, name, dis) {
  const L = d.lesson, info = d.files_info || [];
  if (L.read && !S.open[name + ":reread"]) return `<ul class="doclist">${L.docs.map((x) => `<li dir="auto">${esc(t("md_l_doc", x.id, x.name, x.paragraphs))}</li>`).join("")}</ul>
    ${d.course || L.lesson_name ? `<p class="small muted" dir="auto">${esc([d.course, L.lesson_name].filter(Boolean).join(" · "))}</p>` : ""}
    <div class="row"><button id="openfolder" type="button" class="ghost">${t("open_folder")}</button>
      ${d.has_dialogue ? `<span class="small muted">${t("md_l_locked")}</span>` : `<button id="reread" type="button" class="ghost">${t("md_l_reread")}</button>`}</div>`;
  const stem = (f) => f.replace(/\.[^.]+$/, "");
  return `<p class="small"><strong>${t("md_l_names")}</strong></p>
    ${info.map((f, i) => `<div class="docrow"><span class="pill">D${i + 1}</span><bdi dir="auto" class="small">${esc(f.name)}</bdi>
      <input class="docname" data-i="${i}" dir="auto" maxlength="60" value="${esc(L.names[i] || stem(f.name))}">
      ${f.pdf ? `<label class="small">${t("md_l_lang")} <select class="doclang" data-f="${esc(f.name)}"><option value="en" ${f.pdf.hebrew_text ? "" : "selected"}>${t("lang_en")}</option>
        <option value="he" ${f.pdf.hebrew_text ? "selected" : ""}>${t("lang_he")}</option></select></label>` : ""}</div>`).join("")}
    <div class="row" style="margin-top:10px"><input id="lcourse" dir="auto" maxlength="80" placeholder="${t("md_l_course")}" value="${esc(d.course || "")}">
      <input id="llesson" dir="auto" maxlength="120" placeholder="${t("md_l_lesson")}" value="${esc(L.lesson_name || "")}"></div>
    <p class="small muted">${t("md_l_course_sub")}</p>
    <div class="row"><button class="primary" id="lessonread" type="button" ${dis}>${t("md_l_read")}</button></div>`;
}
// Lesson prep, the roles step (after the files are read, before the ideas; design-roles.md): each file Supporting (the
// default: every file alike) or Leading; once one is Leading, what the leading files are and the depth for the parts of
// the supporting files they don't touch. "Make the ideas prompt" sets them (prompt-multi --lead ...).
function lessonRoles(d, name, dis) {
  const L = d.lesson, roles = L.roles || [], anyLead = roles.includes("leading"), kind = L.lead_kind || "presentation";
  if (L.roles_set && !S.open[name + ":roles"]) {
    return `${anyLead ? `<ul class="doclist">${L.docs.map((x, i) => `<li dir="auto">${esc(x.id)} · ${esc(x.name)} <span class="pill ${roles[i] === "leading" ? "done" : ""}">${t(roles[i] === "leading" ? "md_r_lead" : "md_r_sup")}</span></li>`).join("")}</ul>
      <p class="small muted">${t("md_r_k_" + kind)} · ${t("md_r_depth")} ${t("md_r_d_" + (L.depth || DEPTH_OF(kind)))}</p>` : `<p class="small">${t("md_r_all_sup")}</p>`}
      ${d.has_dialogue ? "" : `<div class="row"><button id="rolechange" type="button" class="ghost">${t("md_r_change")}</button></div>`}`;
  }
  return `<p class="small">${t("md_r_note")}</p>
    ${L.docs.map((x, i) => `<div class="docrow"><bdi dir="auto">${esc(t("md_l_doc", x.id, x.name, x.paragraphs))}</bdi><span class="spacer"></span>
      <select class="docrole" data-i="${i}" aria-label="${t("md_r_role")}"><option value="supporting">${t("md_r_sup")}</option>
        <option value="leading" ${roles[i] === "leading" ? "selected" : ""}>${t("md_r_lead")}</option></select></div>`).join("")}
    <div id="rolebox" class="field" ${anyLead ? "" : "hidden"}>
      <label class="small">${t("md_r_kind")} <select id="leadkind">${["presentation", "summary", "work", "other"].map((k) =>
        `<option value="${k}" ${k === kind ? "selected" : ""}>${t("md_r_k_" + k)}</option>`).join("")}</select></label>
      <label class="small">${t("md_r_depth")} ${depthSelect("leaddepth", L.depth || DEPTH_OF(kind))}</label>
      <p class="small muted">${t("md_r_always")}</p></div>
    ${L.prompts.length || L.ideas_done ? `<p class="small muted">${t("md_r_reask")}</p>` : ""}
    <div class="row"><button class="primary" id="lessonroles" type="button" ${dis}>${t("md_r_go")}</button></div>`;
}
function depthSelect(id, value) {
  return `<select id="${id}">${["none", "mention", "short", "full"].map((x) => `<option value="${x}" ${x === value ? "selected" : ""}>${t("md_r_d_" + x)}</option>`).join("")}</select>`;
}
// [4, 5, 6, 9] -> "P4-P6, P9" (tools/multi.py compact)
function compactIds(ids) {
  const out = []; let run = [];
  const flush = () => run.length && out.push(run.length === 1 ? `P${run[0]}` : `P${run[0]}-P${run[run.length - 1]}`);
  [...ids].sort((a, b) => a - b).forEach((i) => { if (run.length && i === run[run.length - 1] + 1) run.push(i); else { flush(); run = [i]; } });
  flush();
  return out.join(", ");
}
// File roles, after the ideas check: how each supporting file relates to the leading ones (links.json), the contradictions
// and the places cited differently, and the depth for the unrelated parts (changeable until the script is saved)
function rolesReport(d, dis) {
  const R = d.lesson.links;
  if (!R) return "";
  const docs = R.docs.map((x) => `<li dir="auto"><strong>${esc(x.id)} · ${esc(x.name)}</strong>: ${t("md_r_counts", x.USED.length, x.CONTRA.length, x["CITED-DIFFERENTLY"].length, x.PARTLY.length, x.UNRELATED.length)}
      ${x.UNRELATED.length ? `<br><span class="muted">${t("md_r_unrel")} ${compactIds(x.UNRELATED)}</span>` : ""}</li>`).join("");
  const notes = R.notes.map((n) => `<li dir="auto"><strong>${t(n.verdict === "CONTRA" ? "md_r_v_CONTRA" : "md_r_v_CITED")}</strong>: ${esc(n.doc)}-P${n.p} → ${esc(n.to.join(", "))}${n.quote ? ` <span class="muted">“${esc(n.quote)}”</span>` : ""}</li>`).join("");
  const anyUnrel = R.docs.some((x) => x.UNRELATED.length);
  return `<div class="ideabox"><p><strong>${t("md_r_report")}</strong></p><ul class="doclist small">${docs}</ul>
    ${notes ? `<ul class="doclist small">${notes}</ul>` : ""}
    ${!anyUnrel ? `<p class="small muted">${t("md_r_all_related")}</p>` : d.has_dialogue ? "" : `<div class="row small">${t("md_r_depth_now")} ${depthSelect("depthnow", R.depth)}
      <button id="depthapply" type="button" class="ghost" ${dis}>${t("md_r_apply")}</button></div>`}</div>`;
}
// Lesson prep, the ideas: each ideas prompt with Copy and Save as a file, a box for its answer; the check's findings.
// One box at a time: the first prompt not answered yet; the answered ones are a line each, the later ones a "Next" line.
// With file roles the leading file's prompt comes first, then each source's (made once the leading ideas are checked).
function lessonIdeas(d, name, W, dis) {
  const L = d.lesson, c = L.check, ok = !!(L.ideas_done && c && !c.errors), n = L.prompts.length;
  const roles = (L.roles || []).includes("leading");
  const doc = (id) => (L.docs.find((x) => x.id === id) || {}).name || "";
  const leadNames = L.docs.filter((x, i) => (L.roles || [])[i] === "leading").map((x) => `${x.id} · ${x.name}`).join(", ");
  const label = (p) => !roles ? (p.doc ? `${p.doc} · ${doc(p.doc)}` : t("md_l_all_docs"))
    : p.source ? `${t("md_l_src_prompt")}: ${p.doc} · ${doc(p.doc)}` : `${t("md_l_lead_prompt")}: ${p.doc ? `${p.doc} · ${doc(p.doc)}` : leadNames}`;
  const cur = L.prompts.findIndex((p) => !p.saved);
  const fixing = c && c.errors, showAll = fixing || S.open[name + ":ideas"];
  const showBoxes = !ok || S.open[name + ":ideas"];
  const line = (p, i) => `<div class="row small" dir="auto">${p.saved ? `<span class="pill done">✓ ${t("md_l_saved")}</span>` : `<span class="muted">${t("md_l_next")}</span>`}
      <span class="${p.saved ? "" : "muted"}">${t("md_l_prompt_n", i + 1, n)} · ${esc(label(p))}</span></div>`;
  const waiting = roles && !L.ideas_done && cur < 0 && !(c && c.errors) && !L.prompts.some((p) => p.source)
    ? `<div class="row small muted">${t("md_l_next")} ${t("md_l_src_prompt")} · ${t("md_l_after_lead")}</div>` : "";
  const box = (p, i) => (!showAll && i !== cur) ? line(p, i) : `<div class="ideabox"><div class="row"><strong>${t("md_l_prompt_n", i + 1, n)}</strong>
      <span class="small" dir="auto"><strong>${esc(label(p))}</strong></span>${p.saved ? `<span class="pill done">${t("md_l_saved")}</span>` : ""}</div>
    ${p.source ? `<p class="small muted" dir="auto">${p.focus && p.focus.length ? t("md_l_focus", p.focus.join(", ")) : t("md_l_focus_none")}</p>` : ""}
    ${fixing && n > 1 && (p.errors || p.warnings) ? `<div class="copyrow"><button class="big" type="button" data-ifix="${esc(p.answer)}">⧉ ${t("md_l_fix_this", p.errors + p.warnings)}</button><span class="small muted">${t("md_l_fix_how_this")}</span></div>` : ""}
    <div class="copyrow">${p.saved ? "" : autoBtn("", dis, `data-iauto="${esc(p.answer)}"`)}<button class="${p.saved ? "" : "big"}" type="button" data-icopy="${esc(p.file)}" ${p.chars > NO_PASTE ? `disabled title="${t("no_paste_btn")}"` : ""}>⧉ ${t("copy_big")}</button>
      <a class="fakebtn" href="/api/work/${W}/ideas_prompt.txt?file=${encodeURIComponent(p.file)}&t=${TOKEN}" download>⇩ ${t("save_prompt")}</a></div>
    ${p.chars > LONG_PROMPT ? `<p class="note">${t(p.chars > NO_PASTE ? "no_paste" : "long_prompt", p.chars.toLocaleString(LOCALE[LANG]))}</p>` : ""}
    ${showBoxes ? `<textarea class="script" rows="5" dir="auto" data-ians="${esc(p.answer)}" placeholder="${t("md_l_paste")}"></textarea>
      <div class="row" style="margin-top:6px"><button class="primary" type="button" data-isave="${esc(p.answer)}" ${dis}>${t("md_l_save")}</button></div>` : ""}</div>`;
  return `<p class="small">${t(roles ? "md_l_roles_intro" : "md_l_ideas_intro")}</p><p class="small"><strong>${t("md_l_new_chat")}</strong></p>
    ${n ? L.prompts.map(box).join("") + waiting : `<p class="small muted">${t("md_l_none")}</p>`}
    ${!c && L.prompts.every((p) => p.saved) ? `<div class="row"><button id="ideascheck" type="button" ${dis}>${t("md_l_check")}</button></div>` : ""}
    ${c && c.errors ? `<p class="headline">${t("md_l_found", c.errors + c.warnings)}</p>${findingsHtml(c)}
      ${n > 1 ? `<p class="small muted">${t("md_l_fix_each")}</p>` : `<div class="copyrow"><button class="big" id="ideasfix" type="button">⧉ ${t("md_l_fix_copy")}</button><span class="small muted">${t("md_l_fix_how")}</span></div>`}` : ""}
    ${ok ? `<p class="good">✓ ${t("md_l_ok")}</p>${c.warnings ? findingsHtml(c) : ""}${rolesReport(d, dis)}
      ${d.has_prompt ? "" : `<button id="ideascheck" type="button" ${dis}>${t("md_l_check")}</button>`}
      ${showBoxes ? "" : `<button class="linkish small" id="newideas" type="button">${t("md_l_newideas")}</button>`}` : ""}`;
}
function wireLesson(d, name, W) {
  const on = (id, fn) => { const el = $("#" + id); if (el) el.onclick = fn; };
  on("reread", () => { S.open[name + ":reread"] = true; render(); });
  on("lessonread", () => {
    const names = [...document.querySelectorAll(".docname")].map((x) => x.value.trim());
    const langs = Object.fromEntries([...document.querySelectorAll(".doclang")].map((x) => [x.dataset.f, x.value]));
    S.open[name + ":reread"] = false;
    run(`/api/work/${W}/lesson_read`, { names, langs, course: $("#lcourse").value.trim(), lesson: $("#llesson").value.trim() }, null, { step: 1 });
  });
  on("rolechange", () => { S.open[name + ":roles"] = true; render(); });
  on("lessonroles", () => {
    const roles = [...document.querySelectorAll(".docrole")].map((x) => x.value);
    const lead = roles.includes("leading") ? { lead_kind: $("#leadkind").value, depth: $("#leaddepth").value } : {};
    S.open[name + ":roles"] = false;
    run(`/api/work/${W}/lesson_roles`, { roles, ...lead }, null, { step: 6 });
  });
  // the roles: the kind and depth show once a file is Leading; a kind sets its default depth until the depth is picked
  document.querySelectorAll(".docrole").forEach((x) => (x.onchange = () => {
    $("#rolebox").hidden = ![...document.querySelectorAll(".docrole")].some((y) => y.value === "leading");
  }));
  const lk = $("#leadkind"), ld = $("#leaddepth");
  if (ld) ld.onchange = () => { ld.dataset.picked = "1"; };
  if (lk) lk.onchange = () => { if (!ld.dataset.picked) ld.value = DEPTH_OF(lk.value); };
  on("depthapply", () => run(`/api/work/${W}/lesson_depth`, { depth: $("#depthnow").value }, null, { step: 5 }));
  on("ideascheck", () => run(`/api/work/${W}/ideas_check`, {}, null, { step: 5 }));
  on("newideas", () => { S.open[name + ":ideas"] = true; render(); });
  on("ideasfix", async () => {
    try { const p = await api(`/api/work/${W}/improve?stage=ideas`); if (await copyText(p.text)) toast(t("copied")); } catch (e) { fail(e); }
  });
  document.querySelectorAll("[data-ifix]").forEach((b) => (b.onclick = async () => {   // one fix request per chat (run, 2026-12-24)
    try { const p = await api(`/api/work/${W}/improve?stage=ideas&answer=${encodeURIComponent(b.dataset.ifix)}`); if (await copyText(p.text)) toast(t("copied")); }
    catch (e) { fail(e); }
  }));
  document.querySelectorAll("[data-iauto]").forEach((b) => (b.onclick = () =>   // this prompt, then any other without an answer
    run(`/api/work/${W}/auto`, { what: "ideas", answer: b.dataset.iauto, all: true }, null, { step: 5 })));
  document.querySelectorAll("[data-icopy]").forEach((b) => (b.onclick = async () => {
    try { const p = await api(`/api/work/${W}/ideas_prompt?file=${encodeURIComponent(b.dataset.icopy)}`); if (await copyText(p.text)) toast(t("copied")); }
    catch (e) { fail(e); }
  }));
  document.querySelectorAll("[data-isave]").forEach((b) => (b.onclick = async () => {
    const answer = b.dataset.isave, text = document.querySelector(`[data-ians="${answer}"]`).value;
    if (!text.trim()) return toast(t("empty_answer"), true);
    try {
      const s = await api(`/api/work/${W}/ideas_save`, { answer, text });
      S.open[name + ":ideas"] = false;
      if (s.id) follow(s, null, { step: 5 }); else { toast(t("md_l_saved_next")); render(); }
    } catch (e) { if (e.data && MODE_ERRORS[e.data.error]) toast(t(MODE_ERRORS[e.data.error]), true); else fail(e); }
  }));
}

// ------------------------------------------------------------------ 1b. Read the text (design-ui.md section 1, tbd.md M1)
// The page as the OCR saw it beside the text it read, the doubtful words marked, and a "wrong -> right" table. The server reads
// only what the tools already wrote; saving writes fixes.tsv and runs only the steps after OCR (no new OCR, no retyping).
const RV = { work: null, page: 0, rows: null, zoom: false };
const bare = (s) => String(s).replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
function flagText(f) {
  const F = t("rv_flags"), m = f.match(/^(\d+%) unknown words/);
  if (m) return F.unknown(m[1]);
  return f.startsWith("fragment") ? F.fragment : f.startsWith("does not end") ? F.cut : f.startsWith("starts mid") ? F.mid
    : f.startsWith("junk") ? F.junk : f;
}
async function renderReview(v, name) {
  const W = encodeURIComponent(name);
  if (RV.work !== name) Object.assign(RV, { work: name, page: 0, rows: null, zoom: false });
  let d; try { d = await api(`/api/work/${W}/review`); } catch (e) { toast(t("rv_noreview"), true); S.route = "work"; return render(); }
  if (!RV.rows) RV.rows = d.fixes.map((r) => ({ ...r }));
  const pages = d.pages, busy = !!JOB.id, locked = d.locked;
  RV.page = Math.max(0, Math.min(RV.page, pages.length - 1));
  const pg = pages[RV.page] || { n: 0, text: "", doubts: [], flagged: [] };
  const arrow = RTL.has(LANG) ? "←" : "→";
  const fixedBy = new Map(RV.rows.filter((r) => r.wrong && r.right).map((r) => [r.wrong, r.right]));
  const doubt = new Set(pg.doubts.map((x) => x.word));
  const isDoubt = (tok) => doubt.has(tok) || doubt.has(bare(tok)) || (d.kind === "hebrew" && [...doubt].some((x) => tok.includes(x)));
  const textHtml = pg.text.split(/(\s+)/).map((tok) => {
    if (!tok || /^\s+$/.test(tok)) return esc(tok);
    const fix = fixedBy.get(bare(tok)) ?? fixedBy.get(tok);
    const cls = fix !== undefined ? " fixed" : isDoubt(tok) ? " doubt" : "";
    return `<span class="w${cls}"${fix !== undefined ? ` title="${esc(arrow + " " + fix)}"` : ""}>${esc(tok)}</span>`;
  }).join("");
  // what is left to check on a page: the doubtful words with no correction yet, and the flagged paragraphs
  const left = (p) => p.doubts.filter((x) => !fixedBy.has(bare(x.word)) && !fixedBy.has(x.word)).length + p.flagged.length;
  const label = (p) => t("rv_page_opt", p.n, left(p));
  const status = (r) => r.found === undefined || r.found === null ? "" : r.found
    ? `<span class="found">✓ ${d.kind === "hebrew" ? t("rv_found_n", r.found) : t("rv_found")}</span>` : `<span class="notfound">⚠ ${t("rv_not_found")}</span>`;
  const lockedAttr = locked ? "disabled" : "";
  v.innerHTML = `<div class="row"><h1>${t("rv_title")}</h1><span class="spacer"></span>
      <button data-go="work" data-work="${esc(name)}" type="button">${RTL.has(LANG) ? "→" : "←"} ${t("rv_back")}</button></div>
    <p class="small muted">${t("rv_sub")}${d.kind === "hebrew" ? " " + t("rv_sub_he") : ""}</p>
    ${locked ? `<p class="note">${t("rv_locked")}</p>` : ""}
    ${runningHere(1) ? liveBox() : ""}${failedHere(1) ? problemBox() : ""}
    <div class="row rvnav"><button id="rvprev" type="button" ${RV.page > 0 ? "" : "disabled"}>${t("rv_prev")}</button>
      <select id="rvpage">${pages.map((p, i) => `<option value="${i}" ${i === RV.page ? "selected" : ""}>${esc(label(p))}</option>`).join("")}</select>
      <button id="rvnext" type="button" ${RV.page < pages.length - 1 ? "" : "disabled"}>${t("rv_next")}</button>
      ${pg.printed ? `<span class="small muted">${t("rv_printed", pg.printed)}</span>` : ""}</div>
    <div class="rvgrid">
      <div><div class="rvimg ${RV.zoom ? "zoom" : ""}" title="${t("rv_zoom")}"><img id="rvimg" alt="" src="/api/work/${W}/page/${pg.n}.png?t=${TOKEN}"></div>
        <p class="small muted" id="rvnopic" hidden>${t("rv_no_pic")}</p></div>
      <div><div class="rvtext" id="rvtext" dir="${d.dir}">${textHtml || "…"}</div>
        <p class="small muted">${locked ? "" : t("rv_click_hint")}</p></div>
    </div>
    <div class="panel"><div class="small"><strong>${t("rv_doubts")}</strong></div>
      <div class="chips" dir="${d.dir}">${pg.doubts.length ? pg.doubts.map((x) => `<button type="button" class="chip" data-word="${esc(x.word)}" ${lockedAttr}>${esc(x.word)}${x.conf != null ? ` <span class="muted">${x.conf}%</span>` : ""}</button>`).join("")
        : `<span class="small muted">${t("rv_no_doubts")}</span>`}</div>
      ${pg.flagged.length ? `<div class="small" style="margin-top:10px"><strong>${t("rv_flagged")}</strong></div>
        <ul class="flagged">${pg.flagged.map((f) => `<li><span class="muted">P${esc(f.id)}:</span> ${esc(f.flags.map(flagText).join("; "))}
          <div class="small muted" dir="${d.dir}">${esc(f.text)}</div></li>`).join("")}</ul>` : ""}
      ${d.auto.length ? `<details class="small"><summary>${t("rv_auto", d.auto.length)}</summary><div class="muted">${t("rv_auto_sub")}</div>
        <ul dir="${d.dir}">${d.auto.map((x) => `<li>${esc(x.where)}: ${esc(x.wrong)} → ${esc(x.right)}</li>`).join("")}</ul></details>` : ""}
      ${d.notes.length ? `<details class="small"><summary>${t("rv_notes", d.notes.length)}</summary>
        <pre class="preview">${esc(d.notes.join("\n"))}</pre></details>` : ""}</div>
    <section class="panel"><h2>${t("rv_fixes")}</h2>
      <table class="fixes"><thead><tr><th>${t("rv_wrong")}</th><th></th><th>${t("rv_right")}</th><th></th><th></th></tr></thead><tbody>
      ${RV.rows.map((r, i) => `<tr><td><input data-i="${i}" data-k="wrong" dir="${d.dir}" value="${esc(r.wrong)}" ${lockedAttr}></td>
        <td class="arrow">${arrow}</td><td><input data-i="${i}" data-k="right" dir="${d.dir}" value="${esc(r.right)}" placeholder="${t("rv_right_ph")}" ${lockedAttr}></td>
        <td class="small">${status(r)}</td><td>${locked ? "" : `<button type="button" class="ghost small" data-rm="${i}" title="${t("rv_remove")}">✕</button>`}</td></tr>`).join("")}
      </tbody></table>
      ${locked ? "" : `<div class="row" style="margin-top:8px"><button id="rvadd" type="button" class="ghost">＋ ${t("rv_add")}</button>
        <button id="rvsel" type="button" class="ghost">＋ ${t("rv_add_sel")}</button><span class="small muted">${t("rv_skip_note")}</span></div>
      <div class="row" style="margin-top:12px"><button class="primary" id="rvsave" type="button" ${busy ? "disabled" : ""}>${t("rv_save")}</button>
        <span class="small muted">${t("rv_save_note")}</span></div>`}</section>`;
  wireProblem();
  const on = (id, fn) => { const el = $("#" + id); if (el) el.onclick = fn; };
  const go = (i) => { RV.page = i; render(); };
  on("rvprev", () => go(RV.page - 1));
  on("rvnext", () => go(RV.page + 1));
  $("#rvpage").onchange = (e) => go(+e.target.value);
  const img = $("#rvimg");
  img.onerror = () => { img.parentElement.hidden = true; $("#rvnopic").hidden = false; };
  img.parentElement.onclick = () => { RV.zoom = !RV.zoom; img.parentElement.classList.toggle("zoom", RV.zoom); };
  const focusRow = (i) => { const el = document.querySelector(`input[data-i="${i}"][data-k="right"]`); if (el) { el.focus(); el.select(); } };
  // an English scan: the tidying's own suggestion, only for a word the OCR doubts (a name it doesn't know stays empty), in its case
  const suggest = (word) => {
    const s = pg.doubts.some((x) => bare(x.word) === word) && (d.suggest[word.toLowerCase()] || [])[0];
    return !s ? "" : word[0] === word[0].toUpperCase() && word[0] !== word[0].toLowerCase() ? s[0].toUpperCase() + s.slice(1) : s;
  };
  const addRow = (wrong) => {
    wrong = wrong.replace(/\s+/g, " ").trim();
    if (locked || !wrong) return;
    let i = RV.rows.findIndex((r) => r.wrong === wrong);
    if (i < 0) { RV.rows.push({ wrong, right: suggest(wrong) }); i = RV.rows.length - 1; render().then(() => focusRow(i)); }
    else focusRow(i);
  };
  $("#rvtext").onclick = (e) => { const w = e.target.closest(".w"); if (w && !String(getSelection()).trim()) addRow(bare(w.textContent) || w.textContent); };
  document.querySelectorAll(".chip[data-word]").forEach((b) => (b.onclick = () => addRow(bare(b.dataset.word) || b.dataset.word)));
  const sel = $("#rvsel");
  if (sel) {   // the punctuation at the selection's ends stays in the text, as for a clicked word
    sel.onmousedown = (e) => e.preventDefault();
    sel.onclick = () => { const x = String(getSelection()).replace(/\s+/g, " ").trim(); addRow(bare(x) || x); };
  }
  on("rvadd", () => { RV.rows.push({ wrong: "", right: "" }); render().then(() => { const el = document.querySelector(`input[data-i="${RV.rows.length - 1}"][data-k="wrong"]`); if (el) el.focus(); }); });
  document.querySelectorAll("table.fixes input").forEach((el) => (el.oninput = () => {
    const r = RV.rows[+el.dataset.i]; r[el.dataset.k] = el.value; delete r.found;
  }));
  document.querySelectorAll("[data-rm]").forEach((b) => (b.onclick = () => { RV.rows.splice(+b.dataset.rm, 1); render(); }));
  on("rvsave", async () => {
    const done = (ok) => { if (ok) { RV.rows = null; toast(t("rv_saved")); } };
    try { follow(await api(`/api/work/${W}/fixes`, { fixes: RV.rows }), done, { step: 1, work: name }); }
    catch (e) { const k = { locked: "rv_locked", noocr: "rv_noocr", noreview: "rv_noreview" }[e.data && e.data.error]; if (k) toast(t(k), true); else fail(e); }
  });
}

// ------------------------------------------------------------------ the player: speed, carry on where you stopped, "listened"
const SPEEDS = [1, 1.25, 1.5, 1.75];
const store_ = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
const clockOf = (s) => { s = Math.floor(s); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${x}` : `${m}:${x}`; };
// chapters: the sections' starts (render_gemini.py's OUT.sections.json; also written into the MP3 as ID3 chapters, tbd.md S1)
function playerHtml(src, key, chapters = []) {
  const sp = +(store_.get("podcaster-speed") || 1);
  const list = chapters.length > 1 ? `<details class="chapters" data-ch="${esc(key)}" ${S.open["ch:" + key] ? "open" : ""}>
      <summary class="small">${t("jump_to", chapters.length)}</summary><ol>${chapters.map((c) => `<li><button type="button" class="linkish"
        data-at="${+c.start}" ${c.estimated ? `title="${t("jump_est")}"` : ""}><bdi dir="ltr" class="ctime">${c.estimated ? "~" : ""}${clockOf(c.start)}</bdi>
        <bdi dir="auto">${esc(c.title)}</bdi></button></li>`).join("")}</ol></details>` : "";
  return `<div class="player" data-key="${esc(key)}"><audio controls preload="metadata" src="${src}"></audio>
    <div class="speeds">${SPEEDS.map((s) => `<button type="button" data-speed="${s}" class="${s === sp ? "on" : ""}">${s}×</button>`).join("")}</div>${list}</div>`;
}
function wirePlayers(onListened) {
  document.querySelectorAll(".player").forEach((p) => {
    const a = p.querySelector("audio"), key = "podcaster-pos:" + p.dataset.key;
    const setRate = (s) => { a.playbackRate = s; a.defaultPlaybackRate = s;
      p.querySelectorAll("[data-speed]").forEach((b) => b.classList.toggle("on", +b.dataset.speed === s)); };
    setRate(+(store_.get("podcaster-speed") || 1));
    p.querySelectorAll("[data-speed]").forEach((b) => (b.onclick = () => { setRate(+b.dataset.speed); store_.set("podcaster-speed", b.dataset.speed); }));
    a.addEventListener("loadedmetadata", () => { const pos = +(store_.get(key) || 0); if (pos > 5 && pos < a.duration - 10) a.currentTime = pos; }, { once: true });
    const ch = p.querySelector("details.chapters");
    if (ch) ch.ontoggle = () => { S.open["ch:" + p.dataset.key] = ch.open; };
    p.querySelectorAll("[data-at]").forEach((b) => (b.onclick = () => {
      const go = () => { a.currentTime = +b.dataset.at; a.play().catch(() => null); };
      if (a.readyState >= 1) go(); else { a.addEventListener("loadedmetadata", go, { once: true }); a.load(); }
    }));
    let last = 0;
    a.addEventListener("timeupdate", () => {
      if (Math.abs(a.currentTime - last) > 5) { last = a.currentTime; store_.set(key, String(Math.floor(a.currentTime))); }
      if (a.duration && a.currentTime / a.duration > 0.95 && !p.dataset.done) { p.dataset.done = "1"; if (onListened) onListened(); }
    });
  });
}

// ------------------------------------------------------------------ voices: samples made once, two hosts
function voicePanel() {
  const all = (S.voices && S.voices.voices) || [], more = S.open["voices:more"];
  const list = more ? all : all.slice(0, (S.voices && S.voices.featured) || 8);
  const s = S.settings;
  return `<div class="voices">${list.map((v) => `<div class="voice"><span class="vname"><strong>${esc(v.name)}</strong> <span class="muted small">${esc(v.style)}</span></span>
      <button type="button" class="ghost small" data-sample="${esc(v.name)}">${v.sample ? t("play_sample") : t("make_sample")}</button>
      <label class="small"><input type="radio" name="va" value="${esc(v.name)}" ${s.voice_a === v.name ? "checked" : ""}> ${t("host_a")}</label>
      <label class="small"><input type="radio" name="vb" value="${esc(v.name)}" ${s.voice_b === v.name ? "checked" : ""}> ${t("host_b")}</label></div>`).join("")}</div>
    <button type="button" class="linkish small" id="morevoices">${more ? t("fewer_voices") : t("more_voices")}</button>`;
}
function wireVoices(after) {
  const m = $("#morevoices"); if (m) m.onclick = () => { S.open["voices:more"] = !S.open["voices:more"]; after(); };
  document.querySelectorAll("[data-sample]").forEach((b) => (b.onclick = async () => {
    const name = b.dataset.sample, v = S.voices.voices.find((x) => x.name === name);
    if (!v.sample) {
      b.disabled = true; b.textContent = t("sample_making");
      try { await api("/api/voices/sample", { voice: name }); v.sample = true; }
      catch (e) { b.disabled = false; b.textContent = t("make_sample"); return e.data && e.data.error === "nokey" ? toast(t("nokey"), true) : fail(e); }
      b.disabled = false; b.textContent = t("play_sample");
    }
    new Audio(`/api/voicefile/${encodeURIComponent(name)}?t=${TOKEN}`).play().catch(() => null);
  }));
  document.querySelectorAll("input[name=va], input[name=vb]").forEach((r) => (r.onchange = async () => {
    const key = r.name === "va" ? "voice_a" : "voice_b", other = r.name === "va" ? S.settings.voice_b : S.settings.voice_a;
    if (r.value === other) { toast(t("voices_differ"), true); return after(); }
    S.settings = await api("/api/settings", { [key]: r.value });
  }));
}

// ------------------------------------------------------------------ stars, halves allowed
const STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><defs><linearGradient id="hg"><stop offset="50%" stop-color="currentColor"/>' +
  '<stop offset="50%" stop-color="transparent"/></linearGradient></defs><path d="M12 2.6l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.5 6.1 20.6l1.2-6.5L2.5 9.5l6.6-.9z"/></svg>';
function starsHtml(value, interactive) {
  return `<span class="stars ${interactive ? "pick" : ""}" role="${interactive ? "radiogroup" : "img"}" aria-label="${value || 0} / 5">${[1, 2, 3, 4, 5].map((n) => {
    const fill = value >= n ? "full" : value >= n - 0.5 ? "half" : "empty";
    return `<span class="star ${fill}" data-n="${n}">${STAR}${interactive ? `<button type="button" class="h1" data-v="${n - 0.5}" aria-label="${n - 0.5}"></button>
      <button type="button" class="h2" data-v="${n}" aria-label="${n}"></button>` : ""}</span>`; }).join("")}</span>`;
}
function paintStars(box, v) {
  box.querySelectorAll(".star").forEach((s) => { const n = +s.dataset.n; s.className = "star " + (v >= n ? "full" : v >= n - 0.5 ? "half" : "empty"); });
}

function organiseLine(d, name) {
  const semOn = !!S.sems;
  if (!S.open[name + ":org"]) return `<div class="orgline small muted"><span dir="auto">📁 ${semOn ? esc(semName(semById(d.semester))) + " · " : ""}${esc(d.course || t("no_course"))}${d.tags && d.tags.length ? " · " + esc(d.tags.join(", ")) : ""}</span>
    <button type="button" class="linkish small" id="orgedit">${t("organise")}</button></div>`;
  const sem = semOn ? semById(d.semester) : null;
  const courses = sem ? sem.courses : [...new Set(S.works.map((w) => w.course).filter(Boolean))];
  return `<div class="row orgline">${semOn ? `<select id="orgsem" title="${t("semester")}">${S.sems.semesters.map((s) => `<option value="${esc(s.id)}" ${s.id === d.semester ? "selected" : ""}>${esc(semName(s))}</option>`).join("")}</select>` : ""}
    <input id="orgcourse" list="courselist" dir="auto" placeholder="${t("course")}" value="${esc(d.course || "")}">
    <datalist id="courselist">${courses.map((c) => `<option value="${esc(c)}">`).join("")}</datalist>
    <input id="orgtags" dir="auto" placeholder="${t("tags")}" value="${esc((d.tags || []).join(", "))}">
    <button type="button" class="primary" id="orgsave">${t("save")}</button><button type="button" class="ghost" id="orgcancel">${t("cancel")}</button></div>`;
}
function wireOrganise(W, name) {
  const on = (id, fn) => { const el = $("#" + id); if (el) el.onclick = fn; };
  on("orgedit", () => { S.open[name + ":org"] = true; render(); });
  on("orgcancel", () => { S.open[name + ":org"] = false; render(); });
  const os = $("#orgsem");
  if (os) os.onchange = () => {   // the courses offered follow the semester picked
    const sem = semById(os.value);
    $("#courselist").innerHTML = (sem ? sem.courses : []).map((c) => `<option value="${esc(c)}">`).join("");
  };
  on("orgsave", async () => { try { await api(`/api/work/${W}/organise`, { course: $("#orgcourse").value, tags: $("#orgtags").value,
      ...(os ? { semester: os.value } : {}) });
    S.open[name + ":org"] = false; await refresh(); render(); } catch (e) { fail(e); } });
}
const untilText = (ts) => new Date(ts * 1000).toLocaleString(LOCALE[LANG], { weekday: "short", hour: "2-digit", minute: "2-digit" });

// ------------------------------------------------------------------ quick mode: only what needs the user
// The page works out where the podcast stands and starts the next step that needs no one: reading (all pages, repairs on,
// the language detected; a file read before is reused), the prompt, the script check, the audio (no listening check).
// It stops for the AI chat, for must-fix items, for a missing key, and on any failure (the problem panel, no retry loop).
async function renderQuick(v, d, name) {
  const W = encodeURIComponent(name), mine = JOB.id && JOB.work === name, check = d.check;
  // the server starts every step that needs no one (App.advance); the page only shows where things stand
  let stage = 0, body = "";
  if (!d.has_text) {
    stage = 0; body = `<p>${t("q_reading")}</p>`;

  } else if (!d.has_dialogue) {
    stage = 1;
    if (d.has_prompt) body = `${d.review ? `<p class="small"><button class="linkish" type="button" data-go="review" data-work="${esc(name)}">${t("rv_open", d.review.doubts + d.review.flagged)}</button>
        <span class="muted">${t("rv_open_sub")}</span></p>` : ""}<p>${t("q_turn")}</p>
      <div class="copyrow">${autoBtn("qauto", JOB.id ? "disabled" : "")}${promptButtons(d, W, "qcopy")}</div>${longNote(d)}
      <p class="small"><strong>${t("new_chat")}</strong></p>
      <div class="chatlinks small">${t("chats")} <a href="https://claude.ai/new" target="_blank" rel="noopener">Claude</a>
        <a href="https://chatgpt.com/" target="_blank" rel="noopener">ChatGPT</a><a href="https://gemini.google.com/app" target="_blank" rel="noopener">Gemini</a></div>
      <textarea id="qanswer" class="script" rows="7" dir="${scriptDir()}" placeholder="${t("paste_answer")}"></textarea>
      <div class="row" style="margin-top:8px"><button class="primary big" id="qsave" type="button" ${JOB.id ? "disabled" : ""}>${t("save_answer")}</button></div>`;
  } else if (!check) {
    stage = 2; body = `<p>${t("q_checking")}</p>`;
  } else if (check.errors > 0 && !d.anyway) {
    stage = 2; body = `<p>${t("q_fix", check.errors)}</p>${findingsHtml(check)}${loopNotes(d)}<p class="note">${t("imp_same_chat")}</p>
      <div class="copyrow">${autoBtn("qautofix", JOB.id ? "disabled" : "")}<button class="big" id="qfix" type="button">⧉ ${t("imp_copy")}</button></div>
      <textarea id="qanswer" class="script" rows="7" dir="${scriptDir()}" placeholder="${t("imp_paste")}"></textarea>
      <div class="row" style="margin-top:8px"><button class="primary big" id="qsave" type="button" ${JOB.id ? "disabled" : ""}>${t("imp_save")}</button></div>`;
  } else if (check.short && !d.anyway) {
    stage = 2; body = `<p class="note">${t("q_short", check.short.minutes, check.short.min)}</p><p class="small muted">${t("imp_same_chat")}</p>
      <div class="row"><button class="primary big" id="qanyway" type="button" ${JOB.id ? "disabled" : ""}>${t("q_short_ok")}</button>
        <button id="qfix" type="button">⧉ ${t("q_short_more")}</button></div>
      <textarea id="qanswer" class="script" rows="5" dir="${scriptDir()}" placeholder="${t("imp_paste")}"></textarea>
      <div class="row" style="margin-top:8px"><button id="qsave" type="button" ${JOB.id ? "disabled" : ""}>${t("imp_save")}</button></div>`;
  } else {
    stage = 3;
    const est = d.estimate || { minutes: 0, requests: 0 };
    if (!S.keys.length) body = `<p><strong>${t("q_key")}</strong></p>${keyPanel(false)}`;
    else if (termsUnset(d)) body = termsBox(d);
    else if (d.quota_until) body = d.part ? partHtml(d, W, name) : `<p class="note">${t("quota_wait", untilText(d.quota_until))}</p>`;
    else {
      const p = d.audio_plan;
      body = `${d.audio_resumed && d.audio_running ? `<p class="note">${t("resumed")}</p>` : ""}<p>${t("q_audio", Math.max(1, Math.round(est.minutes)), est.requests)}</p>
        ${planHtml(d)}${p && !p.fits ? `<p class="small muted">${t("fit_sub")}</p>` : ""}${partHtml(d, W, name)}`;
      madeDialog(name, canFit(p) ? p.part_eta / 60 : p && p.eta ? p.eta / 60 : est.minutes);
    }
  }
  const strip = `<ol class="dots quick">${t("q_steps").map((x, i) => `<li class="${i === stage ? "now" : i < stage ? "done" : ""}">${x}</li>`).join("")}</ol>`;
  const failedStep = S.failed && S.failed.work === name;
  v.innerHTML = `<div class="row"><h1 dir="auto">${esc(d.title || name)}</h1><span class="spacer"></span>
      <button data-go="home" type="button">${RTL.has(LANG) ? "→" : "←"} ${t("nav_home")}</button></div>
    <div class="quickcard"><div class="quickname">${t("q_name")}</div>${strip}
      ${mine ? liveBox() : ""}${failedStep ? problemBox() : ""}
      ${d.quick_failed && !mine ? `<p class="small warn">${t("q_failed")} <button type="button" id="qretry">${t("q_retry")}</button></p>` : ""}${body}</div>
    <div class="row"><button class="linkish small" id="tosteps" type="button">${t("show_steps")}</button></div>`;
  wireProblem(); wireLoop(W); wireTerms(d);
  if (!S.keys.length && stage === 3) wireKeyPanel(async () => { await api(`/api/work/${W}/retry`, {}).catch(() => null); render(); });
  const on = (id, fn) => { const el = $("#" + id); if (el) el.onclick = fn; };
  on("qauto", () => run(`/api/work/${W}/auto`, { what: "script" }, null, { step: 3 }));
  on("qautofix", () => run(`/api/work/${W}/auto`, { what: "improve" }, null, { step: 3 }));
  on("qcopy", async () => { try { const p = await api(`/api/work/${W}/prompt`); if (await copyText(p.text)) toast(t("copied")); } catch (e) { fail(e); } });
  on("qfix", async () => { try { const p = await api(`/api/work/${W}/improve`); if (await copyText(p.text)) toast(t("copied")); } catch (e) { fail(e); } });
  on("qsave", () => { const text = $("#qanswer").value; if (!text.trim()) return toast(t("empty_answer"), true); run(`/api/work/${W}/save`, { text }, null, { step: 3 }); });
  on("qanyway", () => api(`/api/work/${W}/anyway`, {}).then(() => setTimeout(render, 400)).catch(fail));
  on("qretry", () => { S.failed = null; api(`/api/work/${W}/retry`, {}).then(() => setTimeout(render, 400)).catch(fail); });
  on("tosteps", () => api(`/api/work/${W}/mode`, { mode: "detailed" }).then(render).catch(fail));
  // while a step runs, the page looks again every few seconds (the server goes on by itself, also with the page closed)
  clearTimeout(S.quickTimer);
  if (!mine && stage !== 1 && !(stage === 2 && check && check.errors > 0) && !(stage === 3 && !S.keys.length)) S.quickTimer = setTimeout(() => S.route === "work" && S.work === name && render(), 3000);
}

// ------------------------------------------------------------------ Gemini key: the guided flow (setup and settings)
function keyPanel(inSetup) {
  const v = KEY_VIDEO;
  return `${S.keys.length ? `<ol class="keys">${S.keys.map((k, i) => `<li>${esc(k)} ${keyUse(S.keyUsage[i])} <button class="ghost danger small" data-rm="${i}" type="button">${t("remove")}</button></li>`).join("")}</ol>
    <p class="small muted">${t("key_use_note")}</p>` : inSetup ? "" : `<p class="muted">${t("keys_none")}</p>`}
    <p class="note">${t("key_free")}</p><p class="small muted">${t("gemini_policy")}</p>
    <ol class="guide">${t("key_guide").map((g) => `<li>${g}</li>`).join("")}</ol>
    <div class="row"><a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener" class="fakebtn">${t("key_open")}</a>
      <button id="showvideo" type="button" class="ghost">▶ ${t("key_video")}</button></div>
    <div id="video" hidden><iframe title="Get a Gemini API key" loading="lazy" allow="encrypted-media; picture-in-picture" allowfullscreen
      data-src="https://www.youtube-nocookie.com/embed/${v.id}?start=${v.start}&end=${v.end}&rel=0&modestbranding=1&autoplay=1"></iframe></div>
    <div class="row" style="margin-top:12px"><input id="newkey" dir="ltr" placeholder="${t("key_paste")}" style="flex:1;min-width:260px" autocomplete="off">
      <button class="${S.keys.length ? "" : "primary"}" id="addkey" type="button">${t(S.keys.length ? "key_add_more" : "key_add")}</button></div>
    <p class="small muted">${t("key_second")} ${t("key_privacy")}</p>`;
}
// requests used today per key (counted by the app; Google doesn't report them): red when used up
function keyUse(u) {
  if (!u) return "";
  const pct = Math.min(100, Math.round((100 * u.used) / u.limit));
  if (u.full) return `<span class="keyuse full">${t("key_use_full")}</span>`;
  if (u.used > u.limit) return `<span class="keyuse">${t("key_use_over", u.used, u.limit)}</span>`;
  return `<span class="keyuse ${pct >= 80 ? "high" : ""}">${t("key_use", u.used, u.limit, pct)}</span>`;
}
function wireKeyPanel(after) {
  const sv = $("#showvideo");
  if (sv) sv.onclick = () => { const box = $("#video"), f = box.querySelector("iframe"); if (!f.src) f.src = f.dataset.src; box.hidden = !box.hidden; };
  $("#addkey").onclick = async () => {
    const key = $("#newkey").value.trim(); if (!key) return;
    const m = key.match(/AIza[\w-]{30,}/); const k = m ? m[0] : key;
    const r = await api("/api/keys/test", { key: k }).catch(() => ({ ok: false, why: "offline" }));
    if (!r.ok) return toast(t("key_bad")[r.why] || `${t("key_bad").other}: ${r.why}`, true);
    let added; try { added = await api("/api/keys/add", { key: k }); } catch (e) { return fail(e); }   // full keys never come back to the page
    await refresh(); after(); toast(t(added && added.dup ? "key_dup" : "key_ok"));
  };
  document.querySelectorAll("[data-rm]").forEach((b) => (b.onclick = async () => { await api("/api/keys/remove", { index: +b.dataset.rm }); await refresh(); after(); }));
}

// ------------------------------------------------------------------ output folder (setup and settings)
function folderPanel() {
  const f = S.folders || {}, cur = S.settings.output_dir;
  const choice = cur === f.documents ? "docs" : cur === f.desktop ? "desk" : "other";
  return `<label class="radio"><input type="radio" name="out" value="docs" ${choice === "docs" ? "checked" : ""}> ${t("folder_docs")} <span class="muted small" dir="ltr">${esc(f.documents)}</span></label>
    <label class="radio"><input type="radio" name="out" value="desk" ${choice === "desk" ? "checked" : ""}> ${t("folder_desk")} <span class="muted small" dir="ltr">${esc(f.desktop)}</span></label>
    <label class="radio"><input type="radio" name="out" value="other" ${choice === "other" ? "checked" : ""}> ${t("folder_other")}
      <input id="outdir" dir="ltr" style="flex:1;min-width:240px" value="${choice === "other" ? esc(cur) : ""}"></label>`;
}
async function saveFolder() {
  const f = S.folders || {}, c = document.querySelector("input[name=out]:checked")?.value;
  const path = c === "docs" ? f.documents : c === "desk" ? f.desktop : $("#outdir").value.trim();
  if (path) { S.settings = await api("/api/settings", { output_dir: path }); await refresh(); }
}

// ------------------------------------------------------------------ extra tools (setup and settings)
const mb = (b) => (b >= 2 ** 30 ? (b / 2 ** 30).toFixed(2) + " GB" : Math.round(b / 2 ** 20) + " MB");
function extrasPanel() {
  return `<div class="extras">${S.extras.map((x) => `<label class="extra">
      <input type="checkbox" class="xpick" value="${x.id}" ${x.installed ? "checked disabled" : x.available === false ? "disabled" : ""}>
      <span><strong>${esc(x.name)}</strong><span class="muted small"> · ${mb(x.size)}${x.installed ? " · " + t("su_installed") : x.available === false ? " · " + t("su_unavailable") : ""}</span>
      ${x.licence_url && !x.installed ? `<br><span class="small">${t("su_licence")} <a href="${x.licence_url}" target="_blank" rel="noopener">${esc(x.licence)}</a></span>` :
        `<br><span class="small muted">${esc(x.licence)}</span>`}</span></label>`).join("")}</div>
    <div class="row"><button id="xfind" type="button" class="ghost">${t("su_extras_find")}</button>
      ${S.extras.some((x) => x.available !== false) ? `<button id="xget" type="button" class="primary">${t("su_extras_get")}</button>` : ""}</div>`;
}
function wireExtras(after) {
  $("#xfind").onclick = () => run("/api/extras/find", {}, () => after(), { step: "extras" });
  if ($("#xget")) $("#xget").onclick = async () => {
    const ids = [...document.querySelectorAll(".xpick:checked:not(:disabled)")].map((c) => c.value);
    if (!ids.length) return toast(t("su_extras_none"));
    if (ids.includes("canary") || ids.includes("crisperwhisper")) ids.unshift("audiocpp");
    try { followDownload(await api("/api/extras/install", { ids })); after(); } catch (e) { fail(e); }   // in the background
  };
}

// ------------------------------------------------------------------ the check: its steps, times, and ticks as they pass
function checkPanel(results) {
  const total = S.plan.reduce((a, p) => a + p.seconds, 0);
  return `<ul class="checklist">${S.plan.map((p) => {
      const r = results[p.key];
      return `<li class="${r ? (r.ok ? "ok" : "bad") : ""}"><span class="tick">${r ? (r.ok ? "✓" : "✗") : JOB.id && JOB.step === "check" ? '<span class="spinner"></span>' : "○"}</span>
        <span>${(OS === "mac" && t("checks")[p.key + "_mac"]) || t("checks")[p.key] || p.key}${r && !r.ok ? `<br><span class="small" dir="ltr">${esc(r.detail.slice(0, 200))}</span>` : ""}</span>
        <span class="muted small">${t("seconds", p.seconds)}</span></li>`; }).join("")}</ul>
    <p class="small muted">${t("su_total", total)}</p>`;
}
const parseChecks = (lines) => Object.fromEntries(lines.map((l) => l.match(/^\[(ok|FAIL)\] (\w+): (.*)$/)).filter(Boolean)
  .map((m) => [m[2], { ok: m[1] === "ok", detail: m[3] }]));

// ------------------------------------------------------------------ the public counter (a choice, on by default)
const countBox = () => `<label class="row small count"><input type="checkbox" id="countpods" ${S.settings.count_podcasts ? "checked" : ""}>
  <span>${t("count_label")}<br><span class="muted">${t("count_note")}</span></span></label>`;
function wireCount() {
  const c = $("#countpods"); if (c) c.onchange = async () => { S.settings = await api("/api/settings", { count_podcasts: c.checked }); };
}

// ------------------------------------------------------------------ this PC (processor, memory, graphics), from /api/machine
const gbText = (b) => (b ? `${Math.max(1, Math.round(b / 2 ** 30))} GB` : "?");
function loadMachine() {
  if (S.machine !== undefined) return;
  S.machine = null;
  api("/api/machine").then((m) => { S.machine = m; const box = $("#machine"); if (box) box.outerHTML = machineBox(); })
    .catch(() => (S.machine = undefined));
}
function machineBox() {
  const m = S.machine;
  if (!m) return `<div class="machine small muted" id="machine">${t("machine_wait")}</div>`;
  const gpus = (m.gpus || []).map((g) => `${esc(g.name)} (${gbText(g.vram)})`).join("; ") || t("machine_nogpu");
  return `<div class="machine small" id="machine"><strong>${t("machine_title")}</strong>
    <div><bdi>${t("machine_cpu", esc(m.cpu || "?"), m.cores ?? "?", m.threads ?? "?")}</bdi></div>
    <div>${t("machine_ram", gbText(m.ram))}</div><div><bdi>${t("machine_gpu", gpus)}</bdi></div>
    <div class="muted">${t("machine_note")}</div></div>`;
}

// ------------------------------------------------------------------ "Buy me a coffee" (COFFEE_URL)
const coffeeBox = () => (COFFEE_URL ? `<div class="coffee row"><a class="fakebtn" href="${esc(COFFEE_URL)}" target="_blank" rel="noopener">${t("coffee")}</a>
  <span class="small muted">${t("coffee_sub")}</span></div>` : "");

// ------------------------------------------------------------------ my world (beta, 2026-12-23): tags about the user's life
// Setup's first page and Settings. The server adds them to a podcast's prompt (server.py, world_request): a few everyday
// examples from the user's world, so the podcast feels like theirs.
function worldBox() {
  const tags = S.settings.my_world || [];
  return `<div class="field world"><label>${t("world_title")}</label><span class="small muted">${t("world_sub")}</span>
    <div class="chips">${tags.map((x, i) => `<span class="pill tag" dir="auto">${esc(x)} <button type="button" class="linkish" data-worlddel="${i}" aria-label="×">×</button></span>`).join("")}</div>
    <div class="row"><input id="worldin" dir="auto" maxlength="40" placeholder="${t("world_ph")}"><button type="button" id="worldadd">${t("world_add")}</button></div></div>`;
}
function wireWorld(again) {
  const save = async (tags) => { try { S.settings = await api("/api/settings", { my_world: tags }); again(); } catch (e) { fail(e); } };
  const add = () => {   // "a, b" adds both
    const words = $("#worldin").value.split(/[,،\n]/).map((x) => x.trim()).filter(Boolean);
    if (words.length) save([...(S.settings.my_world || []), ...words]);
  };
  const b = $("#worldadd"); if (!b) return;
  b.onclick = add;
  $("#worldin").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); add(); } };
  document.querySelectorAll("[data-worlddel]").forEach((x) => (x.onclick = () => save((S.settings.my_world || []).filter((_, i) => i !== +x.dataset.worlddel))));
}

// ------------------------------------------------------------------ translated terms (2026-12-23)
// A podcast in another language than its article: per language pair, the user chooses once, before its first audio, whether
// terms are translated (on) or said as the article has them, with the translation in brackets the first time (off, the
// default). The server swaps them in the text the voices get (server.py, audio_text).
const pairLabel = (pair) => { const [a, b] = pair.split(">"); return `${t("lang_" + a)} ${RTL.has(LANG) ? "←" : "→"} ${t("lang_" + b)}`; };
const termsUnset = (d) => !!(d.terms && d.terms.pair && (d.terms.choice === null || d.terms.choice === undefined));
async function setTermPair(pair, value) {
  try { await api("/api/settings", { term_pairs: { ...(S.settings.term_pairs || {}), [pair]: value } }); await refresh(); render(); }
  catch (e) { fail(e); }
}
function termsBox(d) {
  const T = d.terms;
  if (!T || !T.pair) return "";
  if (termsUnset(d)) return `<div class="note termsbox"><strong>${t("terms_title", pairLabel(T.pair))}</strong><p class="small">${t("terms_sub")}</p>
      <label class="row small"><input type="checkbox" id="termson"> ${t("terms_switch")}</label>
      <div class="row"><button class="primary" id="termssave" type="button">${t("terms_save")}</button></div></div>`;
  return `<label class="row small"><input type="checkbox" id="termstoggle" ${T.choice ? "checked" : ""}> ${t("terms_switch")} (${pairLabel(T.pair)})</label>
    ${!T.choice && !T.count && d.has_dialogue ? `<p class="small muted">${t("terms_none")}</p>` : ""}`;
}
function wireTerms(d) {
  const T = d.terms; if (!T || !T.pair) return;
  const save = $("#termssave"); if (save) save.onclick = () => setTermPair(T.pair, !!$("#termson").checked);
  const tog = $("#termstoggle"); if (tog) tog.onchange = () => setTermPair(T.pair, tog.checked);
}

// ------------------------------------------------------------------ requests before the audio (tbd.md M11)
// The server counts the requests the audio needs (app/audio_plan.py: the renderer's own packing, minus what its cache has)
// against the requests left today on all keys. Over the limit: red, and "make what fits" makes whole parts now, the rest later.
const canFit = (p) => !!(p && !p.fits && p.sections && p.part_needed > 0);
function planHtml(d) {
  const p = d.audio_plan;
  if (!p || !S.keys.length || d.final) return "";
  if (!p.needed) return `<p class="small good">${t("plan_made")}</p>`;
  const line = t("plan_line", p.needed, p.total - p.needed, p.left);
  return p.fits ? `<p class="small">${line}</p>` : `<p class="small over">${line} ${t(p.left ? "plan_over" : "plan_none_left")}</p>`;
}
function partHtml(d, W, name) {   // the whole parts made so far, while the rest waits for Google's reset
  if (!d.part || d.final) return "";
  return `<div class="final"><div><strong>${t("part_title", d.part.sections, d.part.of, Math.max(1, Math.round(d.part.minutes || 1)))}</strong></div>
    ${playerHtml(`/api/audio/${W}/part.mp3?t=${TOKEN}&v=${d.part.sections}`, name + "/part", d.part.chapters || [])}
    ${d.quota_until ? `<p class="small muted">${t("part_wait", untilText(d.quota_until))}</p>` : ""}</div>`;
}

// ------------------------------------------------------------------ the pop-up once a podcast is being made (once per podcast per session)
function madeDialog(name, minutes) {
  S.madeShown = S.madeShown || new Set();
  if (S.madeShown.has(name)) return;
  S.madeShown.add(name);
  const box = document.createElement("div");
  box.className = "modal"; box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true");
  box.innerHTML = `<div class="modalcard"><h2>🎙 ${t("made_title")}</h2><p>${t("made_time", Math.max(1, Math.round(minutes || 1)))}</p>
    <p>${t("made_ask")}</p><div class="row"><span class="spacer"></span><button class="primary" type="button">${t("made_ok")}</button></div></div>`;
  const onKey = (e) => { if (e.key === "Escape") close(); };
  const close = () => { box.remove(); document.removeEventListener("keydown", onKey); };
  box.querySelector("button").onclick = close;
  box.onclick = (e) => { if (e.target === box) close(); };
  document.addEventListener("keydown", onKey);
  document.body.appendChild(box); box.querySelector("button").focus();
}

// ------------------------------------------------------------------ first run: the setup pages
async function renderSetup(v) {
  const n = S.setupStep, steps = t("su_steps"), s = S.settings;
  if (n === 5) loadMachine();
  const dots = `<ol class="dots">${steps.map((x, i) => `<li class="${i === n ? "now" : i < n ? "done" : ""}">${x}</li>`).join("")}</ol>`;
  let body = "", sub = "";
  if (n === 0) {
    sub = t("su_lang_sub");
    body = `<div class="field"><label>${t("set_ui")}</label><div class="seg" id="uiseg">
        <button type="button" data-v="en" class="${s.ui_lang === "en" ? "on" : ""}">English</button><button type="button" data-v="he" class="${s.ui_lang === "he" ? "on" : ""}">עברית</button><button type="button" data-v="ar" class="${s.ui_lang === "ar" ? "on" : ""}">العربية</button></div></div>
      <div class="field"><label>${t("set_podcast")}</label><div class="seg" id="podseg">
        <button type="button" data-v="en" class="${s.podcast_lang === "en" ? "on" : ""}">${t("lang_en")}</button><button type="button" data-v="he" class="${s.podcast_lang === "he" ? "on" : ""}">${t("lang_he")}</button><button type="button" data-v="ar" class="${s.podcast_lang === "ar" ? "on" : ""}">${t("lang_ar")}</button></div>
        <span class="small muted">${t("set_podcast_note")}</span>${arNote()}</div>${worldBox()}`;
  } else if (n === 1) { sub = t("su_key_sub"); body = keyPanel(true); }
  else if (n === 2) { sub = t("su_voice_sub"); body = voicePanel(); }
  else if (n === 3) { sub = t("su_folder_sub"); body = folderPanel(); }
  else if (n === 4) { sub = t("su_extras_sub"); body = DL.running ? dlBox() : JOB.id && JOB.step === "extras" ? liveBox() : extrasPanel(); }
  else if (DL.running) {   // only for users downloading right now: the check tests the new tools, so it waits for them
    sub = t("su_check_sub");
    body = machineBox() + `<p class="note dlwait">${t("dl_check_wait", DL.progress)}</p>` + countBox();
  } else {
    sub = t("su_check_sub");
    body = machineBox() + checkPanel(S.checkResults || {}) + countBox() + (S.checkDone ? (S.checkFailed ? `<p class="warn small">${t("su_failed")}</p>` : "") : "")
      + (failedHere("check") ? problemBox() : "");
  }
  const nextLabel = n === 5 ? (DL.running ? t("dl_start_now") : S.checkDone ? t("su_done") : t("su_check_run"))
    : n === 1 && !S.keys.length ? t("skip_now") : t("next");
  const noKeyYet = n === 1 && !S.keys.length;
  v.innerHTML = `<div class="setup"><div class="brandline"><img src="icon.svg" alt="" width="44" height="44"><h1>${t("su_title")}</h1></div>${dots}
    <div class="panel"><p>${sub}</p>${body}</div>
    ${noKeyYet ? `<p class="small muted">${t("su_key_skip")}</p>` : ""}
    <div class="row">${n ? `<button id="suback" type="button" class="ghost" ${JOB.id ? "disabled" : ""}>${t("back")}</button>` : ""}<span class="spacer"></span>
      ${n === 1 && S.keys.length ? `<span class="small gonext">${t("key_next")}</span>` : ""}
      <button id="sunext" type="button" class="${noKeyYet ? "" : "primary big"}${n === 1 && S.keys.length ? " ready" : ""}" ${JOB.id ? "disabled" : ""}>${nextLabel}${noKeyYet ? ` ${RTL.has(LANG) ? "←" : "→"}` : ""}${n === 1 && S.keys.length ? ` ${RTL.has(LANG) ? "←" : "→"}` : ""}</button></div></div>`;
  const seg = (id, key) => document.querySelectorAll(`#${id} button`).forEach((b) => (b.onclick = async () => {
    S.settings = await api("/api/settings", { [key]: b.dataset.v }); setLang(S.settings.ui_lang); render(); }));
  if (n === 0) { seg("uiseg", "ui_lang"); seg("podseg", "podcast_lang"); wireWorld(render); }
  if (n === 1) wireKeyPanel(render);
  if (n === 2) wireVoices(render);
  if (n === 4 && !JOB.id && !DL.running) wireExtras(render);
  wireProblem(); wireCount();
  const back = $("#suback"); if (back) back.onclick = () => { S.setupStep--; render(); };
  $("#sunext").onclick = async () => {
    if (n === 3) await saveFolder();
    if (n < 5) { S.setupStep++; return render(); }
    if (DL.running) { S.settings = await api("/api/setup/done", {}); S.route = "home"; S.setupStep = 0; return render(); }
    if (!S.checkDone) {
      S.checkResults = {};
      const st = await run("/api/doctor", {}, (ok, lines) => { S.checkResults = parseChecks(lines); S.checkDone = true; S.checkFailed = !ok; }, { step: "check" });
      if (st) JOB.onLines = (lines) => { S.checkResults = parseChecks(lines); const list = $(".checklist"); if (list) list.outerHTML = checkPanel(S.checkResults).split("<p")[0]; };
      return;
    }
    S.settings = await api("/api/setup/done", {}); S.route = "home"; S.setupStep = 0; render();
  };
}

// ------------------------------------------------------------------ the bin
async function renderBin(v) {
  let items = []; try { items = (await api("/api/bin")).bin; } catch (e) { fail(e); }
  const when = (s) => new Date(s * 1000).toLocaleString(LOCALE[LANG]);
  v.innerHTML = `<div class="row"><h1>🗑 ${t("bin_title")}</h1><span class="spacer"></span>
      ${items.length ? `<button id="binempty" type="button" class="danger">${t("bin_empty")}</button>` : ""}</div>
    <p class="muted">${t("bin_sub")}</p>
    ${items.length ? `<div class="binlist">${items.map((x) => `<div class="binitem">
        <div><strong>${x.kind === "audio" ? t("bin_audio") : t("bin_podcast")}:</strong> <bdi dir="auto">${esc(x.title)}</bdi>
          <div class="small muted">${when(x.deleted)} · ${x.mb} MB</div></div>
        <span class="spacer"></span><button type="button" data-restore="${esc(x.id)}">${t("bin_restore")}</button>
        <button type="button" class="ghost danger" data-forever="${esc(x.id)}">${t("bin_forever")}</button></div>`).join("")}</div>`
      : `<p class="muted">${t("bin_empty_list")}</p>`}`;
  document.querySelectorAll("[data-restore]").forEach((b) => (b.onclick = async () => {
    try { const r = await api("/api/bin/restore", { id: b.dataset.restore }); toast(t("bin_restored")); await refresh(); S.route = "work"; S.work = r.work; render(); }
    catch (e) { fail(e); }
  }));
  document.querySelectorAll("[data-forever]").forEach((b) => (b.onclick = async () => {
    try { await api("/api/bin/delete", { id: b.dataset.forever }); await refresh(); render(); } catch (e) { fail(e); }
  }));
  const e = $("#binempty"); if (e) e.onclick = async () => { if (!confirm(t("bin_confirm"))) return; await api("/api/bin/empty", {}); await refresh(); render(); };
}

// ------------------------------------------------------------------ settings
function renderSettings(v) {
  const s = S.settings;
  loadMachine();
  const ch = S.settings.update_channel || S.channel || "release";
  v.innerHTML = `<h1>${t("set_title")}</h1>
    <div class="panel updpanel"><h2>${t("set_updates")}</h2>
      <div class="row small"><span>${t("set_version")}: <bdi dir="ltr">${esc(UPD.s.current || t("upd_dev"))}</bdi></span>
        ${UPD.s.current ? `<button id="updcheck" type="button" class="ghost small">${t("upd_check")}</button>` : ""}
        ${updOffered() ? `<button id="updnow" type="button" class="big">${UPD.s.status === "manual" ? t("upd_get") : t("upd_now")}</button>` : ""}</div>
      <div class="field"><label>${t("upd_channel")}</label><select id="updchannel">
        <option value="release" ${ch === "release" ? "selected" : ""}>${t("ch_release")}</option>
        <option value="beta" ${ch === "beta" ? "selected" : ""}>${t("ch_beta")}</option></select>
        <span class="small muted">${t("ch_note")}</span></div></div>
    <div class="panel">${worldBox()}</div>
    <div class="panel"><h2>${t("set_terms")}</h2>${Object.keys(s.term_pairs || {}).length
      ? Object.entries(s.term_pairs).map(([pair, on]) => `<label class="row small"><input type="checkbox" data-termpair="${esc(pair)}" ${on ? "checked" : ""}> ${t("terms_switch")} (${pairLabel(pair)})</label>`).join("")
      : `<p class="small muted">${t("set_terms_none")}</p>`}</div>
    <div class="panel"><div class="field"><label>${t("set_ui")}</label><select id="uilang"><option value="en">English</option><option value="he">עברית</option><option value="ar">العربية</option></select></div>
      <div class="field"><label>${t("set_podcast")}</label><select id="podlang"><option value="en">${t("lang_en")}</option><option value="he">${t("lang_he")}</option><option value="ar">${t("lang_ar")}</option></select>
        <span class="small muted">${t("set_podcast_note")}</span>${arNote()}</div>
      <div class="field"><label>${t("set_theme")}</label><select id="theme"><option value="system">${t("theme_system")}</option>
        <option value="light">${t("theme_light")}</option><option value="dark">${t("theme_dark")}</option></select></div>
      ${countBox()}
      <label class="row small count"><input type="checkbox" id="quickdef" ${S.settings.quick_mode ? "checked" : ""}>
        <span><strong>${t("q_name")}</strong><br><span class="muted">${t("set_quick")}</span></span></label>
      <label class="row small count"><input type="checkbox" id="autodef" ${S.settings.auto_prompt ? "checked" : ""}>
        <span><strong>${t("auto_btn")}</strong><br><span class="muted">${t("set_auto")}</span></span></label></div>
    <div class="panel"><h2>${t("set_voice")}</h2>
      <label class="radio"><input type="radio" name="avoice" value="1" ${S.settings.author_voice ? "checked" : ""}>
        <span><strong>${t("vs_author")}</strong><br><span class="small muted">${t("vs_author_sub")}</span></span></label>
      <label class="radio"><input type="radio" name="avoice" value="0" ${S.settings.author_voice ? "" : "checked"}>
        <span><strong>${t("vs_plain")}</strong><br><span class="small muted">${t("vs_plain_sub")}</span></span></label>
      <p class="small muted">${t("vs_note")}</p></div>
    <div class="panel"><h2>${t("set_out")}</h2>${folderPanel()}<div class="row" style="margin-top:8px"><button id="saveout" type="button">${t("save")}</button>
      <button id="openout" type="button" class="ghost">${t("open_folder")}</button></div></div>
    <div class="panel"><h2>${t("set_keys")}</h2>${keyPanel(false)}</div>
    <div class="panel"><h2>${t("set_voices")}</h2><p class="small muted">${t("su_voice_sub")}</p>${voicePanel()}</div>
    <div class="panel"><h2>${t("set_copy")}</h2>
      <label class="radio"><input type="radio" name="copy" value="" ${!s.copy_to ? "checked" : ""}> ${t("copy_none")}</label>
      ${S.drive ? `<label class="radio"><input type="radio" name="copy" value="drive" ${s.copy_to === S.drive ? "checked" : ""}> ${t("copy_drive", "")}<span class="muted small" dir="ltr">${esc(S.drive)}</span></label>` : ""}
      <label class="radio"><input type="radio" name="copy" value="other" ${s.copy_to && s.copy_to !== S.drive ? "checked" : ""}> ${t("copy_other")}
        <input id="copyother" dir="ltr" style="flex:1;min-width:240px" value="${s.copy_to && s.copy_to !== S.drive ? esc(s.copy_to) : ""}"></label>
      <div class="row"><button id="savecopy" type="button">${t("save")}</button></div>
      <p class="small muted">${t("copy_note")}</p></div>
    <div class="panel"><h2>${t("set_phone")}</h2><p class="small muted">${t("phone_sub")}</p>
      ${S.phone ? `<div class="phone"><div id="qr"></div><div><bdi dir="ltr" class="small">${esc(S.phone.split("#")[0])}</bdi></div></div>` : ""}
      <div class="row"><button id="phonebtn" type="button">${S.phone ? t("phone_off") : t("phone_on")}</button></div></div>
    <div class="panel"><h2>${t("set_extras")}</h2>${DL.running ? dlBox() : JOB.id && JOB.step === "extras" ? liveBox() : extrasPanel()}</div>
    ${COFFEE_URL ? `<div class="panel">${coffeeBox()}</div>` : ""}
    <div class="panel"><h2>${t("set_check")}</h2>
      ${machineBox()}${failedHere("check") ? problemBox() : ""}
      ${S.checkView ? checkPanel(S.checkView) : ""}
      ${DL.running ? `<p class="small muted">${t("dl_check_busy")}</p>` : ""}
      <div class="row"><button id="doctor" type="button" ${JOB.id || DL.running ? "disabled" : ""}>${t("run_check")}</button><button id="resetup" type="button" class="ghost">${t("rerun_setup")}</button>
        <span class="spacer"></span><button class="danger" id="quit" type="button">${t("quit")}</button></div></div>`;
  $("#uilang").value = s.ui_lang; $("#podlang").value = s.podcast_lang; $("#theme").value = s.theme || "system";
  wireCount();
  $("#quickdef").onchange = async (e) => { S.settings = await api("/api/settings", { quick_mode: e.target.checked }); toast(t("saved_settings")); };
  $("#autodef").onchange = async (e) => { S.settings = await api("/api/settings", { auto_prompt: e.target.checked }); toast(t("saved_settings")); };
  document.querySelectorAll("input[name=avoice]").forEach((r) => (r.onchange = async () => {
    S.settings = await api("/api/settings", { author_voice: r.value === "1" }); toast(t("saved_settings")); }));
  $("#theme").onchange = async (e) => { S.settings = await api("/api/settings", { theme: e.target.value }); setTheme(S.settings.theme); };
  $("#uilang").onchange = async (e) => { S.settings = await api("/api/settings", { ui_lang: e.target.value }); setLang(S.settings.ui_lang); render(); };
  $("#podlang").onchange = async (e) => { S.settings = await api("/api/settings", { podcast_lang: e.target.value }); S.voices = null;
    await refresh(); toast(t("saved_settings")); renderSettings(v); };   // the voice samples are per language
  $("#saveout").onclick = async () => { await saveFolder(); toast(t("saved_settings")); render(); };
  $("#openout").onclick = () => api("/api/open", {}).catch(fail);
  wireKeyPanel(() => renderSettings(v));
  wireVoices(() => renderSettings(v));
  $("#savecopy").onclick = async () => {
    const c = document.querySelector("input[name=copy]:checked")?.value;
    const path = c === "drive" ? S.drive : c === "other" ? $("#copyother").value.trim() : "";
    S.settings = await api("/api/settings", { copy_to: path }); toast(t("saved_settings"));
  };
  $("#phonebtn").onclick = async () => { const r = await api("/api/phone", { on: !S.phone }); S.phone = r.url || ""; renderSettings(v); };
  if (S.phone && window.qrcode) {   // the phone's own link as a QR code (app/ui/qrcode.js, MIT)
    const q = qrcode(0, "M"); q.addData(S.phone); q.make(); $("#qr").innerHTML = q.createSvgTag({ cellSize: 5, margin: 2 });
  }
  if (!(JOB.id && JOB.step === "extras") && !DL.running) wireExtras(() => renderSettings(v));
  $("#doctor").onclick = () => { S.checkView = {}; run("/api/doctor", {}, (ok, lines) => { S.checkView = parseChecks(lines); }, { step: "check" }); };
  wireProblem();
  const un = $("#updnow"); if (un) un.onclick = applyUpdate;
  wireWorld(() => renderSettings(v));
  document.querySelectorAll("[data-termpair]").forEach((c) => (c.onchange = () => setTermPair(c.dataset.termpair, c.checked)));
  $("#updchannel").onchange = async (e) => {   // the server looks for that channel's newest version at once
    try { await api("/api/settings", { update_channel: e.target.value }); await refresh(); toast(t("saved_settings")); }
    catch (err) { return fail(err); }
    setTimeout(async () => { await checkUpdate(); renderSettings(v); }, 2500);
  };
  const uc = $("#updcheck"); if (uc) uc.onclick = async () => {
    try { UPD.s = await api("/api/update/check", {}); paintUpdate();
      if (UPD.s.status === "none") toast(t("upd_none")); else if (UPD.s.status === "error") toast(t("upd_err"), true); }
    catch (e) { fail(e); }
  };
  $("#resetup").onclick = () => { S.route = "setup"; S.setupStep = 0; S.checkDone = false; render(); };
  $("#quit").onclick = async () => { if (JOB.id && JOB.title === "Making the audio" && !confirm(t("quit_audio"))) return;
    await api("/api/quit", {}).catch(() => null); document.body.innerHTML = `<main><p>${t("quit_done")}</p></main>`; };
}

// ------------------------------------------------------------------ jobs the server starts by itself, on every screen
// Quick mode's next step, the audio after the daily-limit wait, audio resumed after a close: the page looks every few
// seconds and follows such a job (the job bar, its timer, the step's progress box), on whatever screen is open
// (2026-12-23: it showed only after reopening a podcast). A form being filled in (Settings, setup) isn't redrawn.
setInterval(async () => {
  if (JOB.id || document.hidden) return;
  let c; try { c = await api("/api/current"); } catch { return; }
  if (c.job && c.job.running && !JOB.id) follow(c.job, null, c.job.where || {}, !["home", "work"].includes(S.route));
}, 4000);

// ------------------------------------------------------------------ start
refresh().then(render).catch(() => { document.body.innerHTML = "<main><p>Open Podcaster from its icon (this page has no session).</p></main>"; });
