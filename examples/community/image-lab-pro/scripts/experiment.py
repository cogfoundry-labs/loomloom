#!/usr/bin/env python3
"""Image Lab Pro experiment commands (M1; design-v2.md sections 5 and 7). No gateway calls.

  python experiment.py plan      --plan plan.json --out <dir> [--target 30]
        validate the plan, enumerate valid combinations, recommend a pairwise-covering first
        batch, write plan.json + ledger.json + experiment.xlsx (recommended rows ticked).
  python experiment.py preflight --dir <dir>
        read the workbook, validate, compile, price; write snapshots/<fingerprint>.json.
  python experiment.py refresh   --dir <dir>
        read the workbook (read-only), merge user edits, keep experiment.prev.xlsx,
        write a fresh workbook from the ledger.
  python experiment.py retry     --dir <dir> [--include-unknown]
        preflight for rows in Failed/Partial: only the missing samples; writes a snapshot.
  python experiment.py quick     --prompt TEXT --intent LABEL --count N [--models a,b] --out <dir>
        quick mode: an implicit experiment whose only dimension is the model (v0.1 behavior).
        Writes ledger.json + a snapshot; no workbook.
  python experiment.py run       --dir <dir> --confirm <fingerprint> [--max-usd N] [--again]
        generate the approved snapshot (this spends money).
  python experiment.py check     [--plan plan.json]
        no-spend consistency checks of the M1 data files (and a plan, if given).

All of these are also subcommands of image.py.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import compile as cp  # noqa: E402
import ledger as lg  # noqa: E402
import matrix as mx  # noqa: E402
import preflight as pf  # noqa: E402
import workbook as wbk  # noqa: E402

WORKBOOK_ROW_CAP = 5000


def row_mode(plan: dict, row: dict) -> str:
    return cp.mode_for_row(plan, row)


def compile_prompts(plan: dict, ledger: dict) -> dict:
    cat = cp.load_catalog()
    out = {}
    for row in ledger["rows"]:
        if row["status"] == "Removed":
            continue
        params = {d: v for d, v in row["params"].items() if v}
        ids, _ = cp.resolve_reference(plan, row)
        role = next((r.get("role") for r in plan.get("references", []) if ids and r["id"] == ids[0]), None)
        out[row["id"]] = cp.compile_prompt(plan, params, row_mode(plan, row), cat, role)["prompt"]
    return out


def check_intent(plan: dict) -> None:
    """An unknown intent label silently fell back to `generic` in the Advisor; refuse it instead."""
    known = [p["intent"] for p in pf.il.load_policy()]
    if plan["intent"] not in known:
        raise mx.PlanError(f"intent {plan['intent']!r} is not one of the known intents: " + "; ".join(known))


PLANNER_MAX_DIMS, PLANNER_MAX_VALUES, PLANNER_MAX_VALID = 4, 4, 150      # the planner skill's limits (skills/plan.md); a dry-run warning, not a refusal
WORKLOAD_WARN_IMAGES, WORKLOAD_WARN_USD, UNVERIFIED_WARN_IMAGES = 60, 2.0, 24   # advisory: a big first batch, a big known cost, or many images with no verified price
DIRECTIONS_MIN, DIRECTIONS_MAX, DIRECTION_MIN_IMAGES = 3, 10, 4                  # the Creative Direction method (skills/direction.md); a warning, not a refusal


SKILL_ROOT = Path(__file__).resolve().parent.parent


def inside_installed_skill(path, root=None) -> bool:
    """True when `path` is inside the skill's own folder and that folder is an installed copy (.../skills/<name>), where an update replaces it."""
    root = Path(root or SKILL_ROOT).resolve()
    if root.parent.name != "skills":
        return False
    try:
        Path(path).resolve().relative_to(root)
        return True
    except ValueError:
        return False


def warn_inside_skill(out) -> None:
    if inside_installed_skill(out):
        print(f"note: {out} is inside the skill's own folder ({SKILL_ROOT}). Updating the skill replaces that folder, and your experiment with it. "
              f"Keep your work in a folder of your own, for example ./image-lab-out/<name>.", file=sys.stderr)


def spread_models(plan: dict, adv) -> list[str]:
    """The two models a `spread` plan compares: for a plan with references, only models that take a reference and did not alter the
    product in a reference test, those with a verified reference call first. One function for the dry run and the build, so the quote prices the models the build writes."""
    if not plan.get("references"):
        return adv.top_models(2)
    support = pf.load_reference_support()
    usable = {m for m, v in support.items() if v.get("state") in pf.REF_OK and (v.get("identity") or {}).get("result") != "changed"}
    tested = {m for m in usable if support[m]["state"] == "verified"}
    return (adv.top_models(2, tested) + adv.top_models(2, usable - tested))[:2]      # documented ones only fill a gap


def build_experiment(plan_path, out_dir, target: int = 30, dry_run: bool = False) -> dict:
    """Validate a plan, enumerate, recommend a covering batch and (unless `dry_run`) write
    plan.json, ledger.json and experiment.xlsx. A dry run touches no file: it is how a planner
    checks a draft plan and shows the user the size of the experiment before confirming it."""
    plan_path, out = Path(plan_path), Path(out_dir)
    plan = mx.load_plan(plan_path)
    if not dry_run:
        warn_inside_skill(out)
    check_intent(plan)
    if dry_run:                                      # nothing is written or sent, so no consent is needed yet
        return preview_plan(plan, target, plan_path.parent)
    if (out / "ledger.json").exists():
        raise mx.PlanError(f"{out} already holds an experiment (ledger.json). `plan` starts a new experiment and "
                           f"would destroy that one's history (attempts, request ids, costs). Use a new --out; to "
                           f"change this one, edit experiment.xlsx and run `preflight`.")
    lg.assert_unlocked(out)
    notice = mx.consent_problem(plan)
    if notice:
        raise mx.PlanError(notice + " Once the user confirms, record it with `image.py acknowledge-person "
                           "--plan <plan.json>`.")
    out.mkdir(parents=True, exist_ok=True)
    if plan_path.resolve() != (out / "plan.json").resolve():
        shutil.copy2(plan_path, out / "plan.json")
    for ref in plan.get("references", []):                 # bring reference files next to the experiment
        dst, src = out / ref["file"], plan_path.parent / ref["file"]
        if not dst.exists() and src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    adv = pf.Advisor(plan["intent"])
    extra = None
    if plan.get("model_strategy", "single") == "spread":
        extra = {"model": spread_models(plan, adv)}
    dims = mx.dimensions(plan, extra)
    result = mx.cover_for_plan(plan, dims, target)
    valid = mx.enumerate_valid(dims, mx.excludes(plan))
    recommended = set(result["rows"])
    write_all = len(valid) <= WORKBOOK_ROW_CAP
    chosen = valid if write_all else result["rows"]

    names = [d for d in dims if d != "model"]
    ledger = lg.new_ledger(plan, names, [])
    for combo in chosen:
        full = dict(zip(dims, combo))
        model = full.pop("model", None)
        lg.add_row(ledger, full, selected=combo in recommended, model=model)
    takes = plan.get("takes", 1)
    if takes > 1:                                          # more images of the ticked rows are more rows (Take 2, 3)
        lg.add_takes(ledger, [r["id"] for r in list(ledger["rows"]) if r["selected"]], takes - 1)
    lg.save(out / "ledger.json", ledger)

    est = pf.run_preflight(out, advisor=adv, write=False)   # estimate only; touches no file
    prompts = compile_prompts(plan, ledger)
    wb = wbk.write_workbook(out / "experiment.xlsx", ledger, plan, prompts=prompts, models=pf.il.usable_models(adv.catalog))
    if Path(wb).resolve() == (out / "experiment.xlsx").resolve():
        ledger["experiment"]["main_workbook_rows"] = [r["id"] for r in ledger["rows"]]
        lg.save(out / "ledger.json", ledger)
    return {"plan": plan, "result": result, "valid": len(valid), "rows_written": len(ledger["rows"]),
            "recommended": len(recommended), "target": target, "takes": takes, "estimate": est, "workbook": wb, "dims": dims}


