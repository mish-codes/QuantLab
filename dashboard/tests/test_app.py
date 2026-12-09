"""Frontend tests for the app root (resume landing) and the Stock Risk Scanner page."""
from streamlit.testing.v1 import AppTest
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parents[1]  # dashboard/ - AppTest paths must be absolute


class TestLandingPage:
    def test_loads_without_error(self):
        at = AppTest.from_file(str(DASHBOARD / "app.py"), default_timeout=10)
        at.run()
        assert not at.exception, f"App crashed: {at.exception}"

    def test_renders_resume_with_quantlabs_link(self):
        """The root page embeds static/resume.html in an iframe (st.iframe),
        with the {{QUANTLABS_URL}} placeholder filled in for the
        `ENTER QUANTLABS` buttons."""
        at = AppTest.from_file(str(DASHBOARD / "app.py"), default_timeout=10)
        at.run()
        frames = at.get("iframe")
        assert len(frames) == 1, "expected the resume iframe"
        html = frames[0].proto.srcdoc
        assert "ENTER QUANTLABS" in html
        assert "{{QUANTLABS_URL}}" not in html
        assert "/QuantLabs" in html


class TestScannerPage:
    def _run_scanner(self):
        """Run scanner page with mocked external calls."""
        at = AppTest.from_file(str(DASHBOARD / "pages/1_Stock_Risk_Scanner.py"), default_timeout=15)
        at.run()
        return at

    def test_loads_without_error(self):
        at = self._run_scanner()
        assert not at.exception, f"Scanner page crashed: {at.exception}"

    def test_shows_title(self):
        at = self._run_scanner()
        markdown_blobs = " ".join(m.value for m in at.markdown)
        assert "ql-page-title" in markdown_blobs

    def test_has_four_tabs(self):
        at = self._run_scanner()
        assert len(at.tabs) == 4

    def test_has_scan_button(self):
        at = self._run_scanner()
        buttons = [b.label for b in at.button]
        assert any("Scan" in label for label in buttons)

    def test_has_preset_buttons(self):
        at = self._run_scanner()
        buttons = [b.label for b in at.button]
        assert any("Tech Giants" in label for label in buttons)
        assert any("Safe Haven" in label for label in buttons)
        assert any("Balanced" in label for label in buttons)

    def test_has_equal_weight_button(self):
        at = self._run_scanner()
        buttons = [b.label for b in at.button]
        assert any("Equal Weight" in label for label in buttons)
