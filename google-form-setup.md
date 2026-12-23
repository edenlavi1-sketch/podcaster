# Google Form setup (done 2026-12-22 with the quick way; kept for setting up a new form)

One Google Form collects what the app sends to the author, with no server of our own (`design-ui.md` 10.3, 10.4).
Until `app/counter.json` is filled, the app sends nothing: the counter and the ratings are only kept on the user's PC.

| What | Sent when | What the row holds | Status in the app |
|---|---|---|---|
| Public counter | a podcast is finished for the first time, if the user left "count my podcasts" on (setup, Settings) | `event` = `podcast` | built |
| Rating | the user rates a finished podcast (0.5-5 stars; under 4 the app asks for a few words) | `event` = `rating`, `rating`, `comment` (optional, the user's own words) | built |
| Request | the user writes in the home page's "An idea or a request?" box and presses "Send to the author" | `event` = `request`, `comment` (the user's own words; the existing comment question, so the form needs no change) | built 2026-12-23; without a form the words are kept on the PC (`requests.jsonl` beside the settings) |
| Problem report | the user presses "Report the problem", reads the report, then "Send to the author" | `event` = `report`, `report` (the cleaned report the user saw: the failed step, the last log lines with names, paths, keys and text removed, the Windows version, and the PC's processor, memory and graphics) | built; the send button shows only when `report_field` is set |
| The report's article and script | the same press, with the box "Also send the article's text and the script" on (the default since 2026-12-23; shown with the size) | then `event` = `source` rows, `report` = "Report <id>, part i of n" and up to 40,000 characters (a sheet cell holds 50,000): the article as the tools read it, the script, a summary. The report row starts "Report <id>: ... follow in n row(s)". A form can't take files without a Google sign-in, so the text goes, not the files | built; put together with `tools/read_form.py --save DIR` |
| The report's screenshots | the same press, with screenshots added or pasted in the report box (up to 3, shrunk to 1600 px JPEG on the PC; since 2026-12-23) | `event` = `screenshot` rows, `report` = "Report <id>, screenshot k of m, part i of n" and up to 40,000 characters of the picture in base64 | built; `tools/read_form.py --save DIR` writes `report-<id>-shot<k>.jpg` |

Never sent: names, file names, keys, the user's email; the lesson's text and the script only in a problem report with its
box on (above). Keep the responses sheet private: it holds those texts. Google sees the sender's IP address, as with
any web request.

## The quick way: one script does steps 1-6 (about 5 minutes)
1. Open https://script.google.com, signed in with the Google account that should own the form. **New project**, name it `Podcaster form`.
2. Replace the code with the script below. Save (Ctrl+S).
3. In the toolbar, pick the function **setup** and press **Run**. Allow access when asked (Google warns the app isn't verified:
   Advanced -> Go to Podcaster form (unsafe); it's your own script). It makes the form and its sheet, sends one `test` row
   (never counted), and prints a block for `app/counter.json` in the Execution log. Copy that block.
4. **Deploy -> New deployment** -> type **Web app**; Execute as **Me**; Who has access **Anyone**. Deploy, copy the **Web app URL**.
5. Send both (the block and the URL) to whoever updates the repo: they go in `app/counter.json` and the README badges (step 7).
6. Optional: open the form (its link is in the log), Responses -> three dots -> email notifications (step 8).

```js
// Podcaster's Google Form (google-form-setup.md). Run setup() once; then deploy as a web app for the README badges (doGet).
// makeReadKey() (once) lets tools/read_form.py read the rows with a secret key (google-form-setup.md, "Reading the responses").
function setup() {
  const form = FormApp.create("Podcaster");
  form.setDescription("Rows sent by the Podcaster app: counter, ratings, problem reports. See google-form-setup.md.");
  try { form.setEmailCollectionType(FormApp.EmailCollectionType.DO_NOT_COLLECT); } catch (e) { form.setCollectEmail(false); }
  form.setLimitOneResponsePerUser(false);   // true would force a Google sign-in, which the app can't do
  try { form.setRequireLogin(false); } catch (e) {}   // only exists for work and school accounts
  form.setAcceptingResponses(true);
  form.addTextItem().setTitle("event");            // none is required: a counter row fills only "event"
  form.addTextItem().setTitle("rating");
  form.addParagraphTextItem().setTitle("comment");
  form.addParagraphTextItem().setTitle("report");

  const ss = SpreadsheetApp.create("Podcaster (Responses)");
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());
  PropertiesService.getScriptProperties().setProperty("SHEET", ss.getId());

  // The entry.NNN of each question, read from a pre-filled link (the same IDs the app posts)
  const r = form.createResponse();
  form.getItems().forEach((it, i) => {
    const q = it.getType() === FormApp.ItemType.TEXT ? it.asTextItem() : it.asParagraphTextItem();
    r.withItemResponse(q.createResponse("q" + i));
  });
  const ids = {};
  for (const m of r.toPrefilledUrl().matchAll(/entry\.(\d+)=q(\d)/g)) ids[m[2]] = "entry." + m[1];
  const formUrl = form.getPublishedUrl().replace(/\/viewform.*$/, "/formResponse");

  // One "test" row, so the sheet has its columns (the badges count only "podcast" and "rating" rows)
  form.createResponse().withItemResponse(form.getItems()[0].asTextItem().createResponse("test")).submit();

  Logger.log("Form (to look at it): " + form.getPublishedUrl());
  Logger.log("Sheet: " + ss.getUrl());
  Logger.log("For app/counter.json:\n" + JSON.stringify({form_url: formUrl, field: ids[0], rating_field: ids[1],
                                                         comment_field: ids[2], report_field: ids[3]}, null, 1));
}

// A new secret key for reading the rows; it replaces the old one. Copy it from the log into the repo's .env.
function makeReadKey() {
  const key = (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, "");
  PropertiesService.getScriptProperties().setProperty("READ_KEY", key);
  Logger.log("For .env (never commit it):\nPODCASTER_FORM_KEY=" + key);
}

// ?rows&key=KEY[&since=N]: every row after row N as JSON, for tools/read_form.py. Without the right key: an error only.
function rows_(p) {
  const key = PropertiesService.getScriptProperties().getProperty("READ_KEY");
  let out;
  if (!key || p.key !== key) {
    out = {error: "wrong or missing key"};
  } else {
    const ss = SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty("SHEET"));
    const sheet = ss.getSheets().find((s) => s.getFormUrl()) || ss.getSheets()[0];
    const data = sheet.getDataRange().getValues();
    const head = data[0].map(String), since = Number(p.since || 0);
    out = {rows: data.slice(1).map((r, i) => {
      const row = {row: i + 2};
      head.forEach((h, j) => { row[h] = r[j] instanceof Date ? r[j].toISOString() : String(r[j]); });
      return row;
    }).filter((r) => r.row > since)};
  }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}

// The README badges (shields.io "endpoint" JSON): ?show=rating for the average rating, otherwise the finished podcasts.
function doGet(e) {
  if (e && e.parameter && e.parameter.rows !== undefined) return rows_(e.parameter);
  const ss = SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty("SHEET"));
  const sheet = ss.getSheets().find((s) => s.getFormUrl()) || ss.getSheets()[0];
  const data = sheet.getDataRange().getValues();
  const head = data[0].map(String), rows = data.slice(1);
  const ev = head.indexOf("event"), ra = head.indexOf("rating");
  let out;
  if (e && e.parameter && e.parameter.show === "rating") {
    const r = rows.filter((x) => x[ev] === "rating").map((x) => Number(String(x[ra]).replace(",", "."))).filter((x) => x > 0);
    out = {label: "rating", message: r.length ? (r.reduce((a, b) => a + b, 0) / r.length).toFixed(1) + " / 5 (" + r.length + ")" : "none yet"};
  } else {
    out = {label: "podcasts made", message: String(rows.filter((x) => x[ev] === "podcast").length)};
  }
  return ContentService.createTextOutput(JSON.stringify({schemaVersion: 1, color: "2f5d50", ...out}))
    .setMimeType(ContentService.MimeType.JSON);
}
```

The steps below do the same by hand, and explain each setting.

## Checklist
1. [ ] Make the form (4 questions, none required).
2. [ ] Settings: no email collection, no sign-in, no one-response limit.
3. [ ] Get the four `entry.NNN` field IDs from a pre-filled link.
4. [ ] Fill `app/counter.json`; send one test row.
5. [ ] Link the form to a Google Sheet.
6. [ ] Add the Apps Script, deploy it as a web app, open its address once.
7. [ ] Put the badges in `README.md` (they show to everyone once the repo is public).
8. [ ] Optional: email notifications for new responses (ratings, reports).

## 1. Make the form
forms.google.com -> Blank form. Title: `Podcaster`. Description (users never see the form, this is for you): `Rows sent by the
Podcaster app: counter, ratings, problem reports. See google-form-setup.md.`

Four questions, in this order, with exactly these titles (the Apps Script below finds the columns by title):

| # | Title | Type | Required |
|---|---|---|---|
| 1 | `event` | Short answer | **No** |
| 2 | `rating` | Short answer | **No** |
| 3 | `comment` | Paragraph | **No** |
| 4 | `report` | Paragraph | **No** |

**None may be required**: a counter row fills only `event`, and Google refuses a response that leaves a required question empty.
Don't add response validation either (the app sends `2.5`, which "number" validation may refuse in some locales).

## 2. Settings (the gear / Settings tab)
- Responses -> **Collect email addresses: Do not collect**.
- Responses -> **Limit to 1 response: off** (it would force a Google sign-in, which the app can't do).
- If the account is a school or work account: **Restrict to users in <organisation>: off** (otherwise outside users are refused).
- Presentation -> nothing needed.
- Make sure the form is **accepting responses** (Responses tab, the switch at the top).

## 3. Get the field IDs
Three-dot menu -> **Get pre-filled link**. Type anything in each answer (e.g. `e`, `r`, `c`, `p`), press **Get link**, **Copy link**.
The link looks like:
```
https://docs.google.com/forms/d/e/1FAIpQLSc.../viewform?usp=pp_url&entry.1111111111=e&entry.2222222222=r&entry.3333333333=c&entry.4444444444=p
```
Each `entry.NNNNNNNNNN` belongs to the question whose sample answer follows it: `e` -> event, `r` -> rating, `c` -> comment,
`p` -> report. The part up to `/viewform` is the form's address.

## 4. Fill `app/counter.json` and test
`form_url` is the form's address with `/viewform` replaced by `/formResponse`:
```json
{
  "_what": "...",
  "form_url": "https://docs.google.com/forms/d/e/1FAIpQLSc.../formResponse",
  "field": "entry.1111111111",
  "rating_field": "entry.2222222222",
  "comment_field": "entry.3333333333",
  "report_field": "entry.4444444444"
}
```
The file ships inside the app, so users get it with the next update.

Test from PowerShell (a `test` row is never counted: the script counts only `podcast` and `rating` rows):
```powershell
Invoke-WebRequest -Method Post -Uri "https://docs.google.com/forms/d/e/1FAIpQLSc.../formResponse" -Body @{ "entry.1111111111" = "test"; "entry.2222222222" = "4.5" }
```
A `200` answer and a new row under Responses mean it works. A `400` usually means a question is still required, or an ID is
wrong; a page asking to sign in means one of the settings in step 2 is still on. Then try the app: finish a podcast (the counter
row) and rate it (the rating row).

## 5. Link a Google Sheet
Responses tab -> **Link to Sheets** -> Create a new spreadsheet (`Podcaster (Responses)`). Its first row holds the titles:
`Timestamp`, `event`, `rating`, `comment`, `report`.

## 6. The Apps Script (turns the sheet into the badges' numbers)
In the sheet: Extensions -> **Apps Script**. Replace the code with:
```js
// The README badges (shields.io "endpoint" JSON): ?show=rating for the average rating, otherwise the finished podcasts.
// Columns are found by their titles (google-form-setup.md, step 1), so the question order doesn't matter.
function doGet(e) {
  const data = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0].getDataRange().getValues();
  const head = data[0].map(String), rows = data.slice(1);
  const col = (name) => head.indexOf(name);
  const ev = col("event"), ra = col("rating");
  let out;
  if (e && e.parameter && e.parameter.show === "rating") {
    const r = rows.filter((x) => x[ev] === "rating").map((x) => Number(String(x[ra]).replace(",", "."))).filter((x) => x > 0);
    out = {label: "rating", message: r.length ? (r.reduce((a, b) => a + b, 0) / r.length).toFixed(1) + " / 5 (" + r.length + ")" : "none yet"};
  } else {
    out = {label: "podcasts made", message: String(rows.filter((x) => x[ev] === "podcast").length)};
  }
  return ContentService.createTextOutput(JSON.stringify({schemaVersion: 1, color: "2f5d50", ...out}))
    .setMimeType(ContentService.MimeType.JSON);
}
```
Save, then **Deploy -> New deployment -> type: Web app**:
- Description: `badges`
- **Execute as: Me** (the script reads your sheet)
- **Who has access: Anyone** (not "Anyone with a Google account": shields.io has no account)

Authorise when asked (Google warns that the app isn't verified: Advanced -> Go to ... (unsafe); it's your own script).
Copy the **Web app URL** (`https://script.google.com/macros/s/AKfy.../exec`). Open it in a browser: you should see
`{"schemaVersion":1,"color":"2f5d50","label":"podcasts made","message":"0"}`; add `?show=rating` for the rating.

After editing the code later: Deploy -> **Manage deployments** -> edit (pencil) -> Version: **New version** -> Deploy. The URL
stays the same; without a new version it keeps serving the old code.

## 7. The README badges
shields.io reads the JSON and draws the badge; it re-reads it every few minutes, so the numbers update by themselves.
The address goes in URL-encoded (`:` -> `%3A`, `/` -> `%2F`, `?` -> `%3F`, `=` -> `%3D`). In `README.md`, replace the commented
placeholder at the top with:
```markdown
![podcasts made](https://img.shields.io/endpoint?url=https%3A%2F%2Fscript.google.com%2Fmacros%2Fs%2FAKfy...%2Fexec)
![rating](https://img.shields.io/endpoint?url=https%3A%2F%2Fscript.google.com%2Fmacros%2Fs%2FAKfy...%2Fexec%3Fshow%3Drating)
```
Check it at `https://img.shields.io/endpoint?url=...` in a browser first. The badges show to everyone once the repo is public.
If shields.io answers "invalid" (it couldn't follow Google's redirect, or the script was slow), the fallback is a small GitHub
Action that fetches the JSON once an hour and commits it as `badges/podcasts.json`; the badge then reads that file's raw
address. Not built; say if it's needed.

## 8. Optional: email for new responses
Responses tab -> three dots -> **Get email notifications for new responses**. Every row mails you, the counter rows too; with
many users, read the sheet instead (or filter the mails on "Podcaster").

## Keeping it healthy
- **Spam:** the form's address is inside the app, so anyone who looks can add rows (the same holds for any form behind an app).
  If it happens: make a new form, put its address in `app/counter.json`, ship an update; the old form can stop accepting responses.
- **Limits:** Google Forms and Sheets take far more rows than this needs (a sheet holds 10 million cells).
- **Privacy note for users:** setup and Settings already say what is sent ("the word 'podcast'", "the stars and your words").
- Only podcasts finished in the app are counted, not ones made with the command line.

## Reading the responses (author only; added 2026-12-23)
`python tools/read_form.py` prints the rows (problem reports, ratings, requests) in the terminal, so an agent working on the
repo can read the bug reports too. It calls the web app above with `?rows` and a secret key; without the key the web app
gives nothing but the badges. To set it up once, on a form made the quick way:
1. Open the script (https://script.google.com, project `Podcaster form`). Replace the whole code with the quick way's script
   above (it adds `makeReadKey` and `rows_`, and one line at the top of `doGet`). Save.
2. Pick **makeReadKey** in the toolbar, **Run**. Copy the `PODCASTER_FORM_KEY=...` line from the Execution log.
3. **Deploy -> Manage deployments** -> edit (pencil) -> Version: **New version** -> Deploy. The address stays the same, so
   the badges keep working.
4. In the repo's `.env` (never committed): the key line, and `PODCASTER_FORM_URL=` the web app's address (the one inside the
   README badges, `https://script.google.com/macros/s/.../exec`).
5. Try it: `python tools/read_form.py --event report`.

`--new` shows only rows not seen before (the last row read is kept in `.form_seen`, in `.gitignore`). A lost or shared key:
run `makeReadKey` again (the old key stops working at once) and update `.env`. The form itself needs no change for this, nor
for the request box: a request is a row with `event` = `request` and the words in `comment`.

## Problem reports
With `report_field` set, the report box offers "Send to the author" beside "Copy the report" and "Open a GitHub
issue". The row is sent only on that press, and holds exactly the text the user saw (at most 6,000 characters).
Read them in the sheet's `report` column, or filter the notification mails (step 8) on `report`.
