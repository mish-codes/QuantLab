"""Frontend tests for Stock Risk Scanner page."""
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

DASHBOARD = Path(__file__).resolve().parents[1]  # dashboard/ - AppTest paths must be absolute
PAGE = str(DASHBOARD / "pages/1_Stock_Risk_Scanner.py")


def _text(at) -> str:
    """All markdown, caption and info text on the page (main area)."""
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [i.value for i in at.info]
    return " ".join(parts)


class TestStockRiskScanner:
    def _run(self):
        at = AppTest.from_file(PAGE, default_timeout=15)
        at.run()
        return at

    def test_loads_without_error(self):
        at = self._run()
        assert not at.exception, f"Page crashed: {at.exception}"

    def test_shows_title(self):
        at = self._run()
        markdown_blobs = " ".join(m.value for m in at.markdown)
        assert "Stock Risk Scanner" in markdown_blobs

    def test_browser_title_matches_the_app(self):
        with patch("streamlit.set_page_config") as set_page_config:
            self._run()
        titles = [c.kwargs.get("page_title") for c in set_page_config.call_args_list]
        assert titles == ["Stock Risk Scanner"]

    def test_uses_only_the_shared_sidebar(self):
        """No page-specific sidebar block on top of nav.render_sidebar()."""
        at = self._run()
        sidebar = " ".join(m.value for m in at.sidebar.markdown)
        sidebar += " ".join(t.value for t in at.sidebar.title)
        assert "coming soon" not in sidebar.lower()
        assert not at.sidebar.title

    def test_has_expected_tabs(self):
        at = self._run()
        assert len(at.tabs) == 4

    def test_has_ticker_text_input(self):
        at = self._run()
        assert len(at.text_input) >= 1
        labels = [t.label for t in at.text_input]
        assert any("ticker" in lbl.lower() for lbl in labels)

    def test_has_period_radio(self):
        at = self._run()
        labels = [r.label for r in at.radio]
        assert any("period" in lbl.lower() for lbl in labels)

    def test_has_weight_sliders(self):
        at = self._run()
        assert len(at.slider) >= 1

    def test_has_scan_button(self):
        at = self._run()
        buttons = [b.label for b in at.button]
        assert any("Scan" in label for label in buttons)

    def test_has_preset_buttons(self):
        at = self._run()
        buttons = [b.label for b in at.button]
        assert any("Tech Giants" in label for label in buttons)
        assert any("Safe Haven" in label for label in buttons)
        assert any("Balanced" in label for label in buttons)

    def test_has_equal_weight_button(self):
        at = self._run()
        buttons = [b.label for b in at.button]
        assert any("Equal Weight" in label for label in buttons)

    def test_has_run_checks_button(self):
        at = self._run()
        buttons = [b.label for b in at.button]
        assert any("Run Checks" in label for label in buttons)

    def test_health_tab_has_no_hardcoded_test_inventory(self):
        """Test results live in the Tests tab (read from test_results.json),
        not in a hand-maintained list under System Health."""
        at = self._run()
        next(b for b in at.button if b.label == "Run Checks").click().run()
        assert not at.exception, f"Page crashed: {at.exception}"
        health = at.tabs[1]
        assert len(health.expander) == 0
        assert "Tests" in " ".join(m.value for m in health.markdown)

    def test_ai_narrative_is_described_as_optional(self):
        at = self._run()
        text = _text(at)
        assert "AI-powered" not in text
        assert "Anthropic API key" in text
        subtitle = next(
            m.value for m in at.markdown if m.value.startswith('<p class="ql-page-subtitle"')
        )
        assert "optional" in subtitle.lower()
