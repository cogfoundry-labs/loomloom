"""Which models an automatic pick may use, which only a user may name, and which are refused (model-catalog.yaml `availability`),
plus the limits of the models added 2026-12-16."""
import argparse
import contextlib
import copy
import datetime
import io
import json
import unittest
from unittest import mock

from test_preflight import ADVISOR, PLAN, Base, make_experiment, ex, pf  # noqa: E402
import generate as gen  # noqa: E402
import matrix as mx  # noqa: E402

il = pf.il
# No model in the real catalog is switched off since Nano Banana 3 was switched on (2026-12-18), so these tests switch it
# off themselves (catalog_with_off) to keep checking that an off model is refused everywhere.
OFF = "google/gemini-nano-banana-3"
OFF_NOTE = "CogFoundry has not published its input settings yet"
MANUAL = "azure/mai-image-2.7-flash"
_real_catalog = il.load_model_catalog


def catalog_with_off() -> dict:
    cat = _real_catalog()
    cat[OFF] = {**cat[OFF], "availability": "off", "availability_note": OFF_NOTE}
    return cat
MAI = "azure/mai-image-2.7"
SUN26 = "openai/gpt-image-2.6-sunburst"


def text_plan(strategy):
    plan = copy.deepcopy(PLAN)
    plan["references"] = []
    plan.pop("prompt", None)
    plan["model_strategy"] = strategy
    return plan


def select(exp, n):
    path = exp / "ledger.json"
    ledger = json.loads(path.read_text(encoding="utf-8"))
    for i, r in enumerate(ledger["rows"]):
        r["selected"] = i < n
    path.write_text(json.dumps(ledger), encoding="utf-8")
    (exp / "experiment.xlsx").unlink()                        # the ledger alone decides what is ticked


class Availability(Base):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(il, "load_model_catalog", catalog_with_off)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.adv = pf.Advisor(PLAN["intent"])                 # built on the catalog with OFF switched off

    def dies(self, fn, *a):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            fn(*a)
        return err.getvalue()

    def test_automatic_picks_never_use_a_manual_or_off_model(self):
        for p in il.load_policy():
            for n in il.COUNTS:
                used = {a["model"] for a in il.plan_for(p["intent"], n)["allocation"]}
                self.assertFalse(used & {OFF, MANUAL}, (p["intent"], n))
            adv = pf.Advisor(p["intent"])
            self.assertFalse(set(adv.top_models(99)) & {OFF, MANUAL})
            self.assertIsNone(adv.best({OFF, MANUAL}))        # not even as the least-bad choice

    def test_the_least_bad_fallback_skips_them_too(self):
        rows = [{**r, "disqualified": True} for r in self.adv.ranked]
        self.assertNotIn(il._primary(rows)["model"], (OFF, MANUAL))

    def test_a_manual_model_runs_when_named_and_an_off_model_is_refused_with_the_reason(self):
        self.assertEqual(il.plan_for("generic", 2, [MANUAL])["allocation"][0]["model"], MANUAL)
        self.assertIn("not published its input settings", self.dies(il.plan_for, "generic", 2, [OFF]))
        self.assertIn("switched off", self.dies(il._parse_alloc, f"{OFF}:1:1K:-", il.load_model_catalog()))
        src = self.tmp / "p.json"
        src.write_text(json.dumps(text_plan("fixed:" + OFF)), encoding="utf-8")
        with self.assertRaisesRegex(mx.PlanError, "switched off"):
            ex.build_experiment(src, self.tmp / "o", dry_run=True)

    def test_preflight_refuses_an_off_model_typed_into_a_row(self):
        for model, ready in ((OFF, 0), (MANUAL, 1)):
            exp = make_experiment(self.tmp / model.replace("/", "-"), text_plan("fixed:" + model))
            select(exp, 1)
            rep = pf.run_preflight(exp, advisor=self.adv)
            self.assertEqual(rep["ready"], ready, rep["issues"])
        self.assertNotIn(OFF, il.usable_models(il.load_model_catalog()))          # nor offered in the workbook

    def test_a_manual_or_off_model_does_not_move_the_tiers_of_the_others(self):
        cat, arena = il.load_model_catalog(), il.load_arena_scores()
        self.assertIn(OFF, arena["models"])
        scores = il.arena_scores_for(cat, arena)
        self.assertNotIn(OFF, scores)
        without = {**arena, "models": {m: v for m, v in arena["models"].items() if m != OFF}}
        self.assertEqual(scores, il.arena_scores_for(cat, without))

    def test_every_automatic_model_has_all_its_scores(self):
        arena = il.load_arena_scores()["models"]
        for m, e in il.load_model_catalog().items():
            if il.availability(e) == "auto":
                self.assertEqual(set(arena[m]), set(il.DIMENSIONS), m)
            else:
                self.assertTrue(e.get("availability_note"), m)


