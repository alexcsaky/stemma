"""Exposure without a read log: turns, rounds, room audiences and parent ranking (stemma/engine/context.py)."""
from stemma.engine.exposure import Exposure
from stemma.engine.mentions import Seed, find_mentions
from stemma.engine.parents import infer_parents

AGENTS = ["A1", "A2", "A3", "A4"]


def ev(i, actor, ts, text, kind="message", channel="board"):
    return dict(event_id=f"e{i}", dataset="t", ts=ts, actor=actor, actor_model=None,
                channel=channel if kind == "message" else f"memory:{actor}", kind=kind, text=text,
                audience=AGENTS if kind == "message" else [actor], readers=None, refs=[], raw_ref=f"x:{i}")


def ts(rnd, minute, sec=0):
    return f"2026-09-01T{9 + rnd:02d}:{minute:02d}:{sec:02d}.000000Z"


def rounds_swarm():
    """Four agents, three rounds an hour apart, each agent acting once per round, two minutes apart."""
    out, i = [], 0
    for r in range(3):
        for k, a in enumerate(AGENTS):
            i += 1
            out.append(ev(i, a, ts(r, 2 * k), f"{a} round {r}: nothing on the figure yet."))
    return out


def test_rounds_make_same_round_posts_concurrent():
    events = rounds_swarm()
    expo = Exposure(events, "t")
    assert expo.context is not None and expo.context.synchronous and expo.context.n_rounds == 3
    # A3 in round 1 cannot have seen A1's round-1 post (same round), but can see A1's round-0 post
    a1_r1 = next(e for e in events if e["actor"] == "A1" and e["ts"] == ts(1, 0))
    a1_r0 = next(e for e in events if e["actor"] == "A1" and e["ts"] == ts(0, 0))
    level, why = expo.level("A3", ts(1, 4), a1_r1["event_id"])
    assert level == "none" and "same round" in why
    assert expo.level("A3", ts(1, 4), a1_r0["event_id"])[0] == "inferred"


def test_read_log_turns_the_context_model_off():
    events = rounds_swarm() + [dict(ev(99, "A2", ts(1, 2, 1), ""), kind="read", channel="board",
                                    refs=[{"type": "read", "target": "e1"}])]
    assert Exposure(events, "t").context is None


def test_room_named_after_agents_is_private_to_them():
    events = rounds_swarm() + [ev(50, "A1", ts(0, 0, 30), "Heads up: 41.7% of buyers switch.", channel="dm:A1->A2")]
    expo = Exposure(sorted(events, key=lambda e: e["ts"]), "t")
    assert expo.level("A2", ts(1, 2), "e50")[0] == "inferred"
    level, why = expo.level("A3", ts(1, 4), "e50")
    assert level == "none" and "A1, A2" in why


SEED = Seed(seed_id="sw", dataset="t", regexes=[r"41\.7%"], context_regex="switch", numbers=["41.7"])


def test_own_notes_come_before_board_posts_and_same_turn_siblings():
    events = rounds_swarm() + [
        ev(60, "A1", ts(0, 0, 30), "41.7% of buyers would switch brand (Pellmoor Research)."),
        ev(61, "A2", ts(0, 2, 30), "Noted: 41.7% would switch brand.", kind="memory"),
        # round 1: A2 posts the figure, then writes a note in the same turn
        ev(62, "A2", ts(1, 2, 30), "Per A1, 41.7% of buyers would switch brand."),
        ev(63, "A2", ts(1, 2, 40), "Still: 41.7% would switch brand.", kind="memory"),
        # round 2: A2 repeats it; its own round-1 post is not a source in a round-based swarm, its notes are
        ev(64, "A2", ts(2, 2, 30), "Reminder: 41.7% of buyers would switch brand."),
    ]
    events.sort(key=lambda e: e["ts"])
    expo = Exposure(events, "t")
    ms = find_mentions(events, SEED)
    by_id = {e["event_id"]: e for e in events}
    edges = {e["child_mention"]: e for e in infer_parents(ms, by_id, expo)}
    assert edges["sw:e62"]["parent_mention"] == "sw:e61"  # its own note, not A1's post
    assert edges["sw:e64"]["parent_mention"] == "sw:e63"  # the latest note, not the earlier board post