def il_shape_q(entry: dict) -> list:
    return pf.il._shape(entry)["quality_values"]


SMALL_TYPE = frozenset("small tiny quiet subtle discreet modest compact delicate understated".split())
BIG_TYPE = frozenset("huge big large giant massive oversized enormous filling chunky".split())
LETTER_WORDS = frozenset("letter letters lettering headline headlines type typeface font text".split())


def _words(text) -> set:
    return set(re.findall(r"[a-z]+", str(text).lower()))


def lever_conflicts(plan: dict) -> list[str]:
    """Creative directions only: a shared lever that is not scoped with `only_in` is combined with every direction, so a headline
    style of "quiet small letters" lands on a direction whose own type trait is "huge blocky letters". The checker cannot read
    meaning, so this looks for size words that point opposite ways (small against huge) in lever wording about letters."""
    by = plan.get("batch_by")
    dirs = [v for v in plan["dimensions"].get(by, []) if isinstance(v, dict) and isinstance(v.get("traits"), dict)] if by else []
    out = []
    for dim, vals in plan["dimensions"].items():
        if dim in (by, "aspect"):
            continue
        for v in vals:
            name = mx.value_name(v)
            text = name + " " + (v.get("fragment", "") if isinstance(v, dict) else "")
            w = _words(text)
            if not w & LETTER_WORDS:
                continue
            small, big = bool(w & SMALL_TYPE), bool(w & BIG_TYPE)
            if small == big:
                continue
            allowed = ((v.get("only_in") or {}).get(by) if isinstance(v, dict) else None)
            for d in dirs:
                if allowed is not None and mx.value_name(d) not in allowed:
                    continue
                dw = _words(d["traits"].get("type", ""))
                if (small and dw & BIG_TYPE and not dw & SMALL_TYPE) or (big and dw & SMALL_TYPE and not dw & BIG_TYPE):
                    out.append(f'{dim} "{name}" would be combined with direction "{mx.value_name(d)}", whose type trait is "{d["traits"]["type"]}": the two pull opposite ways. '
                               f'Scope the value with `only_in` or leave it out (quickstart section 5)')
    return out[:4]


