"""Local lexical alignment, inline edit spans and review prompts."""

import re
from collections import defaultdict, deque
from decimal import Decimal

from rapidfuzz import fuzz, process
from rapidfuzz.distance import LCSseq, Levenshtein

NUMBER = r"(?<!\w)[+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+-]?\d+)?%?|(?<!\w)[+\-−]?\.\d+%?"
CITE = r"\\(?:cite[pt]?|autocite)\*?(?:\[[^\]]*\])*\{([^{}]+)\}|\[(\d+(?:\s*[,\-–]\s*\d+)*)\]"


def citations(s):
    return {key.strip() for a, b in re.findall(CITE, s) for key in (a or b).split(",")}


def numbers(s):
    return re.findall(NUMBER, re.sub(CITE, "", s))


def align(a, b):
    """Reserve exact matches first to avoid cascades after insertions."""
    slots = defaultdict(deque)
    for j, y in enumerate(b):
        slots[y["kind"], y["text"]].append(j)
    pairs = {}
    for i, x in enumerate(a):
        same = slots[x["kind"], x["text"]]
        if same:
            pairs[i] = same.popleft()
    used = set(pairs.values())

    def key(x):
        return re.sub(NUMBER, "#", x["text"].lower())[:1800]

    choices = defaultdict(dict)
    for j, y in enumerate(b):
        if j not in used:
            choices[y["kind"]][j] = key(y)
    candidates = []
    for i, x in enumerate(a):
        if i in pairs:
            continue
        for _, score, j in process.extract(
            key(x), choices[x["kind"]], scorer=fuzz.ratio, score_cutoff=47, limit=6
        ):
            candidates.append((-score, abs(i - j), i, j))
    for _, __, i, j in sorted(candidates):
        if i not in pairs and j not in used:
            pairs[i] = j
            used.add(j)
    for i, x in enumerate(a):
        yield x, b[pairs[i]] if i in pairs else None
    for j, y in enumerate(b):
        if j not in used:
            yield None, y


def highlight(a, b):
    def tokens(s):
        return re.findall(NUMBER + r"|\w+|\s+|[^\w\s]", s)

    x, y = tokens(a), tokens(b)
    left, right = [], []
    for op, i, k, j, l in LCSseq.opcodes(x, y):
        if k > i:
            left.append(["".join(x[i:k]), op != "equal"])
        if l > j:
            right.append(["".join(y[j:l]), op != "equal"])
    return left, right


def compare(old, new):
    changes = []
    warnings = [
        f"{d.name} · {w}" for d in (old, new) for w in dict.fromkeys(d.warnings)
    ]
    if old.ext != new.ext:
        warnings.append(
            "Mixed formats · Style checks disabled. Block boundaries can differ."
        )

    def keys(d):
        return set().union(
            *(citations(x["text"]) for x in d.blocks if x["kind"] != "References")
        )

    missing = keys(old) - keys(new)
    for x, y in align(old.blocks, new.blocks):
        a, b = (z["text"] if z else "" for z in (x, y))
        kind = (x or y)["kind"]
        tags = []
        reasons = []
        if a != b:
            tags.append(kind)
            if kind == "References":
                reasons.append(
                    "Check remaining citations for a missing source."
                    if not b
                    else "Verify the author, year and source against in-text citations."
                )
            if kind == "Tables":
                reasons.append(
                    "Check this row against its column headings and the values quoted in the text."
                )
            if kind == "Figures":
                reasons.append(
                    "Check the illustration, caption and related claims together."
                )
            if kind == "Text":
                lost = sorted(citations(a) & missing)
                if lost:
                    tags.append("References")
                    reasons.append(
                        "Citation no longer found in the text — "
                        + ", ".join(lost)
                        + ". Check support for the claim."
                    )
                if (
                    bool(re.search(r"\b(no|not|never|without)\b", a, re.IGNORECASE))
                    != bool(re.search(r"\b(no|not|never|without)\b", b, re.IGNORECASE))
                    and a
                    and b
                ):
                    reasons.append(
                        "Negation changed. Check whether the conclusion has reversed."
                    )
            if x and y and kind in ("Text", "Tables") and numbers(a) != numbers(b):
                tags.append("Numbers")
                prev, now = numbers(a), numbers(b)
                for op, i, k, j, l in Levenshtein.opcodes(prev, now):
                    if op != "equal":
                        reasons.append(
                            f"{', '.join(prev[i:k]) or '∅'} → {', '.join(now[j:l]) or '∅'}."
                        )
                if (
                    len(prev) == len(now) == 1
                    and prev[0].endswith("%") == now[0].endswith("%")
                    and not re.search("[eE]", prev[0] + now[0])
                ):

                    def decimal(v):
                        return Decimal(v.rstrip("%").replace(",", "").replace("−", "-"))

                    if max(len(prev[0]), len(now[0])) < 25:
                        delta = decimal(now[0]) - decimal(prev[0])
                        unit = " percentage points" if prev[0].endswith("%") else ""
                        reasons.append(f"Difference {delta:+f}{unit}.")
                reasons.append(
                    "Verify units, calculations and repeated values in the abstract and results."
                )
        if x and y and old.ext == new.ext and x["style"] != y["style"]:
            tags.append("Formatting")
            reasons.append(
                "Check emphasis and consistency with the surrounding section."
            )
        if not tags:
            continue
        left, right = highlight(a, b)
        action = (
            "Added"
            if not x
            else "Removed"
            if not y
            else "Restyled"
            if a == b
            else "Rewritten"
            if kind == "Text"
            else "Updated"
        )
        if not reasons:
            reasons.append(
                {
                    "Added": "Check the evidence supporting this new passage.",
                    "Removed": "Check whether later passages still rely on this content.",
                }.get(action, "Review the wording for changes to scope or meaning.")
            )
        changes.append(
            {
                "id": len(changes) + 1,
                "before": x,
                "after": y,
                "left": left,
                "right": right,
                "tags": tags,
                "action": action,
                "reason": " ".join(reasons),
            }
        )
    return {
        "files": [d.name for d in (old, new)],
        "blocks": [len(d.blocks) for d in (old, new)],
        "changes": changes,
        "warnings": warnings,
    }
