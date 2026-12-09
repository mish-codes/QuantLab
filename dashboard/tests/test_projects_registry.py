"""Landing-page project registry (lib/projects.py)."""

from pathlib import Path

from lib.projects import FEATURED_KEYS, PROJECTS_BY_CATEGORY

DASHBOARD = Path(__file__).resolve().parents[1]
ALL = [p for projs in PROJECTS_BY_CATEGORY.values() for p in projs]


def test_unfinished_apps_are_labelled_experiments():
    assert "Experiments" in PROJECTS_BY_CATEGORY
    assert "Half-baked" not in PROJECTS_BY_CATEGORY


def test_every_page_link_exists():
    missing = [p.page_link for p in ALL if not (DASHBOARD / p.page_link).is_file()]
    assert missing == []


def test_keys_are_unique():
    keys = [p.key for p in ALL]
    assert len(keys) == len(set(keys))


def test_featured_keys_are_registered():
    keys = {p.key for p in ALL}
    assert [k for k in FEATURED_KEYS if k not in keys] == []