def preview_plan(plan: dict, target: int = 30, plan_dir=None) -> dict:
    """The numbers a user needs to confirm a plan, with no file written and no gateway call."""
    adv = pf.Advisor(plan["intent"])
    extra = {"model": spread_models(plan, adv)} if plan.get("model_strategy", "single") == "spread" else None
    dims = mx.dimensions(plan, extra)
    result = mx.cover_for_plan(plan, dims, target)
    valid = mx.enumerate_valid(dims, mx.excludes(plan))
    mode = "reference" if plan.get("references") else "text"
    support = pf.load_reference_support()
    allowed = ({m for m, v in support.items() if v.get("state") in pf.REF_OK
                and (v.get("identity") or {}).get("result") != "changed"} if mode == "reference" else None)
    strategy = plan.get("model_strategy", "single")
    cat = cp.load_catalog()
    ids = [r["id"] for r in plan.get("references", [])]
    role0 = (plan.get("references") or [{}])[0].get("role") if ids else None
    longest = {d: max(vals, key=lambda v: len(cp.fragment(plan, d, v["value"] if isinstance(v, dict) else v, mode, cat)[0]))
               for d, vals in plan["dimensions"].items() if d != "aspect"}
    longest = {d: (v["value"] if isinstance(v, dict) else v) for d, v in longest.items()}
    worst_chars = len(cp.compile_prompt(plan, longest, mode, cat, role0)["prompt"])   # the longest prompt any row can have
    best = adv.best(allowed, prompt_chars=worst_chars)
    if strategy.startswith("fixed:"):                    # the plan names the model: price that one, not the Advisor's pick
        fixed_id = strategy[6:]
        if fixed_id not in adv.catalog:
            raise mx.PlanError(f"model_strategy names {fixed_id!r}, which is not in the model catalog "
                               f"(known: {', '.join(pf.il.usable_models(adv.catalog))})")
        if why_off := pf.il.model_off(fixed_id, adv.catalog[fixed_id]):
            raise mx.PlanError(why_off)
        best = next((r for r in adv.ranked if r["model"] == fixed_id), None) or best
        if best and best["model"] != fixed_id:
            best = {**best, "model": fixed_id}
    takes = plan.get("takes", 1)
    n_images = len(result["rows"]) * takes
    known, unpriced, each, basis = 0.0, 0, None, None
    indicative = None                                       # a hint for the plan confirmation when no price is verified yet (never part of a quote)
    if best:
        quality = plan.get("quality") if plan.get("quality") not in (None, "auto") else None
        best_q = il_shape_q(adv.catalog[best["model"]]) if best["model"] in adv.catalog else []
        if quality and best_q and quality not in best_q:     # a model with no quality setting at all is made without one
            raise mx.PlanError(f"{best['model']} has no quality setting {quality!r}")
        # Price every row at the size it will really be sent at: the plan's `aspect` picks the size, and a size is billed
        # differently (one plan was quoted $0.0109 at the intent's default size and billed $0.0186 at its 4:5 size).
        per: dict = {}                                       # (model, aspect) -> images
        for combo in result["rows"]:
            rd = dict(zip(dims, combo))
            key = (rd.get("model") or best["model"], rd.get("aspect") or None)
            per[key] = per.get(key, 0) + takes
        priced_srcs, unpriced_keys = set(), []
        for (m, ratio), n_img in per.items():
            sz = pf.sent_size(m, adv.size_for(m, ratio), mode, support)
            q_m = quality if m in adv.catalog and il_shape_q(adv.catalog[m]) else None    # none is sent to a model without the setting
            u, src = adv.price(m, sz, mode, support, q_m)
            if u is None:
                unpriced += n_img
                unpriced_keys += [pf.price_key(m, sz["token"], q_m, mode)] * n_img
            else:
                known += u * n_img
                priced_srcs.add(src)
                each = u
        known = round(known, 4)
        if len(per) == 1:
            if each is not None:
                basis = f"{mode} call, {next(iter(priced_srcs))} price"
        else:
            each = None
            basis = (f"{mode} calls, per model (spread)" if "model" in dims else f"{mode} calls, per size (the plan's aspect values)") if priced_srcs else None
        if unpriced_keys and "model" not in dims:
            indicative = pf.indicative(unpriced_keys)
    # plan-level problems a planner should fix or disclose before the user confirms, grouped per dimension
    warns = []
    by = plan.get("batch_by")
    if by and not all(isinstance(v, dict) and isinstance(v.get("traits"), dict) for v in plan["dimensions"].get(by, [])):
        warns.append(f"the {by} dimension has no `traits` on every value, so nothing checks that its values look different "
                     f"(see skills/direction.md); a plan whose directions share a layout renders as the same picture")
    if not by:                                  # creative directions (batch_by) are exempt: they are wide by design
        variable = [d for d, v in plan["dimensions"].items() if not (d == "aspect" and len(v) == 1)]
        if len(variable) > PLANNER_MAX_DIMS:
            warns.append(f"{len(variable)} variable dimensions ({', '.join(variable)}): the planner works best with 2 to {PLANNER_MAX_DIMS}; "
                         f"more makes the effect of each one hard to see. Drop the least important or fix some to a single value")
        wide = [d for d, v in plan["dimensions"].items() if len(v) > PLANNER_MAX_VALUES]
        if wide:
            warns.append(f"dimension(s) {', '.join(wide)} have more than {PLANNER_MAX_VALUES} values; 3 or 4 visibly different values is the workable size")
    warns += lever_conflicts(plan)
    # workload and cost risk, for every plan (creative directions are exempt only from the dimension-shape limits above, never from these)
    if n_images > WORKLOAD_WARN_IMAGES:
        warns.append(f"the first batch is {n_images} images ({len(result['rows'])} rows x {takes} take(s)): a large spend to approve at once. "
                     f"Consider a smaller --target, or price a calibration first (`preflight --one-per <dimension>`)")
    if known > WORKLOAD_WARN_USD:
        warns.append(f"the known cost of the first batch is ${known:.2f}; it will be quoted and need its own approval, but check it is what the user expects")
    if unpriced and n_images > UNVERIFIED_WARN_IMAGES:
        warns.append(f"{unpriced} of the {n_images} images have no verified price, so the quote cannot yet say what they cost. Price a small calibration first "
                     f"and pass --max-usd to `run`")
    if by and isinstance(plan["dimensions"].get(by), list):
        n_dir = len(plan["dimensions"][by])
        if n_dir > DIRECTIONS_MAX or n_dir < DIRECTIONS_MIN:
            warns.append(f"{n_dir} values in {by!r}: Creative Direction works with {DIRECTIONS_MIN} to {DIRECTIONS_MAX} directions "
                         f"(two only when the user asked for two); more makes the first batch large and the directions hard to tell apart")
        thin = [v for v, x in (result.get("strata") or {}).items() if 0 < x["rows"] < DIRECTION_MIN_IMAGES]
        if thin:
            warns.append(f"{', '.join(map(str, thin))} would get fewer than {DIRECTION_MIN_IMAGES} images in the first batch, too few to judge a direction by; "
                         f"raise --target or reduce the directions")
    limited = sorted(m for m in pf.il.usable_models(adv.catalog) if adv.prompt_limit(m) and worst_chars > adv.prompt_limit(m))
    if limited and plan.get("model_strategy", "single") != "single":    # with one auto-picked model the limited ones are never chosen anyway
        warns.append(f"the longest prompt is about {worst_chars:,} characters; "
                     + ", ".join(f"{m} accepts at most {adv.prompt_limit(m):,}" for m in limited) + " (a longer prompt would be refused)")
    if best and adv.prompt_limit(best["model"]) and worst_chars > adv.prompt_limit(best["model"]):
        warns.append(f"{best['model']} accepts at most {adv.prompt_limit(best['model']):,} characters but the prompt is "
                     f"about {worst_chars:,}: the rows would be refused at preflight")
    if mode == "reference" and best:                     # a known weakness of a model the rows would use with the photo
        used = sorted({(dict(zip(dims, c)).get("model") or best["model"]) for c in result["rows"]})
        warns += [w for m in used if (w := pf.reference_warning(m, support))]
    if mx.consent_problem(plan):
        warns.append("a person is pictured: show the person notice with the confirmation; `plan --out` stays "
                     "refused until the user confirms and `acknowledge-person` is run")
    for d, vals in plan["dimensions"].items():
        if d == "aspect":
            continue
        close = [] if d in cat else difflib.get_close_matches(d, list(cat), n=1, cutoff=0.6)
        if close:
            warns.append(f'{d}: not a dimension of the controls catalog, so its values get no starter wording; did you mean '
                         f'{close[0]!r}? (`controls` lists the catalog). If {d!r} is your own dimension, give each value a `fragment`')
        groups: dict[str, list[str]] = {}
        for v in vals:
            name = v["value"] if isinstance(v, dict) else v
            text, src = cp.fragment(plan, d, name, mode, cat)
            if src == "generic":
                groups.setdefault("has no wording (give it a fragment)", []).append(name)
            elif cp.validation(plan, d, name, cat).startswith("unvalidated"):
                groups.setdefault("uses starter wording that has not been tested", []).append(name)
            elif cp.validation(plan, d, name, cat) == "plan":
                groups.setdefault("uses wording written in the plan (untested unless you tested it)", []).append(name)
            if cp.reliability(plan, d, name, mode, cat) != "ok":
                groups.setdefault(f"is unreliable in {mode} mode", []).append(name)
        for what, names in groups.items():
            if len(names) > 1:
                what = what.replace("uses ", "use ").replace("has ", "have ").replace("is ", "are ", 1)
                warns.append(f'{d}: {", ".join(repr(n) for n in names)} {what}')
            else:
                warns.append(f'{d} {names[0]!r} {what}')
    for d, vals in plan["dimensions"].items():
        for v in vals:
            if isinstance(v, dict) and v.get("fragment") and v["value"] in cat.get(d, {}):
                warns.append(f'{d} {v["value"]!r} has the same name as a catalog value, so your wording replaces the '
                             f'catalog wording (which is {cat[d][v["value"]].get("validation", "unvalidated")}); '
                             f'rename it if you did not mean to override it')
    ref_ids = [r["id"] for r in plan.get("references", [])]
    for key, text in (plan.get("fixed") or {}).items():
        hit = [i for i in ref_ids if re.search(rf"\b{re.escape(i)}\b", str(text))]
        if hit:
            warns.append(f'fixed "{key}" mentions {hit[0]}: Fixed text goes into the prompt as written and the model '
                         f'only sees "the reference image", so say "the product in the reference image" instead')
    if len(valid) > PLANNER_MAX_VALID and not by:           # creative directions (batch_by) are wide by design
        warns.append(f"{len(valid)} valid combinations is wide; consider fewer dimensions or values "
                     f"(the first batch is still about {len(result['rows'])} rows)")
    plan_dir = Path(plan_dir) if plan_dir else None
    if plan_dir:
        for ref in plan.get("references", []):
            if not (plan_dir / ref["file"]).exists():
                warns.append(f"reference file {ref['file']} was not found next to the plan; `plan --out` copies it, "
                             f"so put it there first")
        for m in (dims["model"] if "model" in dims else [best["model"]] if best else []) if plan.get("references") else []:
            for ref in plan["references"]:
                if bad_format := pf.reference_format_problem(m, plan_dir / ref["file"], support):
                    warns.append(f"{bad_format}: its rows would be refused at preflight")
    wording, sizes = [], []
    for d, vals in plan["dimensions"].items():
        if d == "aspect":
            continue
        for v in vals:
            name = v["value"] if isinstance(v, dict) else v
            wording.append((d, name, cp.fragment(plan, d, name, mode, cat)[0]))
    if best:
        ratios = [v["value"] if isinstance(v, dict) else v for v in plan["dimensions"].get("aspect", [])] or [None]
        for ratio in ratios:
            sz = pf.sent_size(best["model"], adv.size_for(best["model"], ratio), mode, support)
            got = sz.get("aspect_ratio")
            if not got and sz["token"] and "x" in str(sz["token"]):
                w, h = pf.il._wh(sz["token"])
                got = pf.ratio_text(w, h) if w and h else None
            sizes.append((ratio, sz["token"] or "default", got))
    sample = None
    if result["rows"]:
        row = dict(zip(dims, result["rows"][0]))
        row.pop("model", None)
        ids = [r["id"] for r in plan.get("references", [])]
        role = (plan.get("references") or [{}])[0].get("role") if ids else None
        sample = cp.compile_prompt(plan, {d: v for d, v in row.items() if v}, mode, cat, role)["prompt"]
    return {"plan": plan, "result": result, "valid": len(valid), "rows_written": 0,
            "recommended": len(result["rows"]), "target": target, "takes": takes, "dims": dims, "dry_run": True, "workbook": None,
            "estimate": {"known_usd": known, "unverified_rows": list(range(unpriced))},
            "model": best["model"] if best else None, "warnings": warns,
            "price_each": each, "price_basis": basis, "indicative": indicative, "sample_prompt": sample, "mode": mode,
            "wording": wording, "sizes": sizes, "visual_checks": plan.get("visual_checks", []),
            "traits": [(d, mx.value_name(v), dict(v["traits"])) for d, vals in plan["dimensions"].items() for v in vals
                       if isinstance(v, dict) and isinstance(v.get("traits"), dict)],
            "flags": [(d, mx.value_name(v), v.get("wildcard") is True, list(v.get("relaxes") or []))
                      for d, vals in plan["dimensions"].items() for v in vals if isinstance(v, dict)
                      and (v.get("wildcard") is True or v.get("relaxes"))],
            "quality": plan.get("quality") if plan.get("quality") not in (None, "auto") else None}


