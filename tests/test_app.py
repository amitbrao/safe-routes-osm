import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app_dir(tmp_path, data_dir):
    d = tmp_path / "app"
    d.mkdir()
    shutil.copy(ROOT / "app.py", d / "app.py")
    (d / "src").symlink_to(ROOT / "src")
    shutil.copytree(data_dir, d / "data")
    return d


def test_app_renders(app_dir):
    at = AppTest.from_file(str(app_dir / "app.py"), default_timeout=60).run()
    assert not at.exception
    assert at.metric[0].value == "5"
    assert len(at.tabs) == 5


def test_school_picker_changes_metrics(app_dir):
    at = AppTest.from_file(str(app_dir / "app.py"), default_timeout=60).run()
    options = at.selectbox[0].options
    assert len(options) == 5
    at.selectbox[0].select_index(len(options) - 1).run()
    assert not at.exception
    assert at.selectbox[0].value == options[-1]
