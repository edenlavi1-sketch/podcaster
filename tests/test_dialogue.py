"""Tests for the extended summary (two hosts): parsing in tools/render_dialogue.py and the rules in tools/flow.py.
Run: python -m unittest discover tests -v"""
import importlib.util
import unittest
from pathlib import Path

T = Path(__file__).parent.parent / "tools"


def load(name):
    spec = importlib.util.spec_from_file_location(name, T / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = load("render_dialogue")
F = load("flow")


class Parse(unittest.TestCase):
    def test_sections_and_turns_in_order(self):
        text = "[B0]\nA: Hello there.\n\n[B1]\nB: First point.\nA: Second point.\n"
        self.assertEqual(R.parse_dialogue(text), [(0, "A", "Hello there."), (1, "B", "First point."), (1, "A", "Second point.")])

    def test_line_without_speaker_is_refused(self):
        with self.assertRaises(ValueError):
            R.parse_dialogue("[B1]\nA: fine.\nno speaker here\n")

    def test_turn_before_first_tag_is_refused(self):
        with self.assertRaises(ValueError):
            R.parse_dialogue("A: too early.\n[B1]\n")


def turns(n_words_each=200, sections=12):
    out = []
    for s in range(1, sections + 1):
        out += [(s, "A", "word " * n_words_each + "end."), (s, "B", "word " * n_words_each + "end.")]
    return out


class Rules(unittest.TestCase):
    def test_monologue_is_flagged(self):
        bad, _ = F.check_dialogue_turns([(1, "A", "word " * 200), (1, "B", "ok.")], 0, 99)
        self.assertTrue(any("monologue" in b for b in bad))

    def test_one_host_section_is_flagged(self):
        bad, _ = F.check_dialogue_turns([(1, "A", "one."), (1, "A", "two.")], 0, 99)
        self.assertTrue(any("only one host" in b for b in bad))

    def test_section_ending_on_question_is_flagged(self):
        bad, _ = F.check_dialogue_turns([(1, "A", "Hi."), (1, "B", "But why?")], 0, 99)
        self.assertTrue(any("ends on a question" in b for b in bad))

    def test_length_range(self):
        short = [(s, sp, "word " * 40 + "end.") for s in range(1, 4) for sp in "AB"]
        bad, _ = F.check_dialogue_turns(short, 15, 20)
        self.assertTrue(any(b.startswith("length") for b in bad))

    def test_balanced_conversation_in_range_passes(self):
        bad, warn = F.check_dialogue_turns(turns(n_words_each=120), 15, 20)   # 2,904 words = about 15.9 min
        self.assertEqual(bad, [])
        self.assertEqual(warn, [])

    def test_lopsided_hosts_warn(self):
        t = [(s, "A", "word " * 120 + "end.") for s in range(1, 13)] + [(s, "B", "yes.") for s in range(1, 13)]
        _, warn = F.check_dialogue_turns(sorted(t, key=lambda x: x[0]), 0, 99)
        self.assertTrue(any("barely talks" in w for w in warn))


class Questions(unittest.TestCase):
    def interview(self, n=36):
        """B asks, A answers, all the way through."""
        return [(1 + k // 12, "B" if k % 2 == 0 else "A",
                 "So what does the worker do next?" if k % 2 == 0 else "She talks to the landlord about the repairs, and we see why.")
                for k in range(n)]

    def test_rhetorical_question_inside_a_turn_does_not_ask(self):
        self.assertFalse(F.asks("Do you fix the person, or the world? The book calls it private troubles."))
        self.assertTrue(F.asks('And the landlord side?"'))

    def test_interview_pattern_warns(self):
        warn, _ = F.check_conversation(self.interview())
        text = " ".join(warn)
        self.assertIn("end on a question", text)
        self.assertIn("host B asks 18 of the 18", text)
        self.assertIn("in a row on a question", text)

    def test_shared_questions_do_not_warn(self):
        t = self.interview()
        for k in range(len(t)):                     # only every third B turn asks, and A asks some too
            s, spk, _ = t[k]
            asks = (spk == "B" and k % 12 == 0) or (spk == "A" and k % 12 == 7)
            t[k] = (s, spk, "But why would the landlord listen?" if asks else "Right, and that changes the plan for the family.")
        warn, _ = F.check_conversation(t)
        self.assertFalse([w for w in warn if "question" in w and "why/how" not in w], warn)


class Hebrew(unittest.TestCase):
    """Hebrew is the default dialogue language (2026-12-14): the conversation measures read Hebrew too."""

    def test_reply_openers_pronouns_and_why_how(self):
        self.assertTrue(F.picks_up("הקמפיין עולה הרבה כסף.", "נכון, ובכל זאת הוא מגיע לכולם."))
        self.assertTrue(F.picks_up("בגרמניה הקמפיין עבד.", "והקמפיין הזה ממומן היום בעוד מדינות."))    # a shared stem, with a prefix
        self.assertFalse(F.picks_up("בגרמניה הקמפיין עבד.", "שישה קריטריונים קובעים את הציון."))
        self.assertEqual(len(F.PERSON.findall("אני חושבת שאתם תסכימו, ושלנו יש תפקיד.")), 3)
        self.assertEqual(len(F.DEEP_Q.findall("ולמה דווקא גברים? כי קשה להם לבקש עזרה.")), 1)
        self.assertTrue(F.STOCK_OPEN.match("בדיוק, זה העניין."))

    def test_no_contraction_error_for_hebrew(self):
        self.assertTrue(F.is_hebrew("A: שלום, מה שלומך? B: בסדר, OK."))
        self.assertFalse(F.is_hebrew("A: Hello there. B: שלום."))

    def test_sentences_split_before_hebrew(self):
        self.assertEqual(len(F.split_sentences("זו ירידה דרמטית. והיא מראה שמניעה עובדת.")), 2)


class Arabic(unittest.TestCase):
    """Arabic (added 2026-12-23, untested on a real dialogue): read as Arabic, its punctuation as Latin, no English-only
    measures."""

    def test_language_and_punctuation(self):
        self.assertTrue(F.is_arabic("A: مرحبًا، كيف حالك؟ B: بخير، OK."))
        self.assertFalse(F.is_english("A: مرحبًا، كيف حالك؟"))
        self.assertEqual(F.text_language("שלום לכולם"), "he")
        self.assertEqual(F.text_language("مرحبًا بالجميع"), "ar")
        self.assertEqual(F.text_language("The hosts said that this is the end of the show."), "en")
        self.assertEqual(F.latin_punct("لماذا؟ لأن، ببساطة؛ هكذا."), "لماذا? لأن, ببساطة; هكذا.")

    def test_conversation_measures_read_arabic(self):
        self.assertTrue(F.picks_up("الحملة مكلفة جدًا.", "صحيح، ومع ذلك تصل إلى الجميع."))
        self.assertTrue(F.picks_up("في ألمانيا نجحت الحملة.", "والحملة هذه تموَّل اليوم في دول أخرى."))  # a shared stem, with a prefix
        self.assertEqual(len(F.PERSON.findall("أنا أعتقد أنكم ستوافقون، ونحن لنا دور.")), 3)
        self.assertEqual(len(F.DEEP_Q.findall(F.latin_punct("ولماذا الرجال بالذات؟ لأن طلب المساعدة صعب عليهم."))), 1)
        self.assertTrue(F.STOCK_OPEN.match("بالضبط، هذا هو الأمر."))
        self.assertEqual(len(F.split_sentences("هذا انخفاض كبير. وهو يبيّن أن الوقاية تنجح.")), 2)

    def test_latin_letters_warn_in_arabic(self):
        _, warn = F.check_turn_text([(1, "A", "هذا ما يسمى empowerment في العمل الاجتماعي."), (1, "B", "صحيح، التمكين.")])
        self.assertTrue(any("Latin letters in an Arabic dialogue: empowerment" in w for w in warn), warn)

    def test_dialogue_file_order(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "dialogue").mkdir()
            self.assertIsNone(F.find_dialogue(work))
            (work / "dialogue" / "dialogue.txt").write_text("[B0]\nA: Hi.\n", encoding="utf-8")
            self.assertEqual(F.find_dialogue(work).name, "dialogue.txt")
            (work / "dialogue" / "dialogue_ar.txt").write_text("[B0]\nA: مرحبًا.\n", encoding="utf-8")
            self.assertEqual(F.find_dialogue(work).name, "dialogue_ar.txt")
            (work / "dialogue" / "dialogue_he.txt").write_text("[B0]\nA: שלום.\n", encoding="utf-8")
            self.assertEqual(F.find_dialogue(work).name, "dialogue_he.txt")


class AnyLanguage(unittest.TestCase):
    """A source in any language (2026-12-23): its language is told, its size and numbers read right, and a translated
    script isn't faulted for quotes, key phrases or names it can't hold word for word."""

    def test_languages_told_from_the_text(self):
        samples = {"Les États-providence sont différents dans les pays du Nord et pour les autres.": "fr",
                   "Los estados de bienestar son distintos en los países del norte y por eso.": "es",
                   "Der Wohlfahrtsstaat ist nicht überall gleich, und das ist auch gut so.": "de",
                   "Государство всеобщего благосостояния существует в разных формах.": "ru",
                   "Держава загального добробуту існує в різних формах.": "uk",
                   "福利国家在不同国家有不同的形式。": "zh", "福祉国家は国によって異なる形をとります。": "ja",
                   "دولت رفاه در کشورهای مختلف شکل‌های گوناگونی دارد و پژوهش": "fa", "Η κοινωνική πολιτική": "el",
                   "The study shows that welfare states are not the same.": "en", "שלום לכולם": "he"}
        for text, code in samples.items():
            self.assertEqual(F.detect_language(text), code, text)
        self.assertEqual(F.alphabet_of("fr"), F.alphabet_of("en"))
        self.assertNotEqual(F.alphabet_of("ru"), F.alphabet_of("en"))

    def test_words_without_spaces(self):
        self.assertEqual(F.words_of("福利国家在不同国家有不同的形式。"), 9)       # 15 characters / 1.7
        self.assertEqual(F.words_of("Two words"), 2)
        self.assertEqual(F.words_of("Le mot 福利国家"), 4)

    def test_number_formats(self):
        self.assertEqual(sorted(F.number_values("20,5 % und 1.234.567 Euro, 1 234 personnes, 3,14")),
                         [3.14, 20.5, 1234.0, 1234567.0])
        self.assertEqual(sorted(F.number_values("1,234 people in 2010")), [1234.0, 2010.0])
        self.assertEqual(F.new_facts("Le taux est de 20,5 %.", "The rate is 20.5 percent.")[0], [])

    def test_sentences_in_any_alphabet(self):
        self.assertEqual(F.split_sentences("Это первое. Это второе."), ["Это первое.", "Это второе."])
        self.assertEqual(F.split_sentences("第一句。第二句。"), ["第一句。", "第二句。"])
        self.assertEqual(len(F.split_sentences("See e.g. this one. Next.")), 2)

    def test_translated_script_quotes_and_names(self):
        heard = [(1, "A", 'Esping-Andersen calls them "three worlds of welfare capitalism", and Sweden is one.')]
        whole = [(1, "Esping-Andersen parle des « trois mondes de l'État-providence » et la Suède en fait partie pour les "
                     "auteurs.")]
        self.assertIn("the script is in English, the source in French", F.translation_note(heard, whole))
        self.assertIsNone(F.translation_note(heard, [(1, "Esping-Andersen speaks of the three worlds of the welfare "
                                                         "state, and that is the main idea of the book.")]))
        self.assertEqual(F.new_facts("אספינג-אנדרסן מדבר על שלושה עולמות", "Esping-Andersen and Sweden")[1], [])
        self.assertEqual(F.new_facts("Esping-Andersen parle de la Suède et du Danemark.", "Esping-Andersen and Norway")[1],
                         ["Norway"])        # one alphabet: a new name is still caught

    def test_prompt_for_any_source(self):
        top, end = F.language_lines("en", "Государство всеобщего благосостояния существует в разных формах.")
        self.assertIn("The source below is in Russian: translate as you write", top[1])
        self.assertEqual(end[-1], "REMINDER: write the script in English only, although the source above is in Russian.")
        top, _ = F.language_lines("he", "Kiswahili ni lugha ya Afrika Mashariki.")
        self.assertIn("The source below is in another language than Hebrew: translate as you write", top[1])
        self.assertIn("Any part of the source in yet another language is translated into Hebrew as well.", top[1])


class QwenNotes(unittest.TestCase):
    def test_notes_tsv_with_header_and_comments(self):
        self.assertEqual(R.load_notes("turn\tnote\n# a comment\n1\tsurprised question\n\n3\tlanding the conclusion\n"),
                         {1: "surprised question", 3: "landing the conclusion"})

    def test_turn_without_note_is_refused(self):
        with self.assertRaises(ValueError):
            R.load_notes("1\tfine\n2\t\n")

    def test_repeated_turn_is_refused(self):
        with self.assertRaises(ValueError):
            R.load_notes("1\tfine\n1\tagain\n")

    def test_style_marks_give_notes_and_are_never_spoken(self):
        turns = R.parse_dialogue("[B1]\nA: {S:calm, explaining} Direct practice is work with clients.\nB: Right.\n")
        self.assertEqual(R.style_notes(turns), {1: "calm, explaining"})
        P = load("prepare_tts")
        self.assertEqual(P.prepare(turns[0][2], [], set()).strip(), "Direct practice is work with clients.")
        self.assertEqual(F.spoken_turn(turns[0][2]), "Direct practice is work with clients.")      # the checks don't count it

    def test_requests_use_turn_note_else_default(self):
        spoken = [(1, "A", "Hello."), (1, "B", "Hi."), (1, "A", "Hello.")]
        reqs = R.qwen_requests(spoken, {"A": "Vivian", "B": "Ryan"}, {2: "surprised"}, "relaxed", 1)
        self.assertEqual([(r["speaker"], r["instruct"]) for r in reqs], [("Vivian", "relaxed"), ("Ryan", "surprised"), ("Vivian", "relaxed")])
        self.assertEqual(reqs[0]["id"], reqs[2]["id"])          # same text, voice and note -> same cache file
        self.assertNotEqual(reqs[0]["id"], R.qwen_requests(spoken[:1], {"A": "Vivian"}, {1: "warm"}, "relaxed", 1)[0]["id"])


def tone(seconds, amp):
    """A 200 Hz square-ish tone at 24 kHz (16-bit samples)."""
    from array import array
    n = round(seconds * R.SR)
    return array("h", (amp if (i // 60) % 2 else -amp for i in range(n)))


def hush(seconds):
    from array import array
    return array("h", bytes(2 * round(seconds * R.SR)))


class JoinAudio(unittest.TestCase):
    def test_edges_trimmed_and_long_pause_shortened(self):
        x = hush(0.5) + tone(1.0, 8000) + hush(0.7) + tone(1.0, 8000) + hush(0.5)
        y = R.tidy_turn(x, edge=0.03, pause_from=0.3, keep=0.5)
        # 2 s of tone + 2 x 0.03 s edges + pause 0.3 + (0.7 - 0.3) * 0.5 = 0.5 s
        self.assertAlmostEqual(len(y) / R.SR, 2.0 + 0.06 + 0.5, delta=0.03)

    def test_short_pause_kept(self):
        x = tone(1.0, 8000) + hush(0.2) + tone(1.0, 8000)
        self.assertEqual(len(R.tidy_turn(x, edge=0.03)), len(x))

    def test_level_matches_quiet_and_loud_turns(self):
        quiet, _ = R.level_to(tone(1.0, 1000) + hush(1.0), -20)
        loud, _ = R.level_to(tone(1.0, 20000), -20)
        self.assertAlmostEqual(R.speech_level_db(quiet), -20, delta=0.3)     # the pause doesn't count
        self.assertAlmostEqual(R.speech_level_db(loud), -20, delta=0.3)

    def test_peak_cap(self):
        from array import array
        spiky = array("h", [200] * 24000)
        spiky[100] = 20000
        y, capped = R.level_to(spiky, -3)
        self.assertTrue(capped)
        self.assertLessEqual(max(abs(v) for v in y), round(0.95 * 32768) + 1)


if __name__ == "__main__":
    unittest.main()
