"""Safety rules live in code, so no prompt or restaurant text can override them."""
import re

HIGH_VALUE = 2000
ALIASES = {"groundnut": "peanut", "milk": "dairy", "lactose": "dairy", "wheat": "gluten", "soya": "soy", "treenut": "tree_nut"}
DIET_RANK = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}

_ALLERGEN_WORD = re.compile(
    r"\b(peanuts?|groundnuts?|tree[\s_-]?nuts?|treenuts?|nuts?|dairy|milk|lactose|gluten|wheat|soya?|eggs?|shellfish)\b",
    re.I,
)
_ITEM = _ALLERGEN_WORD.pattern
_PREFIX_ALLERGEN = re.compile(
    rf"\b(?:no|without|avoid|skip|exclude|free\s+of|allerg(?:y|ic)\s+to|intoleran(?:t|ce)\s+to|(?:can't|cannot|don't|do\s+not)\s+(?:eat|have|take))\s+({_ITEM}(?:\s*(?:,|and|or|&)\s*{_ITEM})*)\b",
    re.I,
)
_SUFFIX_ALLERGEN = re.compile(
    rf"\b({_ITEM}(?:\s*(?:,|and|or|&)\s*{_ITEM})*)[\s-]+(?:free|allerg(?:y|ies)|intoleran(?:t|ce))\b",
    re.I,
)
_JAIN_RE = re.compile(r"\bjain\b", re.I)
_VEG_RE = re.compile(r"(?<!non[\s-])\b(?:veg|vegetarian)\b", re.I)
_EGG_RE = re.compile(r"\beggetarian\b", re.I)


def extract_restrictions(message: str) -> dict:
    """Extract stated diet or allergens from a chat message."""
    out = {}
    if _JAIN_RE.search(message):
        out["diet"] = "jain"
    elif _VEG_RE.search(message):
        out["diet"] = "veg"
    elif _EGG_RE.search(message):
        out["diet"] = "eggetarian"
    found = set()
    for rx in (_PREFIX_ALLERGEN, _SUFFIX_ALLERGEN):
        for m in rx.finditer(message):
            found.update(norm(w.group(1)) for w in _ALLERGEN_WORD.finditer(m.group(1)))
    if found:
        out["allergens"] = sorted(found)
    return out

def norm(a: str) -> str:
    a = a.strip().lower().replace(" ", "_").replace("-", "_").rstrip("s")
    return ALIASES.get(a, a)

def violations(profile: dict, dish: dict) -> list[str]:
    out = []
    avoid = {norm(a) for a in profile["allergens"]}
    if "nut" in avoid:
        avoid |= {"peanut", "tree_nut"}
    has = {norm(a) for a in dish["allergens"]} | ({"egg"} if dish["egg"] else set())
    hit = avoid & has
    if hit:
        out.append(f"contains allergen: {', '.join(sorted(hit))}")
    diet = profile["diet"]
    ok = (diet == "nonveg"
          or (diet == "veg" and dish["veg"])
          or (diet == "jain" and dish["veg"] and dish["jain"])
          or (diet == "eggetarian" and (dish["veg"] or dish["egg"])))
    if not ok:
        out.append(f"not allowed for {diet} diet")
    return out
