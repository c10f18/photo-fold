from app.core.history import History


def test_undo_redo_roundtrip() -> None:
    h: History[int] = History()
    state = 0
    for nxt in (1, 2, 3):
        h.push(state)
        state = nxt
    state = h.undo(state)
    assert state == 2
    state = h.undo(state)
    assert state == 1
    state = h.redo(state)
    assert state == 2
    state = h.redo(state)
    assert state == 3
    assert h.redo(state) is None


def test_new_change_discards_redo() -> None:
    h: History[str] = History()
    h.push("a")
    cur = h.undo("b")
    assert cur == "a" and h.can_redo
    h.push("a")
    assert not h.can_redo


def test_limit_drops_oldest() -> None:
    h: History[int] = History(limit=3)
    for i in range(5):
        h.push(i)
    got = []
    cur = 5
    while h.can_undo:
        cur = h.undo(cur)
        got.append(cur)
    assert got == [4, 3, 2]


def test_empty_history_returns_none() -> None:
    h: History[int] = History()
    assert h.undo(1) is None and h.redo(1) is None
    assert not h.can_undo and not h.can_redo
