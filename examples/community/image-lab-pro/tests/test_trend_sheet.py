"""scripts/trend_sheet.py and the trend_use rule: every trend source says what it supports, and every trend link is traced to the prompt."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import ledger as lg  # noqa: E402
import matrix as mx  # noqa: E402
import trend_sheet as ts  # noqa: E402

SRC = {"url": "https://a.example/x", "title": "A", "kind": "trade press", "published": "2026-01-12", "read": "full", "supports": "Mismatched letters are spreading."}
TREND = {"id": "t1", "name": "Type collage", "evidence_strength": "strong", "visual_mechanism": "Each letter comes from a different source.",
         "adaptation": "The headline built from separately appliqued fabric patches.", "avoid": "Paper cut-outs.",
         "traits": {"ground": "coarse canvas", "medium": "applique", "layout": "headline big", "type": "mismatched letters", "density": "busy", "palette": "red"},
         "sources": [SRC, dict(SRC, url="https://www.b.example/y", title="B")]}
SHEET = {"schema_version": 1, "trends": [TREND]}
FRAG = "Huge letters, each one a separately appliqued fabric patch in a different cloth, the woman small. Keep out: no paper"
USE = [{"from": "separately appliqued fabric patches", "prompt": "each one a separately appliqued fabric patch in a different cloth"}]


def plan(value_extra=None, research=True):
    v = {"value": "2 Collage", "fragment": FRAG, "trend": {"id": "t1", "name": "Type collage"}, "trend_use": USE}
    v.update(value_extra or {})
    p = {"schema_version": mx.SCHEMA_VERSION, "brief": "a poster", "intent": "poster / flyer",
         "dimensions": {"direction": ["1 Your brief", v], "aspect": ["3:4"]}}
    if research:
        p["research"] = {"trends_file": "trends.json"}
    return p


class SheetRules(unittest.TestCase):
    def test_a_complete_sheet_passes(self):
        self.assertEqual(ts.sheet_errors(SHEET), [])

    def test_each_source_must_say_what_it_supports_and_how_much_was_read(self):
        bad = copy.deepcopy(SHEET)
        del bad["trends"][0]["sources"][0]["supports"]
        bad["trends"][0]["sources"][1]["read"] = "skimmed"
        errs = ts.sheet_errors(bad)
        self.assertTrue(any("source 1: `supports` is required" in e for e in errs))
        self.assertTrue(any("source 2: `read` is required" in e for e in errs))

    def test_a_quote_is_short_and_supports_is_a_paraphrase_not_an_excerpt(self):
        bad = copy.deepcopy(SHEET)
        bad["trends"][0]["sources"][0]["quote"] = " ".join(["word"] * 15)
        bad["trends"][0]["sources"][1]["supports"] = "x" * 400
        errs = ts.sheet_errors(bad)
        self.assertTrue(any("at most 14 words" in e for e in errs))
        self.assertTrue(any("one-line paraphrase" in e for e in errs))
        ok = copy.deepcopy(SHEET)
        ok["trends"][0]["sources"][0]["quote"] = "letters from everywhere"
        self.assertEqual(ts.sheet_errors(ok), [])

    def test_strong_needs_two_sites_both_read_in_full(self):
        one_site = copy.deepcopy(SHEET)
        one_site["trends"][0]["sources"][1]["url"] = "https://a.example/z"          # the same site twice is not independent
        self.assertTrue(any("`strong` needs two sources" in e for e in ts.sheet_errors(one_site)))
        partial = copy.deepcopy(SHEET)
        partial["trends"][0]["sources"][1]["read"] = "partial"
        self.assertTrue(any("`strong` needs two sources" in e for e in ts.sheet_errors(partial)))
        partial["trends"][0]["evidence_strength"] = "moderate"
        self.assertEqual(ts.sheet_errors(partial), [])

    def test_the_from_end_must_be_words_of_the_trend(self):
        self.assertEqual(ts.use_errors(plan()["dimensions"]["direction"][1], TREND), [])
        v = plan({"trend_use": [{"from": "words I made up", "prompt": "the woman small"}]})["dimensions"]["direction"][1]
        self.assertTrue(any("`from` 'words I made up' is not in trend 't1'" in e for e in ts.use_errors(v, TREND)))
        v = plan({"trend_use": [{"from": "COARSE  canvas", "prompt": "the woman small"}]})["dimensions"]["direction"][1]
        self.assertEqual(ts.use_errors(v, TREND), [])                               # traits count; case and spacing do not


class PlanRule(unittest.TestCase):
    def test_a_trend_led_value_needs_trend_use(self):
        p = plan()
        del p["dimensions"]["direction"][1]["trend_use"]
        self.assertTrue(any("needs trend_use" in e for e in mx.validate_plan(p)))
        self.assertEqual(mx.validate_plan(plan()), [])

    def test_the_prompt_end_must_be_words_of_the_fragment(self):
        p = plan({"trend_use": [{"from": "separately appliqued fabric patches", "prompt": "letters cut from paper"}]})
        self.assertTrue(any("`prompt` 'letters cut from paper' is not in this value's fragment" in e for e in mx.validate_plan(p)))
        p = plan({"trend_use": [{"from": "x"}]})
        self.assertTrue(any("needs text `from` and `prompt`" in e for e in mx.validate_plan(p)))
        p = plan({"trend": None})
        self.assertTrue(any("trend_use without a trend link" in e for e in mx.validate_plan(p)))

    def test_trend_use_never_changes_the_plan_hash(self):
        p = plan()
        q = copy.deepcopy(p)
        q["dimensions"]["direction"][1]["trend_use"] = [{"from": "x", "prompt": "y"}]
        self.assertEqual(lg.plan_hash(p), lg.plan_hash(q))


class BriefUse(unittest.TestCase):
    def brief_plan(self, use):
        p = plan()
        p["dimensions"]["direction"][0] = {"value": "1 Your brief", "fragment": "Warm rice-white linen, a big serif headline", "brief_use": use}
        return p

    def test_the_prompt_end_must_be_in_the_fragment(self):
        self.assertEqual(mx.validate_plan(self.brief_plan([{"from": "rice white", "prompt": "warm rice-white linen"}])), [])
        errs = mx.validate_plan(self.brief_plan([{"from": "rice white", "prompt": "olive linen"}]))
        self.assertTrue(any("brief_use 1: `prompt` 'olive linen' is not in this value's fragment" in e for e in errs))
        self.assertTrue(any("needs text `from` and `prompt`" in e for e in mx.validate_plan(self.brief_plan([{"from": "x"}]))))

    def test_brief_file_is_a_relative_path_and_never_changes_the_hash(self):
        p = self.brief_plan([{"from": "rice white", "prompt": "warm rice-white linen"}])
        q = copy.deepcopy(p)
        q["brief_file"] = "brief.txt"
        del q["dimensions"]["direction"][0]["brief_use"]
        self.assertEqual(lg.plan_hash(p), lg.plan_hash(q))
        q["brief_file"] = "../secret.txt"
        self.assertTrue(any("brief_file must be a relative path" in e for e in mx.validate_plan(q)))

    def test_the_from_end_must_be_words_of_the_brief_file(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        (tmp / "brief.txt").write_text("A poster. Palette: warm rice white,\n peony blue.", encoding="utf-8")
        p = self.brief_plan([{"from": "Warm  Rice white", "prompt": "warm rice-white linen"}, {"from": "neon green", "prompt": "a big serif headline"}])
        p["brief_file"] = "brief.txt"
        errs = ts.brief_use_errors(p, tmp)
        self.assertEqual(len(errs), 1)
        self.assertIn("`from` 'neon green' is not in brief.txt", errs[0])
        p["brief_file"] = "missing.txt"
        self.assertIn("was not found", ts.brief_use_errors(p, tmp)[0])
        del p["brief_file"]                                                         # without a brief file the plan's own brief is the text
        self.assertEqual(len(ts.brief_use_errors(p, tmp)), 2)


class CheckCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def check(self, p, sheet):
        (self.tmp / "plan.json").write_text(json.dumps(p), encoding="utf-8")
        if sheet is not None:
            (self.tmp / "trends.json").write_text(json.dumps(sheet), encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPTS / "image.py"), "check", "--plan", str(self.tmp / "plan.json")],
                              capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})

    def test_check_reports_every_trend_problem_and_passes_a_traced_plan(self):
        r = self.check(plan(), SHEET)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Trend Sheet OK", r.stderr)
        bad = copy.deepcopy(SHEET)
        del bad["trends"][0]["sources"][0]["supports"]
        r = self.check(plan({"trend_use": [{"from": "not in the sheet", "prompt": "the woman small"}]}), bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL: Trend Sheet: trends.json: trend 't1' source 1: `supports` is required", r.stderr)
        self.assertIn("`from` 'not in the sheet' is not in trend 't1'", r.stderr)

    def test_a_missing_sheet_or_unknown_trend_fails(self):
        r = self.check(plan(), None)
        self.assertEqual(r.returncode, 1)
        self.assertIn("was not found", r.stderr)
        r = self.check(plan({"trend": {"id": "t9"}}), SHEET)
        self.assertIn("links trend 't9', which is not in trends.json", r.stderr)


if __name__ == "__main__":
    unittest.main()
