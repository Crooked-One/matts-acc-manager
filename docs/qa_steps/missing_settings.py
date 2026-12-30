"""Browser step of docs/missing-settings-test-plan.md, section 4. Run it with docs/qa_browser.py."""
from qa_browser import *

KEY = "isRefuellingAllowedInRace"
RULES = {"qualifyStandingType": 1, "pitWindowLengthSec": 600, "isRefuellingTimeFixed": True}  # KEY is not there
FIELDS = """(tab) => [...tab.querySelectorAll("[data-key]")].map((e) => { const r = e.getBoundingClientRect();
  return [e.dataset.key, ...[r.left, r.top, r.width, r.height].map(Math.round)]; })"""


@step("W6", "A setting that is not in the file, chosen and taken away again with the keyboard")
def w6(b):
    b.write("eventRules", RULES)
    b.open("eventRules")
    places = b.body("").first.evaluate(FIELDS)
    for choice, want in (("On", {**RULES, KEY: True}), ("(not set)", RULES)):
        b.field(KEY).select_option(label=choice)
        b.field(KEY).focus()
        for _ in range(40):
            if b.focus() == "Save":
                break
            b.page.keyboard.press("Tab")
        b.t(f"{choice}: Tab leads to Save", "Save", b.focus())
        b.page.keyboard.press("Enter")
        b.settled()
        b.t(f"{choice}: saved, and the focus is still on Save", [GOES_LIVE, "Save"], [b.beside(), b.focus()])
        b.t(f"{choice}: the file", want, b.read("eventRules"))
        b.t(f"{choice}: no field has moved", places, b.body("").first.evaluate(FIELDS))
