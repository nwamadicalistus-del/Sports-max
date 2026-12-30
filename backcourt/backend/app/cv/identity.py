"""
Player re-identification: links a tracker's numeric ID (which only means
"this blob moved consistently frame-to-frame") to a real registered Player.

Approach: OCR the jersey number from the player's bounding-box crop. This is
far more reliable than face recognition at typical game-camera distance and
angle, and it's exactly the number you already store on the Player record.
Confidence is intentionally not treated as certain — results should require
either a high OCR confidence held consistently across several frames, or a
human confirming the match once in the review UI (see GameParticipant.identity_confirmed).

easyocr is used here for a working out-of-the-box implementation; swapping in
a small custom-trained digit classifier (trained on your own jersey crops)
would be faster and more accurate for production use.
"""
from dataclasses import dataclass

import numpy as np
import easyocr

_reader: easyocr.Reader | None = None


def _get_reader() -> easyocr.Reader:
    global _reader
    if _reader is None:
        _reader = easyocr.Reader(["en"], gpu=False)
    return _reader


@dataclass
class JerseyReadResult:
    number: int | None
    confidence: float


def read_jersey_number(player_crop: np.ndarray) -> JerseyReadResult:
    """
    player_crop: a cropped BGR image of just one detected player's bounding box.
    Returns the best-guess jersey number found in the crop, or None if no
    confident digit sequence was found.
    """
    reader = _get_reader()
    results = reader.readtext(player_crop, allowlist="0123456789")

    if not results:
        return JerseyReadResult(None, 0.0)

    # Take the highest-confidence numeric read.
    best = max(results, key=lambda r: r[2])
    text, conf = best[1], best[2]

    try:
        number = int(text)
    except ValueError:
        return JerseyReadResult(None, 0.0)

    return JerseyReadResult(number, float(conf))


class IdentityResolver:
    """
    Maintains a running vote-count of (tracker_id -> jersey_number) reads
    across many frames, so a single bad OCR read on one frame doesn't flip
    an established identity. Call `observe` per-frame, `resolve` to get the
    current best guess for a tracker_id.
    """

    def __init__(self, min_votes_to_confirm: int = 5):
        self.votes: dict[int, dict[int, int]] = {}  # tracker_id -> {jersey_number: count}
        self.min_votes_to_confirm = min_votes_to_confirm

    def observe(self, tracker_id: int, read: JerseyReadResult):
        if read.number is None or read.confidence < 0.5:
            return
        bucket = self.votes.setdefault(tracker_id, {})
        bucket[read.number] = bucket.get(read.number, 0) + 1

    def resolve(self, tracker_id: int) -> tuple[int | None, bool]:
        """Returns (best_jersey_number, is_confirmed)."""
        bucket = self.votes.get(tracker_id)
        if not bucket:
            return None, False
        best_number = max(bucket, key=bucket.get)
        confirmed = bucket[best_number] >= self.min_votes_to_confirm
        return best_number, confirmed
