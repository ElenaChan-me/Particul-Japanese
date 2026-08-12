#!/usr/bin/env python3
"""
Phase 3 step 1: find the terms that actually need a glossary entry.

The brief lists candidate terms (Particle, Research, Upgrade, ...) but a
glossary built from a guessed list is worse than useless - it standardises words
the game never uses and misses the ones it does. So the candidates are derived
from the extracted corpus itself, ranked by how often they occur and in how many
distinct categories (a term crossing several screens is exactly the one that
must not drift).

Usage:
    py tools/analyze_terms.py
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "localization" / "source.json"

# Words that carry no game meaning and would only pad the glossary.
STOP = {
    "the", "a", "an", "and", "or", "of", "to", "for", "in", "on", "at", "by",
    "with", "from", "your", "you", "is", "are", "be", "can", "will", "all",
    "this", "that", "it", "its", "as", "if", "when", "each", "per", "into",
    "one", "two", "three", "more", "most", "also", "gives", "give", "allows",
    "allow", "adds", "add", "up", "out", "back", "than", "but", "not", "no",
    "yes", "s", "x", "i", "ii", "iii", "iv", "v", "have", "has", "had", "do",
    "does", "make", "makes", "get", "gets", "start", "starts", "now", "still",
    "just", "very", "so", "such", "any", "some", "there", "here", "then",
}


def main() -> int:
    entries = json.loads(SOURCE.read_text(encoding="utf-8"))
    entries = [e for e in entries if e["category"] != "dev"]

    unigrams: Counter[str] = Counter()
    bigrams: Counter[str] = Counter()
    cats: defaultdict[str, set] = defaultdict(set)

    for e in entries:
        src = e["source"]
        # Placeholders are not words.
        src = re.sub(r"\{\d+\}", " ", src)
        words = re.findall(r"[A-Za-z][A-Za-z'-]+", src)
        lowered = [w for w in words]
        for w in lowered:
            if w.lower() in STOP or len(w) < 3:
                continue
            unigrams[w] += 1
            cats[w].add(e["category"])
        for a, b in zip(lowered, lowered[1:]):
            if a.lower() in STOP or b.lower() in STOP:
                continue
            if a[0].isupper() and b[0].isupper():
                bigrams[f"{a} {b}"] += 1
                cats[f"{a} {b}"].add(e["category"])

    print("=== capitalised multi-word terms (proper nouns / feature names) ===")
    for term, n in bigrams.most_common(40):
        print(f"  {n:>3}x  {term:<34} categories={sorted(cats[term])}")

    print("\n=== single words, ranked by cross-category spread then frequency ===")
    ranked = sorted(
        unigrams.items(), key=lambda kv: (-len(cats[kv[0]]), -kv[1], kv[0].lower())
    )
    for term, n in ranked[:70]:
        c = sorted(cats[term])
        flag = "  <-- crosses screens" if len(c) >= 3 else ""
        print(f"  {n:>3}x  {term:<24} in {len(c)} cats {c}{flag}")

    # Case variants of the same word are a drift risk in their own right.
    print("\n=== case variants of the same word ===")
    by_lower: defaultdict[str, set] = defaultdict(set)
    for w in unigrams:
        by_lower[w.lower()].add(w)
    for low, forms in sorted(by_lower.items()):
        if len(forms) > 1:
            print(f"  {low:<20} {sorted(forms)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
