"""kx's context list: the shown / hidden tabs (tab ticks, ctrl-x hides or shows again) and
ctrl-l, which changes who a context signs in as with ←→ in its cell. The list stays open."""
import subprocess
import time

from term import Term
from bluetools_worlds import KX, aws, kube


def start(sb):
    kube(sb)
    t = Term([KX], sb.env)
    t.wait_for("context>")
    t.wait_for("data-prod")
    t.settle()
    return t


def hidden(sb):
    return (sb.read("~/.config/kx/hidden") or "").split()


def test_ctrl_x_hides_the_row_and_the_hidden_tab_brings_it_back(sb):
    t = start(sb)
    t.key("ctrl-x")
    t.wait_for("✓ Hid ")
    assert t.alive(), "the list should stay open"
    gone = hidden(sb)
    assert len(gone) == 1, gone
    t.wait_for("shown 1")
    t.settle()
    t.key("right")
    t.wait_for("ctrl-x unhide")
    t.wait_for(gone[0])
    t.settle()                                   # the hidden tab's rows are in
    t.key("ctrl-x")
    t.wait_for("shows again")
    assert hidden(sb) == []
    t.key("esc")
    t.wait_exit()


def test_tab_ticks_and_ctrl_x_hides_the_ticked(sb):
    t = start(sb)
    t.key("tab")
    t.wait_for("[✓]")
    t.wait_for("hide 1 ticked")
    t.key("down", "tab")
    t.wait_for("hide 2 ticked")
    t.key("ctrl-x")
    t.wait_for("Hid 2 contexts")
    assert sorted(hidden(sb)) == ["data-prod", "shop-dev"]
    t.wait_gone("[✓]")                           # the ticks go once they're used
    t.key("esc")
    t.wait_exit()


def test_kx_ls_still_lists_hidden_ones(sb):
    kube(sb)
    sb.write("~/.config/kx/hidden", "data-prod\n")
    out = subprocess.run([KX, "ls"], env=sb.env, capture_output=True, text=True).stdout
    assert "data-prod" in out and "hidden" in out


def eks_world(sb):
    """apps-dev, an EKS cluster in account 111111111111, signs in as shop-prod (another account's)."""
    aws(sb)
    sb.write("~/.kube/config", """
        apiVersion: v1
        kind: Config
        clusters:
        - cluster: {server: "https://127.0.0.1:1"}
          name: arn:aws:eks:us-east-1:111111111111:cluster/apps-dev-eks
        contexts:
        - context: {cluster: "arn:aws:eks:us-east-1:111111111111:cluster/apps-dev-eks", user: u1}
          name: apps-dev
        current-context: apps-dev
        users:
        - name: u1
          user:
            exec:
              apiVersion: client.authentication.k8s.io/v1beta1
              command: aws
              args: [eks, get-token, --cluster-name, apps-dev-eks, --region, us-east-1]
              env: [{name: AWS_PROFILE, value: shop-prod}]
        """)
    sb.env.update(KUBECONFIG=sb.path("~/.kube/config"), KX_BASE_KUBECONFIG=sb.path("~/.kube/config"),
                  KX_SHELL_FILE=sb.path("~/kx-shell.yaml"), KX_EVAL_FILE=sb.path("~/kx.eval"))


def test_ctrl_l_changes_the_sign_in_with_the_arrows(sb):
    eks_world(sb)
    t = Term([KX], sb.env)
    t.wait_for("apps-dev")
    t.settle()
    t.key("ctrl-l")
    t.wait_for("Who should apps-dev sign in as?")
    t.wait_for("1 profile in")                    # only the cluster's account: shop-dev
    t.key("right")
    t.wait_for("‹ shop-dev ›")
    t.key("enter")
    t.wait_for("apps-dev signs in as shop-dev")
    assert t.alive(), "the list should stay open"
    assert "value: shop-dev" in sb.read("~/.kube/config")
    t.key("esc")
    t.wait_exit()


def test_ctrl_l_ctrl_a_offers_every_profile_and_esc_changes_nothing(sb):
    eks_world(sb)
    t = Term([KX], sb.env)
    t.wait_for("apps-dev")
    t.settle()
    t.key("ctrl-l")
    t.wait_for("1 profile in")
    t.key("ctrl-a")
    t.wait_for("every profile (2)")
    t.key("right")
    t.settle()
    t.key("esc")
    t.wait_for("context>")
    assert "value: shop-prod" in sb.read("~/.kube/config")
    t.key("esc")
    t.wait_exit()


