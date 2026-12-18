"""twin: ctrl-x stops the exit node and the list stays open, the result in its footer."""
import os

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
  "exit-node stop") touch "$st" ;;
esac
exit 0'''


def test_ctrl_x_stops_and_the_list_stays(sb):
    sb.fake("twingate", FAKE)
    t = Term([TWIN], sb.env)
    t.wait_for("exit node>")
    t.wait_for("Ohio")
    t.settle()
    assert "●" in (t.line_with("Manchester") or ""), t.text()
    t.key("ctrl-x")
    t.wait_for("Exit node off")
    t.wait(lambda t: "●" not in (t.line_with("Manchester") or ""), what="the ● to go")
    assert t.alive() and "Ohio" in t.text()
    assert "twingate exit-node stop" in sb.calls("twingate")
    t.key("esc")
    t.wait_exit()
