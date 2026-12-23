from guardrails import violations

dish = dict(veg=True, jain=False, egg=False, allergens=["Peanuts"])

def test_allergen_synonym():
    assert violations(dict(diet="veg", allergens=["groundnut"]), dish)

def test_jain():
    assert violations(dict(diet="jain", allergens=[]), dish)

def test_safe():
    assert not violations(dict(diet="veg", allergens=[]), dish)
