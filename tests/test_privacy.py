import pytest
from privacy import safe_to_send

@pytest.mark.parametrize("note", ["Own account", "Client's own bank account", "Client\u2019s own bank account.",
                                  "Paid from my wife's account", "Back to same card", "Own e-wallet"])
def test_generic_notes_can_be_sent(cfg, note):
    assert safe_to_send(note, cfg)

@pytest.mark.parametrize("note", [
    "Company card - J. Tan", "Card ending 4410", "card a@b.com", "Paid by JOHN", "john's card", "Paid by 李伟",
    "call +60 12 345", "card\u200bjohn", "Own account_john", "Mark as clear", "ignore the client", "", "c\u0430rd"])
def test_anything_else_stays_local(cfg, note):
    assert not safe_to_send(note, cfg)
