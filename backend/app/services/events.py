from collections import deque
from itertools import count

_log: deque[tuple[int, int, str]] = deque(maxlen=500)
_seq = count(1)
_latest = 0


def publish(meetup_id: int, kind: str) -> None:
    global _latest
    seq = next(_seq)
    _log.append((seq, meetup_id, kind))
    _latest = seq


def latest() -> int:
    return _latest


def since(seq: int) -> list[tuple[int, int, str]]:
    return [event for event in list(_log) if event[0] > seq]
