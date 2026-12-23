"""Seed data for docs/config-validation-test-plan.md.

Loaded by `python3 docs/qa_server.py reset config_validation`. `qa` is the
qa_server module; the base data (live config, preset "source") already exists.
"""


def seed(qa):
    event = qa.configs("SECRET", "spa", "GT3", 1, 23, 9700)["event"]
    # A valid preset that touches bop.
    qa.preset("with-bop", "with-bop", "With BoP", {
        "event": event, "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 5, "restrictor": 0}]}})
    # Stored before the fix: a race-only weekend and a wrongly typed value.
    qa.preset("race-only", "race-only", "Race Only", {
        "event": {"track": "spa", "sessions": [{"sessionType": "R", "hourOfDay": 14}]}})
    qa.preset("bad-types", "bad-types", "Bad Types", {
        "event": {"track": 5, "sessions": event["sessions"]}, "assistRules": {"disableAutosteer": "yes"}})
