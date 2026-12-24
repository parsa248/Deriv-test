import json
from pathlib import Path
import pytest
from config import load_config

RAW = json.loads((Path(__file__).parent.parent / "config.json").read_text())

def write(tmp_path, section, key, value):
    raw = json.loads(json.dumps(RAW)); raw[section][key] = value
    p = tmp_path / "c.json"; p.write_text(json.dumps(raw)); return p

@pytest.mark.parametrize("section,key,value", [
    ("ai", "base_url", "http://example.com"), ("ai", "base_url", "https://user:pw@example.com"),
    ("ai", "model", "../../x?y"), ("ai", "attempts", 0), ("ai", "timeout_seconds", "60"),
    ("rules", "limit", "NaN"), ("rules", "limit", "-1"), ("rules", "window_hours", 0),
    ("rules", "rates", {"USD": "0"}), ("rules", "rates", {"EUR": "1.1"}), ("rules", "rates", {"USD": "2"}),
    ("input", "max_rows", True), ("privacy", "safe_words", "abc"), ("privacy", "safe_words", ["card1"])])
def test_unsafe_config_rejected(tmp_path, section, key, value):
    with pytest.raises(ValueError):
        load_config(write(tmp_path, section, key, value))

def test_missing_setting_rejected(tmp_path):
    p = tmp_path / "c.json"; p.write_text("{}")
    with pytest.raises(ValueError):
        load_config(p)
