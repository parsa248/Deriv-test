import subprocess, sys
from pathlib import Path
import pytest
from loader import load
import triage
HEAD = "txn_id,client_id,type,amount,currency,timestamp,note\n"
ROOT = Path(__file__).parent.parent

@pytest.mark.parametrize("amount", ["1e999999", "9" * 40, "1e-400"])
def test_absurd_amount_goes_to_review(tmp_path, cfg, amount):
    p = tmp_path / "t.csv"
    p.write_text(HEAD + f"A,C,withdrawal,{amount},EUR,2026-12-22T10:00:00Z,x\n")
    assert load(p, cfg)[0].amount is None
    r = triage.run(p, None, cfg)
    assert r["results"][0]["codes"][0] == "DATA" and len(str(r)) < 2000

@pytest.mark.parametrize("content", [b"\xff\xfe\x00bad", b"a,b\n", HEAD.encode() + b'A,C,deposit,1,USD,x,"' + b"z" * 200000 + b'"\n'])
def test_unreadable_file_gives_clean_error(tmp_path, content):
    p = tmp_path / "t.csv"; p.write_bytes(content)
    r = subprocess.run([sys.executable, "triage.py", str(p), "--out", str(tmp_path / "o")],
                       cwd=ROOT, capture_output=True, text=True, env={"PATH": ""})
    assert r.returncode == 1 and "Could not read or write" in r.stderr and "Traceback" not in r.stderr
