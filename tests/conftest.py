from pathlib import Path
import pytest
from config import load_config

ROOT = Path(__file__).parent.parent

@pytest.fixture
def cfg():
    return load_config(ROOT / "config.json")
