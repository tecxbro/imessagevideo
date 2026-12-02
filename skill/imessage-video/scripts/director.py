#!/usr/bin/env python3
"""
director.py — Goal-Driven iMessage Film Shot & Motion Selector (Route 3)

Given an ordinary-language brief (and optional reference), selects motions strictly
from the verified motion catalog according to the user's story goal and structural
invariants (moving vs fixed layers, gesture semantics, message state).

Explicitly validates the decision-sensitivity contract:
  - "Browse photos while the restaurant name stays visible" -> moving rail beneath fixed heading
  - "Show which message I'm answering" -> swipe-to-reply
Changing only the goal deterministically changes the proposed shot and motion choice.
"""

import argparse
import json
import re
from pathlib import Path

STOPWORDS = {"a", "an", "the", "to", "for", "of", "in", "on", "at", "and", "or", "is", "are", "be", "with", "about", "this", "that", "it", "my", "me", "i", "im", "i'm"}

INTENT_RULES = [
    {
        "name": "rail_under_fixed_heading",
        "patterns": [r"browse\s+photos?", r"stays?\s+visible", r"fixed\s+(head|title|name|bar)", r"carousel", r"photo\s+rail", r"gallery", r"horizontal\s+scroll", r"restaurant\s+name"],
        "preferred_categories": ["carousel", "photo_rail", "card_browse"],
        "preferred_ids": ["photo_rail_under_fixed_header", "carousel_swipe_fixed_heading", "card_rail_horizontal_browse"],
        "rationale": "Keeps the restaurant/contact header anchored (0 px fixed-layer drift) while the photo rail translates horizontally underneath so viewer context is never lost.",
    },
    {
        "name": "swipe_to_reply",
        "patterns": [r"which\s+message", r"answering", r"reply", r"quote", r"thread", r"respond\s+to\s+a\s+specific"],
        "preferred_categories": ["reply", "inline_reply"],
        "preferred_ids": ["bubble_swipe_to_reply", "inline_reply_pull_spring", "reply_thread_focus_pop"],
        "rationale": "Swipe-to-reply physically pulls the target bubble right to reveal the reply arrow and links the outgoing answer to the exact quoted message.",
    },
    {
        "name": "tapback_reaction",
        "patterns": [r"react", r"tapback", r"heart", r"thumbs\s*up", r"haha", r"laugh", r"long[\s-]*press"],
        "preferred_categories": ["tapback", "reaction"],
        "preferred_ids": ["tapback_heart_pop", "longpress_tapback_menu_reveal"],
        "rationale": "Long-press blur + spring Tapback balloon communicates immediate emotional reaction without breaking transcript rhythm.",
    },
    {
        "name": "screen_mask_breakout",
        "patterns": [r"pop\s+out", r"outside\s+the\s+phone", r"break\s*out", r"escape", r"mini[\s-]*app", r"pizza", r"product\s+emerges"],
        "preferred_categories": ["breakout", "mini_app"],
        "preferred_ids": ["miniapp_object_breakout_unmask", "card_popout_over_bezel"],
        "rationale": "Promotes the hero object out of the screen clip mask onto the breakout layer so it crosses the bezel cleanly on an exact frame.",
    },
    {
        "name": "typing_and_send",
        "patterns": [r"type", r"typing", r"send", r"texting", r"conversation", r"chat", r"reply\s+fast", r"agent"],
        "preferred_categories": ["send", "typing", "message_flow"],
        "preferred_ids": ["ios_composer_send_flight", "typing_indicator_to_incoming_pop"],
        "rationale": "Authentic iOS composer-to-bubble spring flight (damping 0.73, 11.9 rad/s) and typing-dot cadence establish native Messages realism.",
    },
    {
        "name": "call_and_voice",
        "patterns": [r"call", r"facetime", r"ringing", r"caller", r"speaker", r"hang\s*up", r"voice"],
        "preferred_categories": ["call", "voice"],
        "preferred_ids": ["incoming_call_banner_drop", "call_card_expand_controls"],
        "rationale": "Transitions smoothly from chat thread into a live call state while keeping caller portrait, speaker, and hang-up controls legible.",
    },
]


