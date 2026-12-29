"""kx: the context picker, kx sync's checklist and a resource list (kx pods), all on a
scratch kubeconfig and a fake kubectl / aws (tests/lib/fixture.py). Questions open in the list."""
import re

from term import Term
from bluetools_worlds import KX, current_context, kube


def start(sb):
    kube(sb)
    t = Term([KX], sb.env)
    t.wait_for("context>")
    t.wait_for("data-prod")
    return t


# ------------------------------------------------------------- the picker
def test_enter_on_expired_login_asks_then_no_switches(sb):
    t = start(sb)
    t.key("enter")
    t.wait_for("Refresh now?")
    assert "data-prod" in t.text(), "the list should stay visible under the question"
    t.key("n")
    assert t.wait_exit() == 0
    assert sb.calls("okta-aws-cli") == []
    assert "shop-dev" in (sb.read("~/kx-shell.yaml") or ""), "this shell's overlay should point at shop-dev"


def test_enter_on_expired_login_then_yes_refreshes(sb):
    t = start(sb)
    t.key("enter")
    t.wait_for("Refresh now?")
    t.key("y")
    assert t.wait_exit() == 0
    assert any("--profile shop-dev" in c for c in sb.calls("okta-aws-cli")), sb.calls()


def test_prod_default_no_keeps_the_list_open(sb):
    t = start(sb)
    t.key("down", "ctrl-d")
    t.wait_for("PROD cluster")
    t.key("n")
    t.wait_gone("PROD cluster")
    t.wait_for("context>")
    assert t.alive(), "the list should stay open after the answer"
    assert current_context(sb) == "shop-dev"
    t.key("esc")
    t.wait_exit()


def test_prod_default_yes_sets_it_and_stays(sb):
    t = start(sb)
    t.key("down", "ctrl-d")
    t.wait_for("PROD cluster")
    t.key("y")
    t.wait_gone("PROD cluster")
    t.settle()
    assert t.alive(), "the list should stay open after the answer"
    t.key("esc")
    t.wait_exit()
    assert current_context(sb) == "data-prod"


def test_sign_in_change_on_a_second_row_draws_on_that_row(sb):
    """ctrl-l on one row, then on another: ←→ draws the profile picker on the second row,
    not where the first one was (each ctrl-l lays out its own tables)."""
    kube(sb)
    cfg = sb.read("~/.kube/config")
    arn = "arn:aws:eks:us-east-1:111111111111:cluster/"   # the account comes from the cluster's ARN
    cfg = cfg.replace("name: c1\n", f"name: c1\n- cluster: {{server: \"https://127.0.0.1:1\"}}\n  name: {arn}shop-dev-eks\n"
                      f"- cluster: {{server: \"https://127.0.0.1:1\"}}\n  name: {arn}shop-qa-eks\n")
    cfg = cfg.replace("{cluster: c1, user: u1, namespace: web}", f"{{cluster: \"{arn}shop-dev-eks\", user: u1, namespace: web}}")
    cfg = cfg.replace("current-context: shop-dev", f"""- context: {{cluster: "{arn}shop-qa-eks", user: u3}}
  name: shop-qa
current-context: shop-dev""")
    cfg += """- name: u3
  user:
    exec:
      apiVersion: client.authentication.k8s.io/v1beta1
      command: aws
      args: [eks, get-token, --cluster-name, shop-qa-eks, --region, us-east-1]
      env: [{name: AWS_PROFILE, value: shop-dev}]
"""
    sb.write("~/.kube/config", cfg)
    t = Term([KX], sb.env)
    t.wait_for("shop-qa")
    t.settle()
    first = re.search(r"shop-\w+", t.cursor_line()).group(0)
    t.key("ctrl-l")
    t.wait_for("Who should")
    t.key("right")
    t.wait_for("none, uses AWS_PROFILE")
    t.key("esc")
    t.wait_gone("Who should")
    t.settle()
    t.key("down")
    t.settle()
    second = re.search(r"shop-\w+", t.cursor_line()).group(0)
    assert second != first and second in ("shop-qa", "shop-dev"), t.text()
    t.key("ctrl-l")
    t.wait_for("Who should " + second)
    t.key("right")
    t.wait_for("none, uses AWS_PROFILE")
    t.settle()
    assert "‹" in t.cursor_line() and second in t.cursor_line(), t.text()
    row = next(line for line in t.text().splitlines() if re.search(r"\[ \].*" + first + r"\b", line))
    assert "‹" not in row, "the picker shows on the row changed before:\n" + t.text()
    t.key("esc", "esc")
    t.wait_exit()