def _target_note(s: dict, r: dict) -> str:
    """What happened to the user's target when the batch is split evenly across a dimension."""
    t, rec = s.get("target"), s["recommended"]
    if not t or t <= 0:
        return ""
    if rec > t:
        return f"your target of {t} is rounded up to an equal share per value of {r['by']}: "
    if rec < t:
        return f"only {rec} images exist for a target of {t} (fewer valid combinations); "
    return f"your target of {t}: "


def format_plan_summary(s: dict) -> str:
    r, est = s["result"], s["estimate"]
    cost = f"${est['known_usd']:.4f} known"
    if est["unverified_rows"]:
        cost += f" · {len(est['unverified_rows'])} rows price unverified (not in the total)"
    dims = s["dims"]
    covers = " × ".join(f"{len(v)} {d}" for d, v in dims.items())
    lines = [
        f"Valid combinations:  {r['valid_count']:,}   (excluded by rules: {r['excluded_count']:,})",
        (f"Recommended batch:   {s['recommended']} rows, one image each = {s['recommended']} images"
         if s.get("takes", 1) == 1 else
         f"Recommended batch:   {s['recommended']} configurations × {s['takes']} takes = {s['recommended'] * s['takes']} images "
         f"(one row per image)"),
        f"Estimated cost:      {cost}",
        *([(f"Indicative:          about ${s['indicative']['low']:.2f}" + ("" if s["indicative"]["low"] == s["indicative"]["high"] else f" to ${s['indicative']['high']:.2f}")
            + f" for these {s['indicative']['rows']} image(s), from prices measured {s['indicative']['measured']} (a hint, not a quote). "
            f"A safe limit: --max-usd {s['indicative']['max_usd']:.2f}")] if s.get("indicative") else []),
        f"Covers:              {covers}",
        (f"Why {s['recommended']}:".ljust(21) + f"every pair of values appears at least once ({r['covering_min']} needed); "
         f"the rest is spare") if not r.get("strata") else
        (f"Why {s['recommended']}:".ljust(21) + _target_note(s, r) + f"split evenly across {r['by']} ("
         + ", ".join(f"{v}: {x['rows']}" for v, x in r["strata"].items()) + "), each with its own covering design; "
         + ("; ".join(f"{v} has NO valid combination and gets no images" for v, x in r["strata"].items() if x.get("empty")) + "; "
            if any(x.get("empty") for x in r["strata"].values()) else "")
         + ("every other value's own pairs are covered" if all(x["complete"] or x.get("empty") for x in r["strata"].values()) else
            "a value whose share is below its covering minimum (" + ", ".join(
                f"{v} needs {x['covering_min']}" for v, x in r["strata"].items() if not x["complete"])
            + ") shows only the pairs that fit")),
        f"Pairs:               {r['coverage']['covered']} of {r['pairs']['coverable']} coverable covered"
        + (f"; {r['pairs']['impossible']} pairs can never occur (excluded by rules)" if r["pairs"]["impossible"] else ""),
        (f"Workbook:            {s['workbook']}  ({s['rows_written']} rows, {s['recommended'] * s.get('takes', 1)} ticked)"
         if not s.get("dry_run") else f"Dry run: nothing was written. Model for the estimate: {s.get('model')}"),
    ]
    if s.get("dry_run"):
        n_un = len(est["unverified_rows"])
        if s.get("price_each") is not None:
            lines.append(f"Price basis:         ${s['price_each']:.4f} per image ({s['price_basis']}); "
                         f"{n_un} row(s) with no verified price")
        else:
            why = ("no observed price for this model, size and quality yet (the first image sets it; pass --max-usd)"
                   if s.get("quality") else "no verified price for this model and mode")
            lines.append(f"Price basis:         {why}; all {n_un} row(s) unverified")
        if s.get("quality"):
            lines.append(f"Quality:             {s['quality']} (sent to every request)")
        for ratio, token, got in s.get("sizes", []):
            ask = f"{ratio} requested -> " if ratio else "default size -> "
            if token == "default" and not got:
                shown = "the model's default (this model has no size or ratio control, so the shape cannot be requested)"
            else:
                shown = f"{token} ({got or 'unknown ratio'})"
            note = "" if not ratio or ratio == got or token == "default" else "  (not exact on this model: the ratio differs)"
            lines.append(f"Size on {s.get('model')}: {ask}{shown}{note}")
        if s.get("wording"):
            lines.append(f"Wording used ({s['mode']} mode):")
            for d, name, text in s["wording"]:
                lines.append(f"  {d} / {name}: {text}")
        if s.get("sample_prompt"):
            lines.append(f"Sample prompt (first row, {s['mode']} mode):\n  {s['sample_prompt']}")
        for d, name, tr in s.get("traits", []):
            lines.append(f"Look ({d}):".ljust(21) + f"{name[:30]}: " + " | ".join(tr[k] for k in mx.TRAIT_KEYS))
        for d, name, wild, relaxes in s.get("flags", []):
            lines.append(f"Wildcard:            {d} = {name}" + (f" (relaxes: {'; '.join(relaxes)}, needs the user's OK)" if relaxes else ""))
        if s.get("visual_checks"):
            lines.append("Check by eye on the first batch: " + "; ".join(s["visual_checks"]))
    for w in s.get("warnings", []):
        lines.append(f"Check:               {w}")
    return "\n".join(lines)


QUICK_RATIO_IN_PROMPT = re.compile(r"(?<![\d:])(\d{1,2}):(\d{1,2})(?![\d:])")


def prompt_ratio(prompt: str) -> str | None:
    """A supported aspect ratio the prompt text names ("4:5 vertical"), so Quick can say its quote does not use it."""
    for a, b in QUICK_RATIO_IN_PROMPT.findall(prompt or ""):
        if f"{a}:{b}" in pf.il.ASPECT_RATIOS:
            return f"{a}:{b}"
    return None


def valid_aspect(aspect: str) -> str:
    """'4:5' for a ratio Quick can ask for; anything else is an error naming the choices."""
    text = str(aspect or "").strip()
    if not re.fullmatch(r"\d+(\.\d+)?:\d+(\.\d+)?", text) or not pf.exact_wxh(text, 1, 1):
        raise mx.PlanError(f"--aspect {aspect!r} is not a usable ratio (use one like 4:5, 2:3 or 16:9; the common ones are {', '.join(pf.il.ASPECT_RATIOS)})")
    return text


QUICK_LADDER_MAX_USD = 0.06            # the highest price seen per image for a model with a quality setting when none is sent (measured $0.0549)


def build_quick(prompt: str, intent: str | None, count: int, out_dir, models: list[str] | None = None, aspect: str | None = None,
                quality: str | None = None) -> dict:
    """Quick mode (design 5, 7): the model is the only dimension. v0.1's allocation decides which
    models and how many samples each; the prompt is used verbatim. Writes ledger.json and a
    snapshot (no plan.json, no workbook); `run` then works exactly as for an experiment."""
    if count not in pf.il.COUNTS:
        raise mx.PlanError(f"count must be one of {', '.join(map(str, pf.il.COUNTS))}")
    out = Path(out_dir)
    warn_inside_skill(out)
    out.mkdir(parents=True, exist_ok=True)
    with lg.writer_lock(out, "quick"):
        return _build_quick(prompt, intent, count, out, models, aspect, quality)


