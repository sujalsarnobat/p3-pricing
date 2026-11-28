"""Trace entries (applied / rejected) and canonical JSON hashing. Pure."""
from __future__ import annotations

import hashlib
import json


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def result_hash(result: dict) -> str:
    return hashlib.sha256(canonical_json(result).encode("utf-8")).hexdigest()


def build_applied(chosen, order_applied, units) -> list[dict]:
    """One entry per applied rule: its units (all units it used) and total saving."""
    per: dict[str, dict] = {}
    for a in chosen:
        e = per.setdefault(a.rule_id, {"idx": [], "saving": 0})
        e["idx"].extend(a.unit_indices)
        e["saving"] += a.saving
    out = [{"rule": rid, "units": [units[i].uid for i in sorted(e["idx"])], "saving": e["saving"]}
           for rid, e in per.items()]
    out.extend({"rule": rid, "units": [], "saving": s} for rid, _, s in order_applied)
    out.sort(key=lambda x: (x["rule"], x["units"][0] if x["units"] else ""))
    return out


def build_rejected(relevant, inactive: dict, applied_ids: set, rules_with_candidates: set,
                   group_winner: dict, net_after_items: int) -> list[dict]:
    """Reason for every relevant rule that was not applied (spec 5.6 enum)."""
    out = []
    for r in relevant:
        if r.id in applied_ids:
            continue
        if r.id in inactive:
            reason = inactive[r.id]
        else:
            winner = group_winner.get(r.group) if r.group is not None else None
            other = winner is not None and winner != r.id
            if r.layer == "order":
                if r.min_spend > net_after_items:
                    reason = "below_min_spend"
                elif other:
                    reason = f"exclusive_with:{winner}"
                else:
                    reason = "no_match"
            elif r.id not in rules_with_candidates:
                reason = "no_match"
            elif other:
                reason = f"exclusive_with:{winner}"
            else:
                reason = "worse_total"
        out.append({"rule": r.id, "reason": reason})
    out.sort(key=lambda x: x["rule"])
    return out
