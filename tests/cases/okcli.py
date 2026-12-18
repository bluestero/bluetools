"""okcli's picker: questions open in the list (CLAUDE.md, tasks/03)."""
from term import Term
from bluetools_worlds import OKCLI, aws


def start(sb):
    aws(sb)
    t = Term([OKCLI], sb.env)
    t.wait_for("profile>")
    t.wait_for("shop-prod")
    return t


def test_enter_on_expired_asks_in_the_list_then_yes_refreshes(sb):
    t = start(sb)
    t.key("enter")
    t.wait_for("Refresh now?")
    assert "shop-prod" in t.text(), "the list should stay visible under the question"
    t.key("y")
    assert t.wait_exit() == 0
    assert any("--profile shop-dev" in c for c in sb.calls("okta-aws-cli")), sb.calls()
    assert "export AWS_PROFILE=shop-dev" in (sb.read("~/okcli.eval") or "")


def test_enter_on_expired_then_no_switches_without_refresh(sb):
    t = start(sb)
    t.key("enter")
    t.wait_for("Refresh now?")
    t.key("n")
    assert t.wait_exit() == 0
    assert sb.calls("okta-aws-cli") == []
    assert "export AWS_PROFILE=shop-dev" in (sb.read("~/okcli.eval") or "")


def test_esc_on_the_question_is_no(sb):
    t = start(sb)
    t.key("enter")
    t.wait_for("Refresh now?")
    t.key("esc")
    assert t.wait_exit() == 0
    assert sb.calls("okta-aws-cli") == []
    assert "export AWS_PROFILE=shop-dev" in (sb.read("~/okcli.eval") or "")


def test_esc_on_the_list_does_nothing(sb):
    t = start(sb)
    t.key("esc")
    assert t.wait_exit() == 0
    assert not sb.read("~/okcli.eval")


def test_prod_default_no_keeps_it(sb):
    t = start(sb)
    t.key("down", "ctrl-d")
    t.wait_for("PROD profile")
    assert "shop-dev" in t.text(), "the list should stay visible under the question"
    t.key("n")
    t.wait_for("Default unchanged")
    assert t.alive(), "the list stays open after the answer"
    assert sb.read("~/.config/okcli/default") is None
    t.key("esc")
    assert t.wait_exit() == 0


def test_prod_default_yes_sets_it_and_the_list_stays(sb):
    t = start(sb)
    t.key("down", "ctrl-d")
    t.wait_for("PROD profile")
    t.key("y")
    t.wait_for("Default is now shop-prod")
    t.wait(lambda t: "◆" in (t.line_with("shop-prod ") or ""), what="the default mark to move in the list")
    assert (sb.read("~/.config/okcli/default") or "").strip() == "shop-prod"
    t.key("esc")
    assert t.wait_exit() == 0
    assert not sb.read("~/okcli.eval"), "making a default doesn't switch this terminal"


def test_ctrl_d_on_nonprod_sets_it_without_asking(sb):
    t = start(sb)
    t.key("ctrl-d")
    t.wait_for("Default is now shop-dev")
    assert (sb.read("~/.config/okcli/default") or "").strip() == "shop-dev"
    assert t.alive()


def test_ctrl_x_hides_and_the_hidden_tab_shows_it_again(sb):
    t = start(sb)
    t.key("ctrl-x")
    t.wait_for("hid shop-dev")
    t.wait(lambda t: t.line_with("111111111111") is None, what="shop-dev to leave the shown tab")
    assert "hidden (1)" in t.text()
    assert (sb.read("~/.config/okcli/hidden") or "").split() == ["shop-dev"]
    t.key("right")
    t.wait_for("ctrl-x unhide")
    t.wait(lambda t: t.line_with("111111111111") and not t.line_with("222222222222"), what="the hidden tab's rows")
    t.key("ctrl-x")
    t.wait_for("showing shop-dev again")
    assert (sb.read("~/.config/okcli/hidden") or "").split() == []
    t.wait(lambda t: t.line_with("111111111111") is None, what="shop-dev to leave the hidden tab")
    assert "shown (2)" in t.text()


def test_tab_ticks_and_ctrl_x_hides_the_ticked(sb):
    t = start(sb)
    t.key("tab")
    t.wait_for("[✓]")
    t.wait_for("ctrl-x hide selected (1)")
    t.settle()                                   # the ticked row is drawn before ↓ moves on
    t.key("down", "tab")
    t.wait_for("ctrl-x hide selected (2)")
    t.settle()
    t.key("ctrl-x")
    t.wait_for("hid 2 profiles")
    assert sorted((sb.read("~/.config/okcli/hidden") or "").split()) == ["shop-dev", "shop-prod"]
    t.wait_for("shown (0)")


def test_hidden_profiles_still_switch_and_list(sb):
    aws(sb)
    sb.write("~/.config/okcli/hidden", "shop-prod\n")
    from term import Term
    from bluetools_worlds import OKCLI
    t = Term([OKCLI, "ls"], sb.env)
    t.wait_exit()
    assert "hidden" in t.line_with("shop-prod")


def test_sync_list_ticks_with_boxes_and_saves_the_ticked(sb):
    """okcli sync: [ ] / [✓] in every row (all ticked at the start); tab unticks one."""
    aws(sb)
    sb.write("~/fetched", """
        [shop-Okta-IdP-Admin]
        aws_access_key_id = a
        x_security_token_expires = 2099-01-01T00:00:00Z

        [shop-Okta-IdP-ReadOnly]
        aws_access_key_id = b
        x_security_token_expires = 2099-01-01T00:00:00Z
        """)
    sb.write("~/.config/okcli/sources",
             "shop-Okta-IdP-Admin\tarn:aws:iam::111111111111:role/Admin\n"
             "shop-Okta-IdP-ReadOnly\tarn:aws:iam::111111111111:role/ReadOnly\n")
    sb.env.update(OKCLI_TEST_FETCH=sb.path("~/fetched"))
    from term import Term
    t = Term([OKCLI, "sync"], sb.env)
    t.wait_for("roles found")
    t.wait(lambda t: t.text().count("[✓]") == 2, what="both rows ticked")
    t.key("tab")
    t.wait(lambda t: t.text().count("[✓]") == 1 and "[ ]" in t.text(), what="one row unticked")
    t.key("ctrl-a")
    t.wait(lambda t: t.text().count("[✓]") == 2, what="ctrl-a: all again")
    t.key("ctrl-a")
    t.wait(lambda t: "[✓]" not in t.text(), what="ctrl-a: none")
    t.key("tab")
    t.wait(lambda t: t.text().count("[✓]") == 1, what="one ticked")
    unticked = t.line_with("[ ]")
    t.key("enter")
    assert t.wait_exit(timeout=15) == 0
    yaml = sb.read("~/.okta/okta.yaml")
    gone = "ReadOnly" if "ReadOnly" in unticked else "Admin"
    kept = "Admin" if gone == "ReadOnly" else "ReadOnly"
    assert f"role/{kept}" in yaml and f"role/{gone}" not in yaml, yaml
