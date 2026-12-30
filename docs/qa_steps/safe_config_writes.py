"""Browser steps of docs/safe-config-writes-test-plan.md, section 5. Run them with docs/qa_browser.py."""
from qa_browser import *

YES, NO = "Yes, Apply and Restart", "No, Apply Only"
REFUSED = ["Preset not applied", "The app has no permission to write bop.json. No changes were made. The server was not restarted.",
           "Check the permissions of the file and its folder, then apply the preset again. Your unsaved changes in Race Weekend, Assists are still there."]
# The button with the focus, and the preset if it is on a card.
FOCUS = "() => { const a = document.activeElement; return [a.textContent, a.closest('.preset-card')?.querySelector('strong').textContent ?? '']; }"


def restarts() -> int:
    log = qa_server.QA / "docker.log"
    return log.read_text().count("/restart") if log.is_file() else 0


@step("W5", "An apply that the disk refuses keeps the edits of two tabs")
def w5(b):
    b.expected_errors = ["status of 422"]
    b.seed()
    before, bop = restarts(), DATA / "cfg" / "bop.json"
    live = b.read("event")
    b.open("event")
    b.field("ambientTemp").fill("33")
    b.go("assistRules")
    b.field("stabilityControlLevelMax").fill("44")
    try:
        bop.chmod(0o444)
        for how in ("Escape", "Enter", "a click"):
            b.go("presets")
            b.press("Source Preset", "Apply")
            b.dialog().get_by_role("button", name=YES, exact=True).click()
            close = b.dialog().get_by_role("button", name="Close", exact=True)
            close.wait_for()
            b.t(f"{how}: the message names both tabs, the focus is on Close", [REFUSED, ["Close", ""]], [[x for x in b.texts() if x], b.page.evaluate(FOCUS)])
            if how == "a click":
                close.click()
            else:
                b.page.keyboard.press(how)
            b.dialog().wait_for(state="detached")
            b.page.wait_for_timeout(100)  # the browser reports the closing a little later, and only then the focus moves
            b.t(f"{how}: closed, and the focus is on Apply of that card", ["Apply", "Source Preset"], b.page.evaluate(FOCUS))
            seen = []
            for tab, key in (("event", "ambientTemp"), ("assistRules", "stabilityControlLevelMax")):
                b.go(tab)
                seen.append(b.shown(key))
            b.t(f"{how}: both edits are still there", ["33", "44"], seen)
        b.t("nothing applied, no restart", [live, before], [b.read("event"), restarts()])
    finally:
        bop.chmod(0o644)


@step("W1", "A save that the disk refuses, and the same save once it can write")
def w1(b):
    b.expected_errors = ["status of 422"]
    b.seed()
    event = DATA / "cfg" / "event.json"
    b.open("event")
    b.field("ambientTemp").fill("33")
    try:
        event.chmod(0o444)
        b.button("Save").click()
        b.dialog().wait_for()
        b.t("the dialog, with the focus on Close", ["Not saved", "The app has no permission to write event.json.", "Close"],
            [b.title(), next((x for x in b.texts() if "permission to write" in x), "")[:46], b.focus()])
        b.t("beside Save, the value, and no toast", ["⚠ Not Saved", "33", False], [b.beside(), b.shown("ambientTemp"), b.page.locator("#toast").is_visible()])
    finally:
        event.chmod(0o644)
    b.choose("Close")
    b.save()
    b.t("then it is saved without a question", [GOES_LIVE, 0, 33], [b.beside(), b.dialog().count(), b.read("event")["ambientTemp"]])


@step("W8", "Five saves and an apply, without anything refused")
def w8(b):
    b.seed()
    b.open("event")
    b.page.evaluate("""() => { window.said = []; const e = document.querySelector("#body-event .save-bar .muted");
      new MutationObserver(() => e.textContent && said.at(-1) !== e.textContent && said.push(e.textContent)).observe(e, { childList: true, characterData: true, subtree: true }); }""")
    for temp in (30, 31, 32, 33, 34):
        b.page.evaluate("() => { said.length = 0; }")
        b.field("ambientTemp").fill(str(temp))
        b.save()
        b.t(f"{temp} degrees: what it says, the toast, the file", [["Saving…", GOES_LIVE], ["event saved", "ok"], temp],
            [b.page.evaluate("() => said"), b.toast(), b.read("event")["ambientTemp"]])
    b.go("presets")
    b.press("Source Preset", "Apply")
    b.dialog().get_by_role("button", name=NO, exact=True).wait_for()
    b.choose(NO)
    b.t("the preset is applied", ["ok", "spa"], [b.toast()[1], b.read("event")["track"]])
