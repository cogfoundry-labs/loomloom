"""scripts/case_study.py: a shareable page built from a finished experiment (needs Pillow; skipped without it)."""
import copy
import html
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
import case_study as cs  # noqa: E402
import ledger as lg  # noqa: E402
import review as rv  # noqa: E402
from test_visual_review import PLAN, finish, make_experiment  # noqa: E402

try:
    from PIL import Image
except ImportError:                                   # pragma: no cover
    Image = None

META = {"slug": "demo", "title": "Demo Poster", "summary": "One brief. Two directions. A few images.",
        "groups": {"1 Alpha": {"name": "Alpha", "idea": "The first idea.", "gives_up": "Nothing.", "outcome": "Worked."},
                   "2 Beta": {"name": "Beta", "idea": "The second idea.", "wildcard": True}},
        "batches": {"1": {"title": "First look", "note": "four images"}}, "row_tags": {},
        "caveats": [{"title": "A caveat", "text": "Read this <first> & then use it."}], "trigger": "use Image Lab Pro",
        "prompt": "A poster, 4:5 \"vertical\" <b>bold</b> & more"}


TREND_VALUE = {"value": "2 Beta", "trend": {"id": "t1"},
               "fragment": "Huge letters cut from cloth, each in a different fabric, the figure small. Keep out: no paper",
               "trend_use": [{"from": "letters cut from cloth", "prompt": "letters cut from cloth, each in a different fabric"}]}


def rounds_of(page: str) -> list:
    i = page.index("var ROUNDS = ") + len("var ROUNDS = ")
    j = page.index(";\n  function initRoundNav")
    return json.loads(page[i:j])


