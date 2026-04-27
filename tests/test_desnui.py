"""
Tests for desnUI catalog and dedup logic.
"""

def test_catalog_counts():
    from desnui.catalog import SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS
    assert len(SHADCN_COMPONENTS) > 50, "shadcn should have 50+ components"
    assert len(COSS_COMPONENTS) > 40, "coss should have 40+ components"
    assert len(DEVL_COMPONENTS) > 100, "devl should have 100+ components"


def test_dedup_catalog():
    from desnui.dedup import build_dedup_catalog
    from desnui.catalog import SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS
    
    catalog = build_dedup_catalog(SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS)
    catalog_list = list(catalog.values())
    
    # Should have hundreds of components
    assert len(catalog_list) > 300
    
    # button should be shadcn
    button = catalog["button"]
    assert button["source"] == "shadcn"
    
    # button-v2 should be coss
    button_v2 = catalog["button-v2"]
    assert button_v2["source"] == "coss"
    
    # dialog should be shadcn
    dialog = catalog["dialog"]
    assert dialog["source"] == "shadcn"
    
    # Every versioned component should have cross-source references
    for comp in catalog_list:
        if "-v2" in comp["name"] or "-v3" in comp["name"]:
            versions = comp.get("versions", [])
            assert len(versions) > 1, f"{comp['name']} should have multiple versions"


def test_same_source_duplicates():
    from desnui.dedup import build_dedup_catalog
    from desnui.catalog import SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS
    
    catalog = build_dedup_catalog(SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS)
    
    # devl has two 'profile' components (settings and card)
    assert "profile" in catalog
    assert "profile-card" in catalog
    assert catalog["profile"]["source"] == "devl"
    assert catalog["profile"]["category"] == "settings"
    assert catalog["profile-card"]["category"] == "card"
    
    # devl has two 'notifications' (form and timeline)
    assert "notifications" in catalog
    assert "notifications-timeline" in catalog


def test_canonical_resolve():
    from desnui.dedup import resolve_canonical
    
    assert resolve_canonical("dropdown-menu", "shadcn") == "dropdown-menu"
    assert resolve_canonical("menu", "coss") == "dropdown-menu"
    assert resolve_canonical("preview-card", "coss") == "hover-card"
    assert resolve_canonical("hover-card", "shadcn") == "hover-card"
    assert resolve_canonical("otp-field", "coss") == "input-otp"
    assert resolve_canonical("input-otp", "shadcn") == "input-otp"


def test_fuzzy_match():
    from desnui.server import _fuzzy_match
    
    assert _fuzzy_match("button", "button") == 1.0
    assert _fuzzy_match("btn", "button") == 0.5
    assert _fuzzy_match("dialog", "modal-dialog") == 0.8  # substring match
    assert _fuzzy_match("table", "table") == 1.0
    assert _fuzzy_match("chart", "chart-bar") == 0.8
    assert _fuzzy_match("xyz", "button") == 0.0


if __name__ == "__main__":
    test_catalog_counts()
    test_dedup_catalog()
    test_same_source_duplicates()
    test_canonical_resolve()
    test_fuzzy_match()
    print("All tests passed!")
