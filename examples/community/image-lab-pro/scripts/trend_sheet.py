"""The Trend Sheet (`trends.json`) and the trail from a source to the words a prompt sends (free, no network).

What makes a trend checkable:
- every source of a trend says what it supports: `supports` (a one-line paraphrase of what that page says), at most one short `quote`
  (under 15 words) and `read` (how much of the page was read: full, partial, or snippet);
- `strong` evidence needs two sources from different sites that were both read in full;
- a direction built on a trend carries `trend_use`: pairs of `from` (words copied from the Trend Sheet: the trend's mechanism, adaptation,
  avoid or traits) and `prompt` (words copied from the direction's fragment). Both ends are exact text, so a reader can follow the trail.

`check --plan` runs these checks; matrix.py checks the `prompt` end on its own (it has no Trend Sheet). See references/trend-schema.md.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

READ_LEVELS = ("full", "partial", "snippet")
QUOTE_MAX_WORDS = 14
SUPPORTS_MAX = 320
NO_SOURCE_IMAGES = "No images from these sources were viewed or sent to the model; only the words shown here were."


def norm(s) -> str:
    """Lower case, straight quotes and single spaces: how two texts are compared."""
    s = str(s or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def contains(haystack, needle) -> bool:
    n = norm(needle)
    return bool(n) and n in norm(haystack)


def trend_text(trend: dict) -> str:
    """The Trend Sheet words a `trend_use.from` may quote."""
    traits = trend.get("traits") if isinstance(trend.get("traits"), dict) else {}
    return " | ".join(str(x) for x in [trend.get("visual_mechanism"), trend.get("adaptation"), trend.get("avoid"), *traits.values()] if x)


def source_errors(s, where: str) -> list[str]:
    if not isinstance(s, dict):
        return [f"{where}: a source must be an object"]
    errs = []
    sup = s.get("supports")
    if not isinstance(sup, str) or not sup.strip():
        errs.append(f"{where}: `supports` is required: one line saying what this page says that backs the trend (your paraphrase)")
    elif len(sup) > SUPPORTS_MAX:
        errs.append(f"{where}: `supports` is a one-line paraphrase (at most {SUPPORTS_MAX} characters), not an excerpt")
    q = s.get("quote")
    if q is not None and (not isinstance(q, str) or not q.strip() or len(q.split()) > QUOTE_MAX_WORDS):
        errs.append(f"{where}: `quote` is optional, and at most {QUOTE_MAX_WORDS} words copied exactly from the page")
    if s.get("read") not in READ_LEVELS:
        errs.append(f"{where}: `read` is required: {', '.join(READ_LEVELS)} (how much of the page was actually read)")
    return errs


def _site(url) -> str:
    host = urlparse(str(url or "")).hostname or ""
    return host[4:] if host.startswith("www.") else host


def sheet_errors(data) -> list[str]:
    if not isinstance(data, dict) or not isinstance(data.get("trends"), list):
        return ["not a Trend Sheet (no `trends` list)"]
    errs = []
    seen = set()
    for i, t in enumerate(data["trends"]):
        if not isinstance(t, dict):
            errs.append(f"trends[{i}] must be an object")
            continue
        tid = t.get("id")
        where = f"trend {tid!r}"
        if not isinstance(tid, str) or not re.fullmatch(r"t[0-9]+", tid):
            errs.append(f"trends[{i}]: id must be t1, t2, ...")
        elif tid in seen:
            errs.append(f"{where}: duplicate id")
        seen.add(tid)
        srcs = t.get("sources")
        if not isinstance(srcs, list) or not srcs:
            errs.append(f"{where}: at least one source is required")
            continue
        for k, s in enumerate(srcs):
            errs.extend(source_errors(s, f"{where} source {k + 1}"))
        if t.get("evidence_strength") == "strong":
            full_sites = {_site(s.get("url")) for s in srcs if isinstance(s, dict) and s.get("read") == "full" and _site(s.get("url"))}
            if len(full_sites) < 2:
                errs.append(f"{where}: `strong` needs two sources from different sites, both read in full (found {len(full_sites)}); "
                            "grade it moderate or weak")
    return errs


def use_errors(value: dict, trend: dict | None) -> list[str]:
    """The `from` end of each trend_use pair must be words from the Trend Sheet (the `prompt` end is checked by matrix.py)."""
    if trend is None:
        return []
    name = value.get("value")
    errs = []
    text = trend_text(trend)
    for k, u in enumerate(value.get("trend_use") or []):
        if isinstance(u, dict) and isinstance(u.get("from"), str) and not contains(text, u["from"]):
            errs.append(f"direction {name!r} trend_use {k + 1}: `from` {u['from']!r} is not in trend {trend.get('id')!r} "
                        "(copy words from its visual_mechanism, adaptation, avoid or traits)")
    return errs


def brief_text(plan: dict, plan_dir: Path) -> tuple:
    """(text, source) of the user's brief: the plan's `brief_file` (word for word), next to the plan or one folder up, else its `brief`."""
    name = plan.get("brief_file")
    if isinstance(name, str) and name.strip():
        for p in (plan_dir / name, plan_dir.parent / name):
            if p.is_file():
                return p.read_text(encoding="utf-8"), p.name
        return None, name
    return plan.get("brief") or "", "the plan's brief"


def brief_use_errors(plan: dict, plan_dir: Path) -> list[str]:
    """Each `brief_use.from` must be words of the user's brief."""
    errs = []
    vals = [(d, v) for d, vs in (plan.get("dimensions") or {}).items() if isinstance(vs, list) for v in vs if isinstance(v, dict) and v.get("brief_use")]
    if not vals:
        return []
    text, src = brief_text(plan, plan_dir)
    if text is None:
        return [f"brief_file {src} was not found next to the plan"]
    for d, v in vals:
        for k, u in enumerate(v["brief_use"]):
            if isinstance(u, dict) and isinstance(u.get("from"), str) and not contains(text, u["from"]):
                errs.append(f"{d} {v.get('value')!r} brief_use {k + 1}: `from` {u['from']!r} is not in {src} (copy the brief's words exactly)")
    return errs


def load(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def plan_errors(plan: dict, plan_dir: Path, direction: str = "direction") -> list[str]:
    """Every Trend Sheet problem `check --plan` reports for a plan whose directions link trends."""
    vals = [v for v in (plan.get("dimensions") or {}).get(direction, []) if isinstance(v, dict) and v.get("trend")]
    if not vals:
        return []
    name = (plan.get("research") or {}).get("trends_file") if isinstance(plan.get("research"), dict) else None
    if not isinstance(name, str) or not name.strip():
        return ["directions link trends but the plan has no research.trends_file"]
    path = next((p for p in (plan_dir / name, plan_dir.parent / name) if p.is_file()), None)
    if path is None:
        return [f"the Trend Sheet {name} was not found next to the plan"]
    try:
        data = load(path)
    except (OSError, ValueError) as e:
        return [f"the Trend Sheet {path} cannot be read: {e}"]
    errs = [f"{path.name}: {e}" for e in sheet_errors(data)]
    trends = {str(t.get("id")): t for t in data.get("trends", []) if isinstance(t, dict)} if isinstance(data, dict) else {}
    for v in vals:
        link = v["trend"]
        tid = str(link.get("id") if isinstance(link, dict) else link)
        if tid not in trends:
            errs.append(f"direction {v.get('value')!r} links trend {tid!r}, which is not in {path.name}")
            continue
        errs.extend(use_errors(v, trends[tid]))
    return errs
