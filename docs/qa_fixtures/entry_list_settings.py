"""Seed data for docs/entry-list-settings-test-plan.md.

Loaded by `python3 docs/qa_server.py reset entry_list_settings`. `qa` is the qa_server
module; the base data (live config, preset "source") already exists. The files are written
past the save check, because the app without this feature refuses the -1.
"""

# Every setting the form did not show, unknown keys at every level, and what is easily "tidied up":
# empty and missing names, no Steam ID, true/false, 0 and -1. All of it is valid.
ENTRIES = [
    {"drivers": [
        {"playerID": "S1", "firstName": "", "lastName": "NoFirst", "shortName": "NOF", "driverCategory": 2,
         "nationality": 14, "futureKey": [1, None]},
        {"playerID": "", "firstName": "NoId", "lastName": "Driver", "nationality": 86}],
     "raceNumber": 5, "forcedCarModel": 3, "customCar": "a.json", "overrideDriverInfo": 1,
     "overrideCarModelForCustomCar": 0, "isServerAdmin": 1, "defaultGridPosition": -1, "ballastKg": 0,
     "futureKey": {"a": [1, None], "b": "x"}},
    {"overrideCarModelForCustomCar": -1, "customCar": "b.json",
     "drivers": [{"playerID": "", "lastName": "First Row", "nationality": -1}, {"futureKey": 2}]},
    {"drivers": [{"playerID": "S3"}]},
    {"drivers": [{"playerID": "S4", "nationality": 0}], "overrideDriverInfo": True,
     "overrideCarModelForCustomCar": True, "isServerAdmin": True, "defaultGridPosition": 0},
    {"drivers": [{"playerID": "S5", "nationality": 84}], "overrideDriverInfo": False,
     "overrideCarModelForCustomCar": False, "isServerAdmin": False, "raceNumber": -1, "restrictor": 0},
    {"drivers": [], "futureKey": "no drivers"},
]
BOP = [
    {"track": "spa", "carModel": 1, "futureKey": {"a": 1}},
    {"track": "monza", "carModel": 3, "ballastKg": 0, "restrictor": 5, "futureKey": None},
    {"restrictor": 2.5, "carModel": 99, "track": "some_new_track", "ballastKg": -40},
]
SESSIONS = [
    {"sessionType": "P", "futureKey": [1]},
    {"timeMultiplier": 0, "hourOfDay": 0, "sessionType": "Q", "dayOfWeekend": 2, "sessionDurationMinutes": 15,
     "futureKey": {"a": None}},
    {"sessionType": "R", "dayOfWeekend": 3, "hourOfDay": 14, "sessionDurationMinutes": 60, "timeMultiplier": 1},
]


def seed(qa):
    cfg = qa.DATA / "cfg"
    qa.put_json(cfg / "entrylist.json", {"futureTop": 1, "forceEntryList": 0, "entries": ENTRIES})
    qa.put_json(cfg / "bop.json", {"futureTop": 1, "entries": BOP})
    qa.put_json(cfg / "event.json", {
        "track": "spa", "ambientTemp": 24, "cloudLevel": 0.3, "rain": 0.1, "weatherRandomness": 2,
        "metaData": "", "futureTop": 1, "sessions": SESSIONS})

    # For the preview: one nationality differs, and more changes than are listed.
    first = ENTRIES[0]
    one = {**first, "drivers": [{**first["drivers"][0], "nationality": 2}, first["drivers"][1]]}
    qa.preset("one-change", "one-change", "One Change", {"entrylist": {"entries": [one, *ENTRIES[1:]]}})
    many = [{"drivers": [{"playerID": f"S{100 + i}", "firstName": "<b>Bold</b>"}], "raceNumber": i + 1} for i in range(60)]
    qa.preset("many-changes", "many-changes", "Many Changes", {"entrylist": {"entries": many}})
    qa.preset("names", "names", "Names", {
        "entrylist": {"entries": [
            {"drivers": [{"playerID": "S1"}], "customCar": "my_car.json", "overrideCarModelForCustomCar": -1},
            {"drivers": [{"playerID": "S2"}]}]},
        "event": {"track": "red_bull_ring", "sessions": [{"sessionType": "P", "hourOfDay": 9}]}})
