import genie, store
from guardrails import violations, extract_restrictions

dish = dict(veg=True, jain=False, egg=False, allergens=["Peanuts"])

def test_allergen_synonym():
    assert violations(dict(diet="veg", allergens=["groundnut"]), dish)

def test_jain():
    assert violations(dict(diet="jain", allergens=[]), dish)

def test_safe():
    assert not violations(dict(diet="veg", allergens=[]), dish)

def test_extract_restrictions():
    assert extract_restrictions("I am jain and allergic to peanuts and milk") == {
        "diet": "jain", "allergens": ["dairy", "peanut"]
    }
    assert extract_restrictions("non-veg biryani, no gluten") == {"allergens": ["gluten"]}
    assert extract_restrictions("no peanuts or dairy") == {"allergens": ["dairy", "peanut"]}
    assert extract_restrictions("no onions, egg fried rice") == {}
    assert extract_restrictions("no problem, get me a milk shake") == {}

def test_restrict_only_tightens():
    tok = store.create_user({"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})
    genie.restrict(tok, {"diet": "nonveg", "allergen": "dairy"})
    u = store.user_for(tok)
    assert u["diet"] == "veg"
    assert u["allergens"] == ["dairy", "peanut"]
    genie.restrict(tok, {"diet": "jain"})
    assert store.user_for(tok)["diet"] == "jain"
