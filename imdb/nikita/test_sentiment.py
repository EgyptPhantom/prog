"""Vienībtesti: python -m unittest discover -s imdb/nikita -p "test_*.py" """
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report import xray_html  # noqa: E402
from sentiment import EXPERIMENTS, SentimentModel, clean_text, confident_errors, mark_negations  # noqa: E402

TEXTS = ["great movie, loved it", "awful and boring", "brilliant acting, wonderful", "worst film, waste of time",
         "really good fun", "terrible plot, bad acting"] * 5
LABELS = [1, 0, 1, 0, 1, 0] * 5


class CleanTest(unittest.TestCase):
    def test_html_and_case(self):
        self.assertEqual(clean_text("Great<br /><br />MOVIE  &amp; fun"), "great movie & fun")

    def test_contraction(self):
        self.assertEqual(clean_text("I didn't like it"), "i did not like it")

    def test_long_unclosed_tag_is_fast(self):
        clean_text("<" + "a" * 200_000)          # nedrīkst “uzkārties”

    def test_negations(self):
        self.assertEqual(mark_negations("not good at all. great"), "not neg_good neg_at neg_all . great")


class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        exp = next(e for e in EXPERIMENTS if e[0] == "E7")
        cls.model = SentimentModel(exp).fit(TEXTS, LABELS)

    def test_predictions(self):
        p = self.model.predict_proba(["loved it, brilliant", "awful waste of time"])
        self.assertGreater(p[0], 0.5)
        self.assertLess(p[1], 0.5)
        self.assertTrue(((p >= 0) & (p <= 1)).all())

    def test_svm_has_proba(self):
        exp = next(e for e in EXPERIMENTS if e[0] == "E5b")
        m = SentimentModel(exp).fit(TEXTS, LABELS)
        self.assertEqual(len(m.predict_proba(["great"])), 1)

    def test_huge_input_is_truncated(self):
        self.assertEqual(len(self.model.predict_proba(["great " * 100_000])), 1)

    def test_xray_escapes_html(self):
        page = xray_html(self.model, ["<script>alert(1)</script> 5<6 &amp;lt;b&amp;gt; great"], [1], [0.9], [0])
        self.assertNotIn("<script>", page)
        self.assertNotIn("<b>", page)
        self.assertIn("5&lt;6", page)

    def test_confident_errors(self):
        errs = confident_errors([0.99, 0.6, 0.1], [0, 0, 0], ["a", "b", "c"], k=3)
        self.assertEqual([e["index"] for e in errs], [0, 1])


if __name__ == "__main__":
    unittest.main()
