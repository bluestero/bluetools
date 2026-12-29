#!/usr/bin/env -S python3 -I
"""open-tab.py URL: opens URL in the default browser and brings the window its tab landed in to
the front. GNOME doesn't let a program started in the background take the focus: it only says
"<browser> is ready". Window Calls (the GNOME extension) can, so: open, wait for the browser
window that is new or whose title changed, focus it. Without Window Calls it just opens."""
import ast, json, shutil, subprocess, sys, time

WC = ["gdbus", "call", "--session", "--dest", "org.gnome.Shell",
      "--object-path", "/org/gnome/Shell/Extensions/Windows", "--method", "org.gnome.Shell.Extensions.Windows."]


def out(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def windows(browser):
    """{id: title} of the browser's windows; None when Window Calls doesn't answer."""
    try:
        wins = json.loads(ast.literal_eval(out(*WC[:-1], WC[-1] + "List"))[0])
    except (ValueError, SyntaxError, IndexError):
        return None
    found = {}
    for w in wins:
        cls = (w.get("wm_class") or "").lower()
        if cls and (cls in browser or browser in cls):   # firefox is firefox_firefox.desktop as a snap
            found[w["id"]] = w.get("title")
    return found


url = sys.argv[1]
opener = shutil.which("xdg-open") or shutil.which("open")
if not opener:
    sys.exit(1)
browser = out("xdg-settings", "get", "default-web-browser").removesuffix(".desktop").lower()
before = windows(browser) if browser else None
subprocess.Popen([opener, url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                 start_new_session=True)
if before is None:
    sys.exit(0)
start = time.monotonic()
while (waited := time.monotonic() - start) < 8:   # a browser that wasn't running takes a while
    time.sleep(0.1)
    now = windows(browser) or {}
    hit = [i for i, title in now.items() if i not in before or before[i] != title]
    if not hit and len(now) == 1 and waited > 1.5:   # one window, same title: it can only be there
        hit = list(now)
    if hit:
        out(*WC[:-1], WC[-1] + "Activate", str(hit[0]))
        break
