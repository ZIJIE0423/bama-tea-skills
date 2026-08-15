#!/usr/bin/env python3
"""Portable deterministic helper for 八马茶艺师.

Pure Python stdlib; no database, no network, no third-party packages.
The LLM remains responsible for natural-language interaction.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "references"


def load_json(name: str) -> dict:
    with (REF / name).open(encoding="utf-8") as f:
        return json.load(f)


def catalog() -> dict:
    return load_json("tea_catalog.json")


def rules() -> dict:
    return load_json("brewing_rules.json")


def persona_model() -> dict:
    return load_json("persona_model.json")


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def find_tea(needle: str) -> dict | None:
    needle = (needle or "").strip()
    for tea in catalog()["teas"]:
        if needle in {tea["name"], tea["sku"], tea.get("product_name")}:
            return tea
        if needle and needle in tea.get("keywords", []):
            return tea
    return None


def identify(text: str) -> dict:
    text = (text or "").strip()
    out = []
    for tea in catalog()["teas"]:
        name = tea["name"]
        core = re.sub(r"[\d年]+", "", name)
        keywords = tea.get("keywords", [])
        if name in text or text in name:
            confidence, basis = 0.9, "名称匹配"
        elif any(k and k in text for k in keywords):
            confidence, basis = 0.8, "关键词匹配"
        elif core and core in text:
            confidence, basis = 0.7, "核心名匹配"
        else:
            continue
        out.append({
            "sku": tea["sku"], "name": tea["name"],
            "confidence": confidence, "basis": basis,
            "identity_review_status": tea.get("identity_review_status", tea.get("status")),
            "pending_fields": tea.get("pending_fields", []),
        })
    if not out:
        for tea in catalog()["teas"]:
            category = tea.get("category", "")
            if category and category in text:
                out.append({
                    "sku": tea["sku"], "name": tea["name"],
                    "confidence": 0.5, "basis": f"茶类匹配（{category}）",
                    "identity_review_status": tea.get("identity_review_status", tea.get("status")),
                    "pending_fields": tea.get("pending_fields", []),
                })
    return {"candidates": out, "needs_confirmation": True}


def tea_context(needle: str) -> dict:
    tea = find_tea(needle)
    r = rules()
    if tea is None:
        return {"tea_name": needle, "brewing_rule": None, "note": "未在目录中找到该茶，请先识茶确认"}
    single = r["single_tea_rules"].get(tea["name"])
    if single:
        br = {k: single.get(k) for k in (
            "method", "steeps", "forms", "rinse", "tea_water_ratio",
            "after_steep_5", "temperature", "teaware", "status", "note"
        )}
    else:
        br = {
            "method": None,
            "category_default": r["category_defaults"].get(tea["category"]),
            "status": "pending_single_rule",
            "note": "缺少单品规则，当前仅返回茶类通用值",
        }
    return {
        "tea_sku": tea["sku"], "tea_name": tea["name"],
        "category": tea["category"], "subcategory": tea.get("subcategory"),
        "brewing_rule": br, "allowed_knowledge": tea.get("flavor_tags", []),
        "pending_fields": tea.get("pending_fields", []), "rule_version": r["version"],
    }


def next_brew(tea: str, brew_no: int, feedback: str | None = None,
              current_duration: float | None = None, form: str | None = None) -> dict:
    r = rules()
    ctx = tea_context(tea)
    br = ctx.get("brewing_rule") or {}
    if not ctx.get("tea_sku"):
        return {"error": "tea_not_found", "note": "请先识茶确认"}
    step = float(r.get("adjust_step_seconds", 5))
    steeps = br.get("steeps") or {}
    forms = br.get("forms") or {}
    selected_form = None
    if forms:
        if not form:
            return {
                "requires_form_confirmation": True,
                "allowed_forms": list(forms),
                "tea_name": ctx["tea_name"], "tea_sku": ctx["tea_sku"],
                "rule_status": br.get("status"),
                "note": "该茶散茶/紧压首泡规则不同，请先确认茶样形态",
            }
        if form not in forms:
            return {"error": "invalid_form", "allowed_forms": list(forms)}
        selected_form = form
        steeps = forms[form].get("steeps", {})
    if str(brew_no) in steeps:
        duration = float(steeps[str(brew_no)])
    elif current_duration is not None:
        duration = float(current_duration)
    elif steeps:
        duration = float(steeps.get("1", 30))
    else:
        duration = 30.0
    temp = br.get("temperature")
    if temp is None and br.get("category_default"):
        d = br["category_default"]
        temp = (d["temp_min"] + d["temp_max"]) / 2
    adj = r.get("adjustment_rules", {}).get(feedback or "")
    action = reason = None
    if adj:
        action, reason = adj.get("action"), adj.get("reason")
        if action == "延长时间":
            duration += step
        elif action in {"提前出汤", "缩短时间"}:
            duration = max(5.0, duration - step)
    return {
        "tea_name": ctx["tea_name"], "tea_sku": ctx["tea_sku"], "next_brew_no": brew_no,
        "temperature": temp, "duration_seconds": duration, "adjustment": action,
        "adjustment_reason": reason, "form": selected_form, "rinse": br.get("rinse"),
        "after_steep_5": br.get("after_steep_5"), "rule_status": br.get("status"),
        "adjust_step_review_status": r.get("adjust_step_review_status"),
        "note": "每泡只调一个变量；±5秒为当前 Demo 步长，仍需专家校准",
    }


def _parse_dt(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return datetime.now(timezone.utc)


def _decay(recorded_at: str | None, model: dict) -> float:
    half = float(model["update_params"]["decay"]["half_life_days"])
    if half <= 0:
        return 1.0
    days = max(0.0, (datetime.now(timezone.utc) - _parse_dt(recorded_at)).total_seconds() / 86400)
    return 0.5 ** (days / half)


def _centered_cosine(a: dict, b: dict) -> float:
    keys = [k for k in a if k in b]
    av = [a[k] - 0.5 for k in keys]
    bv = [b[k] - 0.5 for k in keys]
    dot = sum(x*y for x, y in zip(av, bv))
    na = math.sqrt(sum(x*x for x in av)); nb = math.sqrt(sum(y*y for y in bv))
    return 0.0 if na == 0 or nb == 0 else dot/(na*nb)


def profile(events: list[dict]) -> dict:
    model = persona_model()
    vec = {d: 0.5 for d in model["dimensions"]}
    sign_map = {"like": 1, "dislike": -1, "neutral": 0}
    allowed = set(model["dimensions"]) | set(model["flavor_tag_map"])
    evidence = 0
    for e in events:
        dim = e.get("dimension")
        direction = e.get("direction", "neutral")
        sign = sign_map.get(direction, 0)
        source = e.get("source", "confirm")
        source_weight = float(model["update_params"]["weights"].get(source, 0.0))
        if direction in {"like", "dislike"} and dim in allowed and source_weight > 0:
            evidence += 1
        if sign == 0 or dim not in allowed:
            continue
        factor = source_weight * clamp01(e.get("intensity", 1.0)) * sign * clamp01(e.get("semantic_confidence", 1.0)) * _decay(e.get("recorded_at"), model)
        if dim in model["dimensions"]:
            vec[dim] += factor
        else:
            for d, w in model["flavor_tag_map"][dim].items():
                vec[d] += factor * float(w)
    vec = {k: clamp01(v) for k, v in vec.items()}
    stable_at = max(1, int(model["update_params"]["thresholds"]["stable"]))
    stability = min(1.0, evidence / stable_at) if evidence else 0.0
    weak = int(model["update_params"]["thresholds"].get("weak_to_tendency", 3))
    primary = secondary = None
    scores = []
    if evidence >= weak:
        scores = sorted(((name, _centered_cosine(vec, p["vector"])) for name, p in model["personas"].items()), key=lambda x: x[1], reverse=True)
        if scores and scores[0][1] > 0:
            primary = scores[0][0]
        if len(scores) > 1 and scores[1][1] > 0:
            secondary = scores[1][0]
    return {
        "vector": {k: round(v, 4) for k, v in vec.items()},
        "stability": round(stability, 4), "evidence_count": evidence,
        "primary_persona": primary, "secondary_persona": secondary,
        "persona_scores": [{"name": n, "score": round(s, 4)} for n, s in scores],
    }


def _tea_flavor_vector(tea: dict, model: dict) -> dict:
    vec = {}
    for tag in tea.get("flavor_tags", []):
        for d, w in model["flavor_tag_map"].get(tag, {}).items():
            vec[d] = vec.get(d, 0.0) + float(w)
    return {d: clamp01(v) for d, v in vec.items()}


def _flavor_match(pvec: dict, tvec: dict) -> float:
    if not tvec or not pvec:
        return 0.5
    num = den = 0.0
    for d, w in tvec.items():
        if w <= 0:
            continue
        num += clamp01(pvec.get(d, 0.5)) * w
        den += w
    return clamp01(num / den) if den else 0.5


def recommend(events: list[dict], exploration: float | None = None) -> dict:
    p = profile(events)
    pvec = p["vector"] if p["evidence_count"] else {}
    model = persona_model()
    user_explore = clamp01(exploration if exploration is not None else pvec.get("exploration", 0.5))
    ranked = []
    for tea in catalog()["teas"]:
        tvec = _tea_flavor_vector(tea, model)
        flavor = _flavor_match(pvec, tvec)
        novelty = clamp01(1.0 - flavor)
        explore_fit = clamp01(1.0 - abs(novelty - user_explore))
        total = clamp01(flavor * 0.6 + explore_fit * 0.4)
        ranked.append({
            "sku": tea["sku"], "name": tea["name"], "total_score": round(total, 3),
            "score_breakdown": {"flavor": round(flavor, 3), "exploration": round(explore_fit, 3), "novelty_proxy": round(novelty, 3)},
            "flavor_tags": tea.get("flavor_tags", []), "pending_fields": tea.get("pending_fields", []),
        })
    ranked.sort(key=lambda x: x["total_score"], reverse=True)
    return {"profile": p, "ranked": ranked, "scoring_version": "portable-1.0"}


def read_events(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("events file must be a JSON array")
    return data


def emit(obj: object) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser(prog="tea_master_engine")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("identify"); p.add_argument("--text", required=True)
    p = sp.add_parser("context"); p.add_argument("--tea", required=True)
    p = sp.add_parser("next-brew"); p.add_argument("--tea", required=True); p.add_argument("--brew-no", type=int, required=True); p.add_argument("--feedback"); p.add_argument("--current-duration", type=float); p.add_argument("--form")
    p = sp.add_parser("profile"); p.add_argument("--events", required=True)
    p = sp.add_parser("recommend"); p.add_argument("--events", required=True); p.add_argument("--exploration", type=float)
    args = ap.parse_args()
    if args.cmd == "identify": emit(identify(args.text))
    elif args.cmd == "context": emit(tea_context(args.tea))
    elif args.cmd == "next-brew": emit(next_brew(args.tea, args.brew_no, args.feedback, args.current_duration, args.form))
    elif args.cmd == "profile": emit(profile(read_events(args.events)))
    elif args.cmd == "recommend": emit(recommend(read_events(args.events), args.exploration))


if __name__ == "__main__":
    main()