def test_kx_ns_ctrl_x_hides_a_namespace(sb):
    kube(sb)
    sb.write(sb.fix + "/kubectl-get-namespaces", "default\nkube-system\nweb\n")
    t = Term([KX, "ns"], sb.env)
    t.wait_for("namespace>")
    t.wait_for("kube-system")
    t.settle()
    t.key("tab")                                 # the first row: default
    t.wait_for("hide 1 ticked")
    t.settle()
    t.key("down", "tab")
    t.wait_for("hide 2 ticked")
    t.settle()
    t.key("ctrl-x")
    t.wait_for("Hid 2 namespaces on shop-dev")
    assert sorted((sb.read("~/.config/kx/hidden-ns") or "").splitlines()) == ["shop-dev default", "shop-dev kube-system"]
    assert t.alive(), "the list should stay open"
    t.settle()
    t.key("right")
    t.wait_for("ctrl-x unhide")
    t.wait_for("kube-system")
    t.key("esc")
    t.wait_exit()


def test_kx_ns_ticks_stay_drawn_after_ctrl_d(sb):
    kube(sb)
    sb.write(sb.fix + "/kubectl-get-namespaces", "default\nkube-system\nweb\n")
    t = Term([KX, "ns"], sb.env)
    t.wait_for("namespace>")
    t.wait_for("kube-system")
    t.settle()
    t.key("tab")                                 # default, ticked
    t.wait_for("hide 1 ticked")
    t.settle()
    t.key("down", "ctrl-d")                      # the list is drawn again: the tick still shows
    t.wait_for("Default namespace")
    t.settle()
    assert "[✓]   default" in t.text(), t.text()
    t.key("esc")
    t.wait_exit()


def test_down_right_after_tab_is_kept(sb):
    t = start(sb)
    first = t.cursor_line()
    t.key("tab")
    time.sleep(0.15)
    t.key("up")                                  # while the tick is still working: the cursor still moves
    t.wait_for("hide 1 ticked")
    t.settle()
    assert t.cursor_line() != first, t.text()
    t.key("esc")
    t.wait_exit()


# ------------------------------------------------------------- shift-tab
def four(sb):
    """data-prod, shop-dev (current), shop-qa, shop-stage."""
    kube(sb)
    cfg = sb.read("~/.kube/config").replace("current-context: shop-dev", """- context: {cluster: c1, user: u2}
  name: shop-qa
- context: {cluster: c1, user: u2}
  name: shop-stage
current-context: shop-dev""")
    sb.write("~/.kube/config", cfg)
    t = Term([KX], sb.env)
    t.wait_for("shop-stage")
    t.settle()
    return t


def test_shift_tab_ticks_from_the_closest_ticked_row(sb):
    t = four(sb)
    t.key("up", "tab")                           # the top row
    t.wait_for("hide 1 ticked")
    t.settle()                                   # tab's redraw done: no down is lost
    t.key("down", "down", "down")
    t.wait(lambda t: "shop-stage" in (t.cursor_line() or ""), what="the cursor on the bottom row")
    t.key("shift-tab")                           # the bottom row: every row from the tick down
    t.wait_for("hide 4 ticked")
    t.wait(lambda t: t.text().count("[✓]") == 4, what="4 boxes ticked")
    t.key("esc")
    t.wait_exit()


def test_shift_tab_ticks_only_rows_the_filter_shows(sb):
    t = four(sb)
    t.key(*"shop-dev | shop-stage")              # those two (ui_fzf matches exactly), not shop-qa between
    t.wait(lambda t: "shop-qa" not in t.text() and "data-prod" not in t.text(), what="the filter")
    t.settle()
    t.key("tab")
    t.wait_for("hide 1 ticked")
    t.key("down")
    t.settle()
    t.key("shift-tab")
    t.wait_for("hide 2 ticked")
    t.key("ctrl-x")
    t.wait_for("Hid 2 contexts")
    assert sorted(hidden(sb)) == ["shop-dev", "shop-stage"], hidden(sb)
    t.key("esc")
    t.wait_exit()


def test_ctrl_a_ticks_every_row_then_none_and_the_rows_stay(sb):
    t = start(sb)
    t.key("ctrl-a")
    t.wait_for("hide 2 ticked")
    t.settle()
    t.key("ctrl-a")
    t.wait_gone("[✓]")
    t.settle()
    assert "shop-dev" in t.text() and "data-prod" in t.text(), t.text()
    t.key("esc")
    t.wait_exit()
