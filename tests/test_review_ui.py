from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_review_hides_and_reveals_without_writing():
    saved = {p: p.read_bytes() for p in (ROOT / "decided").glob("*.md")}
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=30).run()
    assert not app.exception
    assert not app.dataframe
    assert not any("recorded decision" in h.value for h in app.subheader)
    app.radio[1].set_value("need more evidence").run()
    assert "recorded decision was reject" in app.subheader[-1].value
    app.button[0].click().run()
    assert app.radio[1].value is None
    app.selectbox[0].select("rec-2026-08-17-001").run()
    app.radio[1].set_value("approve").run()
    assert "recorded decision was edit" in app.subheader[-1].value
    assert "@@ scope" in app.code[-1].value
    app.radio[0].set_value("Inspect the queue").run()
    assert app.dataframe and not app.exception
    assert saved == {p: p.read_bytes() for p in (ROOT / "decided").glob("*.md")}