def test_moved_columns_keep_the_box_first_and_the_keys_on_the_right_context(sb):
    """alt-shift-→ moves CONTEXT off the first column: the [ ] box stays first, and tab,
    ctrl-x and enter still act on the row's context (not on the namespace now first)."""
    t = start(sb)
    t.key("alt-shift-right")
    t.wait(lambda t: re.search(r"NAMESPACE\s+CONTEXT", t.text()), what="CONTEXT moved right")
    t.settle()
    for line in t.text().splitlines():
        if "shop-dev" in line and "web" in line or "data-prod" in line and "default" in line:
            assert re.search(r"[▌▶] \[[ ✓]\] (web|default)", line), "the box should stay first:\n" + t.text()
    hid = re.search(r"shop-dev|data-prod", t.cursor_line()).group(0)   # a move puts the cursor first
    left = "data-prod" if hid == "shop-dev" else "shop-dev"
    t.key("tab")
    t.wait_for("hide 1 ticked")
    t.key("ctrl-x")
    t.wait_for("Hid " + hid)
    assert hid in (sb.read("~/.config/kx/hidden") or ""), sb.read("~/.config/kx/hidden")
    t.wait_for("hidden 1")
    t.wait(lambda t: hid not in t.cursor_line(), what="the hidden row gone")
    t.settle()
    t.key("enter")                                    # the row left
    if left == "shop-dev":
        t.wait_for("Refresh now?")
        t.key("n")
    assert t.wait_exit() == 0
    assert left in (sb.read("~/kx-shell.yaml") or ""), sb.read("~/kx-shell.yaml")


# ------------------------------------------------------------- kx sync
# shop-dev-eks is added already, shop-new-eks is new
def sync(sb, clusters="shop-dev-eks shop-new-eks"):
    kube(sb)
    sb.write(sb.fix + "/clusters-shop-dev", clusters + "\n")
    sb.write(sb.fix + "/clusters-shop-prod", "")
    t = Term([KX, "sync"], sb.env)
    t.wait_for("which AWS accounts?")
    t.settle()
    t.key("enter")
    t.wait_for("which clusters?")
    t.wait_for(clusters.split()[-1])
    t.settle()
    return t


def test_sync_unticking_an_added_cluster_asks_then_no_keeps_it(sb):
    t = sync(sb)
    t.key("tab", "enter")                       # untick shop-dev (added), apply
    t.wait_for("(unticked)?")
    assert "shop-new-eks" in t.text(), "the checklist should stay visible under the question"
    t.key("n")
    t.wait_exit()
    assert "name: shop-dev" in sb.read("~/.kube/config")
    assert not any("update-kubeconfig --name shop-dev-eks" in c for c in sb.calls("aws"))


def test_sync_unticking_then_yes_removes_it(sb):
    t = sync(sb)
    t.key("tab", "enter")
    t.wait_for("(unticked)?")
    t.key("y")
    t.wait_exit()
    assert "name: shop-dev" not in sb.read("~/.kube/config")


def test_sync_unticking_the_only_cluster_still_asks(sb):
    t = sync(sb, "shop-dev-eks")
    t.key("ctrl-a", "enter")                    # all/none: nothing ticked, apply
    t.wait_for("(unticked)?")
    t.key("y")
    t.wait_exit()
    assert "name: shop-dev" not in sb.read("~/.kube/config")


def test_sync_unticking_every_account_searches_none(sb):
    kube(sb)
    t = Term([KX, "sync"], sb.env)
    t.wait_for("which AWS accounts?")
    t.settle()
    t.key("ctrl-a", "enter")
    t.wait_exit()
    assert "No accounts ticked" in t.flat()
    assert not any("list-clusters" in c for c in sb.calls("aws")), sb.calls("aws")


