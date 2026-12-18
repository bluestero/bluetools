"""ws: without Window Calls, ctrl-x asks in the list (fake gdbus fails, so it's "missing")."""
import os

from term import Term
from bluetools_worlds import WS


def start(sb):
    for name in ("alpha", "beta"):
        os.makedirs(sb.path(f"~/code/{name}"))
    sb.write("~/.config/ws/workspaces", "~/code/alpha\n~/code/beta\n")
    sb.env["WS_EDITOR"] = "code"
    t = Term([WS], sb.env)
    t.wait_for("workspace>")
    t.wait_for("beta")
    t.settle()
    return t


def test_ctrl_x_asks_then_no_keeps_the_list(sb):
    t = start(sb)
    t.key("ctrl-x")
    t.wait_for("Window Calls. Install it now?")
    assert "beta" in t.text(), "the list should stay visible under the question"
    t.key("n")
    t.wait_gone("Install it now?")
    t.key("b")
    t.wait(lambda t: "alpha" not in t.text(), what="typing to filter the list again")
    assert t.alive()
    t.key("esc")
    t.wait_exit()
    assert sb.calls("code") == [], "nothing should have opened"


def test_esc_quits(sb):
    t = start(sb)
    t.key("esc")
    assert t.wait_exit() == 0


def test_tab_ticks_with_a_box_and_enter_opens_the_ticked(sb):
    t = start(sb)
    assert "[ ]" in (t.line_with("alpha") or ""), t.text()
    t.key("down", "tab")
    t.wait(lambda t: "[✓]" in (t.line_with("beta") or ""), what="beta ticked")
    assert "[ ]" in (t.line_with("alpha") or ""), t.text()
    t.key("up", "enter")
    t.wait_for("beta → VS Code")
    assert "alpha → " not in t.text(), t.text()
    t.wait_exit()


def test_ctrl_x_hint_counts_the_ticked_once(sb):
    t = start(sb)
    t.key("tab")
    t.wait_for("close 1 ticked")
    t.settle()
    t.key("down", "tab")
    t.wait_for("close 2 ticked")
    t.wait_for("open 2 ticked")
    assert t.text().count("ticked") == 2, t.text()   # the hint doesn't pile up
    t.key("esc")
    t.wait_exit()


def test_down_right_after_tab_is_kept(sb):
    t = start(sb)
    t.key("tab", "down")                         # quicker than the reload: the cursor still moves on
    t.wait(lambda t: "[✓]" in (t.line_with("alpha") or ""), what="alpha ticked")
    t.settle()
    assert "beta" in t.cursor_line(), t.text()
    t.key("esc")
    t.wait_exit()
