# Design: file roles in Lesson prep (built 2026-12-24, beta: `tools/multi.py`, `skills/multi-source-roles.md`)

Goal: when one file is the point and the others serve it, the podcast follows that file. Examples: a work the student wants
to understand deeply and the sources it uses; a class presentation and its sources; a class summary and the articles the
teacher gave. Today every paragraph of every file is treated the same (an idea each, all required in the script, talk time by
word count), so most of such a podcast goes to source sections the main file never uses.

## Roles (their own step: after the files are read, before the ideas)
The page shows a podcast's steps as tabs. Lesson prep: Files -> Leading and supporting -> Ideas -> Script -> Improve ->
Audio. The roles step sets everything the ideas prompts need (prompt-multi --lead, --lead-kind, --depth), so they
already know what to look for and how deep to go. Its default kind is Class presentation (Lesson prep is mostly a lesson).
- **Supporting** (the default for every file). If all files stay supporting, Lesson prep works as today: each file gets
  equal weight. That is right for some lessons (several articles on one subject), and the page says so.
- **Leading**: a file the podcast is built around. The user moves one or more files to leading.
- Step 1 text: "All files are on Supporting: Podcaster talks about each one equally. If one file is the one you want to
  understand (a work, the class presentation, the class summary), move it to Leading."
- A leading file gets a kind: **A work to study in depth** (a paper, thesis or article, the user's own or anyone's,
  with its sources), **Class presentation**, **Class summary**, **Other**. The kind sets the default depth and how the
  hosts frame the podcast.
- **Depth for the unrelated parts of the supporting files**: **not at all / a mention / short / fully**, shown once a
  file is leading. Default by the first leading file's kind: A work to study in depth -> not at all (only what the work
  uses or what contradicts it); the other kinds -> a mention.
- The aim is to learn the material critically, not to grade it: the hosts never judge the leading file as good or bad,
  and nothing is scored.

## With a leading file
1. **Ideas, in two rounds, one prompt box at a time on the page** (a first version showed every prompt at once and was
   confusing). First the leading files' prompt: ideas as today, every paragraph. Once those are checked, one prompt per
   source, each in its own chat. A source's prompt opens with its FOCUS: the leading files' checked ideas (the subjects
   to look for) and the leading paragraphs that name this source (by the name given in step 1), where the chat looks
   first. Each paragraph of the source gets a link to the leading files, judged by meaning (as Find in sources judges a
   question), naming the leading paragraph(s) it relates to, `[D1-P7]`:
   - `USED`: a leading file builds on it;
   - `CONTRA`: it contradicts or challenges a leading file;
   - `CITED-DIFFERENTLY`: a leading file cites it for something it doesn't say, or says with a different scope,
     strength or population (with a quote from the source);
   - `PARTLY`: background, close to a leading idea;
   - `UNRELATED`: outside the leading files' subject.
   USED, CONTRA, CITED-DIFFERENTLY and PARTLY paragraphs get a full idea record as today. UNRELATED ones always get a
   short record (their subject in a few words; their fact candidates are marked dropped by the code), whatever the depth:
   at "short" or "fully" the script prompt carries their source text, so the depth can change later without a new round.
   The verdict still comes from the meaning. With two or more leading files, the leading prompt also asks where they
   contradict each other.
2. **Ideas check**: as today, plus every supporting paragraph has one link, every named leading paragraph exists, and
   a CITED-DIFFERENTLY quote is in its paragraph word for word. It writes `links.json`, which the app shows.
3. **Report** (in the ideas step, after the check): what is unrelated, by file and place ("D3: paragraphs 4-9, on X"),
   the contradictions, and the places cited differently. The depth can still change here, until the script is saved:
   the script's prompt is made again (`prompt-multi --depth`). Changing the roles themselves (step 1, read again) asks
   for the ideas again, since a supporting file's ideas carry its links.
4. **Script**: follows the leading files' order. USED parts come in where a leading file uses them. **CONTRA parts are
   always discussed** (part of questioning everything): the hosts set the two views side by side and weigh them,
   whatever the depth. **CITED-DIFFERENTLY parts are always pointed out**, as something to learn from, not a mistake to
   mark: what the source actually says, and what that changes for the leading file's claim. PARTLY parts get a sentence.
   UNRELATED parts by the depth. For A work to study in depth, the hosts help the listener know the work and what it
   rests on: what each cited claim is based on, where a source says more or something different, and what a critical
   reader would ask.
5. **Hosts**: host A presents the leading files; host B brings in the supporting files and raises the contradictions (the
   critical reader). With no leading file: as today (A the odd files, B the even ones).
6. **Script checks** (`tools/multi.py`): coverage requires every leading idea, every USED, CONTRA and CITED-DIFFERENTLY
   paragraph, the PARTLY ones briefly, and the unrelated ones by depth (fully: as today; a mention / short: present in a
   theme tag, briefly; not at all: absent). The length is based on the required words, not on all the files.

## Length (decided when built)
The length counts a leading file in full; of a supporting file, the linked paragraphs (USED, CONTRA, CITED-DIFFERENTLY)
in full, PARTLY ones at 15%, unrelated ones by the depth: not at all 0%, a mention 5%, short 25%, fully 100%
(`tools/multi.py` DEPTH_SHARE, PARTLY_SHARE). To be tuned after real runs.