# ------------------------------------------------------------- kx pods
def pods(sb):
    kube(sb)
    sb.write(sb.fix + "/kubectl-get-pods", """
        NAME              READY   STATUS    RESTARTS   AGE
        web-7d4b9c-abcde  1/1     Running   0          5m
        web-7d4b9c-fghij  1/1     Running   0          5m
        """)
    t = Term([KX, "pods", "-n", "web"], sb.env)
    t.wait_for("web-7d4b9c-abcde")
    t.settle()
    return t


def test_pods_restart_asks_then_no_does_nothing(sb):
    t = pods(sb)
    t.key("ctrl-r")
    t.wait_for("A fresh pod replaces it")
    assert "web-7d4b9c-fghij" in t.text(), "the list should stay visible under the question"
    t.key("n")
    t.wait_gone("A fresh pod replaces it")
    t.settle()
    assert t.alive()
    assert not any(" delete " in c for c in sb.calls("kubectl"))
    t.key("esc")
    t.wait_exit()


def test_pods_restart_yes_deletes_the_pod(sb):
    t = pods(sb)
    t.key("ctrl-r")
    t.wait_for("A fresh pod replaces it")
    t.key("y")
    t.wait_for("is being replaced")
    assert t.alive(), "the list should stay open"
    t.pause(0.05)              # 50 ms on: fzf --track ignores keys while it reloads, which used to
    t.key("x", gap=0.5)        # take a whole kubectl call (> 0.15 s even with the fake one)
    assert "pods> x" in t.flat(), "the key pressed after the result was lost"
    t.key("bs")
    assert any(c.startswith("kubectl delete pod web-7d4b9c-abcde") for c in sb.calls("kubectl")), sb.calls("kubectl")
    t.key("esc")
    t.wait_exit()


def test_pods_forward_wrong_port_asks_again_with_the_reason(sb):
    t = pods(sb)
    t.key("ctrl-f")
    t.wait_for("port:")
    t.wait_for("Forward")
    t.key("ctrl-u", "abc", "enter")
    t.wait_for("isn't a port")
    assert "abc" in (t.line_with("port:") or ""), "the typed text should be kept to fix"
    t.key("esc")
    t.wait_gone("isn't a port")
    t.settle()
    assert t.alive(), "esc on the question goes back to the list"
    assert not any("port-forward" in c for c in sb.calls("kubectl"))
    t.key("esc")
    t.wait_exit()


# ------------------------------------------------------- kx pods: hidden tab
APPS = "~/.cache/kx/pod-apps/shop-dev"


def owners_in(sb, t):
    """The owners come from a background job after the list is open."""
    t.wait(lambda t: sb.read(APPS), what="the pods' owners")


def pods_two_apps(sb):
    kube(sb)
    sb.write(sb.fix + "/kubectl-get-pods", """
        NAME              READY   STATUS    RESTARTS   AGE
        api-5f6c7d-xyzwq  1/1     Running   0          5m
        web-7d4b9c-abcde  1/1     Running   0          5m
        web-7d4b9c-fghij  1/1     Running   0          5m
        """)
    sb.write(sb.fix + "/kubectl-pod-owners", """
        web  api-5f6c7d-xyzwq  ReplicaSet  api-5f6c7d  5f6c7d  <none>
        web  web-7d4b9c-abcde  ReplicaSet  web-7d4b9c  7d4b9c  <none>
        web  web-7d4b9c-fghij  ReplicaSet  web-7d4b9c  7d4b9c  <none>
        """)
    t = Term([KX, "pods", "-n", "web"], sb.env)
    t.wait_for("web-7d4b9c-abcde")
    owners_in(sb, t)
    t.settle()
    return t


def test_pods_shift_tab_ticks_from_the_closest_ticked_row(sb):
    t = pods_two_apps(sb)
    t.key("tab")                                      # the top row
    t.wait_for("hide 1 ticked")
    t.settle()                                        # tab's reload done: no down is lost
    t.key("down", "down")
    t.wait(lambda t: "fghij" in (t.cursor_line() or ""), what="the cursor on the bottom row")
    t.key("shift-tab")                                # the bottom row: all three
    t.wait_for("hide 3 ticked")
    t.wait(lambda t: t.text().count("[✓]") == 3, what="3 boxes ticked")
    t.key("esc")
    t.wait_exit()