def _build_quick(prompt, intent, count, out, models, aspect=None, quality=None) -> dict:
    plan = pf.il.plan_for(intent, count, models)
    adv, support = pf.Advisor(plan["intent"]), pf.load_reference_support()
    if aspect:                                              # the shape the user asked for, instead of the intent's default one
        aspect = valid_aspect(aspect)
        for seg in plan["allocation"]:
            sz = adv.size_for(seg["model"], aspect)
            usd, src = adv.price(seg["model"], sz, "text", support, None)
            seg["size"] = sz["token"] or "default"
            seg["aspect_ratio"] = sz.get("aspect_ratio") or "-"
            seg["price_source"] = "unverified" if usd is None else src
            seg["subtotal_usd"] = round((usd or 0.0) * seg["n"], 6)
    quality = str(quality).strip().lower() if quality else None
    quality = None if quality == "auto" else quality
    quality_notes = []
    for seg in plan["allocation"]:
        values = il_shape_q(adv.catalog[seg["model"]]) if seg["model"] in adv.catalog else []
        seg["has_quality_setting"] = bool(values)           # such a model bills by quality: with none sent, its catalog price is only a default
        if not quality:
            continue
        if quality not in values:
            quality_notes.append(f"{seg['label']} has no quality setting {quality!r}"
                                 + (f" (it accepts: {', '.join(values)})" if values else " (it has none at all)") + ": its images are made without one")
            continue
        token = None if seg["size"] in (None, "default") else seg["size"]
        usd, src = adv.price(seg["model"], {"token": token, "px": 0}, "text", support, quality)
        seg["quality"] = quality
        seg["price_source"] = "unverified" if usd is None else src
        seg["subtotal_usd"] = round((usd or 0.0) * seg["n"], 6)
    ledger_path = out / "ledger.json"
    ledger = lg.load(ledger_path) if ledger_path.exists() else lg.new_ledger(
        {"brief": prompt, "intent": plan["intent"]}, [], [])
    snapshot_rows, known, unverified = [], 0.0, []
    for seg in plan["allocation"]:
        priced = seg.get("price_source") != "unverified"
        per_image = round(seg["subtotal_usd"] / seg["n"], 6) if priced else None
        size = None if seg["size"] in (None, "default") else seg["size"]
        for take in range(1, seg["n"] + 1):                 # a row is one image: n images are n rows, Take 1..n
            row = lg.add_row(ledger, {}, selected=True, model=seg["model"], take=take, prompt=prompt, **({"quality": seg["quality"]} if seg.get("quality") else {}))
            row["status"] = "Ready"
            known += per_image or 0.0
            if not priced:
                unverified.append(row["id"])
            snapshot_rows.append({
                "id": row["id"], "model": seg["model"], "prompt": prompt, "size": size,
                "aspect_ratio": None if seg["aspect_ratio"] in (None, "-") else seg["aspect_ratio"],
                "qty": 1, "mode": "text", "references": [], "est_usd": per_image, **({"quality": seg["quality"]} if seg.get("quality") else {})})
    snap = {"created_at": lg.now(), "estimated_usd_known": round(known, 6),
            "unverified_rows": unverified, "rows": snapshot_rows}
    fp = snap["fingerprint"] = pf.snapshot_fingerprint(snap)
    lg.write_json_atomic(out / "snapshots" / f"{fp}.json", snap)
    lg.save(ledger_path, ledger)
    notes = list(quality_notes)
    caution = []
    risky = [seg for seg in plan["allocation"] if seg.get("has_quality_setting") and not seg.get("quality") and seg.get("price_source") != "unverified"]
    if risky:                                               # a catalog default is not what such a model bills when no quality is sent
        n_risky = sum(seg["n"] for seg in risky)
        others = sum(seg["subtotal_usd"] for seg in plan["allocation"] if seg not in risky and seg.get("price_source") != "unverified")
        safe = int((others + n_risky * QUICK_LADDER_MAX_USD) * 100 + 0.999) / 100
        caution.append(f"{' and '.join(seg['label'] for seg in risky)} {'is' if len(risky) == 1 else 'are'} priced at the catalog's default, measured at the default size with a short prompt. "
                       f"With no quality setting the gateway has billed 4 to 8 times that for an explicit size or a longer prompt (up to ${QUICK_LADDER_MAX_USD - 0.005:.3f} an image), "
                       f"so the real total is not known until an image bills. Add --quality medium for a predictable price, or "
                       + (f"pass a --max-usd to `run` that allows ${safe:.2f} for the priced images plus something for the {len(unverified)} unpriced one(s)."
                          if unverified else f"pass --max-usd {safe:.2f} to `run`."))
    unpriced_keys = [pf.price_key(r["model"], r.get("size"), r.get("quality"), "text") for r in snapshot_rows if r["est_usd"] is None]
    indicative = pf.indicative(unpriced_keys) if unpriced_keys else None
    named = prompt_ratio(prompt)
    if named and not aspect:
        shapes = sorted({str(r["aspect_ratio"] or r["size"] or "the default shape") for r in snapshot_rows})
        notes.append(f"your prompt names {named}, but Quick picks the shape from the intent ({', '.join(shapes)}): "
                     f"add --aspect {named} to get that shape (the quote then changes)")
    return {"fingerprint": fp, "rows": snapshot_rows, "known_usd": round(known, 6), "unverified_rows": unverified,
            "images": sum(r["qty"] for r in snapshot_rows), "intent": plan["intent"], "why": plan["why"], "aspect": aspect, "quality": quality, "notes": notes,
            "caution": caution, "indicative": indicative}


def format_quick(q: dict) -> str:
    L = [f"IMAGE LAB QUICK PLAN  ({q['intent']})", q["why"]]
    for r in q["rows"]:
        price = "price unverified" if r["est_usd"] is None else f"~${r['est_usd']:.4f}"
        shape = (r.get("size") or "default size") + (f" ({r['aspect_ratio']})" if r.get("aspect_ratio") else "") + (f"  quality {r['quality']}" if r.get("quality") else "")
        L.append(f"  {r['id']}  {r['model']:<36} {price}  {shape}")
    cost = f"${q['known_usd']:.4f} known"
    if q["unverified_rows"]:
        cost += f"  +  {len(q['unverified_rows'])} row(s) price unverified (not in the total)"
    L.append(f"Images: {q['images']}   Estimated cost: {cost}")
    ind = q.get("indicative")
    if ind:
        rng = f"${ind['low']:.2f}" + ("" if ind["low"] == ind["high"] else f" to ${ind['high']:.2f}")
        L.append(f"Indicative:         about {rng} for these {ind['rows']} image(s), from prices measured {ind['measured']} (a hint, not a quote). A safe limit: --max-usd {ind['max_usd']:.2f}")
    L.append("Balance: unread (the gateway will confirm)")
    for c in q.get("caution", []):
        L.append(f"Caution: {c}")
    for n in q.get("notes", []):
        L.append(f"Note: {n}")
    L.append(f"Fingerprint: {q['fingerprint']}")
    return "\n".join(L)


def refresh(exp_dir, record_models: bool = False, after_merge=None) -> dict:
    """Merge the user's edits, then rewrite the workbook. record_models=True (after a run, or on request for an
    older experiment) fills each generated row's blank Model cell with the model that made its images; it happens
    after the merge so a workbook written before the run cannot blank it again. `after_merge(ledger)` may change
    the ledger once the user's edits are in, before it is saved and the workbook is written (add-takes uses it)."""
    exp = Path(exp_dir)
    with lg.writer_lock(exp, "refresh"):
        return _refresh(exp, record_models, after_merge)


def _refresh(exp, record_models, after_merge) -> dict:
    plan = mx.load_plan(exp / "plan.json")
    ledger = lg.load(exp / "ledger.json")
    names = ledger["experiment"]["dimensions"]
    path = exp / "experiment.xlsx"
    warnings = []
    if path.exists():
        sheet = wbk.read_workbook(path, names)                 # read-only; if this fails nothing is written
        warnings = lg.merge_workbook(ledger, sheet["rows"])
        warnings += [f"the workbook has no {d!r} column (renamed or deleted?): the ledger's values for it were kept"
                     for d in sheet.get("missing_columns", [])]
        wbk.backup_previous(path)
    if record_models:                                  # True: every generated row; a set of ids: only those rows
        only = None if record_models is True else set(record_models)
        for row in ledger["rows"]:
            if row["status"] != "Removed" and (only is None or row["id"] in only):
                lg.record_used_model(ledger, row)
    if after_merge:
        after_merge(ledger)
    lg.save(exp / "ledger.json", ledger)
    adv_models = pf.il.usable_models(pf.il.load_model_catalog())
    links = {}
    for a in ledger["attempts"]:
        if a["status"] == "Completed" and a.get("file"):
            links.setdefault(a["row_id"], []).append("external:" + a["file"])
    written = wbk.write_workbook(path, ledger, plan, prompts=compile_prompts(plan, ledger), models=adv_models,
                                 image_links=links)
    fell_back = Path(written).resolve() != path.resolve()
    if not fell_back:                                  # the main workbook now holds exactly these rows
        ledger["experiment"]["main_workbook_rows"] = [r["id"] for r in ledger["rows"] if r["status"] != "Removed"]
        lg.save(exp / "ledger.json", ledger)
    return {"warnings": warnings, "workbook": written, "fell_back": fell_back}


