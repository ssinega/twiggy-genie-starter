"""Safety rules live in code, so no prompt or restaurant text can override them."""
HIGH_VALUE = 2000
ALIASES = {"groundnut": "peanut", "milk": "dairy", "lactose": "dairy", "wheat": "gluten", "soya": "soy", "treenut": "tree_nut"}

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