@unittest.skipIf(Image is None, "Pillow is not installed")
class CaseStudyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.exp = make_experiment(self.tmp)
        self.ids = [r["id"] for r in lg.load(self.exp / "ledger.json")["rows"]]
        finish(self.exp, self.ids)
        for rid in self.ids:                                     # real, distinct images so the JPEG step has something to read
            Image.new("RGB", (96, 120), (40 * int(rid[1:]) % 255, 90, 160)).save(self.exp / "round-1" / f"{rid}.png")
        rv.record(self.exp, {self.ids[0]: {"checks": {"1": "pass", "2": {"verdict": "fail", "reason": "no books"}}, "note": "No books anywhere."},
                             self.ids[1]: {"checks": {"1": "pass", "2": "pass"}}}, reviewer="Claude")
        self.meta = self.tmp / "meta.json"
        self.meta.write_text(json.dumps(META), encoding="utf-8")
        self.out = self.tmp / "site"

    def build(self, **kw):
        return cs.build(self.exp, self.out, self.meta, **kw)

    def test_the_folder_has_the_page_the_data_and_one_jpeg_per_image(self):
        r = self.build()
        self.assertEqual((r["images"], r["groups"]), (4, 2))
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["assets", "case-study-data.json", "index.html"])
        jpgs = sorted(p.name for p in (self.out / "assets").iterdir())
        self.assertEqual(len(jpgs), 4)
        self.assertTrue(all(n.endswith(".jpg") and n.startswith("d") for n in jpgs))
        with Image.open(self.out / "assets" / jpgs[0]) as im:
            self.assertEqual(im.format, "JPEG")

    def test_every_placeholder_is_filled_and_the_switcher_has_one_round_per_group(self):
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("{{", page)
        rounds = rounds_of(page)
        self.assertEqual(len(rounds), 2)
        self.assertIn("DIRECTION 1 / 2", rounds[0]["body"])
        self.assertIn("VIEW DIRECTION 2", rounds[0]["body"])
        self.assertIn('data-round-index="1"', rounds[0]["body"])
        self.assertIn("DIRECTION 2 / 2", rounds[1]["body"])
        self.assertIn("wildcard", rounds[1]["body"])
        self.assertNotIn("wildcard", rounds[0]["body"].replace("wildcard=", ""))
        self.assertTrue(page.count('id="round-body"') == 1)
        self.assertIn(rounds[0]["body"], page)                                     # the first round is what a visitor sees before any script runs

    def test_the_captions_come_from_the_recorded_verdicts(self):
        self.build()
        data = json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))
        alts = [a for g in data for a in g["alternatives"]]
        by_row = {a["row"]: a for a in alts}
        self.assertEqual(by_row[self.ids[0]]["note"], "No books anywhere.")
        self.assertEqual(by_row[self.ids[0]]["review"]["checks"][1]["verdict"], "fail")
        self.assertEqual(by_row[self.ids[1]]["note"], "All checks passed.")
        self.assertEqual(by_row[self.ids[2]]["note"], "")                          # an unreviewed image has no caption, not an invented one
        self.assertNotIn("review", by_row[self.ids[2]])
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn("No books anywhere.", page)

    def _two_models(self):
        """Make the last image come from a second model that takes no quality setting and made another size."""
        led = lg.load(self.exp / "ledger.json")
        for a in led["attempts"]:
            a["quality"] = "medium"
            if a["row_id"] == self.ids[-1]:
                a.update(model="google/gemini-nano-banana-3", quality=None, size=None, size_actual="864x1152")
        for r in led["rows"]:
            if r["id"] == self.ids[-1]:
                r["model"] = "google/gemini-nano-banana-3"
        lg.save(self.exp / "ledger.json", led)

    def test_each_model_shows_its_own_quality_and_sizes(self):
        self._two_models()
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn("two models, one random draw per row", page)
        self.assertNotIn("one model, one random draw", page)
        self.assertIn("<summary>The gateway, the models and the skill</summary>", page)
        self.assertIn("1 image, with no quality setting, 864&times;1152.", page)   # never "at medium quality" for a model with no such setting
        self.assertIn("(no quality setting)", page)
        self.assertIn("864&times;1152 (", page)                                    # each size names the model that made it
        data = json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data[0]["stats"]["model_labels"]), 2)

    def test_method_steps_show_in_how_this_was_made(self):
        meta = dict(META, method_steps=[{"title": "Trend research", "text": "Five questions <searched>.\n\nSecond paragraph."},
                                        {"title": "", "text": "a step without a title is left out"}])
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn("<summary>How it worked, step by step</summary>", page)
        self.assertIn('<span class="tname">Trend research</span><span class="trole">Five questions &lt;searched&gt;.</span>'
                      '<span class="trole">Second paragraph.</span>', page)
        self.assertNotIn("a step without a title", page)
        self.assertLess(page.index("How it worked, step by step"), page.index("The gateway, the model"))

    def test_method_intro_replaces_the_standard_lead(self):
        self.meta.write_text(json.dumps(dict(META, method_intro="One brief & six ideas.\n\nNot a benchmark.")), encoding="utf-8")
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn('<p class="lead">One brief &amp; six ideas.</p>\n    <p class="lead">Not a benchmark.</p>', page)
        self.assertNotIn("one random draw per row", page)

    def test_the_link_preview_shows_the_cover(self):
        meta = dict(META, row_tags={self.ids[-1]: "your pick"}, canonical_url="https://example.github.io/demo/")
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        cover = next(a for g in json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))
                     for a in g["alternatives"] if a["row"] == self.ids[-1])["asset"]
        self.assertNotEqual(cover, "assets/d1-alternative-01.jpg")
        self.assertIn(f'<meta property="og:image" content="https://example.github.io/demo/{cover}">', page)
        self.assertIn(f'<meta name="twitter:image" content="https://example.github.io/demo/{cover}">', page)

    def test_no_method_steps_means_no_step_list(self):
        self.build()
        self.assertNotIn("How it worked, step by step", (self.out / "index.html").read_text(encoding="utf-8"))

    def test_the_facts_are_derived_from_the_experiment(self):
        r = self.build()
        data = json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(r["cost"], 4 * 0.0186, places=4)
        self.assertEqual(data[0]["stats"]["images_total"], 4)
        self.assertEqual(data[0]["stats"]["sizes"], ["1152x1440"])
        self.assertEqual(data[0]["batches"][0]["title"], "First look")
        self.assertEqual(data[0]["batches"][0]["images"], 4)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn("Batch 1 · First look", page)
        self.assertIn("4 images &middot; 2 directions &middot; 1 model &middot; $0.0744 total", page)
        self.assertIn("medium quality", page)

    def test_user_text_is_escaped_in_the_page_and_the_prompt_is_exact_in_the_copy_source(self):
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<b>bold</b>", page)
        self.assertIn("&lt;b&gt;bold&lt;/b&gt;", page)
        self.assertIn("Read this &lt;first&gt; &amp; then use it.", page)
        copy = re.search(r'<span id="copy-src" hidden>(.*?)</span>', page, re.S).group(1)
        import html
        self.assertEqual(html.unescape(copy), META["prompt"])

    def test_a_script_end_tag_in_the_text_cannot_break_out_of_the_page(self):
        meta = dict(META, caveats=[{"title": "x", "text": "evil </script><script>alert(1)</script>"}])
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        script = page[page.index("var ROUNDS = "):]
        self.assertEqual(len(re.findall(r"(?i)</script", script)), 1)              # only the real end of the script element
        body = rounds_of(page)[0]["body"]                                          # the text is HTML-escaped inside the round too
        self.assertNotIn("<script>alert(1)", body)
        self.assertIn("&lt;script&gt;alert(1)", body)

    def test_a_canonical_url_makes_the_preview_tags_absolute(self):
        self.meta.write_text(json.dumps(dict(META, canonical_url="https://example.github.io/demo/")), encoding="utf-8")
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn('<meta property="og:image" content="https://example.github.io/demo/assets/d1-alternative-01.jpg">', page)
        self.assertIn('<link rel="canonical" href="https://example.github.io/demo/">', page)
        self.meta.write_text(json.dumps(META), encoding="utf-8")                  # without a canonical URL the paths stay relative
        self.build(force=True)
        plain = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn('<meta property="og:image" content="assets/d1-alternative-01.jpg">', plain)

    def test_an_existing_folder_is_not_replaced_without_force(self):
        self.build()
        with self.assertRaisesRegex(cs.CaseStudyError, "--force"):
            self.build()
        self.build(force=True)

    def test_force_never_deletes_a_folder_that_is_not_a_case_study_or_that_holds_the_experiment(self):
        other = self.tmp / "precious"
        other.mkdir()
        (other / "notes.txt").write_text("keep me", encoding="utf-8")
        with self.assertRaisesRegex(cs.CaseStudyError, "not a case-study folder"):
            cs.build(self.exp, other, self.meta, force=True)
        self.assertEqual((other / "notes.txt").read_text(encoding="utf-8"), "keep me")
        with self.assertRaisesRegex(cs.CaseStudyError, "experiment folder"):
            cs.build(self.exp, self.tmp, self.meta, force=True)                       # the parent of the experiment
        self.assertTrue((self.exp / "ledger.json").exists())

    def test_the_header_has_a_cover_and_key_numbers(self):
        self.build()
        head = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))[0]["head"]
        self.assertIn('<li><span class="kn-n">2</span><span class="kn-l">directions</span></li>', head)
        self.assertIn('<li><span class="kn-n">4</span><span class="kn-l">images</span></li>', head)
        self.assertIn('<span class="kn-n">$0.07</span>', head)
        self.assertIn('<figure class="cover"><button type="button" class="cover-open" data-round-index="0" data-row="r001"', head)  # no pick: the first image
        self.assertIn('<img src="assets/d1-alternative-01.jpg"', head)
        self.assertIn("<figcaption>Cover · Alpha (Direction 1) · r001</figcaption>", head)
        meta = dict(META, row_tags={self.ids[3]: "your pick"})
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build(force=True)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        head = rounds_of(page)[0]["head"]
        self.assertIn(f"<figcaption>Cover · Creator&#x27;s pick · Beta (Direction 2) · {self.ids[3]}</figcaption>", head)
        self.assertIn(f'class="cover-open" data-round-index="1" data-row="{self.ids[3]}"', head)        # opens full size in its own direction

    def test_the_header_sums_up_the_checks_of_the_whole_run(self):
        self.build()
        head = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))[0]["head"]
        self.assertIn('<p class="run-results">Across the 2 checked images: 1 of 2 checks passed every time; '
                      '“books are the heart of the picture” failed on 1 of 2.</p>', head)

    def test_an_overview_shows_every_direction_and_marks_the_one_shown(self):
        meta = dict(META, row_tags={self.ids[1]: "your pick"})
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build()
        r = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))
        a, b = r[0]["body"], r[1]["body"]
        self.assertTrue(a.startswith('<section class="dir-overview" aria-label="All directions"><p class="dov-title">The two directions</p>'))
        self.assertLess(a.index("dir-overview"), a.index("round-nav"))                # above the switcher
        self.assertIn('<button type="button" class="dov-card on" data-round-index="0" aria-current="true">'
                      '<img src="assets/d1-alternative-02.jpg"', a)                    # the creator's pick stands for its direction
        self.assertIn('<span class="dov-k">Direction 1 &middot; shown</span><span class="dov-name">Alpha</span>'
                      '<span class="dov-badge">From the brief</span><span class="dov-idea">The first idea.</span>', a)
        self.assertIn('<button type="button" class="dov-card" data-round-index="1"><img src="assets/d2-alternative-01.jpg"', a)
        self.assertIn('class="dov-card on" data-round-index="1"', b)

    def test_the_gallery_lead_names_what_differs_between_the_images(self):
        self.build()
        body = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))[0]["body"]
        self.assertIn('<p class="lead">Two alternatives, each a different combination of mood. '
                      'Select one to see it full size and how it checked out.</p>', body)

    def test_the_detail_sections_fold_and_come_after_the_reuse_section(self):
        self.build()
        body = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))[0]["body"]
        order = ['class="gallery"', 'class="caveats"', 'class="prompt"', 'class="run-facts"', 'class="credits"']
        self.assertEqual([body.index(x) for x in order], sorted(body.index(x) for x in order))
        self.assertIn("<summary>Model, sizes, costs and batches</summary>", body)
        self.assertIn("<summary>The gateway, the model and the skill</summary>", body)
        self.assertIn("<summary>Read the brief and how to reuse it</summary>", body)
        self.assertLess(body.index("Copy prompt"), body.index("Read the brief"))   # copying stays one click away
        self.assertNotIn('class="takeaway"', body)                             # only when the creator writes one
        meta = dict(META, takeaway={"title": "From one brief <to> many", "text": "Four directions."})
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build(force=True)
        body = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))[0]["body"]
        self.assertIn("<h2>From one brief &lt;to&gt; many</h2>", body)
        self.assertLess(body.index('class="takeaway"'), body.index('class="prompt"'))

    def test_the_gallery_says_how_many_planned_rows_were_generated(self):
        ledger = lg.load(self.exp / "ledger.json")
        extra = copy.deepcopy(ledger["rows"][0])
        extra.update(id="r099", status="Planned")
        ledger["rows"].append(extra)
        lg.write_json_atomic(self.exp / "ledger.json", ledger)
        self.build()
        body = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))[0]["body"]
        self.assertIn(" 2 of 3 planned combinations were generated. A&ndash;B label the images here; r001 and the like are rows of the experiment workbook.", body)

    def test_an_experiment_with_one_group_gets_a_plain_gallery(self):
        self.meta.write_text(json.dumps(dict(META, group_by=None)), encoding="utf-8")
        r = self.build()
        self.assertEqual(r["groups"], 1)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        body = rounds_of(page)[0]["body"]
        self.assertNotIn("round-nav", body)
        self.assertNotIn('class="direction"', body)
        self.assertIn("alternative-01.jpg", body)
        self.assertNotIn("lb-dirs", body)                                       # one group: full-size view has nothing to jump to
        self.assertNotIn("data-rounds", body)

    def test_full_size_view_can_browse_every_direction(self):
        self.build()
        r = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))
        a, b = r[0]["body"], r[1]["body"]
        self.assertIn('data-round="0" data-rounds="2" data-offset="0" data-total="4" data-where="Direction 1 &middot; Alpha"', a)
        self.assertIn('data-round="1" data-rounds="2" data-offset="2" data-total="4" data-where="Direction 2 &middot; Beta"', b)
        self.assertIn('<button type="button" class="lb-dir on" data-round-index="0" aria-current="true" title="Alpha">'
                      '<span class="lb-dir-n">1</span><span class="lb-dir-name"> Alpha</span></button>', a)
        self.assertIn('<button type="button" class="lb-dir" data-round-index="1" title="Beta">', a)
        self.assertIn('class="lb-dir on" data-round-index="1"', b)

    def test_the_actual_cost_counts_every_billed_image_not_only_those_shown(self):
        led = lg.load(self.exp / "ledger.json")
        old = dict(next(a for a in led["attempts"] if a["row_id"] == self.ids[0]))
        led["attempts"].insert(0, {**old, "sample": 0, "sample_id": self.ids[0] + "-0", "file": None, "status": "Failed",
                                   "cost": 0.05, "error": "image generated but download failed"})       # billed, never shown
        lg.save(self.exp / "ledger.json", led)
        r = self.build()
        self.assertAlmostEqual(r["cost"], 4 * 0.0186 + 0.05, places=4)
        data = json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(data[0]["stats"]["actual_usd"], 4 * 0.0186 + 0.05, places=4)
        self.assertIn("includes $0.0500 for 1 billed image not shown", (self.out / "index.html").read_text(encoding="utf-8"))

    def test_labels_go_past_z_for_a_large_group(self):
        self.assertEqual([cs.label_of(k) for k in (0, 25, 26, 27, 51, 52)], ["A", "Z", "AA", "AB", "AZ", "BA"])

    def test_bad_inputs_are_clear_errors(self):
        for bad, msg in (({"slug": "x", "title": "t"}, "needs `summary`"), ({**META, "group_by": "nope"}, "not a dimension")):
            self.meta.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaisesRegex(cs.CaseStudyError, msg):
                self.build(force=True)
        with self.assertRaises(cs.CaseStudyError):
            cs.build(self.tmp / "nowhere", self.out, self.meta)

    def set_plan(self, **changes):
        plan = json.loads((self.exp / "plan.json").read_text(encoding="utf-8"))
        for k, v in changes.items():
            if v is None:
                plan.pop(k, None)
            else:
                plan[k] = v
        (self.exp / "plan.json").write_text(json.dumps(plan), encoding="utf-8")

    SHARING = r'<meta (?:property="og:|name="twitter:)|<link rel="canonical"|id="share-x"|id="copy-page"'

    def test_a_pictured_person_needs_the_recorded_confirmation(self):
        self.set_plan(references=[{"id": "ref1", "file": "refs/p.png", "role": "person", "contains_person": True}])
        with self.assertRaisesRegex(cs.CaseStudyError, "person.*acknowledge-person"):
            self.build()
        self.assertFalse((self.out / "index.html").exists())
        self.set_plan(consent_acknowledged="not a timestamp")                 # any text is not a confirmation
        with self.assertRaises(cs.CaseStudyError):
            self.build()

    def test_with_consent_the_full_page_is_built_for_local_viewing_only(self):
        self.set_plan(references=[{"id": "ref1", "file": "refs/p.png", "role": "person", "contains_person": True}],
                      consent_acknowledged="2026-12-14T10:47:16")
        meta = dict(META, canonical_url="https://example.org/demo/")
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        r = self.build()
        self.assertTrue(r["private"])
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(page, self.SHARING)                              # no share buttons, link previews or canonical link
        self.assertIn('<meta name="robots" content="noindex, nofollow">', page)
        self.assertIn("not for publishing", page)
        self.assertIn('id="hero-next"', page)                                # the navigation is all there
        self.assertIn('id="lightbox"', page)
        self.assertEqual(len(rounds_of(page)), 2)
        self.assertTrue(all(d["private"] for d in json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))))

    def test_the_separate_publish_confirmation_restores_the_sharing_parts(self):
        self.set_plan(references=[{"id": "ref1", "file": "refs/p.png", "role": "person", "contains_person": True}],
                      consent_acknowledged="2026-12-14T10:47:16", publish_consent_acknowledged="2026-12-14T11:00:00")
        self.assertFalse(self.build()["private"])
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertRegex(page, r'<meta property="og:image"')
        self.assertIn('id="share-x"', page)
        self.assertNotIn("noindex", page)
        self.assertNotIn("not for publishing", page)
        self.set_plan(consent_acknowledged=None)                             # publishing alone, without the photo-use yes, is not enough
        with self.assertRaises(cs.CaseStudyError):
            self.build(force=True)

    def test_an_experiment_without_a_person_is_unchanged(self):
        self.assertFalse(self.build()["private"])
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="share-x"', page)
        self.assertNotIn("noindex", page)

    def test_each_direction_carries_its_origin_and_a_trend_led_one_its_evidence(self):
        plan = json.loads((self.exp / "plan.json").read_text(encoding="utf-8"))
        plan["dimensions"]["direction"] = ["1 Alpha", TREND_VALUE]
        plan["research"] = {"trends_file": "trends.json"}
        (self.exp / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        (self.exp / "trends.json").write_text(json.dumps({"trends": [{"id": "t1", "name": "Type <collage>", "stage": "growing", "evidence_strength": "strong",
            "relevance": "high", "adaptation": "letters cut from cloth",
            "visual_mechanism": "Each letter from a different source.", "avoid": "Paper <cut-outs>.",
            "sources": [{"url": "https://example.org/a", "title": "A review", "published": "2026-01-12", "read": "full",
                         "supports": "Says mismatched letters are spreading.", "quote": "letters from everywhere"},
                        {"url": "javascript:alert(1)", "title": "Bad"}]}]}), encoding="utf-8")
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        r = rounds_of(page)
        self.assertIn('prov-brief">From the brief<', r[0]["body"])
        self.assertIn("prov-trend", r[1]["body"])
        self.assertIn("Trend-inspired · Type &lt;collage&gt;", r[1]["body"])     # escaped
        self.assertIn('<dt>Inspiration</dt><dd><span class="tc-name">Type &lt;collage&gt;</span><ul class="tc-facts"><li>', r[1]["body"])
        self.assertIn('href="https://example.org/a"', r[1]["body"])
        self.assertNotIn("javascript:", r[1]["body"])                        # only web links are clickable
        self.assertIn("evidence strength: strong", r[1]["body"])
        b = r[1]["body"]                                                     # the whole trail, in order
        steps = ["1 · The sources", "2 · The trend, as read from them", "3 · What was taken", "4 · The exact words sent", "5 · The images"]
        self.assertEqual([b.index(x) for x in steps], sorted(b.index(x) for x in steps))
        self.assertIn("What it says: Says mismatched letters are spreading. <q>letters from everywhere</q>", b)
        self.assertIn("read: full", b)
        self.assertIn('read: <em class="tc-missing">not recorded</em>', b)  # a gap is shown, never hidden
        self.assertIn("Each letter from a different source.", b)
        self.assertIn('&ldquo;letters cut from cloth&rdquo;</span> <span class="tc-arrow">&rarr;</span> <span class="tc-to">&ldquo;letters cut from cloth, each in a different fabric&rdquo;', b)
        self.assertIn("Kept out: Paper &lt;cut-outs&gt;.", b)
        self.assertIn("Huge <mark>letters cut from cloth, each in a different fabric</mark>, the figure small.", b)
        beta = [i for i in json.loads((self.exp / "ledger.json").read_text(encoding="utf-8"))["rows"] if i["params"]["direction"] == "2 Beta"]
        self.assertIn(f"The {len(beta)} images in the gallery below", b)
        self.assertIn("No images from these sources were viewed or sent to the model", b)
        self.assertNotIn("No images from these sources", r[0]["body"])
        data = json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))
        self.assertEqual([d["provenance"]["source"] for d in data], ["brief", "trend"])
        meta = dict(META, provenance=False)
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build(force=True)
        self.assertNotIn("prov-", (self.out / "index.html").read_text(encoding="utf-8").split("var ROUNDS")[1])

    def test_brief_and_original_directions_say_where_they_came_from(self):
        (self.exp / "brief.txt").write_text("Make a poster for the library.\nUse warm amber light and <bold> letters.", encoding="utf-8")
        plan = json.loads((self.exp / "plan.json").read_text(encoding="utf-8"))
        plan["brief_file"] = "brief.txt"
        plan["dimensions"]["direction"] = [
            {"value": "1 Alpha", "fragment": "Books in warm amber light, big letters. Keep out: no people",
             "brief_use": [{"from": "warm amber light", "prompt": "Books in warm amber light"}, {"from": "made-up words", "prompt": "big letters"}]},
            {"value": "2 Beta", "fragment": "A paper boat of pages. Keep out: no water", "wildcard": True, "relaxes": ["books are the heart of the picture"]}]
        (self.exp / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        meta = {k: v for k, v in META.items() if k != "prompt"}                 # no prompt in the meta: the brief file is the prompt shown
        self.meta.write_text(json.dumps(meta), encoding="utf-8")
        self.build()
        r = rounds_of((self.out / "index.html").read_text(encoding="utf-8"))
        a, b = r[0]["body"], r[1]["body"]
        self.assertIn("Where this direction came from", a)
        self.assertIn("Your brief, used as written.", a)
        self.assertIn("<li>Books in warm amber light</li>", a)
        self.assertIn("<dt>Kept out</dt><dd>no people</dd>", a)
        self.assertIn('&ldquo;made-up words&rdquo;</span> <em class="tc-missing">not found in the brief</em>', a)   # a gap is shown, never hidden
        self.assertIn("Use <mark>warm amber light</mark> and &lt;bold&gt; letters.", a)                   # the brief, its taken words marked
        self.assertIn("<mark>Books in warm amber light</mark>, <mark>big letters</mark>.", a)
        self.assertIn("An original idea proposed by the assistant", b)
        self.assertIn("<dt>The rule it relaxes</dt><dd><ul class=\"tc-taken\"><li>books are the heart of the picture</li>", b)
        self.assertIn("<dt>What it keeps from your brief</dt><dd><em class=\"tc-missing\">not recorded</em>", b)
        self.assertIn("<dt>Kept out</dt><dd>no water</dd>", b)
        self.assertIn("Use warm amber light and &lt;bold&gt; letters.</blockquote>", a.split('class="prompt-core">')[1])  # the reuse section shows the real brief

    def test_a_missing_trend_sheet_is_a_clear_error(self):
        plan = json.loads((self.exp / "plan.json").read_text(encoding="utf-8"))
        plan["dimensions"]["direction"] = ["1 Alpha", TREND_VALUE]
        plan["research"] = {"trends_file": "trends.json"}
        (self.exp / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        with self.assertRaisesRegex(cs.CaseStudyError, "provenance.*Trend Sheet"):
            self.build()

    def test_the_template_matches_the_published_page_structure(self):
        tpl = cs.TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", tpl))),
                         ["{{CANONICAL}}", "{{DESCRIPTION}}", "{{OG_IMAGE}}", "{{PAGE_TITLE}}", "{{ROUNDS_JSON}}", "{{ROUND_BODY}}", "{{ROUND_HEAD}}", "{{WORDMARK}}"])
        self.assertIn("function renderRound", tpl)
        self.assertIn('id="round-body"', tpl)


@unittest.skipIf(Image is None, "Pillow is not installed")
class ReviewDisplayTests(unittest.TestCase):
    """The review on the page: a panel under the picture, a badge and a filter on the thumbnails, a card per group, one method section."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.exp = make_experiment(self.tmp)
        self.ids = [r["id"] for r in lg.load(self.exp / "ledger.json")["rows"]]
        finish(self.exp, self.ids)
        for rid in self.ids:
            Image.new("RGB", (96, 120), (40 * int(rid[1:]) % 255, 90, 160)).save(self.exp / "round-1" / f"{rid}.png")
        self.meta = self.tmp / "meta.json"
        self.meta.write_text(json.dumps(META), encoding="utf-8")
        self.out = self.tmp / "site"
        self.groups = {}
        for r in lg.load(self.exp / "ledger.json")["rows"]:
            self.groups.setdefault(r["params"]["direction"], []).append(r["id"])

    def build(self, meta=None):
        if meta is not None:
            self.meta.write_text(json.dumps(meta), encoding="utf-8")
        cs.build(self.exp, self.out, self.meta, force=True)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        return page, rounds_of(page)

    def thumbs(self, body):
        out = {}
        for m in re.finditer(r'<button type="button" class="thumb[^>]*>.*?</button>', body, re.S):
            tag = m.group(0)
            row = re.search(r'data-row="([^"]+)"', tag).group(1)
            rev = re.search(r'data-review="([^"]*)"', tag)
            out[row] = {"review": json.loads(html.unescape(rev.group(1))) if rev else None,
                        "badge": re.search(r'class="thumb-flag ([^"]+)">([^<]*)<', tag)}
        return out

    def first_group(self):
        return self.groups["1 Alpha"]

    def test_without_any_verdict_the_page_has_no_review_parts(self):
        page, rounds = self.build()
        body = rounds[0]["body"]
        for needle in ('id="hero-review"', "thumb-flag f-", 'class="filters"', 'class="method"', "How they checked out", "data-review"):
            self.assertNotIn(needle, body, needle)

    def test_the_panel_lists_each_check_with_its_verdict_and_reason_and_the_reader(self):
        a = self.first_group()[0]
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": {"verdict": "fail", "reason": "no books"}}, "note": "No books."}}, reviewer="Claude")
        page, rounds = self.build(dict(META, check_labels=["Spelled exactly", "Books are the heart"]))
        body = rounds[0]["body"]
        panel = body[body.index('id="hero-review"'):body.index('id="rv-skip"')]
        self.assertIn("Read by Claude, on the full-size image", panel)
        self.assertIn('<li class="rv-pass"><span class="rv-mark">PASS</span><span class="rv-n">1</span><span class="rv-text">Spelled exactly</span></li>', panel)
        self.assertIn('<li class="rv-fail"><span class="rv-mark">FAIL</span><span class="rv-n">2</span><span class="rv-text">Books are the heart<span class="rv-reason">no books</span></span></li>', panel)
        self.assertIn("&quot;Spelled exactly&quot;", body)                                            # the page script gets the labels as data

    def test_a_check_that_does_not_apply_is_not_shown_and_the_panel_says_so(self):
        a = self.first_group()[0]
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": "na"}}})
        _, rounds = self.build()
        body = rounds[0]["body"]
        panel = body[body.index('id="hero-review"'):body.index('id="rv-skip"')]
        self.assertNotIn("rv-na", panel)
        self.assertNotIn('<span class="rv-n">2</span>', panel)
        self.assertIn("Does not apply to this image: check 2", body[body.index('id="rv-skip"'):body.index('id="rv-skip"') + 120])

    def test_thumbnails_sit_on_equal_columns_so_every_row_has_the_same_size(self):
        tpl = (HERE.parent / "references" / "case-study" / "template.html").read_text(encoding="utf-8")
        quick = (HERE.parent / "scripts" / "build-exploration-page.py").read_text(encoding="utf-8")
        for css in (tpl, quick):
            self.assertRegex(css, r"\.gallery-thumbs \{+ display: grid; grid-template-columns: repeat\(auto-fill, minmax\(120px, 1fr\)\)")
            self.assertNotIn("flex: 1 1 150px", css)                      # a growing card made a short last row larger than the rows above
        self.assertIn("margin-bottom: 5px; height: 2.7em;", tpl)              # two caption lines, never part of a third

    def test_each_thumbnail_carries_a_badge_and_its_data_and_an_unreviewed_one_carries_neither(self):
        a, b = self.first_group()[:2]
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": {"verdict": "fail", "reason": "x"}}}, b: {"checks": {"1": "pass", "2": "pass"}}})
        _, rounds = self.build()
        t = self.thumbs(rounds[0]["body"])
        self.assertEqual(t[a]["badge"].groups(), ("f-fail", "FAIL 2"))
        self.assertEqual(t[b]["badge"].groups(), ("f-ok", "OK"))
        self.assertEqual(t[a]["review"]["p"]["v"], [["p", ""], ["f", "x"]])
        for r in self.first_group()[2:]:
            self.assertIsNone(t[r]["review"])
            self.assertIsNone(t[r]["badge"])

    def test_filter_chips_count_each_kind_and_appear_only_when_there_is_more_than_one_kind(self):
        a, b = self.first_group()[:2]
        rv.record(self.exp, {a: {"checks": {"1": "fail", "2": "pass"}}, b: {"checks": {"1": "pass", "2": "pass"}}})
        _, rounds = self.build()
        body = rounds[0]["body"]
        self.assertIn('data-group="flag" data-filter="ok"', body)          # the verdict row, combined with the option rows
        self.assertIn('data-filter="fail"', body)
        self.assertRegex(body, r'data-filter="all" aria-pressed="true">All \d')
        self.assertIn("Clean 1", body)
        self.assertIn("Failed a check 1", body)
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": "pass"}}})                                  # now every reviewed image is clean: nothing to filter by
        _, rounds = self.build()
        self.assertNotIn('class="filters"', rounds[0]["body"])

    def test_each_image_shows_its_own_options_and_the_options_can_be_filtered(self):
        page, rounds = self.build()
        ledger = lg.load(self.exp / "ledger.json")
        rows = {r["id"]: r for r in ledger["rows"]}
        body = rounds[0]["body"]
        for m in re.finditer(r'<button type="button" class="thumb[^>]*>.*?</button>', body, re.S):
            tag = m.group(0)
            rid = re.search(r'data-row="([^"]+)"', tag).group(1)
            opts = json.loads(html.unescape(re.search(r'data-options="([^"]*)"', tag).group(1)))
            self.assertEqual(opts, [["mood", rows[rid]["params"]["mood"]]])    # not the switcher's direction, not the one-value aspect
            self.assertIn(f'data-o0="{rows[rid]["params"]["mood"]}"', tag)
            self.assertIn(f'<span class="thumb-opts">{rows[rid]["params"]["mood"]}</span>', tag)
        first = re.search(r'data-row="([^"]+)"', body).group(1)
        self.assertIn(f'<p class="gallery-opts" id="hero-opts"><span class="opt"><span class="opt-k">Mood:</span> {rows[first]["params"]["mood"]}</span></p>', body)
        moods = [rows[r]["params"]["mood"] for r in self.first_group()]
        if len(set(moods)) > 1:                                              # a filter row only for an option that varies in this group
            self.assertIn('aria-label="Filter by mood"', body)
            for v in set(moods):
                self.assertIn(f'data-group="o0" data-filter="{v}" aria-pressed="false">{v} {moods.count(v)}</button>', body)
        self.assertIn("function optsHtml", page)                             # the script redraws the line for every other image
        self.assertIn('picked[g] = c.dataset.filter', page)

    def test_an_option_with_one_value_in_a_group_gets_no_filter_row(self):
        ledger = lg.load(self.exp / "ledger.json")
        for r in ledger["rows"]:
            if r["params"]["direction"] == "2 Beta":
                r["params"]["mood"] = "calm"
        lg.write_json_atomic(self.exp / "ledger.json", ledger)
        _, rounds = self.build()
        self.assertNotIn("Filter by mood", rounds[1]["body"])
        self.assertIn('class="thumb-opts">calm<', rounds[1]["body"])          # the value is still shown on each image

    def test_the_group_card_summarises_the_verdicts(self):
        a, b = self.first_group()[:2]
        rv.record(self.exp, {a: {"checks": {"1": "fail", "2": "pass"}}, b: {"checks": {"1": "pass", "2": "pass"}}})
        _, rounds = self.build()
        body = rounds[0]["body"]
        self.assertIn("How they checked out", body)
        self.assertIn('<p class="cr-head">1 of 2 missed at least one requirement; 1 met every requirement that applies.</p>', body)
        self.assertIn('<li class="cr-fail"><span class="cr-label">the headline is spelled exactly READ THE SUMMER</span><span class="cr-count">1 passed · 1 failed</span></li>', body)
        self.assertIn('<span class="cr-count">2 passed</span>', body)

    def test_when_every_image_misses_the_same_check_the_headline_says_so(self):
        rv.record(self.exp, {r: {"checks": {"1": "pass", "2": "fail"}} for r in self.first_group()})
        _, rounds = self.build()
        n = len(self.first_group())
        who = f"All {n}" if n > 2 else "Both"
        self.assertIn(f"{who} missed one requirement: books are the heart of the picture. Everything else that applies passed.", rounds[0]["body"])

    def test_the_gallery_shows_a_status_line_and_folds_the_checks(self):
        a, b = self.first_group()[:2]
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": "fail"}}, b: {"checks": {"1": "pass", "2": "pass"}}})
        page, rounds = self.build()
        body = rounds[0]["body"]
        self.assertIn('<p class="gallery-status st-fail" id="hero-status">FAIL · books are the heart of the picture</p>', body)
        self.assertIn('<details class="rv-fold" id="rv-fold"><summary>Inspect the checks</summary>', body)
        self.assertLess(body.index('id="hero-status"'), body.index('id="hero-meta"'))
        self.assertIn("function renderStatus", page)                         # redrawn for every other image

    def test_the_method_section_lists_the_checks_names_the_reader_and_says_it_is_not_an_independent_check(self):
        rv.record(self.exp, {self.ids[0]: {"checks": {"1": "pass", "2": "pass"}}}, reviewer="Claude")
        _, rounds = self.build()
        body = rounds[0]["body"]
        method = body[body.index('class="method"'):body.index('class="credits"')]
        self.assertIn("How the images were checked", method)
        for check in PLAN["visual_checks"]:
            self.assertIn(check, method)
        self.assertIn("by Claude, the assistant that ran the experiment", method)
        self.assertIn("not an independent verification", method)
        self.assertNotIn("second reader", method)                                                        # no model reading, no second reader

    def test_a_second_reading_is_offered_beside_the_first_with_the_differences_marked(self):
        a = self.first_group()[0]
        rv.record(self.exp, {a: {"checks": {"1": "fail", "2": "pass"}}}, source="agent", reviewer="Claude")
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": "pass"}}}, source="model", reviewer="openai/gpt-5.4-mini")
        page, rounds = self.build()
        body = rounds[0]["body"]
        self.assertIn('id="rv-model-wrap"', body)
        self.assertIn("Show the second reading (gpt-5.4-mini)", body)
        mlist = body[body.index('id="rv-model"'):body.index("</ul>", body.index('id="rv-model"'))]
        self.assertIn('<span class="rv-differ">the assistant said fail</span>', mlist)
        self.assertIn('<span class="rv-agree">agrees with the assistant</span>', mlist)
        t = self.thumbs(body)
        self.assertEqual(t[a]["review"]["m"]["by"], "openai/gpt-5.4-mini")
        self.assertEqual(t[a]["review"]["p"]["v"][0][0], "f")                                            # the badge and the main panel stay the assistant's
        method = body[body.index('class="method"'):body.index('class="credits"')]
        self.assertIn("second reader, openai/gpt-5.4-mini", method)
        self.assertIn("agreed on 1 of 2 (50%)", method)
        data = json.loads((self.out / "case-study-data.json").read_text(encoding="utf-8"))
        alt = next(x for g in data for x in g["alternatives"] if x["row"] == a)
        self.assertEqual(alt["model_review"]["reviewer"], "openai/gpt-5.4-mini")
        self.assertEqual(data[0]["checks"], PLAN["visual_checks"])

    def test_the_agreement_leaves_out_checks_that_do_not_apply(self):
        a = self.first_group()[0]
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": "na"}}}, source="agent", reviewer="Claude")
        rv.record(self.exp, {a: {"checks": {"1": "pass", "2": "fail"}}}, source="model", reviewer="gpt")
        c = cs.collect(self.exp, META)
        self.assertEqual(cs.agreement(c), (1, 1))

    def test_a_reason_is_escaped_in_the_rows_and_survives_as_exact_text_in_the_data(self):
        a = self.first_group()[0]
        evil = 'reads <img src=x onerror=alert(1)> & "quotes"'
        rv.record(self.exp, {a: {"checks": {"1": {"verdict": "fail", "reason": evil}, "2": "pass"}}})
        _, rounds = self.build()
        body = rounds[0]["body"]
        self.assertNotIn("<img src=x", body)
        self.assertIn("reads &lt;img src=x onerror=alert(1)&gt; &amp; &quot;quotes&quot;", body)
        self.assertEqual(self.thumbs(body)[a]["review"]["p"]["v"][0], ["f", evil])


if __name__ == "__main__":
    unittest.main()