def test_pods_moved_columns_keep_the_box_first(sb):
    """The pods list's boxes are a column with no title: alt-shift-→ on NAME moves NAME past
    READY, never the boxes (the moves count titled columns only)."""
    t = pods_two_apps(sb)
    t.key("alt-shift-right")
    t.wait(lambda t: re.search(r"READY\s+NAME", t.text()), what="NAME moved right")
    t.settle()
    row = t.line_with("api-5f6c7d-xyzwq")
    assert re.search(r"[▌▶] \[ \]\s+1/1\s+api-5f6c7d-xyzwq", row), "the box should stay first:\n" + t.text()
    t.key("esc")
    t.wait_exit()


def test_pods_tick_then_ctrl_x_hides_the_app_and_stays_open(sb):
    t = pods_two_apps(sb)
    assert "[ ]" in (t.line_with("api-5f6c7d-xyzwq") or ""), "every row starts with a box"
    t.key("down")
    t.key("tab")
    t.wait_for("[✓]")
    t.wait_for("hide 1 ticked")
    t.key("ctrl-x")
    t.wait_for("Hid web")
    t.wait_gone("web-7d4b9c-fghij")
    t.settle()                 # fzf --track drops keys while it reloads
    assert t.alive(), "the list should stay open"
    assert "api-5f6c7d-xyzwq" in t.text()
    assert "hidden 2" in t.flat(), t.text()
    assert (sb.read("~/.config/kx/hidden-pods") or "").split() == ["shop-dev", "web", "web"]
    t.key("right")
    t.wait_for("web-7d4b9c-fghij")
    t.settle()
    assert "api-5f6c7d-xyzwq" not in t.text(), "the hidden tab shows only hidden pods"
    t.key("ctrl-x")
    t.wait_for("Showing web again")
    t.wait_for("nothing hidden here")
    t.settle()
    title = t.line_with("READY")
    assert title.index("NAME") < 25, "the message shouldn't push the columns right:\n" + t.text()
    assert (sb.read("~/.config/kx/hidden-pods") or "").strip() == ""
    t.key("esc")
    t.wait_exit()


def test_pods_hide_by_owner_not_by_name(sb):
    """What a pod belongs to is its owner: every pod here has a name a guess gets wrong."""
    kube(sb)
    owners = [   # pod, owner's kind and name, its hash labels, the app
        ("node-exporter-x7k2p", "DaemonSet", "node-exporter", "<none>", "<none>", "node-exporter"),
        ("node-problems-x7k2p", "DaemonSet", "node-problems", "<none>", "<none>", "node-problems"),
        ("long-gateway-0ad2a72c-6c9c97r9mc", "ReplicaSet", "long-gateway-0ad2a72c-6c9c9fd5b", "6c9c9fd5b", "<none>", "long-gateway-0ad2a72c"),
        ("shop-6d5f8c-abcde", "ReplicaSet", "shop-6d5f8c", "<none>", "6d5f8c", "shop"),
        ("report-28912345-abcde", "Job", "report-28912345", "<none>", "<none>", "report"),
        ("db-0", "StatefulSet", "db", "<none>", "<none>", "db"),
        ("etcd-node-one", "Node", "node-one", "<none>", "<none>", "etcd"),
        ("kafka-bridge-proxy", "<none>", "<none>", "<none>", "<none>", "kafka-bridge-proxy"),
    ]
    sb.write(sb.fix + "/kubectl-get-pods", "%-40sREADY   STATUS    RESTARTS   AGE\n" % "NAME" +
             "".join("%-40s1/1     Running   0          5m\n" % o[0] for o in owners))
    sb.write(sb.fix + "/kubectl-pod-owners", "".join("web  " + "  ".join(o[:5]) + "\n" for o in owners))
    sb.write("~/.config/kx/hidden-pods", "shop-dev web node-exporter\n")
    t = Term([KX, "pods", "-n", "web"], sb.env)
    t.wait_for("kafka-bridge-proxy")
    owners_in(sb, t)
    t.wait_gone("node-exporter")
    t.settle()
    assert "node-problems" in t.text(), t.text()
    for i in range(len(owners) - 1):
        t.key("tab")
        t.wait_for("hide %d ticked" % (i + 1))
        t.settle()
        t.key("down")
    t.key("ctrl-x")
    t.wait_for("hidden 8")
    assert sorted(sb.read("~/.config/kx/hidden-pods").split("\n")[:-1]) == sorted("shop-dev web " + o[5] for o in owners)
    t.key("esc")
    t.wait_exit()


