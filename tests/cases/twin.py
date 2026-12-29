"""twin: ctrl-x stops the exit node and the list stays open, the result in its footer."""
import os
import subprocess

from term import Term
from bluetools_worlds import LAYER

TWIN = os.path.join(LAYER, "bin/twin")

# exit-node list: GB is in use until "exit-node stop" leaves a file behind
FAKE = r'''echo "twingate $*" >>"$TK_CALLS"
st="$TK_FIX/twin-off"
case "$1 $2" in
  "exit-node list")
    if [ -e "$st" ]; then printf 'Traffic is not being routed through an exit node\nEXIT NETWORK NAME\tTIME LEFT\nGB - Manchester\t--\n'
    else printf 'Traffic is being routed through GB - Manchester\nEXIT NETWORK NAME\tTIME LEFT\nGB - Manchester\t1h\n'; fi
    printf 'US - Ohio\t--\n' ;;
  "exit-node stop") sleep 1; touch "$st" ;;
esac
exit 0'''


def test_ctrl_x_stops_and_the_list_stays(sb):
    sb.fake("twingate", FAKE)
    t = Term([TWIN], sb.env)
    t.wait_for("exit node>")
    t.wait_for("Ohio")
    t.settle()
    assert "●" in (t.line_with("Manchester") or ""), t.text()
    t.wait_for("ctrl-x stop")
    t.key("down", "ctrl-x")   # on Ohio: it stops the one in use all the same
    t.wait_for("stop GB - Manchester…")
    t.wait_for("Exit node off")
    t.wait(lambda t: "●" not in (t.line_with("Manchester") or ""), what="the ● to go")
    assert t.alive() and "Ohio" in t.text()
    assert "twingate exit-node stop" in sb.calls("twingate")
    t.wait_gone("ctrl-x stop")   # nothing to stop: no key, and it does nothing
    t.settle()
    n = len(sb.calls("twingate"))
    t.key("ctrl-x")
    t.settle()
    assert "⟳" not in t.text() and not any("stop" in c for c in sb.calls("twingate")[n:]), t.text()
    t.key("esc")
    t.wait_exit()


def test_current_says_when_there_is_none(sb):
    sb.fake("twingate", FAKE)
    run = lambda: subprocess.run([TWIN, "current"], env=sb.env, capture_output=True, text=True, timeout=20)
    p = run()
    assert (p.returncode, p.stdout, p.stderr) == (0, "GB - Manchester\n", ""), p
    open(os.path.join(sb.fix, "twin-off"), "w").close()
    p = run()
    assert p.returncode == 0 and p.stdout == "" and "No exit node in use" in p.stderr, p


def test_enter_routes_through_the_row(sb):
    sb.fake("twingate", FAKE + "\n")
    t = Term([TWIN], sb.env)
    t.wait_for("Ohio")
    t.settle()
    t.key("down", "enter")
    assert t.wait_exit() == 0
    assert "Exit node: US - Ohio" in t.text(), t.text()
    assert "twingate exit-node switch US - Ohio" in sb.calls("twingate")


def test_a_code_two_nodes_have_is_not_guessed(sb):
    sb.fake("twingate", r'''[ "$1 $2" = "exit-node list" ] || exit 0
printf 'Direct\nEXIT NETWORK NAME\tTIME LEFT\nEU - Paris\t--\nEU - Madrid\t--\nUS - Ohio\t--\n' ''')
    run = lambda w: subprocess.run([TWIN, w], env=sb.env, capture_output=True, text=True, timeout=20)
    p = run("eu")
    assert p.returncode == 1 and "! 'eu' matches EU - Paris, EU - Madrid" in p.stderr, p
    assert not any("start" in c for c in sb.calls("twingate"))
    for word, node in (("madrid", "EU - Madrid"), ("us", "US - Ohio")):
        assert run(word).returncode == 0
        assert f"twingate exit-node start {node}" in sb.calls("twingate")