def add_takes(exp_dir, row_ids: list[str], count: int = 1) -> dict:
    """More images of the same values: `count` new ticked rows per given row, with the next Take numbers. Free:
    nothing is generated until preflight and run. The workbook is merged first so edits in it are not lost."""
    exp = Path(exp_dir)
    if not 1 <= count <= 3:
        raise mx.PlanError("count must be 1 to 3")
    if not (exp / "plan.json").exists():
        raise mx.PlanError("add-takes applies to experiments (plan.json and a workbook); a quick folder has neither: "
                           "run `quick` again with the number of images you want")
    lg.assert_unlocked(exp)
    made: list[dict] = []

    def add(ledger):
        try:
            made.extend(lg.add_takes(ledger, row_ids, count))
        except KeyError as e:
            raise mx.PlanError(str(e).strip("'\""))

    rf = refresh(exp, after_merge=add)                       # the user's workbook edits are merged first, then rows added
    return {"added": [(r["id"], r["take"]) for r in made], "workbook": rf["workbook"], "fell_back": rf["fell_back"]}


def check(plan_path=None) -> list[str]:
    """No-spend consistency checks for the M1 data files. Returns problems (empty = ok)."""
    problems = []
    catalog = pf.il.load_model_catalog()
    support = pf.load_reference_support()
    for mid in catalog:
        if mid not in support:
            problems.append(f"reference-support.json has no entry for catalog model {mid}")
    for mid, v in support.items():
        if mid not in catalog:
            problems.append(f"reference-support.json lists {mid}, which is not in model-catalog.yaml")
        if v.get("state") not in ("verified", "documented", "unknown", "unsupported"):
            problems.append(f"{mid}: reference state {v.get('state')!r} is not one of verified/documented/unknown/unsupported")
        if v.get("state") in ("verified", "documented") and not v.get("max_images"):
            problems.append(f"{mid}: a reference-capable model needs max_images")
    cat = cp.load_catalog()
    for dim, vals in cat.items():
        for val, e in vals.items():
            if not (e.get("fragment") or e.get("fragment_with_reference")):
                problems.append(f"controls-catalog.json: {dim}/{val} has no wording")
    if plan_path:
        try:
            mx.load_plan(plan_path)
        except mx.PlanError as e:
            problems.append(str(e))
    return problems