def owner_calls(sb):
    return [c for c in sb.calls("kubectl") if "custom-columns" in c]


def test_pods_owners_are_kept_until_a_new_pod_or_kx_clear(sb):
    import subprocess
    t = pods_two_apps(sb)
    t.key("esc")
    t.wait_exit()
    assert len(owner_calls(sb)) == 1, owner_calls(sb)
    sb.write("~/.config/kx/hidden-pods", "shop-dev web web\n")

    t = Term([KX, "pods", "-n", "web"], sb.env)       # every pod known: hidden from the start
    t.wait_for("api-5f6c7d-xyzwq")
    assert "web-7d4b9c" not in t.text(), t.text()
    t.settle()
    t.key("esc")
    t.wait_exit()
    assert len(owner_calls(sb)) == 1, "known pods need no lookup"

    for f, row in (("/kubectl-get-pods", "web-7d4b9c-newer  1/1     Running   0          5s\n"),
                   ("/kubectl-pod-owners", "web  web-7d4b9c-newer  ReplicaSet  web-7d4b9c  7d4b9c  <none>\n")):
        with open(sb.fix + f, "a") as out:
            out.write(row)
    t = Term([KX, "pods", "-n", "web"], sb.env)       # a new pod of a hidden app goes once it's known
    t.wait_for("api-5f6c7d-xyzwq")
    t.wait(lambda t: "web-7d4b9c-newer" in (sb.read(APPS) or ""), what="the new pod's owner")
    t.wait_gone("web-7d4b9c-newer")
    t.wait_for("hidden 3")
    t.key("esc")
    t.wait_exit()
    assert len(owner_calls(sb)) == 2, owner_calls(sb)

    out = subprocess.run([KX, "clear"], env=sb.env, capture_output=True, text=True)
    assert out.returncode == 0 and "Cleared" in out.stdout + out.stderr, out
    assert not sb.read(APPS)
    assert "shop-dev web web" in sb.read("~/.config/kx/hidden-pods")


def test_pods_hide_says_so_while_the_owner_is_unknown(sb):
    t = pods(sb)                                 # no owners in this world
    t.key("ctrl-x")
    t.wait_for("Still finding out which app")
    assert not sb.read("~/.config/kx/hidden-pods")
    t.key("esc")
    t.wait_exit()


def test_pods_hidden_namespace_left_out_of_every_namespace(sb):
    kube(sb)
    sb.write(sb.fix + "/kubectl-get-pods", """
        NAMESPACE     NAME              READY   STATUS    RESTARTS   AGE
        kube-system   coredns-5d78-qwert  1/1   Running   0          5m
        web           web-7d4b9c-abcde  1/1     Running   0          5m
        """)
    sb.write("~/.config/kx/hidden-ns", "shop-dev kube-system\n")
    t = Term([KX, "pods", "-A"], sb.env)
    t.wait_for("web-7d4b9c-abcde")
    t.settle()
    assert "coredns" not in t.text(), t.text()
    assert "1 hidden" in t.flat(), t.text()
    t.key("esc")
    t.wait_exit()


# ------------------------------------------------------------- kx forwards
def test_forwards_ctrl_x_stops_one_and_stays_open(sb):
    import subprocess
    kube(sb)
    # a process that shows as "kubectl port-forward ..." (perl renames itself)
    p = subprocess.Popen(["perl", "-e", '$0 = "kubectl port-forward -n web pod/web-7d4b9c-abcde 18080:80"; sleep 60'])
    import time
    for _ in range(50):
        if open("/proc/%d/cmdline" % p.pid, "rb").read().startswith(b"kubectl "):
            break
        time.sleep(0.05)
    try:
        t = Term([KX, "forwards"], sb.env)
        t.wait_for("localhost:18080")
        t.settle()
        assert "web-7d4b9c-abcde port 80" in t.text()
        t.key("ctrl-x")
        t.wait_for("Stopped localhost:18080")
        t.wait_gone("web-7d4b9c-abcde port 80")
        assert t.alive(), "the list should stay open"
        assert p.wait(timeout=3) is not None
        t.key("esc")
        t.wait_exit()
    finally:
        p.kill()
