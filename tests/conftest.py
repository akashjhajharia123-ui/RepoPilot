import os
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

TEST_STATE_DIR = REPO_ROOT / ".test_state"


def _reset_test_state():
    shutil.rmtree(TEST_STATE_DIR, ignore_errors=True)
    TEST_STATE_DIR.mkdir(parents=True, exist_ok=True)


_reset_test_state()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_STATE_DIR / 'test.db'}"
os.environ["STORAGE_ROOT"] = str(TEST_STATE_DIR / "storage")
os.environ["LLM_PROVIDER"] = "fake"
os.environ["SANDBOX_BACKEND"] = "fake"

import pytest  # noqa: E402

from app.db.base import Base, SessionLocal, engine  # noqa: E402


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def tmp_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "main.py").write_text("def add(a, b):\n    return a + b\n")
    (repo / "test_main.py").write_text("from main import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n")
    (repo / "pyproject.toml").write_text("[project]\nname='t'\nversion='0.1.0'\n")
    return repo
