"""Tests for the multi-source mode (tools/multi.py, run_pipeline.py import-multi / prompt-multi).
Run: python -m unittest discover tests -v"""
import argparse
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

T = Path(__file__).parent.parent / "tools"


def load(name):
    spec = importlib.util.spec_from_file_location(name, T / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = load("multi")
F = M.F
rp = load("run_pipeline")

DOCS = {
    1: ("Cohen", [
        (1, "Motivation", "Cohen asked students why they chose social work. Most said they wanted to help people in need, "
                          "and the survey found that 62 percent named helping as the first reason."),
        (2, "Motivation", "Students who chose the work for inner reasons stayed in the program longer than those who chose it "
                          "for a stable salary or family pressure."),
        (3, "Support", "The article argues that schools should support inner motivation through supervision and real field work."),
    ]),
    2: ("Strier", [
        (1, "Poverty", "Strier describes poverty as a social condition, not a personal failure, based on 40 interviews with "
                       "workers in welfare offices."),
        (2, "Poverty", "Workers who understood poverty as structural changed how they treated clients: they listened more and "
                       "blamed less."),
    ]),
}


def doc_folder(root: Path, pars: list) -> Path:
    (root / "clean").mkdir(parents=True)
    (root / "flow").mkdir()
    ps = [{"id": i, "section": s, "text": t, "page": 1} for i, s, t in pars]
    (root / "clean" / "paragraphs.json").write_text(json.dumps(ps), encoding="utf-8")
    batches = [{"batch": 1, "ids": [i for i, *_ in pars], "words": sum(len(t.split()) for *_, t in pars),
                "sections": list(dict.fromkeys(s for _, s, _ in pars))}]
    (root / "flow" / "batches.json").write_text(json.dumps(batches), encoding="utf-8")
    (root / "flow" / "batch_01.source.md").write_text("\n".join(f"[P{i}] (n words)\n{t}\n" for i, _, t in pars), encoding="utf-8")
    return root


def class_folder(root: Path, topic=None) -> Path:
    for k, (name, pars) in DOCS.items():
        doc_folder(root / "docs" / f"D{k}", pars)
    meta = {"topic": topic, "docs": [{"id": f"D{k}", "name": n, "file": f"{n}.docx", "kind": "file", "key": "x", "aliases": []}
                                     for k, (n, _) in DOCS.items()]}
    (root / "multi.json").write_text(json.dumps(meta), encoding="utf-8")
    return root


def idea_records() -> str:
    """Valid step-2 records for both documents, tagged [Dk-Pn|S], every fact candidate labelled K."""
    lines = []
    for k, (_, pars) in DOCS.items():
        lines.append(f"# D{k}")
        for i, _, t in pars:
            lines.append(f"[D{k}-P{i}|S] " + " ".join(t.split()[:8]))
            facts = F.extract_facts(t)
            if facts:
                lines.append("  facts: " + " ".join(f"K{f['id']}" for f in facts))
    return "\n".join(lines) + "\n"


GOOD = """# names: D1=Cohen; D2=Strier
[T0]
A: Two readings for one class: Cohen on why students choose social work, and Strier on how workers see poverty.
B: I carry Strier, you carry Cohen, and at the end we ask what ties them together.
[T1: D1-P1-P2]
A: Cohen asked students why they chose social work, and 62 percent named helping people as the first reason.
B: And the ones who chose it for inner reasons stayed in the program longer than those after a stable salary.
A: Right, family pressure and salary didn't keep people in the program.
[T2: D2-P1-P2]
B: Strier treats poverty as a social condition, not a personal failure, from 40 interviews in welfare offices.
A: So workers who saw poverty as structural treated clients differently?
B: Yes, they listened more and blamed less.
[T3: D1-P3]
A: Cohen ends with schools: support inner motivation with supervision and real field work.
B: That's a practical ending, not just a finding.
[CONNECT]
A: The way I read it, Cohen and Strier both ask what is inside the worker: motive in Cohen, the view of poverty in Strier.
B: And both say that inner view changes what happens in practice, staying longer in Cohen, blaming less in Strier.
[KEYS]
A: Cohen: inner reasons keep students in social work. Strier: seeing poverty as structural changes how workers treat clients.
B: Together: what the worker believes shapes the work.
"""


def quiet(fn, *args, **kw):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = fn(*args, **kw)
    return rc, out.getvalue()


class Parse(unittest.TestCase):
    def test_chat_step2_speaks_to_a_chat(self):
        """The end-to-end run (2026-12-24): the step-2 prompt inside the app's ideas prompt named batch files and a
        command-line check, and left open what the chats asked (several terms, spelling, no fact candidates)."""
        step2 = (T.parent / "skills" / "flow-step2-ideas.md").read_text(encoding="utf-8")
        s = M.chat_step2(step2)
        for gone in ("batch_NN.source.md", "flow/ideas_NN.txt", "python tools/flow.py", "see memory"):
            self.assertNotIn(gone, s)
        self.assertIn("separate them with `;`", s)
        self.assertIn("leave out the `facts:` line", s)

    def test_sections_tags_names_and_connect(self):
        p = M.parse_multi(GOOD)
        self.assertEqual(p["errors"], [])
        self.assertEqual(p["tags"][1], [(1, 1), (1, 2)])
        self.assertEqual(p["tags"][2], [(2, 1), (2, 2)])
        self.assertEqual(p["names"], {1: ["Cohen"], 2: ["Strier"]})
        self.assertEqual(p["connect"], 4)                      # the number after the last theme
        secs = [s for s, *_ in p["turns"]]
        self.assertEqual(secs[0], 0)
        self.assertIn(4, secs)
        self.assertEqual(secs[-1], M.RD.KEYS)

    def test_ranges_and_separators(self):
        p = M.parse_multi("[T0]\nA: hi.\n[T1: D1-P2-P4, D2-P7..9 D3-P1]\nA: x.\n")
        self.assertEqual(p["tags"][1], [(1, 2), (1, 3), (1, 4), (2, 7), (2, 8), (2, 9), (3, 1)])

    def test_errors(self):
        for text, msg in [("A: hi.\n", "before the first"),
                          ("[T0]\nA: hi.\n[T1]\nA: x.\n", "names no ideas"),
                          ("[T0]\nA: hi.\n[KEYS]\nA: x.\n[CONNECT]\nB: y.\n", "after [KEYS]"),
                          ("[T0]\nA: hi.\n[T2: D1-P1]\nA: x.\n[T1: D1-P2]\nB: y.\n", "in order"),
                          ("[T0]\nA: hi.\n[T1: D1-P1 and more]\nA: x.\n", "not an id"),
                          ("[T0]\nno speaker\n", "not a tag")]:
            with self.subTest(msg=msg):
                errs = M.parse_multi(text)["errors"]
                self.assertTrue(any(msg in e for e in errs), errs)

    def test_render_copy_uses_step7_tags(self):
        p = M.parse_multi(GOOD)
        r = M.render_text(p)
        self.assertTrue(r.startswith("[B0]\nA: Two readings"))
        self.assertIn("[B4]\nA: The way I read it", r)       # [CONNECT] -> the next [Bn]
        self.assertIn("[KEYS]\nA: Cohen:", r)
        self.assertNotIn("names", r)
        self.assertEqual([s for s, *_ in M.RD.parse_dialogue(r)][-1], M.RD.KEYS)   # the renderers' parser reads it
        self.assertEqual(M.render_sections("T0, t1,CONNECT,KEYS", p), "B0,B1,B4,KEYS")


class Ideas(unittest.TestCase):
    def test_split_and_check(self):
        with tempfile.TemporaryDirectory() as d:
            w = class_folder(Path(d))
            (w / "ideas").mkdir()
            (w / "ideas" / "ideas.txt").write_text(idea_records(), encoding="utf-8")
            rc, out = quiet(M.check_ideas, w)
            self.assertEqual(rc, 0, out)
            split = (w / "docs" / "D2" / "flow" / "ideas_01.txt").read_text(encoding="utf-8")
            self.assertTrue(split.startswith("[P1|S] Strier describes"))
            self.assertNotIn("D2-", split)

    def test_missing_and_unknown_records(self):
        with tempfile.TemporaryDirectory() as d:
            w = class_folder(Path(d))
            (w / "ideas").mkdir()
            recs = idea_records().replace("[D2-P2|S]", "[D2-P9|S]") + "[D5-P1|S] nothing\n"
            (w / "ideas" / "ideas.txt").write_text(recs, encoding="utf-8")
            rc, out = quiet(M.check_ideas, w)
            self.assertEqual(rc, 1)
            self.assertIn("D5-P1", out)
            self.assertIn("paragraphs that do not exist: P9", out)
            self.assertIn("no idea record for: ['P2']", out)

    def test_ideas_prompt_one_file_while_short(self):
        with tempfile.TemporaryDirectory() as d:
            w = class_folder(Path(d))
            docs = M.load_docs(w, M.load_class(w))
            files = M.ideas_prompt(w, docs, "STEP 2 BODY")
            self.assertEqual([f.name for f, _ in files], ["ideas_prompt.md"])
            text = files[0][1]
            self.assertIn("`ideas/ideas.txt`", text)
            self.assertIn("[D2-P1] (n words)", text)
            self.assertIn("STEP 2 BODY", text)
            old = M.IDEAS_ONE_PROMPT_WORDS
            M.IDEAS_ONE_PROMPT_WORDS = 10
            try:
                files = M.ideas_prompt(w, docs, "STEP 2 BODY")
            finally:
                M.IDEAS_ONE_PROMPT_WORDS = old
            self.assertEqual([f.name for f, _ in files], ["ideas_prompt_D1.md", "ideas_prompt_D2.md"])
            self.assertIn("`ideas/D2.txt`", files[1][1])


class Prompt(unittest.TestCase):
    def test_dialogue_prompt(self):
        with tempfile.TemporaryDirectory() as d:
            w = class_folder(Path(d), topic="Values in social work")
            (w / "ideas").mkdir()
            (w / "ideas" / "ideas.txt").write_text(idea_records(), encoding="utf-8")
            quiet(M.check_ideas, w)
            meta = M.load_class(w)
            docs = M.load_docs(w, meta)
            text = M.dialogue_prompt(w, meta, docs, "he", "MULTI BODY", "STEP 7 BODY")
        total = sum(dd["words"] for dd in docs)
        self.assertIn("Write `dialogue/dialogue_he.txt`", text)
        self.assertIn("## OUTPUT LANGUAGE: HEBREW", text)
        self.assertIn("REMINDER: write the script in Hebrew only", text)
        self.assertIn("| D1 | Cohen | A |", text)
        self.assertIn("| D2 | Strier | B |", text)
        self.assertIn("Class topic (from the user", text)
        self.assertIn(f"Sources together: {total:,} words", text)
        self.assertIn("[D1-P1|S] Cohen asked students", text)
        self.assertIn("[D2-P2] Workers who understood", text)
        self.assertLess(text.index("MULTI BODY"), text.index("STEP 7 BODY"))
        self.assertLess(text.index("STEP 7 BODY"), text.index("# THE IDEAS"))

    def test_hosts_for(self):
        self.assertEqual(M.hosts_for(2), {"A": [1], "B": [2]})
        self.assertEqual(M.hosts_for(4), {"A": [1, 3], "B": [2, 4]})


class CheckDialogue(unittest.TestCase):
    def run_check(self, text, ideas=False):
        with tempfile.TemporaryDirectory() as d:
            w = class_folder(Path(d))
            if ideas:
                (w / "ideas").mkdir()
                (w / "ideas" / "ideas.txt").write_text(idea_records(), encoding="utf-8")
                quiet(M.check_ideas, w)
            (w / "dialogue").mkdir()
            (w / "dialogue" / "dialogue.txt").write_text(text, encoding="utf-8")
            old = (F.DIALOGUE_MIN_SHARE, F.DIALOGUE_MAX_SHARE)
            F.DIALOGUE_MIN_SHARE, F.DIALOGUE_MAX_SHARE = 0.1, 5.0      # the fixture is tiny: length is tested on its own
            try:
                return quiet(M.check_dialogue, w)
            finally:
                F.DIALOGUE_MIN_SHARE, F.DIALOGUE_MAX_SHARE = old

    def test_good_dialogue_passes(self):
        rc, out = self.run_check(GOOD)
        self.assertEqual(rc, 0, out)
        self.assertIn("D1: 3 of 3 ideas tagged", out)
        self.assertIn("CONNECT:", out)
        self.assertNotIn("B4", out)                 # sections are named T.. / CONNECT, not B..

    def test_tagged_idea_not_said_warns(self):
        rc, out = self.run_check(GOOD, ideas=True)
        self.assertNotIn("barely show", out)
        rc, out = self.run_check(GOOD.replace("Cohen ends with schools: support inner motivation with supervision and real "
                                              "field work.", "Cohen ends there."), ideas=True)
        self.assertIn("1 tagged idea(s) barely show in their section", out)
        self.assertIn("T3 D1-P3: The article argues", out)

    def test_missing_idea_is_an_error(self):
        rc, out = self.run_check(GOOD.replace("[T1: D1-P1-P2]", "[T1: D1-P1]"))
        self.assertEqual(rc, 1)
        self.assertIn("D1 (Cohen): 1 idea(s) not covered by any [Tn] section: P2", out)

    def test_number_from_untagged_paragraph(self):
        rc, out = self.run_check(GOOD.replace("Right, family pressure", "Strier had 40 interviews, and family pressure"))
        self.assertEqual(rc, 1)
        self.assertIn("T1: NEW NUMBER 40 not in the paragraphs this section tags (it is in D2", out)

    def test_number_on_the_wrong_document(self):
        bad = GOOD.replace("Cohen: inner reasons keep", "Cohen had 40 interviews: inner reasons keep")
        rc, out = self.run_check(bad)
        self.assertEqual(rc, 1)
        self.assertIn("40 is attributed to D1 (Cohen) but it is in D2", out)

    def test_switch_without_a_name_warns(self):
        rc, out = self.run_check(GOOD.replace("B: Strier treats poverty", "B: This one treats poverty"))
        self.assertIn("T2: switches to D2 but never names it", out)

    def test_no_connect_is_an_error(self):
        text = GOOD.split("[CONNECT]")[0] + "[KEYS]" + GOOD.split("[KEYS]")[1]
        rc, out = self.run_check(text)
        self.assertEqual(rc, 1)
        self.assertIn("no [CONNECT] section", out)

    def test_connect_not_counted_in_length(self):
        with tempfile.TemporaryDirectory() as d:
            w = class_folder(Path(d))
            (w / "dialogue").mkdir()
            (w / "dialogue" / "dialogue.txt").write_text(GOOD, encoding="utf-8")
            rc, out = quiet(M.check_dialogue, w)            # real bounds: 25-55% of the sources
        total = sum(len(t.split()) for _, (_, ps) in DOCS.items() for *_, t in ps)
        parsed = M.parse_multi(GOOD)
        counted = sum(len(t.split()) for s, _, t in parsed["turns"] if s != parsed["connect"])
        self.assertIn(f"without [CONNECT] {counted} words = {counted / total:.0%} of the sources", out)


ROLES_GOOD = """# names: D1=Cohen; D2=Strier
[T0]
A: Today we study Cohen's article on why students choose social work, and Strier comes in where Cohen needs him.
B: I bring in Strier, you present Cohen.
[T1: D1-P1-P2 D2-P2]
A: Cohen asked students why they chose social work, and 62 percent named helping people as the first reason.
B: And the ones who chose it for inner reasons stayed in the program longer than those after a stable salary.
A: Strier adds that workers who saw poverty as structural listened more and blamed less.
[T2: D1-P3]
A: Cohen ends with schools: support inner motivation with supervision and real field work.
B: That's a practical ending, not just a finding.
[CONNECT]
A: The way I read it, Strier backs Cohen: what is inside the worker changes the work, as Cohen says.
B: Strier shows it in how workers treat clients, Cohen in who stays in the program.
[KEYS]
A: Cohen: inner reasons keep students in social work. Strier: a structural view of poverty changes practice.
B: Together: what the worker believes shapes the work.
"""


def role_records(d2p1="  link: UNRELATED", d2p2="  link: USED D1-P2") -> str:
    """D1 leading (full records); D2 supporting: P1 a short UNRELATED record (no facts line), P2 linked to D1-P2."""
    lines = []
    for i, _, t in DOCS[1][1]:
        lines.append(f"[D1-P{i}|S] " + " ".join(t.split()[:8]))
        facts = F.extract_facts(t)
        if facts:
            lines.append("  facts: " + " ".join(f"K{f['id']}" for f in facts))
    lines += ["[D2-P1|S] poverty as a social condition.", d2p1]
    t = DOCS[2][1][1][2]
    lines.append("[D2-P2|S] " + " ".join(t.split()[:8]))
    facts = F.extract_facts(t)
    if facts:
        lines.append("  facts: " + " ".join(f"K{f['id']}" for f in facts))
    lines.append(d2p2)
    return "\n".join(x for x in lines if x) + "\n"


class Roles(unittest.TestCase):
    """File roles (design-roles.md): D1 leading, D2 supporting."""
    def folder(self, d, records=None, depth=None, kind="work"):
        w = class_folder(Path(d))
        meta = M.load_class(w)
        meta["docs"][0]["role"], meta["docs"][1]["role"] = "leading", "supporting"
        meta["lead_kind"], meta["depth"] = kind, depth
        M.save_class(w, meta)
        if records is not None:
            (w / "ideas").mkdir()
            (w / "ideas" / "ideas.txt").write_text(records, encoding="utf-8")
        return w

    def test_ideas_prompts_in_two_rounds(self):
        """The leading document first; once its ideas are checked, one prompt per source, with its focus."""
        with tempfile.TemporaryDirectory() as d:
            w = self.folder(d)
            meta = M.load_class(w)
            docs = M.load_docs(w, meta)
            files = M.ideas_prompt(w, docs, "STEP 2 BODY", meta)
            self.assertEqual([f.name for f, _ in files], ["ideas_prompt.md"])
            text = files[0][1]
            self.assertIn("This is the LEADING document", text)
            self.assertIn("[D1-P1] (n words)", text)
            self.assertNotIn("[D2-P1]", text)                                   # the source comes later
            self.assertNotIn("link:", text)
            (w / "ideas" / "ideas.txt").parent.mkdir()
            (w / "ideas" / "ideas.txt").write_text(role_records().split("[D2-P1")[0], encoding="utf-8")
            rc, out = quiet(M.check_ideas, w)
            self.assertEqual(rc, 0, out)
            self.assertIn("a source, asked after the leading documents", out)
            self.assertIn("for each source (D2)", out)
            docs = M.load_docs(w, meta)
            files = M.ideas_prompt(w, docs, "STEP 2 BODY", meta)
            self.assertEqual([f.name for f, _ in files], ["ideas_prompt_D2.md"])
            text = files[0][1]
            self.assertIn("D2 is a SOURCE", text)
            self.assertIn("a work to study in depth", text)
            self.assertIn("[D1-P1|S] Cohen asked", text)                        # the focus: the leading ideas
            self.assertIn("link: CITED-DIFFERENTLY", text)                      # the roles part of the skill
            self.assertIn("`ideas/D2.txt`", text)
            self.assertIn("don't name Strier", text)
            self.assertNotIn("[D1-P1] (n words)", text)                         # not the leading text itself
            plain = M.ideas_prompt(w, M.load_docs(w, meta), "X", {"docs": [{}, {}]})   # no roles: as before
            self.assertNotIn("LEADING", plain[0][1])

    def test_source_focus_names_the_citing_paragraphs(self):
        with tempfile.TemporaryDirectory() as d:
            w = self.folder(d)
            meta = M.load_class(w)
            docs = M.load_docs(w, meta)
            docs[0]["pars"][2]["text"] += " (Strier, 2010)"
            self.assertEqual(M.source_focus(docs, meta), {"D2": ["D1-P2"]})
            _, text = M.source_prompt(w, docs, docs[1], "S2", meta, {1})
            self.assertIn("These claims rest on this source", text)
            self.assertIn("(Strier, 2010)", text)

    def test_links_checked_and_reported(self):
        with tempfile.TemporaryDirectory() as d:
            w = self.folder(d, role_records())
            rc, out = quiet(M.check_ideas, w)
            self.assertEqual(rc, 0, out)
            self.assertIn("facts: D1", (w / "docs" / "D2" / "flow" / "ideas_01.txt").read_text(encoding="utf-8"))  # auto-dropped
            rep = json.loads((w / "links.json").read_text(encoding="utf-8"))
            self.assertEqual((rep["lead"], rep["depth"]), ([1], "none"))   # a work: "not at all" by default
            self.assertEqual((rep["docs"][0]["USED"], rep["docs"][0]["UNRELATED"]), ([2], [1]))

    def test_bad_links(self):
        cases = [(role_records(d2p2=""), "no `link:` line: P2"),
                 (role_records(d2p2="  link: USED"), "must name the leading paragraph"),
                 (role_records(d2p2="  link: USED D2-P1"), "D2-P1 is not a paragraph of a leading document"),
                 (role_records(d2p2="  link: MAYBE D1-P2"), "is not one of"),
                 (role_records(d2p2="  link: CITED-DIFFERENTLY D1-P2"), "needs the words that show it"),
                 (role_records(d2p2='  link: CITED-DIFFERENTLY D1-P2 | "not in the text"'), "not word for word")]
        for recs, want in cases:
            with tempfile.TemporaryDirectory() as d:
                rc, out = quiet(M.check_ideas, self.folder(d, recs))
                self.assertEqual(rc, 1, want)
                self.assertIn(want, out)
        with tempfile.TemporaryDirectory() as d:
            ok = role_records(d2p2='  link: CITED-DIFFERENTLY D1-P2 | "listened more and blamed less"')
            rc, out = quiet(M.check_ideas, self.folder(d, ok))
            self.assertEqual(rc, 0, out)
            notes = json.loads((Path(d) / "links.json").read_text(encoding="utf-8"))["notes"]
            self.assertEqual(notes[0]["verdict"], "CITED-DIFFERENTLY")

    def test_dialogue_prompt_by_depth(self):
        with tempfile.TemporaryDirectory() as d:
            w = self.folder(d, role_records())
            quiet(M.check_ideas, w)
            meta = M.load_class(w)
            docs = M.load_docs(w, meta)
            text = M.dialogue_prompt(w, meta, docs, "en", "MULTI BODY", "STEP 7 BODY")
            self.assertIn("| D1 | Cohen | LEADING | A |", text)
            self.assertIn("| D2 | Strier | supporting | B |", text)
            self.assertIn("Depth for unrelated paragraphs: NOT AT ALL", text)
            self.assertIn("CONTRA paragraphs: ALWAYS discussed", text)          # the roles part of the skill
            self.assertIn("link: USED D1-P2", text)
            self.assertNotIn("[D2-P1|S]", text)                                  # left out
            self.assertNotIn("[D2-P1] Strier describes", text)
            meta["depth"] = "short"
            text = M.dialogue_prompt(w, meta, docs, "en", "MULTI BODY", "STEP 7 BODY")
            self.assertIn("[D2-P1|S] poverty as a social condition", text)
            self.assertIn("[D2-P1] Strier describes", text)

    def run_check(self, depth):
        with tempfile.TemporaryDirectory() as d:
            w = self.folder(d, role_records(), depth)
            quiet(M.check_ideas, w)
            (w / "dialogue").mkdir()
            (w / "dialogue" / "dialogue.txt").write_text(ROLES_GOOD, encoding="utf-8")
            old = (F.DIALOGUE_MIN_SHARE, F.DIALOGUE_MAX_SHARE)
            F.DIALOGUE_MIN_SHARE, F.DIALOGUE_MAX_SHARE = 0.1, 5.0
            try:
                return quiet(M.check_dialogue, w)
            finally:
                F.DIALOGUE_MIN_SHARE, F.DIALOGUE_MAX_SHARE = old

    def test_dialogue_check_follows_the_depth(self):
        rc, out = self.run_check("none")
        self.assertNotIn("not covered", out)
        self.assertIn("D2: 1 of 1 required ideas tagged", out)
        self.assertIn("file roles: leading D1", out)
        rc, out = self.run_check("mention")
        self.assertIn("D2 (Strier): 1 idea(s) not covered by any [Tn] section: P1", out)

    def test_weighted_words(self):
        with tempfile.TemporaryDirectory() as d:
            w = self.folder(d, role_records())
            quiet(M.check_ideas, w)
            docs = M.load_docs(w, M.load_class(w))
            links = M.doc_links(docs[1])
            p2 = F.words_of(docs[1]["pars"][2]["text"])
            self.assertEqual(M.weighted_words(docs[1], {1}, links, "none"), p2)
            self.assertEqual(M.weighted_words(docs[0], {1}, M.doc_links(docs[0]), "none"), docs[0]["words"])
            self.assertEqual(M.weighted_words(docs[1], set(), links, "none"), docs[1]["words"])   # no roles: all of it
            self.assertEqual(M.hosts_for(3, {2}), {"A": [2], "B": [1, 3]})


class ImportMulti(unittest.TestCase):
    def args(self, files, work, **kw):
        return argparse.Namespace(files=[str(f) for f in files], work=str(work), name=kw.get("name"), topic=kw.get("topic"),
                                  force=kw.get("force", False), lead=kw.get("lead"), lead_kind=kw.get("lead_kind"),
                                  depth=kw.get("depth"))

    def test_roles_stored_and_kept(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            srcs = [doc_folder(root / "a", DOCS[1][1]), doc_folder(root / "b", DOCS[2][1])]
            work = root / "class"
            quiet(rp.cmd_import_multi, self.args(srcs, work, lead=[2], lead_kind="summary"), work)
            meta = M.load_class(work)
            self.assertEqual([x["role"] for x in meta["docs"]], ["supporting", "leading"])
            self.assertEqual((meta["lead_kind"], meta["depth"]), ("summary", None))
            quiet(rp.cmd_import_multi, self.args(srcs, work), work)                       # no --lead: kept
            self.assertEqual(M.leading(M.load_class(work)), {2})
            quiet(rp.cmd_import_multi, self.args(srcs, work, lead=[]), work)              # --lead none: all alike
            meta = M.load_class(work)
            self.assertEqual((M.leading(meta), meta["lead_kind"]), (set(), None))
            with self.assertRaises(SystemExit):
                quiet(rp.cmd_import_multi, self.args(srcs, work, lead=[3]), work)

    def test_reuse_folders_then_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            srcs = [doc_folder(root / f"old{k}", pars) for k, (_, pars) in DOCS.items()]
            (srcs[0] / "flow" / "ideas_01.txt").write_text("[P1|S] x\n", encoding="utf-8")
            work = root / "class"
            work.mkdir()
            _, out = quiet(rp.cmd_import_multi, self.args(srcs, work, name=["Cohen"], topic="Values"), work)
            self.assertIn("D1 Cohen: reused the text of", out)
            self.assertIn("and 1 ideas file(s)", out)
            self.assertIn("D2 old2: reused", out)
            meta = json.loads((work / "multi.json").read_text(encoding="utf-8"))
            self.assertEqual([x["name"] for x in meta["docs"]], ["Cohen", "old2"])
            self.assertEqual(meta["topic"], "Values")
            self.assertTrue((work / "docs" / "D1" / "flow" / "ideas_01.txt").exists())
            _, out = quiet(rp.cmd_import_multi, self.args(srcs, work), work)
            self.assertIn("D1 Cohen: unchanged since the last run, kept (with 1 ideas file(s))", out)   # name and topic kept
            self.assertEqual(json.loads((work / "multi.json").read_text(encoding="utf-8"))["topic"], "Values")

    def test_changed_document_with_ideas_needs_force(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            srcs = [doc_folder(root / f"old{k}", pars) for k, (_, pars) in DOCS.items()]
            (srcs[0] / "flow" / "ideas_01.txt").write_text("[P1|S] x\n", encoding="utf-8")
            work = root / "class"
            work.mkdir()
            quiet(rp.cmd_import_multi, self.args(srcs, work), work)
            other = doc_folder(root / "other", [(1, "S", "A different text altogether.")])
            with self.assertRaises(SystemExit) as e:
                quiet(rp.cmd_import_multi, self.args([other, srcs[1]], work), work)
            self.assertIn("--force", str(e.exception))
            _, out = quiet(rp.cmd_import_multi, self.args([other, srcs[1]], work, force=True), work)
            self.assertIn("D1 other: reused", out)
            self.assertFalse((work / "docs" / "D1" / "flow" / "ideas_01.txt").exists())

    def test_two_to_seven_documents(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            one = doc_folder(root / "a", DOCS[1][1])
            for files in ([one], [one] * 8):
                with self.assertRaises(SystemExit):
                    quiet(rp.cmd_import_multi, self.args(files, root / "class"), root / "class")


if __name__ == "__main__":
    unittest.main()


class SharedCheckFixes(unittest.TestCase):
    """Fixes to the shared step-7 checks found on the first multi-source dialogue (2026-12-20)."""
    def test_term_in_a_controversy_label_is_not_heard(self):
        turns = [(1, "A", "{C:40|תביעה ייצוגית} נתחיל. כלי אחד הוא תביעה ייצוגית {T:תביעה ייצוגית}: הליך משפטי לרבים."),
                 (1, "B", "הבנתי.")]
        bad, _ = F.check_dialogue_terms(turns)
        self.assertEqual(bad, [])

    def test_hebrew_reply_openers_with_vav(self):
        for t in ["ומה הם מראים?", "וזה כמעט אף פעם לא כל הסיפור.", "ואז יש עוד בחירה.", "מה זאת אומרת?"]:
            self.assertTrue(F.REPLY_OPEN.match(t), t)
        self.assertFalse(F.REPLY_OPEN.match("ומשפחה היא עניין אחר."))


class HebrewPickup(unittest.TestCase):
    def test_audio_tag_and_reply_words(self):
        self.assertTrue(F.picks_up("והם הפכו למיתוס.", "<sigh> אולי, אבל זה לקח שנים."))
        self.assertTrue(F.picks_up("זה טיעון.", "<chuckle> נכון. אולי."))
        for t in ["למשל?", "ניחשת נכון.", "שוב, אלה לא אותן אוכלוסיות.", "הערה טובה."]:
            self.assertTrue(F.REPLY_OPEN.match(t), t)


class TurnText(unittest.TestCase):
    def test_glued_turn_and_latin_in_hebrew(self):
        turns = [(1, "B", "תוכניות לימודים שישמרו על הרוח הזאת. A: ואחרי התואר, מה פתוח?"), (1, "A", "יש דרכים <sigh> רבות, כמו NASW.")]
        bad, warn = F.check_turn_text(turns)
        self.assertTrue(any("inside this turn" in x for x in bad))
        self.assertTrue(any("NASW" in x for x in warn))
        self.assertEqual(F.check_turn_text([(1, "A", "שלום <short pause> לכם.")]), ([], []))
