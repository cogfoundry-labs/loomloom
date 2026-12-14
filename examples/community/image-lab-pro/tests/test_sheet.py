"""Offline tests for scripts/sheet.py (the experiment contact sheet)."""
import copy
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE))
import generate as gen  # noqa: E402
import ledger as lg  # noqa: E402
import preflight as pf  # noqa: E402
import sheet as sh  # noqa: E402
from test_generate import FakeGateway, quiet  # noqa: E402
from test_m3 import PERSON_PLAN, ledger_select  # noqa: E402
from test_preflight import ADVISOR, Base, PLAN, make_experiment  # noqa: E402

ENV = {**os.environ, "PYTHONUTF8": "1"}


def payload(html: str) -> dict:
    m = re.search(r"const DATA = (.*?);\nconst \$ =", html, re.S)
    return json.loads(m.group(1))


class SheetTests(Base):
    def run_experiment(self, plan=None, n=4, gateway=None):
        exp = make_experiment(self.tmp, plan or PLAN)
        ledger_select(exp, n)
        fp = pf.run_preflight(exp, advisor=ADVISOR)["fingerprint"]
        gen.run_batch(exp, fp, gateway=gateway or FakeGateway(), poll_seconds=0.01, record_prices=False, log=quiet)
        return exp

    def test_the_sheet_holds_every_sample_with_values_cost_model_and_prompt(self):
        exp = self.run_experiment()
        html = sh.build_sheet(exp).read_text(encoding="utf-8")
        d = payload(html)
        self.assertEqual(d["dims"], ["camera", "lighting"])
        self.assertEqual(d["stats"]["images"], 4)
        self.assertEqual(len(d["rows"]), len([r for r in lg.load(exp / "ledger.json")["rows"] if r["status"] != "Removed"]))
        first = next(r for r in d["rows"] if r["samples"])
        smp = first["samples"][0]
        self.assertTrue(smp["file"].startswith("round-1/"))
        self.assertIn("Use the reference image", smp["prompt"])
        self.assertAlmostEqual(d["stats"]["cost"], 4 * 0.039, places=4)
        self.assertEqual(d["dim_values"]["camera"][:3], ["eye-level front", "three-quarter high", "low angle"])
        self.assertFalse(d["person"])

    def test_the_sheet_says_when_no_image_has_finished_yet(self):
        import argparse
        import contextlib
        import io
        self.build()
        self.assertFalse(sh.has_images(self.exp))
        a = argparse.Namespace(dir=str(self.exp), rows=None, cols=None, inline=False, out=None, selected="")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            sh.run(a)
        self.assertIn("contact sheet:", out.getvalue())
        self.assertIn("no image has finished yet", out.getvalue())
        self.assertTrue(sh.has_images(self.tmp / "nowhere"))                         # cannot tell: no false alarm

    def test_default_axes_and_explicit_axes(self):
        exp = self.run_experiment()
        d = payload(sh.build_sheet(exp).read_text(encoding="utf-8"))
        self.assertEqual((d["default_rows"], d["default_cols"]), ("camera", "lighting"))
        d = payload(sh.build_sheet(exp, "lighting", "none", out=self.tmp / "x.html").read_text(encoding="utf-8"))
        self.assertEqual((d["default_rows"], d["default_cols"]), ("lighting", "none"))
        with self.assertRaises(sh.SheetError):
            sh.build_sheet(exp, "nope", None)

    def test_hostile_cell_text_cannot_become_html(self):
        exp = self.run_experiment(n=1)
        led = lg.load(exp / "ledger.json")
        evil = '</script><img src=x onerror=alert(1)>'
        led["rows"][0]["notes"] = evil
        led["rows"][0]["params"]["camera"] = evil
        led["attempts"][0]["error"] = evil
        lg.save(exp / "ledger.json", led)
        html = sh.build_sheet(exp).read_text(encoding="utf-8")
        self.assertNotIn(evil, html)
        self.assertNotIn("</script><img", html)
        self.assertEqual(html.count("</script>"), 1)                       # only the real closing tag
        self.assertEqual(payload(html)["rows"][0]["notes"], evil)           # the data itself round-trips intact

    def test_failed_and_unknown_samples_become_placeholders_with_the_reason(self):
        gw = FakeGateway(lambda n, b: (0, {}, "TimeoutError") if n == 2 else None, fail_reasons={"req-1": "boom"})
        exp = self.run_experiment(n=3, gateway=gw)
        d = payload(sh.build_sheet(exp).read_text(encoding="utf-8"))
        statuses = sorted(s["status"] for r in d["rows"] for s in r["samples"])
        self.assertEqual(statuses, ["Completed", "Failed", "Unknown"])
        self.assertEqual(d["stats"]["problems"], 2)
        bad = [s for r in d["rows"] for s in r["samples"] if s["status"] != "Completed"]
        self.assertTrue(all(s["error"] for s in bad))

    def test_person_experiments_get_a_local_only_banner_and_no_inline_sheet(self):
        person = copy.deepcopy(PERSON_PLAN)
        person["consent_acknowledged"] = "2026-10-07T10:00:00"
        exp = self.run_experiment(person, n=1)
        self.assertTrue(payload(sh.build_sheet(exp).read_text(encoding="utf-8"))["person"])
        with self.assertRaises(sh.SheetError) as cm:
            sh.build_sheet(exp, inline=True)
        self.assertIn("acknowledge-person --publish", str(cm.exception))
        plan = json.loads((exp / "plan.json").read_text(encoding="utf-8"))
        plan["publish_consent_acknowledged"] = "2026-10-07T10:05:00"            # the separate yes to publishing lifts it
        (exp / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        self.assertTrue(sh.build_sheet(exp, inline=True, out=self.tmp / "inline.html").exists())

    def test_inline_embeds_the_images_for_a_normal_experiment(self):
        exp = self.run_experiment(n=2)
        d = payload(sh.build_sheet(exp, inline=True, out=self.tmp / "inline.html").read_text(encoding="utf-8"))
        files = [s["file"] for r in d["rows"] for s in r["samples"]]
        self.assertTrue(all(f.startswith("data:image/png;base64,") for f in files))

    def test_jpeg_images_from_recovered_runs_are_embedded_with_their_type(self):
        exp = self.run_experiment(n=1)
        led = lg.load(exp / "ledger.json")
        a = led["attempts"][0]
        old = exp / a["file"]
        new = old.with_suffix(".jpg")
        old.replace(new)
        a["file"] = a["file"].replace(".png", ".jpg")
        lg.save(exp / "ledger.json", led)
        d = payload(sh.build_sheet(exp, inline=True, out=self.tmp / "j.html").read_text(encoding="utf-8"))
        self.assertTrue(d["rows"][0]["samples"][0]["file"].startswith("data:image/jpeg;base64,"))

    def test_selected_ids_are_highlighted_and_the_cli_builds_the_page(self):
        exp = self.run_experiment(n=1)
        r = subprocess.run([sys.executable, str(SCRIPTS / "image.py"), "sheet", "--dir", str(exp),
                            "--selected", " r001 "], capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("contact sheet:", r.stdout)
        d = payload((exp / "contact-sheet.html").read_text(encoding="utf-8"))
        self.assertEqual(d["selected"], ["r001"])
        typo = subprocess.run([sys.executable, str(SCRIPTS / "image.py"), "sheet", "--dir", str(exp), "--selected", "r001,r999"],
                              capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(typo.returncode, 2)                                   # a picked id that matches nothing is refused
        self.assertIn("r999", typo.stderr)
        bad = subprocess.run([sys.executable, str(SCRIPTS / "image.py"), "sheet", "--dir", str(exp), "--rows", "zzz"],
                             capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(bad.returncode, 2)
        self.assertNotIn("Traceback", bad.stderr)

    def test_after_a_run_the_sheet_and_the_workbook_are_rebuilt_for_experiments_only(self):
        import experiment as ex
        exp = self.run_experiment(n=2)
        self.assertFalse((exp / "contact-sheet.html").exists())             # run_batch alone is only the engine
        out = ex.after_run(exp)
        self.assertEqual(out["sheet"], exp / "contact-sheet.html")
        self.assertTrue((exp / "contact-sheet.html").exists())
        self.assertEqual(payload((exp / "contact-sheet.html").read_text(encoding="utf-8"))["stats"]["images"], 2)
        q = self.tmp / "quick"
        qq = ex.build_quick("a cat", "e-commerce product photo", 1, q)
        gen.run_batch(q, qq["fingerprint"], gateway=FakeGateway(), poll_seconds=0.01, record_prices=False, log=quiet)
        self.assertEqual(ex.after_run(q), {"sheet": None, "workbook": None})
        self.assertFalse((q / "contact-sheet.html").exists())

    def test_quick_mode_folders_have_no_experiment_sheet_but_can_still_be_built(self):
        import experiment as ex
        out = self.tmp / "q"
        q = ex.build_quick("a cat", "e-commerce product photo", 2, out)
        gen.run_batch(out, q["fingerprint"], gateway=FakeGateway(), poll_seconds=0.01, record_prices=False, log=quiet)
        d = payload(sh.build_sheet(out).read_text(encoding="utf-8"))          # no dimensions: a flat grid by model
        self.assertEqual(d["dims"], [])
        self.assertEqual(d["default_rows"], "model")
        self.assertEqual(d["stats"]["images"], 2)



TREND_SHEET = {
    "schema_version": 1, "brief_digest": "test",
    "research": {"provider": "agent-web-search", "method": "3 questions", "retrieved_at": "2026-12-13", "limits": None},
    "trends": [{"id": "t1", "name": "Cozy reading nooks", "stage": "growing", "evidence_strength": "strong",
                "basis": "observed pattern", "relevance": "high", "visual_mechanism": "soft lamp light",
                "adaptation": "a child in a window seat", "avoid": "brand frames",
                "sources": [{"url": "https://example.com/a", "title": "Article A", "kind": "trade press", "published": "2026-11-01"},
                            {"url": "javascript:alert(1)", "title": "Bad link", "kind": "blog", "observed_at": "2026-12-13",
                             "window": "undated"}]}]}


def direction_plan(trend_link=None, trends_file="trends.json"):
    vals = [{"value": "1 Your brief", "fragment": "f"}, {"value": "2 Nook", "fragment": "f"}, {"value": "3 Maps", "fragment": "f"}]
    if trend_link is not None:
        vals[1]["trend"] = trend_link
    plan = {"dimensions": {"direction": vals}}
    if trends_file:
        plan["research"] = {"trends_file": trends_file}
    return plan


class ProvenanceTests(Base):
    def exp_dir(self):
        d = self.tmp / "brief" / "exp"
        d.mkdir(parents=True)
        return d

    def test_each_direction_is_labelled_brief_trend_or_original_with_sources(self):
        exp = self.exp_dir()
        (exp / "trends.json").write_text(json.dumps(TREND_SHEET), encoding="utf-8")
        p = sh.build_provenance(exp, direction_plan({"id": "t1", "name": "Cozy reading nooks"}))
        by = p["by_direction"]
        self.assertEqual(by["1 Your brief"]["source"], "brief")
        self.assertEqual(by["3 Maps"]["source"], "original")
        t = by["2 Nook"]
        self.assertEqual(t["source"], "trend")
        self.assertEqual(t["trend"]["name"], "Cozy reading nooks")
        self.assertEqual(t["trend"]["evidence_strength"], "strong")
        self.assertEqual(t["trend"]["sources"][0]["url"], "https://example.com/a")
        self.assertIsNone(t["trend"]["sources"][1]["url"])            # only http(s) links are kept
        self.assertEqual(t["trend"]["sources"][1]["window"], "undated")
        self.assertEqual(p["research"]["retrieved_at"], "2026-12-13")
        self.assertFalse(t["trend"]["restraint"])

    def test_a_restraint_trend_is_marked(self):
        exp = self.exp_dir()
        quiet = copy.deepcopy(TREND_SHEET)
        quiet["trends"][0]["restraint"] = True
        (exp / "trends.json").write_text(json.dumps(quiet), encoding="utf-8")
        self.assertTrue(sh.build_provenance(exp, direction_plan({"id": "t1"}))["by_direction"]["2 Nook"]["trend"]["restraint"])

    def test_the_trend_sheet_is_found_next_to_the_experiment_or_in_its_parent(self):
        exp = self.exp_dir()
        (exp.parent / "trends.json").write_text(json.dumps(TREND_SHEET), encoding="utf-8")
        p = sh.build_provenance(exp, direction_plan({"id": "t1"}))
        self.assertTrue(p["trends_file"].endswith("trends.json"))
        self.assertEqual(p["by_direction"]["2 Nook"]["source"], "trend")

    def test_an_explicit_trends_file_wins(self):
        exp = self.exp_dir()
        other = self.tmp / "elsewhere.json"
        other.write_text(json.dumps(TREND_SHEET), encoding="utf-8")
        p = sh.build_provenance(exp, direction_plan({"id": "t1"}, trends_file=None), trends_file=other)
        self.assertEqual(p["trends_file"], str(other))

    def test_a_trend_id_missing_from_the_sheet_is_reported_not_hidden(self):
        exp = self.exp_dir()
        (exp / "trends.json").write_text(json.dumps(TREND_SHEET), encoding="utf-8")
        lab = sh.build_provenance(exp, direction_plan({"id": "t9", "name": "Gone"}))["by_direction"]["2 Nook"]
        self.assertEqual(lab["source"], "trend")
        self.assertIn("t9", lab["problem"])

    def test_refusals_no_direction_dimension_or_no_trend_sheet(self):
        exp = self.exp_dir()
        with self.assertRaises(sh.SheetError):
            sh.build_provenance(exp, {"dimensions": {"camera": ["a", "b"]}})
        with self.assertRaisesRegex(sh.SheetError, "no Trend Sheet"):
            sh.build_provenance(exp, direction_plan({"id": "t1"}))
        # no trend-led direction: no sheet needed, everything is brief or original
        p = sh.build_provenance(exp, direction_plan(None, trends_file=None))
        self.assertEqual({v["source"] for v in p["by_direction"].values()}, {"brief", "original"})

    def test_the_sheet_carries_provenance_only_when_asked_and_escapes_it(self):
        exp = SheetTests.run_experiment(self)
        plan = json.loads((exp / "plan.json").read_text(encoding="utf-8"))
        plan["dimensions"]["direction"] = direction_plan({"id": "t1"})["dimensions"]["direction"]
        plan["research"] = {"trends_file": "trends.json"}
        (exp / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        evil = copy.deepcopy(TREND_SHEET)
        evil["trends"][0]["name"] = "</script><script>alert(1)</script>"
        (exp / "trends.json").write_text(json.dumps(evil), encoding="utf-8")
        self.assertIsNone(payload(sh.build_sheet(exp).read_text(encoding="utf-8"))["provenance"])
        html = sh.build_sheet(exp, provenance=True).read_text(encoding="utf-8")
        self.assertNotIn("<script>alert", html)
        d = payload(html)
        self.assertEqual(d["provenance"]["by_direction"]["2 Nook"]["trend"]["name"], evil["trends"][0]["name"])

    def test_a_missing_trends_file_and_odd_sheet_shapes_are_handled(self):
        exp = self.exp_dir()
        with self.assertRaises(sh.SheetError):
            sh.build_provenance(exp, direction_plan(), trends_file=self.tmp / "nope.json")   # no trend-led direction, still an error
        odd = copy.deepcopy(TREND_SHEET)
        odd["trends"][0]["sources"] = 5                                         # not a list: no crash, no sources
        (exp / "trends.json").write_text(json.dumps(odd), encoding="utf-8")
        self.assertEqual(sh.build_provenance(exp, direction_plan({"id": "t1"}))["by_direction"]["2 Nook"]["trend"]["sources"], [])
        p = sh.build_provenance(exp, direction_plan({"id": ["t1"]}))           # an unhashable id is reported, not a crash
        self.assertIn("problem", p["by_direction"]["2 Nook"])

    def test_cli_refuses_trends_without_provenance(self):
        import argparse
        import contextlib
        import io
        exp = self.exp_dir()
        a = argparse.Namespace(dir=str(exp), rows=None, cols=None, inline=False, out=None, selected="",
                               provenance=False, trends="x.json")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(sh.run(a), 2)
        self.assertIn("--trends only goes with --provenance", err.getvalue())


if __name__ == "__main__":
    unittest.main()