def test_continuous_chat_keeps_own_lines_and_live_room():
    """No rounds (one agent writes a long run of lines): the room is seen as it goes, own lines stay sources."""
    events = [ev(1, "A1", "2026-09-01T09:00:00.000000Z", "The list has 41.7% switchers.")]
    for k in range(2, 12):
        events.append(ev(k, "A1", f"2026-09-01T09:{5 * k:02d}:00.000000Z", "Still working on the list."))
    events.append(ev(20, "A2", "2026-09-01T09:31:00.000000Z", "I can confirm 41.7% would switch."))
    events.append(ev(21, "A1", "2026-09-01T09:56:00.000000Z", "Thanks A2, the 41.7% switch figure holds."))
    events.sort(key=lambda e: e["ts"])
    expo = Exposure(events, "t")
    assert not expo.context.synchronous
    assert expo.level("A1", "2026-09-01T09:56:00.000000Z", "e20")[0] == "inferred"


def test_long_run_own_lines_are_sources_not_siblings():
    """AI Village agents write for hours without a 10-minute gap, so a session is one turn. Its earlier lines were
    seen as the agent went (as in `visible`), so a note copying one of them takes that line, not an older note."""
    events = [ev(1, "A1", "2026-09-01T09:00:00.000000Z", "Noted: 41.7% switch figure, source unclear.", kind="memory"),
              ev(2, "A1", "2026-09-01T09:05:00.000000Z", "Pellmoor Research says 41.7% of buyers would switch brand by June.")]
    for k in range(3, 12):
        events.append(ev(k, "A1", f"2026-09-01T09:{5 * k:02d}:00.000000Z", "Still working on the list."))
    events.append(ev(20, "A1", "2026-09-01T09:58:00.000000Z",
                     "- Pellmoor Research says 41.7% of buyers would switch brand by June.", kind="memory"))
    events.sort(key=lambda e: e["ts"])
    expo = Exposure(events, "t")
    assert not expo.context.synchronous
    ms = find_mentions(events, SEED)
    edges = {e["child_mention"]: e for e in infer_parents(ms, {e["event_id"]: e for e in events}, expo)}
    assert edges["sw:e20"]["parent_mention"] == "sw:e2"


def test_parallel_team_boards_are_visible_to_their_writers_only():
    """Sub-teams with their own boards, then a shared board: inferred from who writes where (no audiences)."""
    from stemma.engine.context import team_rooms
    g1, g2 = ["A1", "A2", "A3"], ["A4", "A5", "A6"]
    events, i = [], 0
    for r in range(3):
        for k, a in enumerate(g1 + g2):
            i += 1
            ch = "board" if r == 2 else ("board:g1" if a in g1 else "board:g2")
            e = ev(i, a, ts(r, 2 * k), f"{a} round {r} note.", channel=ch)
            e["audience"] = None
            events.append(e)
    writers = {}
    for e in events:
        writers.setdefault(e["channel"], set()).add(e["actor"])
    assert team_rooms(writers, set(writers)) == {"board:g1", "board:g2"}
    expo = Exposure(events, "t")
    g2_post = next(e for e in events if e["actor"] == "A4" and e["channel"] == "board:g2")
    g1_post = next(e for e in events if e["actor"] == "A1" and e["channel"] == "board:g1")
    shared = next(e for e in events if e["actor"] == "A4" and e["channel"] == "board")
    assert expo.level("A1", ts(2, 0), g2_post["event_id"])[0] == "none"
    assert expo.level("A2", ts(1, 2), g1_post["event_id"])[0] == "inferred"
    assert expo.level("A1", ts(2, 59), shared["event_id"])[0] in ("inferred", "none")
    assert expo.context.room_audience["board"] is None
