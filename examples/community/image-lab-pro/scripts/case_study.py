"""Case study: a shareable static page from a finished experiment (free, needs Pillow).

    python scripts/image.py case-study --dir <experiment> --out <folder> --meta <case-study meta .json>

The page is the Image Lab Pro case-study design (one self-contained index.html, case-study-data.json, assets/ with JPEG q95 images,
relative paths, so any static host serves it). Everything that can be derived comes from the experiment: the images, their
costs and times, the batches, the model, the size, the plan's brief and the verdicts recorded by `image.py review` (they become
the one-line caption under each image). What a person has to write is in the meta file: the title and summary, a short
description of each group, the caveats, and a tag or note for a batch or image.

The switcher steps through the groups of one dimension (`group_by`, usually `direction` for a Creative Direction run), the way the
Image Lab 1 page steps through rounds. An experiment with one group shows a plain gallery. The page's CSS and script live in
references/case-study/template.html; nothing here changes an experiment or spends money.

A pictured person: the page is built once the user's photo-use confirmation is recorded (`consent_acknowledged`, the gate `plan`,
`preflight` and `run` use). Until the separate publish confirmation is recorded too (`acknowledge-person --publish`), the page is
for local viewing: no share buttons, no link-preview tags, `noindex`, and a "not for publishing" note."""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger as lg  # noqa: E402
import matrix as mx  # noqa: E402
import review as rv  # noqa: E402
import sheet as sh  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "references" / "case-study" / "template.html"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def label_of(k: int) -> str:
    """A, B, ... Z, then AA, AB ...: a group without a direction dimension holds every image and can have more than 26."""
    return LETTERS[k] if k < len(LETTERS) else label_of(k // len(LETTERS) - 1) + LETTERS[k % len(LETTERS)]
HOW = ("Copy the prompt above.",
       "Paste it into an agent that has the Image Lab Pro skill (a checkout of <code>examples/community/image-lab-pro</code>; it is not published yet) and ask it to explore creative directions.",
       "Approve the plan, then each paid batch, one at a time. Or swap the subject, style or details to make it yours.")


class CaseStudyError(Exception):
    pass


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# --------------------------------------------------------------------------- #
# reading the experiment
# --------------------------------------------------------------------------- #
def load_meta(path) -> dict:
    p = Path(path)
    try:
        meta = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise CaseStudyError(f"cannot read {p}: {e}")
    for k in ("slug", "title", "summary"):
        if not meta.get(k):
            raise CaseStudyError(f"the meta file needs `{k}`")
    if meta.get("prompt_file"):
        pf = (p.parent / meta["prompt_file"]).resolve() if not Path(meta["prompt_file"]).is_absolute() else Path(meta["prompt_file"])
        try:
            meta["prompt"] = pf.read_text(encoding="utf-8").strip()
        except OSError as e:
            raise CaseStudyError(f"cannot read the prompt file {pf}: {e}")
    meta["_meta_dir"] = str(p.parent.resolve())
    return meta


def group_by_of(meta: dict, ledger: dict):
    return meta.get("group_by", "direction" if "direction" in ledger["experiment"]["dimensions"] else None)


def collect(exp: Path, meta: dict) -> dict:
    """The experiment reduced to what the page shows."""
    import image as il
    ledger = lg.load(exp / "ledger.json")
    plan = mx.load_plan(exp / "plan.json") if (exp / "plan.json").exists() else None
    person = sh._is_person(plan if plan is not None else {}, exp)      # the plan's references, and any approved snapshot that flagged one
    if person and not (plan and mx.consent_ok(plan)):
        raise CaseStudyError("a person is pictured in this experiment and the user's confirmation is not recorded: run "
                             "`image.py acknowledge-person` only after the user confirms the right to use the photo")
    private = person and not mx.publish_confirmed(plan)
    prov = None
    if plan and group_by_of(meta, ledger) == sh.DIRECTION:
        vals = plan.get("dimensions", {}).get(sh.DIRECTION, [])
        want = meta.get("provenance")
        if want is None:
            want = True                                                 # every direction says where it came from
        if want:
            try:
                prov = sh.build_provenance(exp, plan, meta.get("trends_file") and (Path(meta.get("_meta_dir", ".")) / meta["trends_file"]))
            except sh.SheetError as e:
                raise CaseStudyError(f"provenance: {e}")
    rows = {r["id"]: r for r in ledger["rows"]}
    catalog = il.load_model_catalog()
    group_by = group_by_of(meta, ledger)
    if group_by and group_by not in ledger["experiment"]["dimensions"]:
        raise CaseStudyError(f"group_by {group_by!r} is not a dimension of this experiment ({', '.join(ledger['experiment']['dimensions'])})")
    latest: dict = {}
    for a in ledger["attempts"]:
        if a.get("status") == "Completed" and a.get("file") and sh._safe_image(exp, a["file"]) and sh._safe_image(exp, a["file"]).exists():
            latest[a["row_id"]] = a                      # a row's latest finished image
    if not latest:
        raise CaseStudyError("no finished images yet")
    order = []
    if group_by and plan:
        order = [mx.value_name(v) for v in plan["dimensions"].get(group_by, [])]
    groups: dict = {}
    for rid, a in latest.items():
        row = rows[rid]
        key = row["params"].get(group_by) if group_by else "all"
        groups.setdefault(key, []).append((int(rid[1:]), rid, a, row))
    names = [k for k in order if k in groups] + sorted(k for k in groups if k not in order)
    out_groups = []
    for gi, key in enumerate(names):
        items = []
        for k, (_, rid, a, row) in enumerate(sorted(groups[key], key=lambda t: t[0])):
            entry = catalog.get(a["model"], {})
            items.append({"row": rid, "label": label_of(k), "index": k + 1, "file": a["file"], "model": a["model"], "model_label": entry.get("label") or a["model"],
                          "model_url": entry.get("url") or "", "size": a.get("size_actual") or a.get("size") or "", "quality": a["quality"] if "quality" in a else (plan or {}).get("quality"), "cost": float(a.get("cost") or 0),
                          "seconds": a.get("seconds") or 0, "note": rv.caption(row.get("review")), "tag": (meta.get("row_tags") or {}).get(rid, ""),
                          "params": row["params"], "take": row.get("take", 1), "batch": a.get("batch"), "review": row.get("review"), "model_review": row.get("model_review"),
                          "asset": (f"assets/d{gi + 1}-alternative-{k + 1:02d}.jpg" if group_by else f"assets/alternative-{k + 1:02d}.jpg")})
        out_groups.append({"key": key, "index": gi, "items": items})
    all_items = [i for g in out_groups for i in g["items"]]
    # the options that tell one image from another (a workbook column each): every dimension but the switcher's, when its value varies
    option_dims = [d for d in ledger["experiment"]["dimensions"] if d != group_by and len({i["params"].get(d) for i in all_items}) > 1]
    done_by_batch: dict = {}
    for a in ledger["attempts"]:
        if a.get("status") == "Completed":
            done_by_batch[a.get("batch")] = done_by_batch.get(a.get("batch"), 0) + 1
    rejected = [a for a in ledger["attempts"] if a.get("status") == "Failed" and not a.get("cost")]
    batches = [{"no": b["no"], "estimated_usd": float(b.get("estimated_usd") or 0), "actual_usd": float(b.get("actual_usd") or 0), "images": done_by_batch.get(b["no"], 0),
                "ended_at": b.get("ended_at") or ""} for b in ledger.get("batches", [])]
    sizes = sorted({i["size"] for i in all_items if i["size"]})
    models = sorted({i["model"] for i in all_items})
    wildcards = 0
    for vals in ((plan or {}).get("dimensions") or {}).values():
        wildcards += sum(1 for v in vals if isinstance(v, dict) and v.get("wildcard"))
    checks = rv.checks_of(plan)
    labels = list(meta.get("check_labels") or [])
    labels += checks[len(labels):]                                 # a label per check: the short ones from the meta file, else the check's own words
    reviewed = any(i["review"] and i["review"].get("checks") for i in all_items)
    model_names = sorted({i["model_review"]["reviewer"] for i in all_items if i.get("model_review") and i["model_review"].get("checks")})
    import trend_sheet as ts
    brief_full, brief_src = ts.brief_text(plan, exp) if plan else (None, None)
    return {"ledger": ledger, "plan": plan, "group_by": group_by, "private": private, "provenance": prov, "option_dims": option_dims,
            "brief_full": brief_full, "brief_src": brief_src, "checks": checks, "labels": labels, "reviewed": reviewed,
            "has_model": bool(model_names), "model_name": model_names[0] if model_names else "", "groups": out_groups, "items": all_items, "batches": batches, "rejected": len(rejected),
            "models": models, "sizes": sizes, "wildcards": wildcards, "quality": (plan or {}).get("quality"),
            # actual cost is everything billed: retries, replaced takes and billed failures too, not only the images shown
            "cost": round(sum(float(a.get("cost") or 0) for a in ledger["attempts"]), 4),
            "unshown": [a for a in ledger["attempts"] if float(a.get("cost") or 0) > 0 and (a.get("row_id"), a.get("file")) not in
                        {(i["row"], i["file"]) for i in all_items}],
            "est": round(sum(b["estimated_usd"] for b in batches), 4)}


# --------------------------------------------------------------------------- #
# the page
# --------------------------------------------------------------------------- #
def _model_link(label, url, cls: str = "model") -> str:
    return f'<a class="{cls}" href="{esc(url)}" target="_blank" rel="noopener">{esc(label)}</a>' if url else f'<span class="{cls}">{esc(label)}</span>'



# --------------------------------------------------------------------------- #
# the review: a panel under the picture, a badge on each thumbnail, a summary per group, a filter, and one method section
# --------------------------------------------------------------------------- #
CODE = {"pass": "p", "fail": "f", "cant_tell": "u", "na": "n"}
RV_CLASS = {"p": "pass", "f": "fail", "u": "unsure", "n": "na"}
RV_WORD = {"p": "pass", "f": "fail", "u": "unsure", "n": "n/a"}


def reader_label(rev: dict | None) -> str:
    if not rev:
        return ""
    who = rev.get("reviewer") or "the reviewer"
    return who if rev.get("source") in ("model", "user") else f"{who}, on the full-size image"


def compact(rev: dict | None):
    """A review reduced to what the page script needs: who, and [code, reason] per check."""
    if not rev or not rev.get("checks"):
        return None
    return {"by": reader_label(rev), "v": [[CODE[c["verdict"]], c.get("reason") or ""] for c in rev["checks"]]}


def review_json(it: dict) -> str:
    p, m = compact(it.get("review")), compact(it.get("model_review"))
    if not p and not m:
        return ""
    data = {"p": p or m}
    if p and m:
        data["m"] = m
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def flag_of(it: dict) -> tuple:
    """(filter key, badge text, badge class) from the row's verdict; nothing when it has no per-check verdicts."""
    rev = it.get("review")
    mk = rv.mark(rev) if rev and rev.get("checks") else ""
    if mk == "ok":
        return "ok", "OK", "f-ok"
    if mk.startswith("fail"):
        return "fail", mk.upper(), "f-fail"
    if mk.startswith("?"):
        return "unsure", mk, "f-unsure"
    return "none", "", ""


def rv_rows_html(rev: dict, other: dict | None, labels: list) -> tuple:
    """(the <li> rows, the numbers of the checks that do not apply). The same markup the page script builds when you click another picture."""
    html_rows, skipped = "", []
    for i, (code, reason) in enumerate(rev["v"]):
        if code == "n":
            skipped.append(i + 1)
            continue
        cmp = ""
        if other and i < len(other["v"]):
            o = other["v"][i][0]
            cmp = '<span class="rv-agree">agrees with the assistant</span>' if o == code else f'<span class="rv-differ">the assistant said {RV_WORD[o]}</span>'
        label = labels[i] if i < len(labels) and labels[i] else f"Check {i + 1}"
        reason_html = f'<span class="rv-reason">{esc(reason)}</span>' if reason else ""
        html_rows += (f'<li class="rv-{RV_CLASS[code]}"><span class="rv-mark">{RV_WORD[code].upper()}</span><span class="rv-n">{i + 1}</span>'
                      f'<span class="rv-text">{esc(label)}{reason_html}{cmp}</span></li>')
    return html_rows, skipped


def status_of(it: dict, labels: list) -> tuple:
    """(class, text) of the one-line status under the picture, from the recorded verdict (the page script builds the same for every image)."""
    data = json.loads(review_json(it) or "null")
    if not data:
        return "", ""
    v = data["p"]["v"]
    name = lambda i: labels[i] if i < len(labels) and labels[i] else f"Check {i + 1}"
    fails = [name(i) for i, (code, _) in enumerate(v) if code == "f"]
    unsure = [name(i) for i, (code, _) in enumerate(v) if code == "u"]
    if fails:
        return "st-fail", "FAIL · " + ", ".join(fails)
    if unsure:
        return "st-unsure", "UNSURE · " + ", ".join(unsure)
    return "st-ok", "OK · passes every check that applies"


def panel_html(it: dict, c: dict) -> str:
    """The review panel for the first picture (the page script re-renders it for every other one). Empty when nothing was reviewed."""
    if not c["reviewed"]:
        return ""
    labels = json.dumps(c["labels"], ensure_ascii=False, separators=(",", ":"))
    data = json.loads(review_json(it) or "null")
    hidden = "" if data else " hidden"
    p = data["p"] if data else {"by": "", "v": []}
    rows, skipped = rv_rows_html(p, None, c["labels"])
    skip = f'Does not apply to this image: check {", ".join(map(str, skipped))}' if skipped else ""
    model = ""
    if c["has_model"]:
        m = data.get("m") if data else None
        mrows = rv_rows_html(m, p, c["labels"])[0] if m else ""
        short = (c["model_name"] or "a model").split("/")[-1]
        model = (f'\n      <div class="rv-model-wrap" id="rv-model-wrap"{"" if m else " hidden"}>'
                 f'<button type="button" class="btn-ghost rv-model-btn js-only" id="rv-model-btn" aria-expanded="false" data-model="{esc(short)}">Show the second reading ({esc(short)})</button>'
                 f'<p class="rv-by" id="rv-model-by" hidden>{esc("Read by " + m["by"] + " (automatic, one pass)") if m else ""}</p>'
                 f'<ul class="rv-list rv-model" id="rv-model" hidden>{mrows}</ul></div>')
    return (f'      <details class="rv-fold" id="rv-fold"{hidden}><summary>Inspect the checks</summary>\n'
            f'      <div class="review" id="hero-review" data-labels="{esc(labels)}"{hidden}>\n'
            f'        <p class="rv-head"><span class="rv-title">How it checked out</span><span class="rv-by" id="rv-by">{esc("Read by " + p["by"]) if p["by"] else ""}</span></p>\n'
            f'        <ul class="rv-list" id="rv-list">{rows}</ul>\n'
            f'        <p class="rv-skip" id="rv-skip"{"" if skip else " hidden"}>{esc(skip)}</p>{model}\n      </div>\n      </details>\n')


def chips_html(items: list, c: dict) -> str:
    if not c["reviewed"]:
        return ""
    counts = {"ok": 0, "fail": 0, "unsure": 0}
    for it in items:
        k = flag_of(it)[0]
        if k in counts:
            counts[k] += 1
    chips = [("all", f"All {len(items)}")] + [(k, f"{lab} {counts[k]}") for k, lab in (("ok", "Clean"), ("fail", "Failed a check"), ("unsure", "Doubtful")) if counts[k]]
    if len(chips) < 3:
        return ""                                                      # one kind of image: nothing to filter
    btns = "".join(f'<button type="button" class="chip{" on" if k == "all" else ""} js-only" data-group="flag" data-filter="{k}" aria-pressed="{"true" if k == "all" else "false"}">{esc(t)}</button>' for k, t in chips)
    return f'    <div class="filters" aria-label="Filter the images"><span class="filters-lbl js-only">Show</span>{btns}</div>\n'


def option_filters_html(items: list, dims: list) -> str:
    """A row of chips per option that varies in this group: All, then each value with its count. Combined with the verdict filter."""
    rows = ""
    for k, d in enumerate(dims):
        counts: dict = {}
        for it in items:
            v = it["params"].get(d)
            if v not in (None, ""):
                counts[v] = counts.get(v, 0) + 1
        if len(counts) < 2:
            continue
        btns = (f'<button type="button" class="chip on js-only" data-group="o{k}" data-filter="all" aria-pressed="true">All {len(items)}</button>'
                + "".join(f'<button type="button" class="chip js-only" data-group="o{k}" data-filter="{esc(v)}" aria-pressed="false">{esc(v)} {n}</button>'
                          for v, n in counts.items()))
        rows += f'    <div class="filters opt-filters" aria-label="Filter by {esc(d)}"><span class="filters-lbl js-only">{esc(d)}</span>{btns}</div>\n'
    return rows


def check_results(items: list, c: dict) -> tuple:
    """(headline, [(check label, counts text, kind)]) for a group, from the recorded verdicts only; ("", []) when none has verdicts.
    The headline separates the two questions: how each check went, and how many images met every check that applies."""
    rated = [it for it in items if it.get("review") and it["review"].get("checks")]
    if not rated:
        return "", []
    n = len(rated)
    missed = [it for it in rated if any(ck["verdict"] == "fail" for ck in it["review"]["checks"])]
    doubtful = [it for it in rated if it not in missed and any(ck["verdict"] == "cant_tell" for ck in it["review"]["checks"])]
    per: dict = {}
    for it in rated:
        for ck in it["review"]["checks"]:
            per.setdefault(ck["n"], {"pass": 0, "fail": 0, "cant_tell": 0, "na": 0})[ck["verdict"]] += 1
    label = lambda k: c["labels"][k - 1] if k - 1 < len(c["labels"]) and c["labels"][k - 1] else f"Check {k}"
    failed_checks = sorted(k for k, v in per.items() if v["fail"])
    every = f"All {n}" if n > 2 else "Both" if n == 2 else "It"
    others_clean = len(failed_checks) == 1 and not any(v["fail"] or v["cant_tell"] for k, v in per.items() if k != failed_checks[0])
    if not missed and not doubtful:
        head = f"{every} met every requirement that applies."
    elif len(missed) == n and others_clean:
        head = f"{every} missed one requirement: {label(failed_checks[0])}. Everything else that applies passed."
    else:
        clean = n - len(missed) - len(doubtful)
        head = (f"{len(missed)} of {n} missed at least one requirement" + (f"; {len(doubtful)} more could not be fully judged" if doubtful else "")
                + (f"; {clean} met every requirement that applies." if clean else "."))
    lines = []
    for k in sorted(per):
        v = per[k]
        judged = v["pass"] + v["fail"] + v["cant_tell"]
        if not judged:
            continue                                                   # does not apply to any image here
        parts = [f"{v[key]} {word}" for key, word in (("pass", "passed"), ("fail", "failed"), ("cant_tell", "unsure")) if v[key]]
        if v["na"]:
            parts.append(f"{v['na']} not applicable")
        kind = "fail" if v["fail"] else "unsure" if v["cant_tell"] else "pass"
        lines.append((label(k), " · ".join(parts), kind))
    return head, lines


def run_results(c: dict) -> str:
    """One line for the whole run, from the recorded verdicts: how many checks passed on every image, then each check that did not."""
    rated = [it for it in c["items"] if it.get("review") and it["review"].get("checks")]
    if not rated:
        return ""
    per: dict = {}
    for it in rated:
        for ck in it["review"]["checks"]:
            per.setdefault(ck["n"], {"pass": 0, "fail": 0, "cant_tell": 0, "na": 0})[ck["verdict"]] += 1
    label = lambda k: c["labels"][k - 1] if k - 1 < len(c["labels"]) and c["labels"][k - 1] else f"Check {k}"
    judged = {k: v["pass"] + v["fail"] + v["cant_tell"] for k, v in per.items()}
    applied = sorted(k for k in per if judged[k])
    always = [k for k in applied if per[k]["pass"] == judged[k]]
    n = len(rated)
    who = f"all {n} images" if n == len(c["items"]) else f"the {n} checked images"
    rest = []
    for k in applied:
        if k in always:
            continue
        v, j = per[k], judged[k]
        if v["fail"] == j:
            rest.append(f"all {j} missed “{label(k)}”" if j == n else f"all {j} it applies to missed “{label(k)}”")
        else:
            bits = [f"failed on {v['fail']}" if v["fail"] else "", f"unsure on {v['cant_tell']}" if v["cant_tell"] else ""]
            rest.append(f"“{label(k)}” " + " and ".join(b for b in bits if b) + f" of {j}")
    return (f"Across {who}: {len(always)} of {len(applied)} checks passed every time" + ("; " + "; ".join(rest) if rest else "") + ".")


def check_results_html(items: list, c: dict) -> str:
    head, lines = check_results(items, c)
    if not head:
        return ""
    lis = "".join(f'<li class="cr-{kind}"><span class="cr-label">{esc(lab)}</span><span class="cr-count">{esc(txt)}</span></li>' for lab, txt, kind in lines)
    return (f'    <div class="check-results"><p class="tc-title">How they checked out</p><p class="cr-head">{esc(head)}</p>'
            f'<ul class="cr-list">{lis}</ul></div>\n')


def agreement(c: dict) -> tuple:
    """(verdicts compared, verdicts the two readers agree on) over the checks the assistant judged to apply."""
    both = agree = 0
    for it in c["items"]:
        p, m = it.get("review"), it.get("model_review")
        if not (p and m and p.get("checks") and m.get("checks")):
            continue
        for a, b in zip(p["checks"], m["checks"]):
            if a["verdict"] == "na":
                continue
            both += 1
            agree += a["verdict"] == b["verdict"]
    return both, agree


def method_html(meta: dict, c: dict) -> str:
    if not c["reviewed"]:
        return ""
    lis = "".join(f"<li>{esc(t)}</li>" for t in c["checks"])
    first = next(it["review"] for it in c["items"] if it.get("review") and it["review"].get("checks"))
    who = esc(first.get("reviewer") or "the reviewer")
    legend = "".join(f'<span class="rv-{RV_CLASS[k]}"><span class="rv-mark">{RV_WORD[k].upper()}</span>{txt}</span> &nbsp; '
                     for k, txt in (("p", "the image meets it"), ("f", "it does not"), ("u", "the image does not show enough to tell"), ("n", "it does not apply to this image (not shown)")))
    paras = [f"Every image was opened at full size and read against the checks below by {who}, the assistant that ran the experiment, and the verdicts were recorded in the experiment's ledger. "
             "That is a reading by a model, not an independent verification: a person's own look is the check that counts, and image models follow text instructions only loosely, which is why the checks exist."]
    if c["has_model"]:
        both, agree = agreement(c)
        pct = f" ({round(100 * agree / both)}%)" if both else ""
        paras.append(f"A second reader, {esc(c['model_name'] or 'a model')}, read each image once, automatically, against the same checks. "
                     + (f"Across the verdicts the assistant judged to apply, the two readers agreed on {agree} of {both}{pct}. " if both else "")
                     + "Each picture's panel can show the second reading beside the first, with the differences marked.")
    if meta.get("review_note"):
        paras.append(esc(meta["review_note"]))
    body = "".join(f'<p class="lead">{p}</p>' for p in paras)
    short = (f"Every image was checked at full size by {who} against the {len(c['checks'])} checks below. "
             "These are AI readings, not independent verification: a person's own look is the check that counts.")
    return (f'<section class="method">\n    <div class="col">\n    <span class="section-label">Method</span>\n    <h2>How the images were checked</h2>\n'
            f'    <p class="lead">{short}</p>\n'
            f'    <details class="sec-fold"><summary>The checks, the verdict key and how they were read</summary>\n    {body}\n'
            f'      <ol class="method-checks">{lis}</ol>\n      <p class="method-legend">{legend}</p>\n    </details>\n    </div>\n  </section>')


def options_of(it: dict, dims: list) -> list:
    """[[dimension, value], ...]: the image's own value in each option column, in workbook order."""
    return [[d, it["params"][d]] for d in dims if it["params"].get(d) not in (None, "")]


def options_html(opts: list) -> str:
    """'Layout: x · Accent thread: y' (the same markup the page script builds for every other image)."""
    return " &middot; ".join(f'<span class="opt"><span class="opt-k">{esc(d.capitalize())}:</span> {esc(v)}</span>' for d, v in opts)


def thumb_html(it: dict, active: bool, dims: list | None = None) -> str:
    cap = it["row"] + (f" · {it['tag']}" if it["tag"] else "")
    opts = options_of(it, dims or [])
    opt_attrs = (f' data-options="{esc(json.dumps(opts, ensure_ascii=False))}"'
                 + "".join(f' data-o{k}="{esc(it["params"].get(d, ""))}"' for k, d in enumerate(dims or []))) if opts else ""
    opt_line = f'<span class="thumb-opts">{esc(" · ".join(v for _, v in opts))}</span>' if opts else ""
    size = it["size"]
    aria = f' aria-current="true"' if active else ""
    key, badge_text, badge_cls = flag_of(it)
    badge = f'<span class="thumb-flag {badge_cls}">{esc(badge_text)}</span>' if badge_text else ""
    rjson = review_json(it)
    review_attrs = (f' data-flag="{key}" data-review="{esc(rjson)}"' if rjson else "")
    return (f'<button type="button" class="thumb{" active" if active else ""}"{aria} '
            f'aria-label="Show alternative {it["label"]} — {esc(it["row"])}" data-asset="{esc(it["asset"])}" data-label="{it["label"]}" '
            f'data-index="{it["index"]}" data-row="{esc(it["row"])}" data-model="{esc(it["model_label"])}" data-model-url="{esc(it["model_url"])}" data-size="{esc(size)}" '
            f'data-asked="{esc(size)}" data-cost="${it["cost"]:.4f}" data-seconds="{it["seconds"]}" data-note="{esc(it["note"])}"{review_attrs}{opt_attrs} data-selected="">'
            f'<span class="shot">{badge}<img src="{esc(it["asset"])}" alt="Alternative {it["label"]}" loading="lazy"></span>'
            f'<span class="thumb-cap"><span class="ltr">{it["label"]}</span><span class="m">{esc(cap)}</span></span>{opt_line}</button>')


def head_html(meta: dict, c: dict) -> str:
    legend = "".join(f'<li>{_model_link(next((i["model_label"] for i in c["items"] if i["model"] == m), m), next((i["model_url"] for i in c["items"] if i["model"] == m), ""), "lm")}'
                     f'<span class="x">&times;{sum(1 for i in c["items"] if i["model"] == m)}</span></li>' for m in c["models"])
    n_groups = len(c["groups"])
    word = c["group_by"] or "group"
    eyebrow = meta.get("eyebrow") or f"Image Lab Pro &middot; {esc(c['plan']['intent']) if c['plan'] else 'quick'}"
    parts = [f"{len(c['items'])} images"] + ([f"{n_groups} {word}s"] if n_groups > 1 else []) + [f"{len(c['models'])} model" + ("" if len(c["models"]) == 1 else "s"), f"${c['cost']:.4f} total"]
    cover = cover_of(meta, c)
    nums = ([(str(n_groups), f"{word}s")] if n_groups > 1 else []) + [(str(len(c["items"])), "images"), (f"${c['cost']:.2f}", "total cost")]
    keynums = "".join(f'<li><span class="kn-n">{esc(v)}</span><span class="kn-l">{esc(l)}</span></li>' for v, l in nums)
    cover_html = ""
    if cover:
        it, why = cover
        grp = next((g for g in c["groups"] if it in g["items"]), None)
        gname = ((meta.get("groups") or {}).get(grp["key"], {}).get("name") or grp["key"]) if grp and len(c["groups"]) > 1 else ""
        gi = c["groups"].index(grp) if grp else 0
        where = f"{gname} ({word.capitalize()} {gi + 1})" if gname else ""
        cap = " · ".join(x for x in ["Cover", why if why != "cover" else "", where, it["row"]] if x)
        cover_html = (f'\n    <figure class="cover"><button type="button" class="cover-open" data-round-index="{gi}" data-row="{esc(it["row"])}"'
                      f' aria-label="Open the cover full size: {esc(cap)}"><img src="{esc(it["asset"])}" alt="Cover: alternative {esc(it["label"])}, {esc(it["row"])}"></button>'
                      f'<figcaption>{esc(cap)}</figcaption></figure>')
    return (f'<div class="head-grid"><div class="head-text">\n'
            f'<p class="hero-eyebrow">{eyebrow}</p>\n'
            f'<p class="hero-badges"><span class="hero-badge">AI-generated &middot; not a benchmark</span>'
            + (f'<span class="hero-badge private-note">{esc(PRIVATE_NOTE)}</span>' if c.get("private") else "")
            + '</p>\n'
            f'    <h1>{esc(meta["title"])}</h1>\n'
            f'    <p class="summary">{esc(meta["summary"])}</p>\n'
            f'    <ul class="keynums">{keynums}</ul>\n'
            + (f'    <p class="run-results">{esc(run_results(c))}</p>\n' if run_results(c) else "")
            + f'    <ul class="legend" aria-label="{"model" if len(c["models"]) == 1 else "models"} in this run">{legend}</ul>\n'
            f'    <p class="stats">{" &middot; ".join(parts)}</p>\n</div>{cover_html}</div>')


def cover_of(meta: dict, c: dict):
    """(item, why) for the header picture: the meta file's `cover` row, else the creator's pick (a row tagged "your pick"), else the first image."""
    by_row = {i["row"]: i for i in c["items"]}
    if meta.get("cover") in by_row:
        return by_row[meta["cover"]], "cover"
    pick = next((r for r, t in (meta.get("row_tags") or {}).items() if r in by_row and "pick" in str(t).lower()), None)
    if pick:
        return by_row[pick], "Creator's pick"
    return (c["items"][0], "") if c["items"] else None


WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def _word(n: int) -> str:
    return WORDS[n] if 0 <= n < len(WORDS) else str(n)


def _mode(c: dict) -> str:
    plan = c["plan"]
    if not plan:
        return "Quick: one prompt, spread across models"
    if plan.get("batch_by") or c["group_by"] == "direction":
        n = len(c["groups"])
        return f"Creative Direction: {_word(n)} directions" + (f", {_word(c['wildcards'])} marked wildcard" if c["wildcards"] else "")
    return f"Variation: {len([d for d, v in plan['dimensions'].items() if not (d == 'aspect' and len(v) == 1)])} dimensions"


def _model_runs(c: dict) -> list[tuple[str, int, str, list[str]]]:
    """(label, images, quality or "", sizes) per model, from what each model's attempts actually ran at:
    a model with no quality setting shows none, and each model lists only the sizes it made."""
    out = []
    for m in c["models"]:
        its = [i for i in c["items"] if i["model"] == m]
        qs = sorted({i.get("quality") for i in its if i.get("quality") and i.get("quality") != "auto"})
        out.append((its[0]["model_label"], len(its), " / ".join(qs), sorted({i["size"] for i in its if i["size"]})))
    return out


def facts_html(meta: dict, c: dict) -> str:
    plan = c["plan"]
    runs = _model_runs(c)
    if len({q for _, _, q, _ in runs}) == 1:
        model_text = ", ".join(r[0] for r in runs) + (f", {runs[0][2]} quality" if runs[0][2] else "")
    else:
        model_text = ", ".join(lab + (f" ({q} quality)" if q else " (no quality setting)") for lab, _, q, _ in runs)
    ask = (plan or {}).get("dimensions", {}).get("aspect")
    ask_ratio = (mx.value_name(ask[0]) if ask and len(ask) == 1 else None)
    by_size: dict = {}
    for lab, _, _, szs in runs:
        for sz in szs:
            by_size.setdefault(sz, []).append(lab)
    size_text = (f"{ask_ratio} &rarr; " if ask_ratio else "") + " / ".join(
        esc(sz).replace("x", "&times;") + (f" ({esc(', '.join(labs))})" if len(by_size) > 1 else "") for sz, labs in by_size.items())
    reject = f" &middot; {c['rejected']} submit{'s' if c['rejected'] != 1 else ''} rejected, not charged" if c["rejected"] else ""
    cards = [("Mode", esc(_mode(c))), ("Intent", esc(plan["intent"]) if plan else esc(c["ledger"]["experiment"]["intent"])), ("Model", esc(model_text)),
             ("Images", f'{len(c["items"])} generated{reject}'), ("Size", size_text),
             ("Actual cost", f'${c["cost"]:.4f} <span class="fact-aside">(est. ~${c["est"]:.4f}'
                             + (f'; includes ${sum(float(a["cost"]) for a in c["unshown"]):.4f} for {len(c["unshown"])} billed '
                                f'image{"s" if len(c["unshown"]) != 1 else ""} not shown' if c["unshown"] else "") + ')</span>')]
    for b in c["batches"]:
        info = (meta.get("batches") or {}).get(str(b["no"]), {})
        title = info.get("title") or "Run"
        note = info.get("note") or f"{b['images']} images"
        cards.append((f"Batch {b['no']} · {title}", f"${b['actual_usd']:.4f} &mdash; {esc(note)}"))
    cards += [("Approvals", f"{len(c['batches'])} &mdash; each paid batch quoted and approved on its own"),
              ("Generated", esc(meta.get("generated_on") or (c["batches"][-1]["ended_at"][:10] if c["batches"] else "")))]
    return "".join(f'<div class="fact"><span class="fact-label">{esc(l)}</span><p>{v}</p></div>' for l, v in cards)


def caveats_html(meta: dict) -> str:
    items = meta.get("caveats") or []
    if not items:
        return ""
    lis = "".join(f'<li><span class="tname">{esc(x["title"])}</span><span class="trole">{esc(x["text"])}</span></li>' for x in items)
    return (f'<section class="caveats">\n    <div class="col">\n    <span class="section-label">Caveats</span>\n    <h2>What to know</h2>\n'
            f'    <p class="lead">Read these before using the images. They come from checking every image at full size against the plan\'s visual checks.</p>\n'
            f'      <ul class="tool-list">{lis}</ul>\n    </div>\n  </section>')


def prompt_html(meta: dict, c: dict) -> str:
    p = esc(meta.get("prompt") or (c.get("brief_full") if c.get("plan") and c["plan"].get("brief_file") else None) or c["ledger"]["experiment"]["brief"])
    how = meta.get("how") or list(HOW)
    steps = ("\n" + " " * 8).join(f"<li>{x}</li>" for x in how)
    trigger = meta.get("trigger") or "use Image Lab Pro"
    return (f'<section class="prompt">\n    <div class="col">\n    <span class="section-label">Reuse</span>\n    <h2>The prompt</h2>\n'
            f'    <p class="lead">The exact brief this run used. Copy it, or adapt it.</p>\n'
            f'      <button class="copy btn-ghost" data-target="copy-src">Copy prompt</button>\n'
            f'      <p class="prompt-trigger">&rarr; {esc(trigger)}</p>\n'
            f'      <details class="sec-fold"><summary>Read the brief and how to reuse it</summary>\n'
            f'      <blockquote class="prompt-core">{p}</blockquote>\n'
            f'      <ol class="how">\n        {steps}\n      </ol>\n      </details>\n'
            f'      <span id="copy-src" hidden>{p}</span>\n    </div>\n  </section>')


def credits_html(meta: dict, c: dict) -> str:
    li = (f'<li><span class="tname"><a class="tn" href="https://cogfoundry.ai" target="_blank" rel="noopener">CogFoundry model gateway</a></span>'
          f'<span class="trole">Ran every generation in this run through <code>POST /api/v1/tasks/generations</code> and reported the real per-image cost. Run total: ${c["cost"]:.4f}.</span></li>')
    for m, (_, n_its, q, szs) in zip(c["models"], _model_runs(c)):
        its = [i for i in c["items"] if i["model"] == m]
        link = _model_link(its[0]["model_label"], its[0]["model_url"], "tn")
        count = f"All {n_its}" if n_its == len(c["items"]) else str(n_its)
        quality_text = f", at {esc(q)} quality" if q else (", with no quality setting" if len(c["models"]) > 1 else "")
        sizes_text = " / ".join(esc(sz).replace("x", "&times;") for sz in szs)
        li += (f'<li><span class="tname">{link}</span><span class="trole">{count} image{'' if n_its == 1 else 's'}{quality_text}'
               + (f", {sizes_text}" if sizes_text else "") + '.</span></li>')
    li += (f'<li><span class="tname"><a class="tn" href="{esc(meta.get("project_url") or "https://github.com/cogfoundry-labs/loomloom/tree/main/examples/community/image-lab-pro")}" target="_blank" rel="noopener">Image Lab Pro</a></span>'
           f'<span class="trole">A loomloom community example &mdash; the skill that read the brief, proposed the {_word(len(c["groups"])) + " directions" if c["group_by"] == "direction" else "plan"}, priced each batch, ran only the approved ones and kept a record of every attempt.</span></li>')
    n_models = len(c["models"])
    models_word = "one model" if n_models == 1 else f"{_word(n_models)} models"
    steps = [x for x in (meta.get("method_steps") or []) if x.get("title") and x.get("text")]
    how = ""
    if steps:
        lis = "".join(f'<li><span class="tname">{esc(x["title"])}</span>'
                      + "".join(f'<span class="trole">{esc(para)}</span>' for para in str(x["text"]).split("\n\n") if para.strip()) + '</li>'
                      for x in steps)
        how = (f'      <details class="sec-fold" open><summary>How it worked, step by step</summary>\n'
               f'      <ol class="tool-list method-steps">{lis}</ol>\n      </details>\n')
    intro = [x for x in str(meta.get("method_intro") or "").split("\n\n") if x.strip()]
    lead = ("".join(f'    <p class="lead">{esc(x.strip())}</p>\n' for x in intro) if intro else
            f'    <p class="lead">Image Lab Pro is not a benchmark &mdash; {models_word}, one random draw per row, and the directions differ on purpose. It helps you explore a brief. '
            f'Everything below did real, billed work in this run.</p>\n')
    return (f'<section class="credits">\n    <div class="col">\n    <span class="section-label">Provenance</span>\n    <h2>How this was made</h2>\n'
            + lead + f'{how}      <details class="sec-fold"><summary>The gateway, the {"model" if n_models == 1 else "models"} and the skill</summary>\n'
            f'      <ul class="tool-list">{li}</ul>\n      </details>\n    </div>\n  </section>')


PROV_WORD = {"brief": "From the brief", "original": "Original idea", "trend": "Trend-inspired"}   # a trend inspires; its sources are not proof


def prov_text(label: dict | None) -> str:
    """The origin badge's words: From the brief, Original idea, or Trend-inspired · <trend>."""
    if not label:
        return ""
    src = label.get("source")
    t = label.get("trend") or {}
    return PROV_WORD.get(src, src) + (f" · {t['name']}" if src == "trend" and t.get("name") else "")


NOT_RECORDED = '<em class="tc-missing">not recorded</em>'


def _marked(text: str, phrases: list) -> str:
    """The fragment, escaped, with each phrase of `phrases` (found case- and space-insensitively) wrapped in <mark>."""
    import trend_sheet as ts
    spans = []
    flat = re.sub(r"\s", " ", text)
    for ph in phrases:
        pat = r"\s+".join(re.escape(w) for w in ts.norm(ph).split())
        m = re.search(pat, flat.replace("’", "'").replace("‘", "'"), re.I) if pat else None
        if m:
            spans.append((m.start(), m.end()))
    out, pos = "", 0
    for st, en in sorted(spans):
        if st < pos:
            continue
        out += esc(text[pos:st]) + f"<mark>{esc(text[st:en])}</mark>"
        pos = en
    return out + esc(text[pos:])


def _keep_out(fragment) -> str:
    """The fragment's own keep-out clause (the words after 'Keep out:'), exactly as sent."""
    m = re.search(r"keep out:\s*(.+)$", fragment or "", re.I | re.S)
    return m.group(1).strip().rstrip(".") if m else ""


def origin_html(label: dict, items: list, c: dict | None) -> str:
    """The trail of a direction that is not trend-led: from the brief (direction 1) or an original idea. What it took from the brief
    (`brief_use`: the brief's words -> the prompt words), the rule a wildcard relaxes, what it kept out, the exact words sent, the images."""
    import trend_sheet as ts
    src = label.get("source")
    c = c or {}
    brief = c.get("brief_full") or ""
    use = label.get("brief_use") or []
    frag = label.get("fragment")
    keep = _keep_out(frag)
    rows = [i["row"] for i in (items or [])]
    span = (f"{rows[0]}&ndash;{rows[-1]}" if len(rows) > 1 else (rows[0] if rows else ""))
    def pair(u):
        miss = "" if not brief or ts.contains(brief, u["from"]) else ' <em class="tc-missing">not found in the brief</em>'
        return (f'<li><span class="tc-from">&ldquo;{esc(u["from"])}&rdquo;</span>{miss} <span class="tc-arrow">&rarr;</span> '
                f'<span class="tc-to">&ldquo;{esc(u["prompt"])}&rdquo;</span></li>')
    pairs = "".join(pair(u) for u in use)
    taken = "".join(f"<li>{esc(u['prompt'])}</li>" for u in use)
    relax = "".join(f"<li>{esc(x)}</li>" for x in label.get("relaxes") or [])
    if src == "brief":
        insp, note = "Your brief, used as written.", "Built from your brief alone: no trend and no outside source."
        taken_dt = "Taken from your brief"
    else:
        insp = "An original idea proposed by the assistant and approved by you in the plan: no trend and no outside source."
        note, taken_dt = "No outside sources: the idea is the assistant's own.", "What it keeps from your brief"
    short = f'<dl class="tc-short"><dt>Inspiration</dt><dd>{esc(insp)}</dd>'
    if relax:
        short += f'<dt>The rule it relaxes</dt><dd><ul class="tc-taken">{relax}</ul><span class="tc-meta">a wildcard: approved by you</span></dd>'
    short += f'<dt>{taken_dt}</dt><dd>{f"<ul class=tc-taken>{taken}</ul>" if taken else NOT_RECORDED}</dd>'
    short += f'<dt>Kept out</dt><dd>{esc(keep) if keep else NOT_RECORDED}</dd></dl>'
    brief_step = (f'<blockquote class="tc-frag tc-brief">{_marked(brief, [u["from"] for u in use])}</blockquote>'
                  f'<p class="tc-meta">Marked: the words this direction took. From {esc(c.get("brief_src") or "the plan")}.</p>') if brief else NOT_RECORDED
    steps = [("Your brief", brief_step)]
    if src != "brief":
        steps.append(("The idea, and the rule it relaxes", f'<p>{esc(insp)}</p>' + (f'<ul class="tc-list">{relax}</ul>' if relax else "")))
    steps += [
        ("What was taken from the brief", (f'<ul class="tc-list tc-pairs">{pairs}</ul>' if pairs else f"<p>{NOT_RECORDED}</p>")
         + '<p class="tc-meta">Brief words &rarr; the prompt words they became.</p>'),
        ("The exact words sent to the model for this direction",
         (f'<blockquote class="tc-frag">{_marked(frag, [u["prompt"] for u in use])}</blockquote>' if frag else NOT_RECORDED)
         + '<p class="tc-meta">Marked: the words taken from the brief. The brief\'s fixed lines, the same for every direction, were sent too.</p>'),
        ("The images", f'<p>The {len(rows)} images in the gallery below ({span}) were generated from these words.</p>'),
    ]
    lis = "".join(f'<li><span class="tc-k">{k + 1} · {esc(h)}</span>{b}</li>' for k, (h, b) in enumerate(steps))
    return (f'<div class="trend-chain"><p class="tc-title">Where this direction came from</p>{short}<p class="tc-note">{esc(note)}</p>'
            f'<details class="tc-full"><summary>Show the full trail: your brief, what was taken, and the exact words sent</summary>'
            f'<ol class="tc-steps">{lis}</ol></details></div>')


def provenance_html(label: dict | None, items: list | None = None, c: dict | None = None) -> tuple:
    """(badge, chain) for a direction's origin. A trend-led one gets the whole trail: each source and what it says, the trend as read
    from them, which Trend Sheet words became which prompt words, the exact fragment with those words marked, and the images."""
    import trend_sheet as ts
    if not label:
        return "", ""
    src = label.get("source")
    t = label.get("trend") or {}
    badge = f'<span class="hero-badge prov prov-{esc(src)}">{esc(prov_text(label))}</span>'
    if src != "trend":
        return badge, origin_html(label, items or [], c)
    if label.get("problem"):
        return badge, f'<div class="trend-chain"><p class="tc-title">Where this direction came from</p><p>{esc(label["problem"])}</p></div>'
    srcs = ""
    for s_ in t.get("sources") or []:
        name = s_.get("title") or s_.get("url") or "source"
        head = f'<a href="{esc(s_["url"])}" target="_blank" rel="noopener">{esc(name)}</a>' if s_.get("url") else esc(name)
        facts = " · ".join(esc(x) for x in [s_.get("kind"), s_.get("published") or (f"seen {s_['observed_at']}" if s_.get("observed_at") else None)] if x)
        read = f'read: {esc(s_["read"])}' if s_.get("read") else f"read: {NOT_RECORDED}"
        says = esc(s_["supports"]) if s_.get("supports") else NOT_RECORDED
        quote = f' <q>{esc(s_["quote"])}</q>' if s_.get("quote") else ""
        srcs += f'<li><span class="tc-src">{head}</span> <span class="tc-meta">{facts}{" · " if facts else ""}{read}</span><br><span class="tc-says">What it says: {says}{quote}</span></li>'
    grade = " · ".join(esc(f"{k.replace('_', ' ')}: {t[k]}") for k in ("stage", "evidence_strength", "relevance") if t.get(k))
    weak = ' <span class="tc-meta">(one source: a hypothesis, not an established trend)</span>' if t.get("evidence_strength") == "weak" else ""
    use = label.get("use") or []
    pairs = "".join(f'<li><span class="tc-from">&ldquo;{esc(u["from"])}&rdquo;</span> <span class="tc-arrow">&rarr;</span> <span class="tc-to">&ldquo;{esc(u["prompt"])}&rdquo;</span></li>' for u in use)
    frag = label.get("fragment")
    rows = [i["row"] for i in (items or [])]
    span = (f"{rows[0]}&ndash;{rows[-1]}" if len(rows) > 1 else (rows[0] if rows else ""))
    steps = [
        ("The sources", (f'<ul class="tc-list">{srcs}</ul>' if srcs else NOT_RECORDED) + (f'<p class="tc-meta">Graded {grade}{weak}</p>' if grade else "")),
        ("The trend, as read from them", f'<p>{esc(t["visual_mechanism"]) if t.get("visual_mechanism") else NOT_RECORDED}</p>'),
        ("What was taken, and what was kept out",
         (f'<ul class="tc-list tc-pairs">{pairs}</ul>' if pairs else f"<p>{NOT_RECORDED}</p>")
         + f'<p class="tc-meta">Trend Sheet words &rarr; the prompt words they became.</p>'
         + f'<p>Kept out: {esc(t["avoid"]) if t.get("avoid") else NOT_RECORDED}</p>'),
        ("The exact words sent to the model for this direction",
         (f'<blockquote class="tc-frag">{_marked(frag, [u["prompt"] for u in use])}</blockquote>' if frag else NOT_RECORDED)
         + '<p class="tc-meta">Marked: the words taken from the trend. The brief\'s fixed lines, the same for every direction, were sent too; the trend\'s name never was.</p>'),
        ("The images", f'<p>The {len(rows)} images in the gallery below ({span}) were generated from these words.</p>'),
    ]
    lis = "".join(f'<li><span class="tc-k">{k + 1} · {esc(h)}</span>{b}</li>' for k, (h, b) in enumerate(steps))
    # the short version first: the inspiration with its evidence, then the prompt words taken and what was kept out
    srcs_ = t.get("sources") or []
    who = srcs_[0].get("title") if len(srcs_) == 1 and srcs_[0].get("title") else f"{len(srcs_)} sources"
    ev = {"weak": "weak evidence, a hypothesis", "moderate": "moderate evidence", "strong": "strong evidence"}.get(t.get("evidence_strength"), "evidence not graded")
    facts = [who, ev] + ([f"{t['relevance']} relevance to this brief"] if t.get("relevance") else [])
    insp = (f'<span class="tc-name">{esc(t.get("name") or "a trend")}</span>'
            f'<ul class="tc-facts">{"".join(f"<li>{esc(x)}</li>" for x in facts)}</ul>')
    taken = "".join(f"<li>{esc(u['prompt'])}</li>" for u in use)
    short = (f'<dl class="tc-short"><dt>Inspiration</dt><dd>{insp}</dd>'
             f'<dt>Taken into the prompt</dt><dd>{f"<ul class=tc-taken>{taken}</ul>" if taken else NOT_RECORDED}</dd>'
             f'<dt>Kept out</dt><dd>{esc(t["avoid"]) if t.get("avoid") else NOT_RECORDED}</dd></dl>')
    return badge, (f'<div class="trend-chain"><p class="tc-title">Where this direction came from</p>{short}'
                   f'<p class="tc-note">{esc(ts.NO_SOURCE_IMAGES)}</p>'
                   f'<details class="tc-full"><summary>Show the full trail: sources, what each says, and the exact words sent</summary>'
                   f'<ol class="tc-steps">{lis}</ol></details></div>')


def overview_html(meta: dict, c: dict, gi: int) -> str:
    """Every direction at a glance, above the switcher: a picture (the creator's pick in it, else its first image), the name, where it came
    from and its idea. Clicking one shows that direction."""
    n = len(c["groups"])
    if n < 2:
        return ""
    word = c["group_by"] or "group"
    picks = {r for r, t in (meta.get("row_tags") or {}).items() if "pick" in str(t).lower()}
    cards = ""
    for k, g in enumerate(c["groups"]):
        info = (meta.get("groups") or {}).get(g["key"], {})
        it = next((i for i in g["items"] if i["row"] in picks), g["items"][0])
        badge = prov_text((c.get("provenance") or {}).get("by_direction", {}).get(g["key"]))
        on = k == gi
        cards += (f'<button type="button" class="dov-card{" on" if on else ""}" data-round-index="{k}"{" aria-current=\"true\"" if on else ""}>'
                  f'<img src="{esc(it["asset"])}" alt="" loading="lazy"><span class="dov-text">'
                  f'<span class="dov-k">{esc(word.capitalize())} {k + 1}{" &middot; shown" if on else ""}</span>'
                  f'<span class="dov-name">{esc(info.get("name") or g["key"])}</span>'
                  + (f'<span class="dov-badge">{esc(badge)}</span>' if badge else "")
                  + (f'<span class="dov-idea">{esc(info["idea"])}</span>' if info.get("idea") else "")
                  + '</span></button>')
    return (f'<section class="dir-overview" aria-label="All {esc(word)}s"><p class="dov-title">The {_word(n)} {esc(word)}s</p>'
            f'<div class="dov-grid">{cards}</div></section>')


def body_html(meta: dict, c: dict, gi: int) -> str:
    g = c["groups"][gi]
    items = g["items"]
    n = len(c["groups"])
    info = (meta.get("groups") or {}).get(g["key"], {})
    word = (c["group_by"] or "group").upper()
    nav = ""
    if n > 1:
        prev_i, next_i = (gi - 1) % n, (gi + 1) % n
        nav = (f'<nav class="round-nav" aria-label="Switch which {esc(c["group_by"] or "group")} is shown">\n'
               f'    <button type="button" class="round-nav-btn prev" id="round-prev" data-round-index="{prev_i}">&#8592; VIEW {word} {prev_i + 1}</button>\n'
               f'    <span class="round-nav-label">{word} {gi + 1} / {n}</span>\n'
               f'    <button type="button" class="round-nav-btn next" id="round-next" data-round-index="{next_i}">VIEW {word} {next_i + 1} &#8594;</button>\n  </nav>')
    direction = ""
    if n > 1:
        cost = sum(i["cost"] for i in items)
        wild = ('<span class="hero-badge dir-wild">wildcard &middot; relaxes one rule of the brief (approved by you)</span>' if info.get("wildcard") else "")
        badge, chain = provenance_html((c.get("provenance") or {}).get("by_direction", {}).get(g["key"]), items, c)
        wild = badge + wild
        cards = ""
        if info.get("gives_up"):
            cards += f'<div class="fact"><span class="fact-label">Gives up</span><p>{esc(info["gives_up"])}</p></div>'
        if info.get("outcome"):
            cards += f'<div class="fact"><span class="fact-label">How it turned out</span><p>{esc(info["outcome"])}</p></div>'
        cards += f'<div class="fact"><span class="fact-label">In this {esc(c["group_by"] or "group")}</span><p>{len(items)} images &middot; ${cost:.4f}</p></div>'
        direction = (f'<section class="direction">\n    <span class="section-label">{esc((c["group_by"] or "group").capitalize())} {gi + 1} of {n}</span>\n    <h2>{esc(info.get("name") or g["key"])}</h2>\n    {wild}\n'
                     + (f'    <p class="lead">{esc(info["idea"])}</p>\n' if info.get("idea") else "")
                     + f'    <div class="facts dir-facts">{cards}</div>\n{check_results_html(items, c)}{chain}  </section>')
    first = items[0]
    # full-size view browses every image of the run: its arrows cross from one direction into the next, the buttons jump to a direction
    lb_data = lb_dirs = ""
    if n > 1:
        total = sum(len(x["items"]) for x in c["groups"])
        offset = sum(len(x["items"]) for x in c["groups"][:gi])
        lb_data = f' data-round="{gi}" data-rounds="{n}" data-offset="{offset}" data-total="{total}"'
        def gname(k):
            return (meta.get("groups") or {}).get(c["groups"][k]["key"], {}).get("name") or c["groups"][k]["key"]
        btns = "".join(f'<button type="button" class="lb-dir{" on" if k == gi else ""}" data-round-index="{k}"'
                       f'{" aria-current=\"true\"" if k == gi else ""} title="{esc(gname(k))}"><span class="lb-dir-n">{k + 1}</span><span class="lb-dir-name"> {esc(gname(k))}</span></button>'
                       for k in range(n))
        lb_dirs = f'      <div class="lb-dirs js-only" role="group" aria-label="Jump to a {esc(c["group_by"] or "group")}">{btns}</div>\n'
        lb_data += f' data-where="{esc((c["group_by"] or "group").capitalize())} {gi + 1} &middot; {esc(gname(gi))}"'
    dims = c.get("option_dims") or []
    thumbs = "\n      ".join(thumb_html(it, k == 0, dims) for k, it in enumerate(items))
    first_opts = options_of(first, dims)
    opts_line = f'      <p class="gallery-opts" id="hero-opts"{"" if first_opts else " hidden"}>{options_html(first_opts)}</p>\n' if dims else ""
    st_cls, st_text = status_of(first, c["labels"])
    status_line = (f'      <p class="gallery-status {st_cls}" id="hero-status"{"" if st_text else " hidden"}>{esc(st_text)}</p>\n' if c["reviewed"] else "")
    planned = [r for r in c["ledger"]["rows"] if r.get("status") != "Removed" and (not c["group_by"] or r["params"].get(c["group_by"]) == g["key"])]
    ids_note = (f' {len(items)} of {len(planned)} planned combinations were generated. A&ndash;{items[-1]["label"]} label the images here; '
                f'{esc(first["row"])} and the like are rows of the experiment workbook.' if len(planned) > len(items) else "")
    nw = _word(len(items))
    distinct = dims and len(items) > 1 and len({tuple(map(tuple, options_of(it, dims))) for it in items}) == len(items)
    names = [esc(d) for d in dims]
    combo = (f', each a different combination of {", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]}' if distinct else "")
    lead = (f'{nw[0].upper() + nw[1:]} alternative{"s" if len(items) != 1 else ""}{combo}. '
            f'Select one to see it full size and how it checked out.{ids_note}')
    size = first["size"].replace("x", "×")
    meta_line = (f'Alternative {first["label"]} &middot; {esc(first["row"])} &middot; {_model_link(first["model_label"], first["model_url"])}'
                 f' &middot; {esc(size)} &middot; ${first["cost"]:.4f} &middot; {first["seconds"]}s')
    gallery = (f'<section class="gallery">\n    <span class="section-label">Gallery</span>\n    <h2>Pick your image</h2>\n'
               f'    <p class="lead">{lead}</p>\n'
               f'    <div class="gallery-main">\n      <div class="hero-frame">\n'
               f'        <button type="button" class="hero-nav prev js-only" id="hero-prev" aria-label="Previous alternative">&#8592;</button>\n'
               f'        <button type="button" class="hero-nav next js-only" id="hero-next" aria-label="Next alternative">&#8594;</button>\n'
               f'        <button type="button" class="hero-open btn-solid js-only" id="hero-open" aria-label="Open full size">&#8599; Open full size</button>\n'
               f'        <a id="hero-link" href="{esc(first["asset"])}" target="_blank" rel="noopener"><img id="hero-img" src="{esc(first["asset"])}" alt="Alternative {first["label"]}"></a>\n      </div>\n'
               f'{status_line}'
               f'{opts_line}'
               f'      <p class="gallery-meta" id="hero-meta">{meta_line}</p>\n'
               f'      <p class="gallery-noteline" id="hero-note">{esc(first["note"])}</p>\n'
               f'{panel_html(first, c)}'
               f'      <p class="gallery-hint">\n        <span>Click image to open full size<span class="js-only"> &middot; &#8592; &#8594; to browse</span></span>\n'
               f'      <span class="pos" id="hero-pos">1 / {len(items)}</span>\n      </p>\n'
               f'      <button type="button" class="link-btn btn-ghost js-only" id="copy-alt-link">Copy link to alternative {first["label"]}</button>\n    </div>\n'
               f'{chips_html(items, c)}{option_filters_html(items, dims)}'
               f'    <div class="gallery-thumbs" aria-label="alternatives">\n      {thumbs}\n    </div>\n'
               f'    <div class="lightbox" id="lightbox" hidden role="dialog" aria-modal="true" aria-label="Full size image"{lb_data}>\n'
               f'      <button type="button" class="lb-close" id="lb-close" aria-label="Close (Esc)">&times;</button>\n'
               f'{lb_dirs}'
               f'      <button type="button" class="lb-nav prev" id="lb-prev" aria-label="Previous alternative">&#8592;</button>\n'
               f'      <button type="button" class="lb-nav next" id="lb-next" aria-label="Next alternative">&#8594;</button>\n'
               f'      <figure class="lb-figure">\n        <img id="lb-img" src="{esc(first["asset"])}" alt="">\n'
               f'        <figcaption class="lb-bar">\n          <span id="lb-meta"></span>\n'
               f'          <span class="lb-right"><span id="lb-pos"></span><button type="button" class="lb-linkbtn" id="lb-copy-link">Copy link</button><a id="lb-raw" href="{esc(first["asset"])}" target="_blank" rel="noopener">Open raw &#8599;</a></span>\n'
               f'        </figcaption>\n      </figure>\n    </div>\n  </section>')
    facts = (f'<section class="run-facts">\n    <div class="col">\n    <span class="section-label">Details</span>\n    <h2>The run</h2>\n'
             f'    <p class="lead">{len(c["items"])} images, ${c["cost"]:.4f} actually billed, {len(c["batches"])} paid batch{"es" if len(c["batches"]) != 1 else ""}, each quoted and approved on its own. '
             f'These facts are for the whole run, not only this {esc(c["group_by"] or "group")}.</p>\n'
             f'      <details class="sec-fold"><summary>Model, sizes, costs and batches</summary>\n'
             f'      <div class="facts">{facts_html(meta, c)}</div>\n      </details>\n    </div>\n  </section>')
    return "\n\n  ".join(x for x in [overview_html(meta, c, gi), nav, direction, gallery, caveats_html(meta), takeaway_html(meta), prompt_html(meta, c), facts, method_html(meta, c), credits_html(meta, c)] if x)


def takeaway_html(meta: dict) -> str:
    """An optional closing line the creator writes in the meta file (`takeaway`: {title, text}); never generated."""
    t = meta.get("takeaway")
    if not isinstance(t, dict) or not t.get("title"):
        return ""
    return (f'<section class="takeaway">\n    <div class="col">\n    <span class="section-label">Takeaway</span>\n    <h2>{esc(t["title"])}</h2>\n'
            + (f'    <p class="lead">{esc(t["text"])}</p>\n' if t.get("text") else "") + '    </div>\n  </section>')


# --------------------------------------------------------------------------- #
# writing the folder
# --------------------------------------------------------------------------- #
PRIVATE_NOTE = "Private · shows a real person's photo · not for publishing"


def private_template(tpl: str) -> str:
    """The page for local viewing only: no link-preview tags or canonical link, no Share cluster, and noindex."""
    tpl = re.sub(r'\{\{CANONICAL\}\}|<meta (?:property="og:|name="twitter:)[^>]*>\n', "", tpl)
    tpl = re.sub(r'\s*<div class="share js-only">.*?</div>', "", tpl, count=1, flags=re.S)
    tpl = tpl.replace('<meta name="description" content="{{DESCRIPTION}}">',
                      '<meta name="description" content="{{DESCRIPTION}}">\n<meta name="robots" content="noindex, nofollow">', 1)
    if re.search(r'<meta (?:property="og:|name="twitter:)|\{\{CANONICAL\}\}|id="share-x"', tpl) or "noindex" not in tpl:
        raise CaseStudyError("internal: the template changed and the private page could not strip its sharing parts; nothing was built")
    return tpl


def write_assets(exp: Path, out: Path, items: list[dict]) -> None:
    try:
        from PIL import Image
    except ImportError as e:
        raise CaseStudyError("the case study needs Pillow (pip install Pillow)") from e
    (out / "assets").mkdir(parents=True, exist_ok=True)
    for it in items:
        im = Image.open(sh._safe_image(exp, it["file"])).convert("RGB")
        longest = max(im.size)
        if longest > 2048:
            s = 2048 / longest
            im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        im.save(out / it["asset"], format="JPEG", quality=95, optimize=True, progressive=True)


def build(exp_dir, out_dir, meta_path, force: bool = False) -> dict:
    exp, out = Path(exp_dir), Path(out_dir)
    if not (exp / "ledger.json").exists():
        raise CaseStudyError(f"{exp} has no ledger.json")
    meta = load_meta(meta_path)
    c = collect(exp, meta)
    if out.exists() and any(out.iterdir()):
        if not force:
            raise CaseStudyError(f"{out} already has files: pass --force to replace them")
        here, there = out.resolve(), exp.resolve()
        if there == here or here in there.parents:
            raise CaseStudyError(f"{out} is, or contains, the experiment folder: refusing to replace it")
        if not ((out / "index.html").exists() or (out / "case-study-data.json").exists()):
            raise CaseStudyError(f"{out} has files but is not a case-study folder (no index.html or case-study-data.json): refusing to delete it. Choose an empty or new folder")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    write_assets(exp, out, c["items"])
    tpl = TEMPLATE.read_text(encoding="utf-8")
    page_title = meta.get("page_title") or meta["title"]
    canon = (meta.get("canonical_url") or "").strip()
    cover = cover_of(meta, c)                       # the link preview shows the cover, the creator's pick when there is one
    og = (canon.rstrip("/") + "/" if canon else "") + (cover[0] if cover else c["groups"][0]["items"][0])["asset"]
    canon_block = (f'<link rel="canonical" href="{esc(canon)}">\n<meta property="og:url" content="{esc(canon)}">\n' if canon else "")
    rounds = [{"round": gi + 1, "title": f"{meta['title']}: {(meta.get('groups') or {}).get(g['key'], {}).get('name') or g['key']}" if len(c["groups"]) > 1 else meta["title"],
               "head": head_html(meta, c), "body": body_html(meta, c, gi)} for gi, g in enumerate(c["groups"])]
    if c["private"]:
        tpl = private_template(tpl)
    page = (tpl.replace("{{PAGE_TITLE}}", esc(page_title)).replace("{{DESCRIPTION}}", esc(meta["summary"])).replace("{{OG_IMAGE}}", esc(og))
            .replace("{{CANONICAL}}", canon_block).replace("{{WORDMARK}}", esc(meta.get("wordmark") or "Image Lab Pro"))
            .replace("{{ROUND_HEAD}}", rounds[0]["head"]).replace("{{ROUND_BODY}}", rounds[0]["body"])
            .replace("{{ROUNDS_JSON}}", re.sub(r"(?i)</(script)", r"<\\/\1", json.dumps(rounds, ensure_ascii=False))))
    (out / "index.html").write_text(page, encoding="utf-8", newline="\n")
    prompt = meta.get("prompt") or c["ledger"]["experiment"]["brief"]
    data = []
    for g in c["groups"]:
        info = (meta.get("groups") or {}).get(g["key"], {})
        its = g["items"]
        data.append({"kicker": c["plan"]["intent"] if c["plan"] else c["ledger"]["experiment"]["intent"], "title": meta["title"], "slug": meta["slug"],
                     "group": {"by": c["group_by"], "number": g["index"] + 1, "key": g["key"], **{k: info[k] for k in ("name", "idea", "gives_up", "outcome", "wildcard") if k in info}},
                     "summary": meta["summary"], "prompt": prompt, "prompt_trigger": meta.get("trigger") or "use Image Lab Pro",
                     "stats": {"images_total": len(c["items"]), "groups": len(c["groups"]), "models": len(c["models"]), "model_labels": [r[0] for r in _model_runs(c)],
                               "actual_usd": c["cost"], "estimated_usd": c["est"], "sizes": c["sizes"], "quality": c["quality"],
                               "group_images": len(its), "group_usd": round(sum(i["cost"] for i in its), 4)},
                     "batches": [{"no": b["no"], "actual_usd": b["actual_usd"], "estimated_usd": b["estimated_usd"], "images": b["images"],
                                  **{k: v for k, v in (meta.get("batches") or {}).get(str(b["no"]), {}).items()}} for b in c["batches"]],
                     "generated_on": meta.get("generated_on") or (c["batches"][-1]["ended_at"][:10] if c["batches"] else ""),
                     "attribution": {"text": "Generated with CogFoundry's model gateway", "url": "https://cogfoundry.ai"},
                     "alternatives": [{"index": i["index"], "of": len(its), "label": i["label"], "row": i["row"], "asset": i["asset"], "model_label": i["model_label"],
                                       "model_url": i["model_url"], "cost_usd": i["cost"], "seconds": i["seconds"], "actual_size": i["size"], "status": "COMPLETED",
                                       "note": i["note"], "take": i["take"], "levers": {k: v for k, v in i["params"].items() if k not in (c["group_by"], "aspect")},
                                       **({"review": {"reviewer": i["review"]["reviewer"], "source": i["review"]["source"], "checks": i["review"]["checks"]}} if i["review"] and i["review"].get("checks") else {}),
                                       **({"model_review": {"reviewer": i["model_review"]["reviewer"], "checks": i["model_review"]["checks"]}} if i.get("model_review") and i["model_review"].get("checks") else {})}
                                      for i in its],
                     "checks": c["checks"], "check_labels": c["labels"], "caveats": meta.get("caveats") or [], "private": c["private"],
                     **({"provenance": (c["provenance"] or {}).get("by_direction", {}).get(g["key"])} if c["provenance"] else {})})
    (out / "case-study-data.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    mb = sum(p.stat().st_size for p in (out / "assets").glob("*.jpg")) / 1048576
    return {"out": out, "images": len(c["items"]), "groups": len(c["groups"]), "assets_mb": round(mb, 1), "cost": c["cost"], "private": c["private"]}


def add_args(ap) -> None:
    ap.add_argument("--dir", required=True, help="the finished experiment folder")
    ap.add_argument("--out", required=True, help="the case-study folder to write (index.html, case-study-data.json, assets/)")
    ap.add_argument("--meta", required=True, help="the case-study meta file: title, summary, group descriptions, caveats (see references/case-study/README.md)")
    ap.add_argument("--force", action="store_true", help="replace a folder that already has files")


def run(a) -> int:
    try:
        r = build(a.dir, a.out, a.meta, a.force)
    except (CaseStudyError, mx.PlanError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"case study: {r['out']}  ({r['images']} images in {r['groups']} group(s), {r['assets_mb']} MB, total ${r['cost']:.4f})")
    if r["private"]:
        print("private page: a person is pictured and the publish confirmation is not recorded, so it has no share buttons or "
              "link previews. Keep it local; publishing needs the user's yes to the publish notice and `acknowledge-person --publish`.")
    return 0