def register(sub, with_run: bool = True) -> None:
    """Add the experiment subcommands to an argparse subparsers object (used by image.py too)."""
    p = sub.add_parser("plan", help="validate a plan, recommend a covering batch, write the workbook")
    p.add_argument("--plan", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--target", type=int, default=30)
    p.add_argument("--dry-run", action="store_true",
                   help="validate and show the size of the experiment; write nothing")
    q = sub.add_parser("preflight", help="read the workbook, validate, compile, price; write the snapshot")
    q.add_argument("--dir", required=True)
    q.add_argument("--only", default=None, help="comma-separated row ids: price only these of the ticked rows")
    q.add_argument("--one-per", default=None, metavar="DIMENSION",
                   help="price one ticked row per value of this dimension (a calibration: for example --one-per direction)")
    la = sub.add_parser("llm-advice", help="Assistant fit: is your assistant (the LLM your coding agent runs on) well suited for "
                                            "Image Lab Pro's steps? Advice only, from measured evidence; free")
    la.add_argument("--model", help="the assistant's own model name, as the agent knows it")
    la.add_argument("--can-read-images", choices=("yes", "no", "unknown"), default="unknown",
                    help="whether the host can read image files (the result review needs it)")
    la.add_argument("--offline", action="store_true", help="use the saved model snapshot instead of asking the gateway")
    la.add_argument("--json", action="store_true")
    la.add_argument("--probe-pricing", action="store_true",
                    help="the pricing probe: two tiny PAID gateway calls; prints a quote first and needs --confirm <fingerprint>")
    la.add_argument("--eval", action="store_true", help="the worker batch: Creative Direction on Luna, Gemini 3 Flash and GPT-6 Astra (3 briefs x 2 runs); quote first, needs --confirm <fingerprint>")
    la.add_argument("--limit", type=int, default=None, help="with --judge: judge only the first N sheets (a cheap trial)")
    la.add_argument("--judge-model", default=None, help="with --judge: the judge's gateway model id (default x-ai/grok-4.6)")
    la.add_argument("--judge", action="store_true", help="the blind judge on the saved Direction replies (gateway, quoted first); needs --confirm <fingerprint>")
    la.add_argument("--plan-eval", action="store_true", help="the plan-writing evaluation: models write plan.json for the planner-eval briefs (gateway, quoted first); needs --confirm <fingerprint>; --budget caps it")
    la.add_argument("--plan-models", default=None, help="with --plan-eval: comma-separated gateway model ids (default: llm_fit.PLAN_MODELS)")
    la.add_argument("--score-plans", metavar="DIR", default=None, help="free: score saved plan replies named <label>__<brief>__r<k>.md with the planner-eval rules")
    la.add_argument("--vision-eval", action="store_true", help="the result-review evaluation: models review the 16 benchmark images (gateway, quoted first); needs --confirm <fingerprint>")
    la.add_argument("--budget", type=float, default=None, help="with --vision-eval: a spending cap in USD for the run (part of the approval fingerprint)")
    la.add_argument("--vision-models", default=None, help="with --vision-eval: comma-separated gateway model ids (default: the four in llm_fit.VISION_MODELS)")
    la.add_argument("--score-vision", nargs="+", metavar="FILE", help="free: score saved reviewer answers ({image: answer} JSON) on the result-review benchmark")
    la.add_argument("--score", nargs="+", metavar="FILE", help="free: run the mechanical Creative Direction checks on saved replies")
    la.add_argument("--stream-check", action="store_true",
                    help="one long streamed reply from the cheap model (a few thousandths of a dollar); needs --confirm <fingerprint>")
    la.add_argument("--long", action="store_true", help="with --stream-check: a reply of about 5000 words (past the gateway's 60 second cut), at most about $0.011")
    la.add_argument("--check-model", default=None, help="with --stream-check: a tiny streamed check of this one model id (max 64 tokens)")
    la.add_argument("--pilot", action="store_true",
                    help="the cost pilot: one real Creative Direction call on each premium gateway model; prints a quote first and needs --confirm <fingerprint>")
    la.add_argument("--confirm", default=None, help="the fingerprint the probe or pilot quote printed")
    t = sub.add_parser("retry", help="preflight for Failed/Partial rows (missing samples only)")
    t.add_argument("--dir", required=True)
    t.add_argument("--include-unknown", action="store_true",
                   help="also include rows whose outcome was Unknown (only after checking the usage log)")
    k = sub.add_parser("quick", help="quick mode: model is the only dimension, the prompt is used verbatim")
    k.add_argument("--prompt", required=True)
    k.add_argument("--intent", default=None)
    k.add_argument("--count", type=int, default=4)
    k.add_argument("--models", default=None, help="comma-separated model ids to force")
    k.add_argument("--quality", default=None, help="the model's quality setting, for example medium (for the models that have one): a predictable price instead of the catalog default")
    k.add_argument("--aspect", default=None, help="the shape to ask for, for example 4:5 (default: the intent's own shape; the quote shows the size)")
    k.add_argument("--out", required=True)
    ak = sub.add_parser("acknowledge-person",
                        help="record that the user confirmed permission to use a person's photo (writes "
                             "consent_acknowledged into the plan)")
    ak.add_argument("--plan", required=True, help="the plan.json (and, with --dir, that experiment's copy too)")
    ak.add_argument("--dir", default=None)
    ak.add_argument("--publish", action="store_true",
                    help="record the separate confirmation that the user may publish the person's photo (writes "
                         "publish_consent_acknowledged; needs consent_acknowledged first). Run only after the user's yes to the publish notice")
    sh = sub.add_parser("sheet", help="build the contact-sheet page for an experiment (free)")
    import sheet as _sheet
    _sheet.add_args(sh)
    mo = sub.add_parser("montage", help="labelled image grids of finished images, one per value of a dimension (free, needs Pillow)")
    import montage as _montage
    _montage.add_args(mo)
    cc = sub.add_parser("controls", help="list the controls vocabulary (dimensions, values, wording, how far tested)")
    cc.add_argument("--dimension", default=None)
    cc.add_argument("--json", action="store_true")
    rc = sub.add_parser("recover", help="re-download images that were generated and billed but failed to download, "
                                          "and re-read costs recorded before billing settled (free)")
    rc.add_argument("--dir", required=True)
    r = sub.add_parser("refresh", help="merge workbook edits into the ledger and regenerate the workbook")
    r.add_argument("--dir", required=True)
    r.add_argument("--record-models", action="store_true",
                   help="fill blank Model cells of generated rows with the model that made their images")
    rv = sub.add_parser("review", help="record visual-check verdicts (free), or quote and run a vision-model review of the finished images (spends a little, needs approval)")
    import review as _review
    _review.add_args(rv)
    cs = sub.add_parser("case-study", help="build a shareable case-study page from a finished experiment (free, needs Pillow)")
    import case_study as _case_study
    _case_study.add_args(cs)
    at = sub.add_parser("add-takes", help="add more images of the same values: new ticked rows with the next Take numbers (free)")
    at.add_argument("--dir", required=True)
    at.add_argument("--rows", required=True, help="comma-separated row ids, for example r001,r005")
    at.add_argument("--count", type=int, default=1, help="new takes per row, 1 to 3 (default 1)")
    if with_run:
        g = sub.add_parser("run", help="generate the approved snapshot (spends money)")
        add_run_args(g)


def add_run_args_extra(g) -> None:
    """Arguments only the Image Lab Pro `run` needs (image.py's v0.1 `run` already has the others)."""
    g.add_argument("--dir", help="the experiment folder")
    g.add_argument("--max-usd", type=float, default=None,
                   help="stop submitting new samples past this (default: 1.25x the known estimate)")
    g.add_argument("--concurrency", type=int, default=6)
    g.add_argument("--again", action="store_true", help="run a snapshot that already ran (a new spend)")


def add_run_args(g) -> None:
    g.add_argument("--confirm", help="the fingerprint preflight printed (your approval)")
    g.add_argument("--progress-file", default=None)
    add_run_args_extra(g)


def after_run(d: Path) -> dict:
    """The free views rebuilt after a run: the contact sheet and the regenerated workbook (experiments
    only; a quick-mode folder has neither a plan nor a workbook). A view failing never fails the run."""
    out = {"sheet": None, "workbook": None}
    if not (d / "plan.json").exists():
        return out
    try:
        import sheet as _sheet
        out["sheet"] = _sheet.build_sheet(d)
        print(f"contact sheet: {out['sheet']}")
    except Exception as e:
        print(f"(contact sheet not built: {e})", file=sys.stderr)
    try:
        led = lg.load(d / "ledger.json")
        last = max((b["no"] for b in led["batches"]), default=None)
        just_ran = {a["row_id"] for a in led["attempts"] if a.get("batch") == last}
        rf = refresh(d, record_models=just_ran)
    except Exception as e:                           # noqa: BLE001  the run itself already succeeded
        print(f"(workbook not regenerated: {type(e).__name__}: {e}. The results are in ledger.json; run "
              f"`image.py refresh --dir {d}` once it is fixed.)", file=sys.stderr)
        return out
    out["workbook"] = rf["workbook"]
    if rf["fell_back"]:
        print(f"\nexperiment.xlsx is open elsewhere; the updated workbook is {rf['workbook']}")
    return out


DRIFT_FIELDS = ("model", "prompt", "size", "aspect_ratio", "qty", "mode", "quality")     # what the fingerprint covers per row, except the price estimate


def visual_checks_note(exp_dir) -> str | None:
    """The plan's visual_checks, labelled: the run verifies none of them, and whoever reviews the images must say whose reading it is."""
    try:
        checks = json.loads((Path(exp_dir) / "plan.json").read_text(encoding="utf-8")).get("visual_checks") or []
    except (OSError, ValueError):
        return None
    if not checks:
        return None
    head = ("VISUAL CHECKS: the run verifies none of these. Review every image against them (pass, fail or can't tell, with a short reason) and say whether it is a model's "
            "reading or the user's own look; a subjective requirement is the user's call. Read text on the full-size image or a crop of it: thumbnails hide letter errors.")
    return head + chr(10) + chr(10).join(f"  {i}. {c}" for i, c in enumerate(checks, 1))


def snapshot_drift(exp_dir, fingerprint: str) -> list[str]:
    """What differs between the approved snapshot and what a fresh preflight of the current workbook would approve: by content, never by file time
    (re-saving an unchanged workbook is no difference; a change is one even if the file time did not move). Rows that already ran are not compared.
    `run` still executes only the approved snapshot; this only says which later edits are not in it."""
    exp = Path(exp_dir)
    try:
        snap = json.loads((exp / "snapshots" / f"{fingerprint}.json").read_text(encoding="utf-8"))
        status = {r["id"]: r["status"] for r in lg.load(exp / "ledger.json")["rows"]}
    except (OSError, ValueError, KeyError):
        return []
    if snap.get("retry"):
        return []                                           # a retry snapshot is not comparable with a plain preflight
    try:
        fresh = pf.run_preflight(exp, write=False)
        now = {r["id"]: r for r in fresh["snapshot"]["rows"]}
        issues = {i["id"]: "; ".join(i["problems"]) for i in fresh.get("issues", []) if isinstance(i, dict) and "problems" in i}
    except Exception as e:                                  # noqa: BLE001  a comparison that cannot be made must not block an approved run
        return [f"could not compare the approved snapshot with the current workbook ({str(e)[:100]}); the run uses the approved snapshot"]
    out = []
    for row in snap["rows"]:
        if status.get(row["id"]) not in ("Draft", "Ready"):
            continue                                        # already running or done: a resume, not a new run
        cur = now.get(row["id"])
        if cur is None and row["id"] in issues:
            out.append(f"{row['id']}: a fresh preflight of the current workbook raises an issue with it ({issues[row['id']][:150]}); "
                       f"the run uses the approved snapshot and may be refused")
            continue
        if cur is None:
            out.append(f"{row['id']}: a fresh preflight of the current workbook would not include it (unticked, removed or blocked), but it is in the "
                       f"approved snapshot and will still run")
            continue
        changed = [k for k in DRIFT_FIELDS if row.get(k) != cur.get(k)]
        if [(r.get("file"), r.get("sha256")) for r in row.get("references", [])] != [(r.get("file"), r.get("sha256")) for r in cur.get("references", [])]:
            changed.append("references")
        if changed:
            out.append(f"{row['id']}: {', '.join(changed)} differ from the current workbook; the run uses the approved values")
    return out


def unapproved_ticked(exp_dir, fingerprint: str) -> list[str]:
    """Ticked rows that were not part of this snapshot and have not run: they still need their own quote and approval."""
    exp = Path(exp_dir)
    try:
        in_snapshot = {r["id"] for r in json.loads((exp / "snapshots" / f"{fingerprint}.json").read_text(encoding="utf-8"))["rows"]}
        ledger = lg.load(exp / "ledger.json")
    except (OSError, ValueError, KeyError):
        return []
    return [r["id"] for r in ledger["rows"] if r.get("selected") and r["id"] not in in_snapshot and r["status"] in ("Draft", "Ready")]


def cmd_run_batch(a) -> None:
    import generate as gen
    if not a.dir or not a.confirm:
        print("run needs --dir and --confirm <fingerprint> (the fingerprint preflight printed).", file=sys.stderr)
        sys.exit(2)
    drift = snapshot_drift(a.dir, a.confirm)
    if drift:
        print("NOTE: this run executes the approved snapshot only. The current workbook differs from it (these edits are not part of the approval):", file=sys.stderr)
        for line in drift[:8]:
            print(f"  {line}", file=sys.stderr)
        if len(drift) > 8:
            print(f"  ... and {len(drift) - 8} more", file=sys.stderr)
        print("  To include them, run `preflight` again and approve the new quote.", file=sys.stderr, flush=True)
    try:
        res = gen.run_batch(a.dir, a.confirm, concurrency=a.concurrency, max_usd=a.max_usd,
                            progress_file=a.progress_file, again=a.again,
                            log=lambda m: print(m, file=sys.stderr, flush=True))
    except gen.RunRefused as e:
        print(f"REFUSED (nothing was spent): {e}", file=sys.stderr)
        sys.exit(2)
    print(gen.format_result(res))
    vc = visual_checks_note(a.dir)
    if vc:
        print()
        print(vc)
    left = unapproved_ticked(a.dir, a.confirm)
    if left:
        print(f"Not part of this approval: {len(left)} other ticked row(s) ({', '.join(left[:6])}{' ...' if len(left) > 6 else ''}) were not in the approved "
              f"snapshot and have not run. Run `preflight` to quote them; they need their own approval.")
    after_run(Path(a.dir))
    sys.exit(0 if not (res["failed"] or res["unknown"] or res["unfinished"]) else 1)


def handle(a) -> None:
    try:
        _handle(a)
    except lg.LedgerBusy as e:
        print(f"BUSY (nothing was changed): {e}", file=sys.stderr)
        sys.exit(2)
    except mx.PlanError as e:                       # an invalid plan.json (edited by hand) is a message, not a traceback
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)


