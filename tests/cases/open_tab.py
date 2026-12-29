"""lib/open-tab.py: the browser window the tab landed in is focused; without Window Calls it only opens."""
import subprocess

from bluetools_worlds import OKCLI

GDBUS = r'''
case "$*" in
  *List*) t=Old; grep -q xdg-open "$TK_CALLS" 2>/dev/null && t="Sign in"
    printf "('[{\"id\":1,\"wm_class\":\"helium\",\"title\":\"Mail\"},{\"id\":2,\"wm_class\":\"helium\",\"title\":\"%s\"},{\"id\":3,\"wm_class\":\"kitty\",\"title\":\"%s\"}]',)\n" "$t" "$t" ;;
esac'''


def opened(sb):
    p = subprocess.run([OKCLI.replace("/bin/okcli", "/lib/open-tab.py"), "https://x.okta.com/activate"], env=sb.env,
                       cwd=sb.home, capture_output=True, text=True, timeout=20)
    assert p.returncode == 0, p.stderr
    return [c for c in sb.calls("gdbus") if "Activate" in c]


def test_the_window_with_the_new_tab_is_focused(sb):
    sb.fake("xdg-settings", "echo helium.desktop")
    sb.fake("gdbus", GDBUS)
    acts = opened(sb)
    assert len(acts) == 1 and acts[0].endswith("Activate 2"), acts


def test_without_window_calls_it_just_opens(sb):
    sb.fake("xdg-settings", "echo helium.desktop")
    assert opened(sb) == []
