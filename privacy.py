"""Decide which notes may leave this computer.

Detecting personal data directly is unreliable, so this works the other way round: a note
may be sent only if every word is on the approved list. Names, numbers, emails and anything
unfamiliar keep the whole note local.
"""


def safe_to_send(note, cfg):
    words = [w.strip(".,;:!?()\"") for w in note.replace("\u2019", "'").lower().split()]
    words = [w for w in words if w]
    return bool(words) and all(w in cfg.safe_words for w in words)
