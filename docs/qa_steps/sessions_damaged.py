"""Browser steps for the message after a damaged sessions.json (issue #76).

    python3 docs/qa_server.py start "" && python3 docs/qa_browser.py sessions_damaged

Each step damages the file, restarts the test copy and signs in again."""
import subprocess
import sys
from pathlib import Path

from qa_browser import *

FILE = DATA / "sessions.json"
TITLE = "You were signed out"
TEXTS = ["The file that remembers who is signed in was damaged, so you had to sign in again.",
         "Your password and server settings were not changed."]
LOOK = ("width", "backgroundColor", "borderTopColor", "borderTopWidth", "borderRadius", "paddingTop", "paddingLeft")


def damage(content: bytes) -> None:
    """Restart the app with this content in sessions.json."""
    server = [sys.executable, str(Path(qa_server.__file__))]
    subprocess.run([*server, "stop"], check=True, capture_output=True)
    FILE.write_bytes(content)
    subprocess.run([*server, "start"], check=True, capture_output=True)


def sign_in(b) -> None:
    b.page.goto(URL + "/")
    b.t("the page asks for the login", True, b.page.url.endswith("/login"))
    b.page.fill("#username", qa_server.USER)
    b.page.fill("#password", PASSWORD)
    b.page.click("button[type=submit]")
    b.page.locator("#nav").wait_for()
    b.tab = "dashboard"


def look(b) -> list:
    """The style of the open dialog, its heading, its row of buttons and its main button."""
    d = b.dialog()
    return [*(b.style(d, x) for x in LOOK),
            *(b.style(d.locator("h2"), x) for x in ("color", "fontSize", "textTransform")),
            *(b.style(d.locator(".dialog-actions"), x) for x in ("justifyContent", "marginTop")),
            *(b.style(d.locator("button.primary"), x) for x in ("color", "borderRadius", "height"))]


@step("W1", "The whole file is damaged")
def w1(b):
    damage(b"\xff\xfe{}")
    sign_in(b)
    b.dialog().wait_for()
    b.t("heading", TITLE, b.title())
    b.t("texts", TEXTS, b.dialog().locator("p").all_text_contents())
    b.t("focus", "Close", b.focus())
    b.t("the address has no marker", URL + "/", b.page.url.split("#")[0])
    b.shot("desktop")
    mine = look(b)
    b.choose("Close")
    b.page.reload()
    b.page.locator("#nav").wait_for()
    b.t("not again after a reload", 0, b.dialog().count())
    b.open("presets")
    b.button("Import Preset").click()
    b.t("the same look as the preset import", look(b), mine)


@step("W2", "On a phone, closed with Escape")
def w2(b):
    b.size(320, 640)
    damage(b"{")
    sign_in(b)
    b.dialog().wait_for()
    b.shot("phone")
    button = b.dialog().locator("button").bounding_box()
    b.ok("button at least 44 px high", button["height"] >= 44, button["height"])
    b.ok("button full width", button["width"] >= b.dialog().bounding_box()["width"] - 60, button["width"])
    b.ok("nothing scrolls sideways", max(b.sideways()) <= 0, b.sideways())
    b.page.keyboard.press("Escape")
    b.dialog().wait_for(state="detached")


@step("W3", "One damaged entry signs out only that browser")
def w3(b):
    token = next(c["value"] for c in b.context.cookies() if c["name"] == "acc_session")
    other = b.context.browser.new_context()
    page = other.new_page()
    page.goto(URL + "/login")
    page.fill("#username", qa_server.USER)
    page.fill("#password", PASSWORD)
    page.click("button[type=submit]")
    page.locator("#nav").wait_for()
    b.t("a browser that was not signed in gets no message", 0, page.locator("dialog[open]").count())
    sessions = json.loads(FILE.read_text())
    sessions[token] = {"user": qa_server.USER, "expires": "soon"}
    damage(json.dumps(sessions).encode())
    page.goto(URL + "/")
    page.locator("#nav").wait_for()
    b.t("the other browser is still signed in, without a message", ["/", 0], [page.evaluate("location.pathname"), page.locator("dialog[open]").count()])
    other.close()
    sign_in(b)
    b.dialog().wait_for()
    b.t("this one is told", TITLE, b.title())
