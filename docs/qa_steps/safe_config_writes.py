"""Browser steps of docs/safe-config-writes-test-plan.md, section 5. Run them with docs/qa_browser.py."""
from qa_browser import *

YES = "Yes, Apply and Restart"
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
