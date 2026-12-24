import unittest
from types import SimpleNamespace as Page

from ai import chat, study, teacher
from auth import service
from documents import extract
from voice import tts


class StudyTests(unittest.TestCase):
    def test_valid_question_keeps_the_right_answer(self):
        data = {"questions": [{"question": "Q?", "options": ["w", "x", "y", "z"], "correct": 2}]}
        out = study.clean_questions(data)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["options"][out[0]["correct"]], "y")

    def test_bad_questions_are_dropped(self):
        bad = [
            {"question": "Q", "options": ["a", "a", "b", "c"], "correct": 0},
            {"question": "Q", "options": ["a", "b", "c"], "correct": 0},
            {"question": "Q", "options": ["a", "b", "c", "d"], "correct": 7},
            {"question": "", "options": ["a", "b", "c", "d"], "correct": 0},
            "not a dict",
        ]
        self.assertEqual(study.clean_questions({"questions": bad}), [])

    def test_summary_survives_junk(self):
        summary = study.clean_summary({"summary": "oops"})
        self.assertEqual(summary["short"], "")
        self.assertEqual(summary["key_points"], [])


class ChatTests(unittest.TestCase):
    pages = [Page(page_number=1, extracted_text="Plants need sunlight"),
             Page(page_number=2, extracted_text="The Deputy Tahsildar signs certificates")]

    def test_finds_matching_page(self):
        self.assertEqual(chat.retrieve(self.pages, "who signs the certificate", 1)[0].page_number, 2)

    def test_falls_back_to_first_pages(self):
        self.assertEqual(chat.retrieve(self.pages, "zzz qqq", 1)[0].page_number, 1)


class OtherTests(unittest.TestCase):
    def test_diagram_cleaning(self):
        self.assertTrue(teacher.clean_diagram("```dot\ndigraph { a -> b }\n```").startswith("digraph"))
        self.assertEqual(teacher.clean_diagram('digraph { a [href="http://x"] }'), "")
        self.assertEqual(teacher.clean_diagram("hello"), "")
        self.assertEqual(teacher.clean_diagram(None), "")

    def test_speech_text_has_no_markdown(self):
        text = tts.speech_text("**Bold** text", "- item\n[link](http://x)")
        self.assertNotIn("*", text)
        self.assertNotIn("http", text)

    def test_text_cleaning(self):
        self.assertEqual(extract.clean("  a   b \n\n c "), "a b\nc")

    def test_sign_up_rules(self):
        with self.assertRaises(ValueError):
            service.register("", "a@b.co", "longenough1")
        with self.assertRaises(ValueError):
            service.register("Asha", "not-an-email", "longenough1")
        with self.assertRaises(ValueError):
            service.register("Asha", "a@b.co", "short")


if __name__ == "__main__":
    unittest.main()