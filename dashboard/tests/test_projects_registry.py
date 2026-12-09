"""Landing-page project registry (lib/projects.py)."""

from pathlib import Path

from lib.projects import FEATURED_KEYS, PROJECTS_BY_CATEGORY

DASHBOARD = Path(__file__).resolve().parents[1]
ALL = [p for projs in PROJECTS_BY_CATEGORY.values() for p in projs]
BY_KEY = {p.key: p for p in ALL}


def test_category_names():
    assert list(PROJECTS_BY_CATEGORY) == [
        "Geopolitics & risk",
        "Personal finance & property",
        "Quantitative finance & markets",
        "Data science & analytics",
        "Tech demos & references",
        "Experiments",
    ]


def test_every_page_link_exists():
    missing = [p.page_link for p in ALL if not (DASHBOARD / p.page_link).is_file()]
    assert missing == []


def test_keys_are_unique():
    keys = [p.key for p in ALL]
    assert len(keys) == len(set(keys))


def test_featured_keys_are_registered():
    keys = {p.key for p in ALL}
    assert [k for k in FEATURED_KEYS if k not in keys] == []


def test_stock_risk_scanner_calls_the_ai_narrative_optional():
    assert "optional" in BY_KEY["stock_risk_scanner"].description.lower()


def test_benchmark_rates_spells_euro_str():
    assert "€STR" in BY_KEY["benchmark_rates"].description


def test_global_contagion_lists_the_globe_library_it_uses():
    tech = BY_KEY["global_contagion"].tech
    assert "Plotly" in tech
    assert "pydeck" not in tech