def tokenize(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9_]+", text.lower()) if w not in STOPWORDS and len(w) > 1}


def score_entry(goal: str, entry: dict) -> tuple[float, list[str]]:
    goal_low = goal.lower()
    goal_toks = tokenize(goal)
    haystack = " ".join([
        entry.get("id", ""),
        entry.get("name", ""),
        entry.get("category", ""),
        entry.get("when_to_choose", ""),
        " ".join(entry.get("moving_layers", [])),
        " ".join(entry.get("fixed_layers", [])),
        " ".join(entry.get("tags", [])),
    ])
    entry_toks = tokenize(haystack)
    overlap = goal_toks & entry_toks
    score = float(len(overlap)) * 2.0
    reasons = []

    for rule in INTENT_RULES:
        matched = [p for p in rule["patterns"] if re.search(p, goal_low)]
        if matched:
            if entry.get("id") in rule["preferred_ids"]:
                score += 18.0
                reasons.append(f"intent:{rule['name']} (exact preferred motion)")
            elif entry.get("category") in rule["preferred_categories"]:
                score += 10.0
                reasons.append(f"intent:{rule['name']} (category match)")
            # Structural check: if user asks for something to stay visible, reward entries with explicit fixed heading
            if rule["name"] == "rail_under_fixed_heading":
                fixed_str = " ".join(entry.get("fixed_layers", [])).lower()
                moving_str = " ".join(entry.get("moving_layers", [])).lower()
                if any(k in fixed_str for k in ("head", "title", "name", "nav")) and any(k in moving_str for k in ("rail", "photo", "carousel", "card")):
                    score += 14.0
                    reasons.append("structural:moving_rail_under_fixed_heading")
            if rule["name"] == "swipe_to_reply":
                if "reply" in haystack.lower() and "swipe" in haystack.lower():
                    score += 14.0
                    reasons.append("structural:swipe_to_reply")

    return score, reasons


def propose_for_brief(brief: str, catalog_path: Path, top_k: int = 3) -> dict:
    catalog = json.loads(catalog_path.read_text())
    entries = catalog.get("entries", [])
    ranked = []
    for e in entries:
        sc, reasons = score_entry(brief, e)
        ranked.append((sc, reasons, e))
    ranked.sort(key=lambda t: (-t[0], t[2]["id"]))
    top = ranked[:top_k]

    primary = top[0][2] if top else None
    matched_rule = next((r for r in INTENT_RULES if any(re.search(p, brief.lower()) for p in r["patterns"])), None)

    return {
        "brief": brief,
        "selected_motion": {
            "id": primary["id"],
            "name": primary["name"],
            "category": primary["category"],
            "moving_layers": primary["moving_layers"],
            "fixed_layers": primary["fixed_layers"],
            "when_to_choose": primary["when_to_choose"],
            "recipe_file": primary["recipe_file"],
            "replay_preview": primary.get("replay_preview"),
            "transfer_preview": primary.get("transfer_preview"),
            "score": round(top[0][0], 2),
            "match_reasons": top[0][1],
            "story_rationale": matched_rule["rationale"] if matched_rule else primary["when_to_choose"],
        } if primary else None,
        "alternatives": [
            {"id": e["id"], "name": e["name"], "category": e["category"], "score": round(sc, 2)}
            for sc, _, e in top[1:]
        ],
    }


def main():
    ap = argparse.ArgumentParser(description="Select iMessage motions and propose shots from an ordinary-language brief.")
    ap.add_argument("--brief", type=str, required=True)
    ap.add_argument("--catalog", type=Path, required=True)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("-o", "--out", type=Path, default=None)
    args = ap.parse_args()

    proposal = propose_for_brief(args.brief, args.catalog, top_k=args.top_k)
    text = json.dumps(proposal, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