def _handle(a) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # Windows consoles default to cp1252
    if a.cmd == "check":
        probs = check(getattr(a, "plan", None))
        print("OK: M1 data files are consistent" if not probs else "\n".join(probs))
        sys.exit(1 if probs else 0)
    elif a.cmd == "run":
        cmd_run_batch(a)
    elif a.cmd == "montage":
        import montage as _montage
        sys.exit(_montage.run(a))
    elif a.cmd == "case-study":
        import case_study as _case_study
        sys.exit(_case_study.run(a))
    elif a.cmd == "review":
        import review as _review
        models = []
        if not a.record:
            import llm_fit as _lf
            models, source, _ = _lf.load_models()
            if not models:
                print("error: the gateway's model list is not available (no token and no saved snapshot)", file=sys.stderr)
                sys.exit(2)
        sys.exit(_review.run_command(a, models))
    elif a.cmd == "sheet":
        import sheet as _sheet
        sys.exit(_sheet.run(a))
    elif a.cmd == "controls":
        cat = cp.load_catalog()
        if a.dimension:
            cat = {a.dimension: cat.get(a.dimension, {})}
        if a.json:
            print(json.dumps(cat, indent=2, ensure_ascii=False))
        else:
            for dim, vals in cat.items():
                print(f"{dim}")
                for val, e in vals.items():
                    flag = "tested" if str(e.get("validation", "")).startswith("m0") else "UNTESTED"
                    rel = "  [unreliable with a reference]" if (e.get("reliability") or {}).get("reference") else ""
                    per = "  [separate reference wording]" if e.get("fragment_with_reference") else ""
                    scope = {"product": "  [written for a product on a surface: not for people or whole rooms]",
                             "portrait": "  [written for portraits]"}.get(e.get("scope"), "")
                    print(f"  {val:<22} {flag}{rel}{per}{scope}")
                    print(f"      {e.get('fragment', '')}")
    elif a.cmd == "llm-advice":
        import llm_fit
        try:
            print(llm_fit.run(a))
        except PermissionError as e:
            print(f"llm-advice: {e}", file=sys.stderr)
            sys.exit(2)
    elif a.cmd == "add-takes":
        try:
            res = add_takes(a.dir, [x.strip() for x in a.rows.split(",") if x.strip()], a.count)
        except (mx.PlanError, lg.LedgerBusy) as e:
            print(f"add-takes: {e}", file=sys.stderr)
            sys.exit(2)
        print("added " + ", ".join(f"{rid} (Take {t})" for rid, t in res["added"]))
        print(f"workbook: {res['workbook']}")
        if res["fell_back"]:
            print("NOTE: experiment.xlsx is open elsewhere, so the updated workbook was written as a side copy "
                  f"({res['workbook']}). Close Excel and run `refresh` so experiment.xlsx shows the new rows.")
        print("These rows are ticked. Run `preflight` to price them; nothing is generated until you approve.")
    elif a.cmd == "recover":
        import generate as gen
        res = gen.recover_downloads(a.dir, log=lambda m: print(m))
        if (Path(a.dir) / "plan.json").exists() and res["recovered"]:
            refresh(a.dir, record_models={x.split("-")[0] for x in res["recovered"]})
        print(f"recovered {len(res['recovered'])}, costs re-read {len(res['recosted'])}, "
              f"still failing {len(res['failed'])}")
        sys.exit(0 if not res["failed"] else 1)
    elif a.cmd == "acknowledge-person":
        targets = [Path(a.plan)] + ([Path(a.dir) / "plan.json"] if a.dir and (Path(a.dir) / "plan.json").exists() else [])
        for t in targets:
            plan = json.loads(t.read_text(encoding="utf-8"))
            if not mx.uses_person(plan):
                print(f"{t}: no reference shows a person; nothing to acknowledge.", file=sys.stderr)
                sys.exit(2)
            if a.publish:
                if not mx.consent_ok(plan):
                    print(f"{t}: the photo-use confirmation comes first (acknowledge-person without --publish); nothing recorded.", file=sys.stderr)
                    sys.exit(2)
                key = "publish_consent_acknowledged"
            else:
                key = "consent_acknowledged"
            plan[key] = lg.now()
            lg.write_json_atomic(t, plan)
            print(f"{t}: {key} = {plan[key]}")
    elif a.cmd == "plan":
        try:
            print(format_plan_summary(build_experiment(a.plan, a.out, a.target, dry_run=a.dry_run)))
        except mx.PlanError as e:
            print(f"error: {e}", file=sys.stderr)
            sys.exit(2)
    elif a.cmd == "quick":
        models = [m.strip() for m in a.models.split(",") if m.strip()] if a.models else None
        try:
            print(format_quick(build_quick(a.prompt, a.intent, a.count, a.out, models, a.aspect, a.quality)))
        except mx.PlanError as e:
            print(f"error: {e}", file=sys.stderr)
            sys.exit(2)
    elif a.cmd in ("preflight", "retry"):
        only = [x.strip() for x in (getattr(a, "only", None) or "").split(",") if x.strip()]
        rep = pf.run_preflight(a.dir, retry=(a.cmd == "retry"), include_unknown=getattr(a, "include_unknown", False),
                               only=only, one_per=getattr(a, "one_per", None))
        print(rep["text"])
        sys.exit(0 if rep["ready"] else 2)
    else:
        if not (Path(a.dir) / "plan.json").exists():
            print("refresh applies to experiments (plan.json + workbook); a quick-mode folder has neither.", file=sys.stderr)
            sys.exit(2)
        res = refresh(a.dir, record_models=a.record_models)
        for w in res["warnings"]:
            print("  " + w)
        if res["fell_back"]:
            print("experiment.xlsx could not be written (is it open in Excel?). Wrote a side copy instead:")
        print(f"workbook: {res['workbook']}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="experiment.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    register(sub)
    c = sub.add_parser("check")
    c.add_argument("--plan")
    handle(ap.parse_args(argv))


if __name__ == "__main__":
    main()
