"""Browser steps of docs/preset-import-export-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

YES, NO, ONLY = "Yes, Apply and Restart", "No, Apply Only", "Import Only"
EVIL = '<img src=x onerror="window.__xss=1">'


def seeded(b) -> None:
    """The test data of the plan and a fresh Presets tab."""
    b.seed("preset_transfer")
    b.open("presets")
    b.body(".preset-card").first.wait_for()


def restarts() -> int:
    log = qa_server.QA / "docker.log"
    return log.read_text().count("/restart") if log.is_file() else 0


@step("F11", "Import, apply and restart, with Race Weekend open before")
def f11(b):
    seeded(b)
    b.go("event")
    b.field("track").wait_for()
    b.t("before", "Monza", b.shown("track"))
    b.page.evaluate("() => { window.samePage = true; }")
    b.go("presets")
    b.pick({"format": "acc-manager-preset", "formatVersion": 1, "preset": {"name": "league-night", "label": "League Night"}, "configs": {
        "settings": {"carGroup": "GT2"}, "event": {"track": "suzuka", "sessions": [{"sessionType": "Q"}, {"sessionType": "R"}]}}})
    b.dialog().get_by_role("button", name="Import", exact=True).click()  # waits until it is enabled
    yes = b.dialog().get_by_role("button", name=YES, exact=True)
    yes.wait_for()
    before, held, sent = restarts(), [], []
    b.page.on("request", lambda r: r.method == "POST" and sent.append(r.url.removeprefix(URL)))
    b.page.route("**/api/presets/league-night/apply", held.append)
    yes.click()
    b.dialog().get_by_text("Applying and restarting…").wait_for()
    b.t("while it works all buttons are disabled", [True] * 4, [x.is_disabled() for x in b.dialog().locator("button").all()])
    while not held:
        b.page.wait_for_timeout(25)
    held[0].continue_()
    b.dialog().wait_for(state="detached")
    b.t("the toast", ["“League Night” is now active. The server is restarting.", "ok"], b.toast())
    b.t("applied before the restart", ["/api/presets/league-night/apply", "/api/docker"], sent[-2:])
    b.t("one restart", 1, restarts() - before)
    b.go("event")
    b.field("track").wait_for()
    b.t("Race Weekend shows the preset without a page reload", ["Suzuka", True], [b.shown("track"), b.page.evaluate("() => window.samePage === true")])


@step("F18", "Markup in the name, the label and the track")
def f18(b):
    # Counts every element made from the text, also one that is gone again.
    b.page.add_init_script("""(() => { window.made = 0;
      new MutationObserver((all) => { for (const m of all) for (const n of m.addedNodes) if (n.querySelectorAll) made += n.matches('img[src="x" i]') + n.querySelectorAll('img[src="x" i]').length; })
        .observe(document, { childList: true, subtree: true }); })()""")
    seeded(b)

    def safe(where: str) -> None:
        # An image that cannot load, started after everything above: when it has failed, so have those.
        b.page.evaluate("() => new Promise((done) => { const i = new Image(); i.onerror = done; i.src = 'data:image/png,x'; })")
        b.t(f"{where}: no element from the text, no script", [0, 0, True], b.page.evaluate(
            """() => [made, document.querySelectorAll('img[src="x" i], [onerror]').length, window.__xss === undefined]"""))

    doc = {"format": "acc-manager-preset", "formatVersion": 1, "preset": {"name": EVIL, "label": EVIL}, "configs": {
        "settings": {"carGroup": "GT2"}, "event": {"track": EVIL, "sessions": [{"sessionType": "Q"}, {"sessionType": "R"}]}}}
    b.pick(doc)
    b.page.wait_for_function("() => document.querySelector('#import-label').value")
    b.t("the form", [EVIL, EVIL], [b.page.locator("#import-name").input_value(), b.page.locator("#import-label").input_value()])
    safe("the form")
    b.dialog().get_by_role("button", name="Import", exact=True).click()
    b.dialog().get_by_role("button", name=ONLY, exact=True).wait_for()
    b.t("the question", f"Import “{EVIL}”?", b.title())
    safe("the question")
    b.choose(ONLY)
    b.t("the toast of Import Only", [f"Preset “{EVIL}” imported", "ok"], b.toast())
    b.card(EVIL).wait_for()
    b.t("the card", EVIL, b.card(EVIL).locator("strong").text_content())
    safe("Import Only and the card")

    # Preview and Dashboard show a value without a name of its own as they show red_bull_ring: "Red Bull Ring".
    pretty = b.page.evaluate("(s) => prettyName(s)", EVIL)
    b.ok("the page changes only capitals and _ in the track", pretty.lower().replace(" ", "") == EVIL.replace("_", "").replace(" ", ""), pretty)
    b.press(EVIL, "Preview")
    row = b.card(EVIL).locator(".diff-row").filter(has=b.page.get_by_text("Track", exact=True))
    row.wait_for()
    b.t("Preview", pretty, row.locator(".diff-new").text_content())
    safe("Preview")

    before = restarts()
    b.press(EVIL, "Apply")
    b.dialog().get_by_role("button", name=YES, exact=True).wait_for()
    b.t("the question of Apply", f"Apply “{EVIL}”?", b.title())
    safe("the question of Apply")
    b.choose(YES)
    b.t("the toast of Yes", [f"“{EVIL}” is now active. The server is restarting.", "ok"], b.toast())
    b.t("applied, and restarted once", [EVIL, 1], [b.read("event")["track"], restarts() - before])
    safe("Apply and Yes")

    b.go("event")
    b.field("track").wait_for()
    b.t("Race Weekend", f"{EVIL} (Custom Value)", b.shown("track"))
    safe("Race Weekend")

    # The game server writes the settings that it runs with. The fake one does not. The page reads them when it loads.
    current = DATA / "cfg" / "current" / "event.txt"
    qa_server.put_json(current, b.read("event"))
    try:
        b.open("dashboard")
        tracks = b.page.locator("#live-cards .card").filter(has_text=re.compile("^Track"))
        tracks.get_by_text(pretty, exact=True).wait_for()
        b.t("Dashboard", 1, tracks.get_by_text(pretty, exact=True).count())
        safe("Dashboard")
    finally:
        current.unlink()


@step("F22", "Save, preview, apply and delete a preset")
def f22(b):
    seeded(b)
    before = restarts()
    saved = b.read("event")
    b.page.get_by_placeholder("preset name").fill("my-night")
    b.page.get_by_placeholder("display label").fill("My Night")
    b.button("Save Current Race Settings as Preset").click()
    b.card("My Night").wait_for()
    b.t("Save: toast", ["Preset “my-night” saved", "ok"], b.toast())
    b.t("Save: the fields are empty again", ["", ""], [b.page.get_by_placeholder(x).input_value() for x in ("preset name", "display label")])

    note = b.card("My Night").locator(".preview")
    b.press("My Night", "Preview")
    note.get_by_text("No changes — the preset matches the current config.").wait_for()
    b.press("My Night", "Hide")
    b.t("Preview: none left after Hide", 0, note.count())
    b.change("event", track="spa", ambientTemp=18)
    b.press("My Night", "Preview")
    note.locator(".diff-note").wait_for()
    b.t("Preview: what differs now", ["TrackSpa→Monza", "Ambient Temperature (°C)18→24"], note.locator(".diff-row").all_text_contents())

    b.press("My Night", "Apply")
    b.dialog().get_by_role("button", name=NO, exact=True).wait_for()
    b.t("Apply: the question, nothing written before the answer", ["Apply “My Night”?", "spa"], [b.title(), b.read("event")["track"]])
    b.choose(NO)
    b.t("Apply: toast", [True, "ok"], [b.toast()[0].startswith("Applied “My Night” — updated: "), b.toast()[1]])
    b.t("Apply: the settings are back", saved, b.read("event"))
    b.t("Apply Only: no restart", before, restarts())

    b.answers = [False]
    b.press("My Night", "Delete")
    b.page.evaluate("() => fetch('/api/presets').then((r) => r.text())")  # a deletion would have been first
    b.t("Delete: Cancel keeps it", [True, 1], [(DATA / "presets" / "my-night.json").exists(), b.card("My Night").count()])
    b.answers = [True]
    b.press("My Night", "Delete")
    b.card("My Night").wait_for(state="detached")
    b.t("Delete: asks each time", ["Delete preset “My Night”? This cannot be undone."] * 2, b.questions)
    b.t("Delete: toast, and the file is gone", [["Preset deleted", "ok"], False], [b.toast(), (DATA / "presets" / "my-night.json").exists()])

    b.card("Source Preset").wait_for()  # the list is drawn again
    cards = b.body(".preset-card")
    left = cards.count()
    b.t("the other presets are still there", 5, left)
    while left:
        b.answers = [True]
        cards.first.get_by_role("button", name="Delete", exact=True).click()
        b.page.wait_for_function("(n) => { const all = document.querySelectorAll('#body-presets .preset-card').length; return all === n && document.querySelector('#body-presets .panel-head'); }", arg=left - 1)
        left -= 1
    b.t("all deleted: no file left", [], [p.name for p in (DATA / "presets").glob("*.json")])
    b.t("all deleted: the list says so", 1, b.body("p").filter(has_text="No presets yet — save your first one above.").count())
    b.t("all deleted: Import Preset is still shown", [1, True], [b.button("Import Preset").count(), b.button("Import Preset").is_visible()])
    b.button("Import Preset").click()
    b.t("and opens the dialog", "Import preset", b.title())