class NewModels(Base):
    def test_mai_sizes_stay_inside_its_documented_limits(self):
        entry = il.load_model_catalog()[MAI]
        for ratio in ("1:1", "4:5", "16:9", "9:16", "2:1", "21:9", "3:1", "5:1"):
            w, h = il._wh(ADVISOR.size_for(MAI, ratio)["token"])
            self.assertGreaterEqual(min(w, h), 768, ratio)
            self.assertLessEqual(w * h, 4194304, ratio)
        for asked in ("2048x512", "512x2048", "4096x4096", "640x640", "8000x400"):
            w, h = il._wh(il.pick_size([asked], entry)["token"])
            self.assertTrue(il._size_fits(w, h, entry), (asked, w, h))

    def test_an_explicit_size_outside_the_limits_is_corrected(self):
        cat = il.load_model_catalog()
        for asked in ("2048x512", "4096x4096"):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                got = il._parse_alloc(f"{MAI}:1:{asked}:-", cat)[0]["size"]
            self.assertTrue(il._size_fits(*il._wh(got), cat[MAI]), got)
            self.assertIn("<= 4194304 px", err.getvalue())

    def test_requests_carry_only_the_fields_the_schemas_declare(self):
        cat = il.load_model_catalog()
        for m in (MAI, MANUAL, SUN26):
            body = gen.build_request({"id": "r001", "model": m, "prompt": "p", "size": "1024x1024", "aspect_ratio": "1:1",
                                      "quality": "medium", "references": []}, cat, self.tmp)
            want = {"model", "prompt", "size"} | ({"quality"} if m == SUN26 else set())
            self.assertEqual(set(body), want, m)

    def test_mai_takes_png_and_jpeg_photos_but_not_webp(self):
        support = pf.load_reference_support()
        for name, head, ok in (("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * 8, True), ("a.jpg", b"\xff\xd8\xff" + b"0" * 12, True),
                               ("a.webp", b"RIFF0000WEBP0000", False)):
            p = self.tmp / name
            p.write_bytes(head)
            self.assertEqual(pf.reference_format_problem(MAI, p, support) is None, ok, name)
            self.assertIsNone(pf.reference_format_problem(SUN26, p, support))

    def test_mai_gets_no_size_with_a_photo_and_the_user_is_told_when_a_shape_was_asked_for(self):
        plan = copy.deepcopy(PLAN)                            # the gateway refuses a size on a MAI photo request (seen 2026-12-16)
        plan["model_strategy"] = "fixed:" + MAI
        plan["dimensions"]["aspect"] = ["4:5"]
        exp = make_experiment(self.tmp, plan)
        select(exp, 1)
        rep = pf.run_preflight(exp, advisor=ADVISOR)
        row = rep["snapshot"]["rows"][0]
        self.assertIsNone(row["size"])
        self.assertNotIn("size", gen.build_request(row, il.load_model_catalog(), exp))
        self.assertTrue(any("cannot be requested" in w for w in rep["warnings"]), rep["warnings"])
        size = {"token": "1024x1280", "aspect_ratio": None, "px": 1}
        self.assertEqual(pf.sent_size(MAI, size, "text", pf.load_reference_support()), size)

    def test_untested_models_are_not_auto_picked_for_a_reference_photo(self):
        support = {"a": {"state": "verified"}, "b": {"state": "documented"},
                   "c": {"state": "verified", "identity": {"result": "changed"}}}
        self.assertEqual(pf.auto_reference_models(support), {"a"})
        self.assertEqual(pf.auto_reference_models({"b": support["b"]}), {"b"})

    def test_an_unpriced_model_is_never_quoted_at_the_internal_penalty(self):
        plan = il.plan_for("generic", 2, [SUN26])
        self.assertEqual((plan["estimated_usd"], plan["unverified_images"]), (0, 2))
        self.assertNotIn("9.99", json.dumps(plan["allocation"]))
        out = io.StringIO()
        il._print_quote({**plan, "out_dir": "x"}, 5.0, out)
        self.assertIn("2 image(s) price unverified", out.getvalue())
        self.assertNotIn("19.98", out.getvalue())
        mixed = il.plan_for("poster / flyer", 4, ["openai/gpt-image-2.5-sunburst", SUN26])   # 2 priced + 2 unpriced: a real shortfall is still reported
        self.assertEqual(mixed["unverified_images"], 2)
        for bal, short in ((15.0, False), (0.001, True)):
            out = io.StringIO()
            il._print_quote({**mixed, "out_dir": "x"}, bal, out)
            self.assertEqual("insufficient" in out.getvalue(), short, bal)

    def test_resolve_does_not_call_a_good_balance_insufficient(self):
        args = argparse.Namespace(count=4, intent="poster / flyer", models=None, out=str(self.tmp), explain=False)
        out = io.StringIO()
        with mock.patch.multiple(il, readiness=lambda: None, token=lambda: "t", balance_usd=lambda: 15.0), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            il.cmd_resolve(args)
        plan = json.loads(out.getvalue())["plan"]
        self.assertTrue(plan["sufficient"])
        self.assertLess(plan["estimated_usd"], 1)

    def test_a_suggested_replacement_with_no_price_says_so(self):
        cat = il.load_model_catalog()
        only = {m: cat[m] for m in ("openai/gpt-image-2.5-sunburst", SUN26)}   # the unpriced model is the only one left
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(il, "load_model_catalog", lambda: only), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            il._suggest_replacement("openai/gpt-image-2.5-sunburst", {}, "poster / flyer")
        got = json.loads(out.getvalue())
        self.assertEqual((got["suggested_model"], got["suggested_usd_per_image"]), (SUN26, None))
        self.assertIn("price unverified", err.getvalue())

    def test_automatic_picks_skip_an_unpriced_model_while_a_priced_one_remains(self):
        for p in il.load_policy():
            for n in il.COUNTS:
                plan = il.plan_for(p["intent"], n)
                self.assertEqual(plan["unverified_images"], 0, (p["intent"], n))
            adv = pf.Advisor(p["intent"])
            self.assertNotIn(SUN26, adv.top_models(3))
            self.assertNotEqual(adv.best()["model"], SUN26)
        self.assertEqual(il.plan_for("poster / flyer", 2, [SUN26])["allocation"][0]["model"], SUN26)   # naming it still works
        rows = [r for r in ADVISOR.ranked if r["model"] == SUN26]
        self.assertEqual(il._pool(rows), rows)                   # with nothing priced left it may still be used
        adv = pf.Advisor("poster / flyer")
        self.assertEqual(adv.best({SUN26})["model"], SUN26)

    def test_a_variety_pick_says_why_and_is_not_called_the_runner_up(self):
        why = il.plan_for("poster / flyer", 4)["why"]
        self.assertIn("MAI Image 2.7 is from another provider, picked for variety: 1 tier behind GPT Image 2.5 Flare on text rendering", why)
        self.assertIn("Arena margin ±16 against ±7", why)
        self.assertNotIn("runner-up", why)
        self.assertIn("picked for variety", il.plan_for("profile / avatar", 8)["why"])          # also for the third model
        self.assertNotIn("picked for variety", il.plan_for("profile / avatar", 4)["why"])       # Flare is simply the next best

    def test_the_run_estimate_counts_priced_images_only(self):
        cat = il.load_model_catalog()
        tasks = [il._new_task("A", m, m, "1024x1024", None) for m in (MAI, SUN26)]
        usd, unpriced = il._expected_usd(tasks, cat, {})
        self.assertEqual((usd, unpriced), (0.0351, 1))
        with contextlib.redirect_stderr(io.StringIO()):
            rec = il._report(tasks, usd, self.tmp, cat, unpriced=unpriced)
        self.assertEqual((rec["estimated_usd"], rec["unverified_images"]), (0.0351, 1))

    def test_a_price_at_an_explicit_quality_is_not_kept_as_the_plain_reference_price(self):
        att = {"model": SUN26, "status": "Completed", "mode": "reference", "cost": 0.05, "size": "1024x1024"}
        for quality, want in (("medium", None), (None, 0.05)):
            got = []
            with mock.patch.object(pf, "promote_reference", lambda m, usd: got.append(usd)), \
                    mock.patch.object(il, "PRICE_OBSERVATIONS_FILE", str(self.tmp / "obs.json")):
                gen.remember_observations([{**att, "quality": quality}], log=lambda *_: None)
            self.assertEqual(got, [want], quality)
        live = json.loads((pf.Path(pf.__file__).parent.parent / "references" / "reference-support.json").read_text(encoding="utf-8"))
        self.assertIsNone(live["models"][SUN26]["usd_per_image_reference"])

    def test_the_dry_run_warns_about_a_photo_format_the_model_refuses(self):
        plan = copy.deepcopy(PLAN)
        plan["references"][0]["file"] = "refs/a.webp"
        (self.tmp / "refs").mkdir()
        (self.tmp / "refs" / "a.webp").write_bytes(b"RIFF0000WEBP" + b"0" * 8)
        for model, warned in ((MAI, True), (SUN26, False)):
            plan["model_strategy"] = "fixed:" + model
            (self.tmp / "p.json").write_text(json.dumps(plan), encoding="utf-8")
            s = ex.build_experiment(self.tmp / "p.json", self.tmp / "o", dry_run=True)
            self.assertEqual(any("PNG or JPG" in w for w in s["warnings"]), warned, model)

    def test_the_long_prompt_warning_gives_each_model_its_own_limit(self):
        plan = text_plan("spread")
        plan["prompt"] = {"text_prefix": "x" * 33000}
        (self.tmp / "p.json").write_text(json.dumps(plan), encoding="utf-8")
        s = ex.build_experiment(self.tmp / "p.json", self.tmp / "o", dry_run=True)
        text = " ".join(s["warnings"])
        self.assertIn("seedream-5-0-pro accepts at most 500", text)
        self.assertIn(SUN26 + " accepts at most 32,000", text)

    def test_a_hint_shows_its_own_date(self):
        today = datetime.date.today().isoformat()
        hints = {"measured": "2020-01-01", "measured_by_key": {"m|1|q=medium": today}, "usd_per_image": {"m|1|q=medium": 0.01, "m|2|q=medium": 9}}
        r = pf.indicative(["m|3|q=medium"], hints)                # the outdated $9 hint is ignored
        self.assertEqual((r["high"], r["measured"]), (0.01, today))
        shipped = pf.load_price_hints()
        self.assertEqual(shipped["measured_by_key"][SUN26 + "|1024x1024|q=medium"], "2026-12-16")
        self.assertLessEqual(set(shipped["measured_by_key"]), set(shipped["usd_per_image"]))


if __name__ == "__main__":
    unittest.main()
