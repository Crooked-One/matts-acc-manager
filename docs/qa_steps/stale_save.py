"""Browser steps of docs/stale-save-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

UNCONFLICTED, LOAD, ANYWAY, CANCEL = CHOICES = ["Save Unconflicted Changes", "Load Newer Settings", "Save Anyway", "Cancel"]
EVENT = {"track": "monza", "ambientTemp": 24, "cloudLevel": 0.3, "rain": 0.1, "weatherRandomness": 2, "metaData": "League",
         "configVersion": 1, "sessions": [
             {"hourOfDay": 10, "dayOfWeekend": 2, "timeMultiplier": 1, "sessionType": "Q", "sessionDurationMinutes": 15},
             {"hourOfDay": 14, "dayOfWeekend": 3, "timeMultiplier": 1, "sessionType": "R", "sessionDurationMinutes": 60}]}
NEWER = {**EVENT, "track": "spa", "postRaceSeconds": 60, "ambientTemp": 18}
LOADED = ["Newer settings loaded", "ok"]


def edited(b) -> None:
    """The example of UX 3.1 before Save: 30 degrees typed and Meta Data emptied, against NEWER."""
    b.write("event", EVENT)
    b.open("event")
    b.field("ambientTemp").fill("30")
    b.field("metaData").fill("")
    b.write("event", NEWER)


def example(b) -> None:
    edited(b)
    b.save()
    b.dialog().wait_for()


def layout(b) -> dict:
    return b.dialog().evaluate("""(d) => { const r = (e) => { const x = e.getBoundingClientRect(); return { left: x.left, top: x.top, right: x.right, bottom: x.bottom, width: x.width, height: x.height }; };
      const rows = d.querySelector(".newer-changes");
      return { top: d.scrollTop, dialog: r(d), over: d.scrollHeight - d.clientHeight, rows: rows && [rows.clientHeight, rows.scrollHeight],
        buttons: [...d.querySelectorAll(".dialog-actions button")].map((b) => [b.textContent, r(b)]),
        diffs: [...d.querySelectorAll(".diff-row")].map((x) => ({ name: r(x.querySelector(".diff-key")), values: [...x.querySelectorAll(".diff-vals")].map(r) })) }; }""")


def yellow(b, text: str) -> bool:
    return b.style(b.dialog().locator("p").filter(has_text=text).first, "color") == YELLOW


@step("W1", "Two tabs of the browser")
def w1(b):
    b.write("event", EVENT)
    second = b.context.new_page()
    b.open("event")
    b.open("event", second)
    b.field("track").select_option(label="Spa")
    b.save()
    b.t("the first tab saves Spa", GOES_LIVE, b.beside())
    b.field("ambientTemp", second).fill("30")
    b.save(second)
    b.t("the second tab asks, nothing written", [1, "spa", 24], [b.dialog(second).count(), b.read("event")["track"], b.read("event")["ambientTemp"]])
    b.choose(UNCONFLICTED, second)
    b.t("the second tab shows both changes", ["Spa", "30"], [b.shown("track", second), b.shown("ambientTemp", second)])
    b.t("note, toast, nothing above", [GOES_LIVE, ["Your changes were added to the newer settings", "ok"], []], [b.beside(second), b.toast(second), b.above(second)])


@step("W2", "The dialog at desktop width")
def w2(b):
    example(b)
    b.t("focus", CANCEL, b.focus())
    at = layout(b)
    b.t("starts at its top", 0, at["top"])
    b.t("nothing sideways", [0, 0, 0], b.sideways())
    b.t("order of the buttons", CHOICES, [n for n, _ in at["buttons"]])
    b.t("buttons in one row", 1, len({round(r["top"]) for _, r in at["buttons"]}))
    b.t("order from left to right", True, [r["left"] for _, r in at["buttons"]] == sorted(r["left"] for _, r in at["buttons"]))
    colours = [b.style(x, "backgroundColor") for x in b.dialog().locator(".dialog-actions button").all()]
    b.ok("only the first button is red", colours[0] == "rgb(206, 71, 50)" and colours[0] not in colours[1:], colours)
    b.t("groups, conflicts first", ["Conflicts: Changed in Both Places", "Changed Elsewhere", "Your Changes"], b.dialog().locator(".diff-section").all_text_contents())
    b.t("old values crossed out", {"line-through"}, {b.style(x, "textDecorationLine") for x in b.dialog().locator(".diff-old").all()})
    tags = {x.text_content(): b.style(x, "backgroundColor") for x in b.dialog().locator(".diff-tag").all()}
    b.t("four tags, each with its colour", [["elsewhere", "new", "removed", "yours"], 4], [sorted(tags), len(set(tags.values()))])
    b.shot("desktop")


@step("W3", "The dialog on narrow screens")
def w3(b):
    for width in (760, 375, 320):
        b.size(width)
        example(b)
        at = layout(b)
        b.t(f"{width} px: top, nothing sideways", [0, [0, 0, 0]], [at["top"], b.sideways()])
        b.t(f"{width} px: order of the buttons", CHOICES, [n for n, _ in at["buttons"]])
        r = [r for _, r in at["buttons"]]
        b.ok(f"{width} px: buttons below each other, equally wide", all(x["bottom"] <= y["top"] for x, y in zip(r, r[1:])) and len({round(x["width"]) for x in r}) == 1, r)
        b.ok(f"{width} px: full width", r[0]["width"] >= at["dialog"]["width"] - 60, [r[0]["width"], at["dialog"]["width"]])
        b.ok(f"{width} px: at least 44 px high", min(x["height"] for x in r) >= 44, [x["height"] for x in r])
        d = at["diffs"]
        b.ok(f"{width} px: names above their values", all(v["top"] >= x["name"]["bottom"] - 1 for x in d for v in x["values"]), d[0])
        b.t(f"{width} px: the conflict has two values below its name", 2, len(d[0]["values"]))
        gaps = [(x["values"][0]["top"] - x["name"]["bottom"], y["name"]["top"] - x["values"][-1]["bottom"]) for x, y in zip(d, d[1:])]
        b.ok(f"{width} px: a name is closer to its value than to the next name", all(own < following for own, following in gaps), gaps)
        b.shot(f"{width}")
        b.dialog().evaluate("(e) => e.scrollTo(0, e.scrollHeight)")
        last = b.dialog().get_by_role("button", name=CANCEL).bounding_box()
        b.ok(f"{width} px: the end can be reached", last["y"] + last["height"] <= 800, last)
        b.shot(f"{width}-end")


@step("W4", "Enter and Escape")
def w4(b):
    example(b)
    for key in ("Enter", "Escape"):
        if key == "Escape":
            b.save()
            b.dialog().wait_for()
        b.page.keyboard.press(key)
        b.dialog().wait_for(state="detached")
        b.t(f"{key}: nothing saved", [NEWER, "⚠ Not Saved"], [b.read("event"), b.beside()])
        b.t(f"{key}: still typed, focus on Save", ["30", "Save"], [b.shown("ambientTemp"), b.focus()])


@step("W5", "A double click")
def w5(b):
    edited(b)
    box = b.button("Save").bounding_box()
    if box["y"] + box["height"] > 800:
        b.button("Save").scroll_into_view_if_needed()
        box = b.button("Save").bounding_box()
    b.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    b.page.mouse.down(); b.page.mouse.up()
    b.page.wait_for_timeout(150)
    b.page.mouse.down(click_count=2); b.page.mouse.up(click_count=2)
    b.page.wait_for_timeout(400)
    b.t("on Save: the dialog stays, nothing saved", [1, 18], [b.dialog().count(), b.read("event")["ambientTemp"]])
    for name in CHOICES:  # the second click can land on any of them
        r = b.dialog().get_by_role("button", name=name, exact=True).bounding_box()
        b.page.mouse.move(r["x"] + 10, r["y"] + 10)
        b.page.mouse.down(click_count=2); b.page.mouse.up(click_count=2)
        b.page.wait_for_timeout(200)
        b.t(f"second click on {name}: ignored", [1, NEWER], [b.dialog().count(), b.read("event")])


@step("W6", "The dialog with the keyboard")
def w6(b):
    example(b)
    found, seen = [], []
    for _ in range(12):
        b.page.keyboard.press("Tab")
        found.append(b.focus())
        ring = b.page.evaluate("() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0; }")
        seen.append(ring or found[-1] == "nothing")
        if found[-1] == CANCEL:
            break
    # Between the last and the first element the focus can pass the browser itself.
    b.t("order", ["Comparison", *CHOICES], [f for f in found if f != "nothing" and not f.startswith("Not saved")])
    b.t("each with a visible focus", True, all(seen))


@step("W7", "A long comparison")
def w7(b):
    driver = {"firstName": "A", "lastName": "B", "shortName": "ABC", "driverCategory": 2, "playerID": "S76561198000000001"}
    cars = lambda first: {"forceEntryList": 0, "entries": [{"drivers": [{**driver, "playerID": f"S7656119800000{n:04d}"}], "raceNumber": first + n, "forcedCarModel": 3} for n in range(60)]}  # noqa: E731
    for width in (1280, 375):
        b.size(width)
        b.write("entrylist", cars(1))
        b.open("entrylist")
        b.write("entrylist", cars(101))
        b.save()
        b.dialog().wait_for()
        b.t(f"{width} px: 50 rows, then the number of the others", [50, 1], [b.dialog().locator(".diff-row").count(), b.dialog().get_by_text("…and 10 more", exact=True).count()])
        at = layout(b)
        b.ok(f"{width} px: the comparison scrolls", at["rows"][0] < at["rows"][1], at["rows"])
        if width == 1280:
            b.t("1280 px: the dialog itself does not", 0, at["over"])
        rows = b.dialog().locator(".newer-changes")
        rows.focus()
        for _ in range(3):
            b.page.keyboard.press("ArrowDown")
        b.page.wait_for_function("() => document.querySelector('.newer-changes').scrollTop > 0")
        b.t(f"{width} px: only the comparison moved", 0, b.dialog().evaluate("(d) => d.scrollTop"))
        last = b.dialog().locator(".newer-changes ~ p").first.bounding_box()
        r = rows.bounding_box()
        b.ok(f"{width} px: the texts stay close", 0 <= last["y"] - r["y"] - r["height"] <= 40, [r, last])
        b.shot(str(width))


@step("W8", "Slow answers, and Escape meanwhile")
def w8(b):
    for label, doing in ((ANYWAY, "Saving…"), (LOAD, "Loading…")):
        example(b)
        b.page.evaluate("() => { const f = window.fetch; window.fetch = async (...a) => { await new Promise((r) => setTimeout(r, 2000)); return f(...a); }; }")
        b.dialog().get_by_role("button", name=label).click()
        b.t(f"{label}: says what it does", doing, b.dialog().locator("[role=status]").text_content())
        buttons = b.dialog().locator(".dialog-actions button")
        b.t(f"{label}: buttons disabled, and look so", [{True}, {"0.5"}], [{x.is_disabled() for x in buttons.all()}, {b.style(x, "opacity") for x in buttons.all()}])
        for _ in range(5):
            b.page.keyboard.press("Escape")
            b.page.wait_for_timeout(100)
        b.t(f"{label}: the dialog stays, or came back", 1, b.dialog().count())
        b.dialog().wait_for(state="detached")
        b.t(f"{label}: carried out", 30 if label == ANYWAY else 18, b.read("event")["ambientTemp"])


@step("W9", "Save Unconflicted Changes, with a conflict")
def w9(b):
    example(b)
    b.choose(UNCONFLICTED)
    b.t("note and toast", [PARTLY, ["Some of your changes were not saved", "err"]], [b.beside(), b.toast()])
    b.t("focus, value, nothing above", ["Save", "18", []], [b.focus(), b.shown("ambientTemp"), b.above()])


@step("W10", "The texts, and Load Newer Settings")
def w10(b):
    example(b)
    text = b.dialog().inner_text()
    b.ok("says what is discarded", "⚠ Load Newer Settings discards your changes and shows the newer settings." in text
         and "Conflicts keep the newer value, and yours is discarded." in text, text)
    b.t("yellow: Load, Save Anyway, but not Unconflicted", [True, True, False],
        [yellow(b, t) for t in ("⚠ Load Newer Settings", "⚠ Save Anyway", "Save Unconflicted Changes adds")])
    b.choose(LOAD)
    b.t("with edits: toast, note, above, focus", [LOADED, "", [], "Form"], [b.toast(), b.beside(), b.above(), b.focus()])
    b.write("event", EVENT)
    b.open("event")
    b.write("event", NEWER)
    b.save()
    b.t("without edits: the text is not yellow", False, yellow(b, "Load Newer Settings shows the newer settings in this tab."))
    b.choose(LOAD)
    b.t("without edits: toast, note, above, focus", [LOADED, "", [], "Form"], [b.toast(), b.beside(), b.above(), b.focus()])


@step("W11", "The same from Advanced JSON")
def w11(b):
    for label, focus, temp in ((LOAD, "Advanced JSON", 24), (UNCONFLICTED, "Save", 30)):
        b.write("event", EVENT)
        b.open("event")
        b.button("Advanced JSON").click()
        area = b.body("textarea.editor")
        area.fill(json.dumps({**EVENT, "ambientTemp": 30}))
        b.write("event", {**EVENT, "track": "spa"})
        b.save()
        b.choose(label)
        now = json.loads(area.input_value())
        b.t(f"{label}: still there, with the newer text", [True, "spa", temp], [area.is_visible(), now["track"], now["ambientTemp"]])
        b.t(f"{label}: focus", focus, b.focus())


@step("W13", "300 letters without a space")
def w13(b):
    for width in (1280, 320):
        b.size(width)
        b.write("event", EVENT)
        b.open("event")
        b.field("metaData").fill("X" * 300)
        b.change("event", metaData="Y" * 300)
        b.save()
        b.dialog().wait_for()
        b.t(f"{width} px: cut after 57 letters", {"X" * 57 + "…", "Y" * 57 + "…"}, set(b.dialog().locator(".diff-new").all_text_contents()))
        b.t(f"{width} px: nothing sideways", [0, 0, 0], b.sideways())
        frame = b.dialog().bounding_box()
        texts = [x.bounding_box() for x in b.dialog().locator(".diff-new").all()]
        b.ok(f"{width} px: inside the frame", all(x["x"] + x["width"] <= frame["x"] + frame["width"] for x in texts), [frame, texts])


@step("W14", "For screen readers")
def w14(b):
    for width in (1280, 320):
        b.size(width)
        example(b)
        d = b.dialog()
        said = d.evaluate("(e) => ['aria-labelledby', 'aria-describedby'].map((a) => document.getElementById(e.getAttribute(a))?.textContent)")
        b.t(f"{width} px: name and description", ["Not saved: Race Weekend changed elsewhere", "These settings were changed somewhere else after this tab loaded them. Nothing has been saved yet."], said)
        b.t(f"{width} px: found by its name", 1, b.page.get_by_role("dialog", name="Not saved: Race Weekend changed elsewhere").count())
        row = d.locator(".diff-row").filter(has_text="Track").locator(".diff-vals").text_content()
        b.ok(f"{width} px: a row reads from … to …", re.sub(r"[→\s]+", " ", row).startswith("from Monza to Spa"), row)
        sizes = [x.bounding_box() for x in d.locator(".sr-only").all()]
        b.ok(f"{width} px: these words cannot be seen", bool(sizes) and all(s["width"] <= 1 and s["height"] <= 1 for s in sizes), sizes)


@step("W15", "Passwords")
def w15(b):
    b.change("settings", adminPassword="SECRET-old")
    b.open("settings")
    b.field("adminPassword").fill("SECRET-mine")
    b.change("settings", adminPassword="SECRET-theirs")
    b.save()
    row = b.dialog().locator(".diff-row").filter(has_text="Admin Password")
    b.t("changed on both sides, not shown", [["changed (not shown)"] * 2, ["elsewhere", "yours"]],
        [row.locator(".diff-new").all_text_contents(), row.locator(".diff-tag").all_text_contents()])
    b.t("no password in the dialog", False, "SECRET-" in b.dialog().evaluate("(d) => d.outerHTML"))
    b.choose(LOAD)
    b.t("nothing above afterwards", [], b.above())


@step("W16", "A file that cannot be read")
def w16(b):
    b.expected_errors = ["status of 422"]  # the answer about a file that cannot be read
    b.write("event", EVENT)
    b.open("event")
    b.field("ambientTemp").fill("30")
    b.write("event", "{ broken")
    b.save()
    b.t("says so, in yellow", True, yellow(b, "⚠ Load Newer Settings discards your changes and opens the file's text for repair."))
    b.choose(LOAD)
    b.t("only the message about the file is above", 1, len(b.above()))
    b.t("focus on Advanced JSON, Form greyed out", ["Advanced JSON", True, "0.5"],
        [b.focus(), b.button("Form").is_disabled(), b.style(b.button("Form"), "opacity")])
    b.write("event", "{ broken differently")
    b.body("textarea.editor").fill(json.dumps(EVENT))
    b.save()
    b.t("in repair: no comparison", [1, 0], [b.dialog().count(), b.dialog().locator(".newer-changes").count()])
    b.t("in repair: the warning about the text, in yellow", True, yellow(b, "⚠ Load Newer Settings discards your text."))


@step("W17", "Preview of a preset")
def w17(b):
    b.write("event", EVENT)
    for width in (1280, 375):
        b.size(width)
        b.open("presets")
        b.body("button").filter(has_text="Preview").first.click()
        row = b.body(".diff-row").filter(has=b.page.locator(".diff-key", has_text=re.compile("^Track$"))).first
        row.wait_for()
        b.t(f"{width} px: friendly names and values", "Monza→Spa", row.locator(".diff-vals").text_content().replace(" ", ""))
        b.t(f"{width} px: no tags but new", set(), set(b.body(".diff-tag").all_text_contents()) - {"new"})
        b.t(f"{width} px: nothing sideways", 0, b.sideways()[0])
        b.shot(str(width))


@step("W18", "Heads, labels and hints")
def w18(b):
    for tab in ("event", "entrylist", "bop"):
        b.open(tab)
        hint = b.body(".tip-icon").first
        hint.hover()
        b.t(f"{tab}: a hint opens", True, b.body(".tip-wrap .tip-text").first.is_visible())
        b.shot(tab)


@step("W20", "A discarded edit does not come back")
def w20(b):
    example(b)
    b.choose(UNCONFLICTED)
    b.field("rain").fill("0.4")
    b.change("event", cloudLevel=0.6)
    b.save()
    b.t("the second dialog: your changes are discarded", True, yellow(b, "⚠ Load Newer Settings discards your changes"))
    b.choose(LOAD)
    b.t("toast", LOADED, b.toast())
    for when in ("at once", "after coming back"):
        b.t(f"{when}: 18, the old Rain, nothing above", ["18", "0.1", []], [b.shown("ambientTemp"), b.shown("rain"), b.above()])
        b.go("bop")
        b.go("event")


# Notes the text beside the button and how visible it is, in every frame, in ms since start.
RECORD = """(e) => { const from = performance.now(); window.seen = [];
  (function note() { seen.push([performance.now() - from, e.textContent, +getComputedStyle(e).opacity]); window.recording = requestAnimationFrame(note); })(); }"""


def fades(b, what: str, text: str, note, press) -> None:
    """`press` saves; the text stays about 3.5 s, fades for about half a second and is gone."""
    note.evaluate(RECORD)
    press()
    b.page.wait_for_function("(t) => seen.some((s) => s[1] === t) && seen.at(-1)[1] === ''", arg=text, timeout=9000)
    seen = b.page.evaluate("() => { cancelAnimationFrame(recording); return seen; }")
    there = [s for s in seen if s[1] == text]
    full = [s[0] for s in there if s[2] == 1]
    fading = [s for s in there if s[2] < 1 and s[0] > full[-1]]  # not the rest of an earlier fade
    between = len({s[2] for s in fading if 0 < s[2] < 1})  # smoothly: it does not vanish at once
    stays, takes = full[-1] - full[0], there[-1][0] - full[-1]
    b.ok(f"{what}: fully visible for about 3.5 s", 3300 <= stays <= 3900, round(stays))
    b.ok(f"{what}: fades over about half a second", 350 <= takes <= 900 and between >= 5
         and all(x[2] >= y[2] for x, y in zip(fading, fading[1:])), [round(takes), between])


@step("W21", "The note beside Save fades")
def w21(b):
    b.write("event", EVENT)
    b.known_start()  # "Saved ✓" is only for a tab that holds what the game server started with
    for view in ("Form", "Advanced JSON"):
        b.open("event")
        b.button(view).click()
        note = b.body(".save-bar .muted")
        fades(b, view, "Saved ✓", note, b.save)
        b.save()
        b.page.wait_for_function("(e) => e.classList.contains('fading') && getComputedStyle(e).opacity < 0.9", arg=note.element_handle())
        fades(b, f"{view}, saved during the fade", "Saved ✓", note, b.save)
        b.save()
        if view == "Form":
            for key, change in (("ambientTemp", lambda f: f.fill("25")), ("track", lambda f: f.select_option(label="Spa"))):
                b.open("event")
                b.save()
                b.t(f"before changing {key}", "Saved ✓", b.beside())
                change(b.field(key))
                b.t(f"changing {key} removes it at once", "", b.beside())
        else:
            b.body("textarea.editor").press("End")
            b.body("textarea.editor").press("Space")
            b.t("typing in the text removes it at once", "", b.beside())
    b.open("settings")
    b.save()
    b.t("Server, before a tick", "Saved ✓", b.beside())
    b.body("input[type=checkbox]").first.click()
    b.t("a tick box removes it at once", "", b.beside())


@step("W22", "Nothing moves when the note goes")
def w22(b):
    where = "() => JSON.stringify([...document.querySelectorAll('.tab.active .save-bar, .tab.active .save-bar button, .tab.active .panel')].map((e) => e.getBoundingClientRect()))"
    b.write("event", EVENT)
    b.known_start()
    for width in (1280, 375):
        b.size(width)
        b.open("event")
        b.save()
        with_note = b.page.evaluate(where)
        b.t(f"{width} px: Save, the note is there", "Saved ✓", b.beside())
        b.page.wait_for_function("(e) => e.textContent === ''", arg=b.body(".save-bar .muted").element_handle())
        b.t(f"{width} px: Save, nothing moved", with_note, b.page.evaluate(where))
        b.open("account")
        inputs = b.body("input[type=password]")
        inputs.first.wait_for()
        old, new = (PASSWORD, "another-one") if width == 1280 else ("another-one", "a-third-one")
        for i, value in enumerate((old, new, new)):
            inputs.nth(i).fill(value)
        note = b.body(".save-bar .muted")
        places = []

        def change():
            b.button("Change Password").click()
            b.page.wait_for_function("(e) => e.textContent.endsWith('✓')", arg=note.element_handle())
            places.append(b.page.evaluate(where))
        fades(b, f"{width} px: Password Updated", "Password Updated ✓", note, change)
        b.t(f"{width} px: Change Password, nothing moved", places[0], b.page.evaluate(where))


@step("W23", "Spaces in a comparison can be seen")
def w23(b):
    old, new = "A" + " " * 3 + "b", "A" + " " * 50 + "b"  # short enough not to be cut
    for width in (1280, 375):
        b.size(width)
        b.write("event", {**EVENT, "metaData": old})
        b.open("event")
        b.field("metaData").fill(new)
        b.change("event", metaData="A b")
        b.save()
        b.dialog().wait_for()
        b.t(f"{width} px: every space is drawn", ['"A b"', f'"{new}"'], b.dialog().locator(".diff-new").all_inner_texts())
        tall = b.dialog().locator(".diff-new").last.evaluate("(e) => [e.getClientRects()[0].height, parseFloat(getComputedStyle(e).fontSize)]")
        b.ok(f"{width} px: and they wrap", width > 375 or tall[0] > 2 * tall[1], tall)
        b.t(f"{width} px: nothing sideways", [0, 0, 0], b.sideways())
        b.choose(CANCEL)
