"""Seed data for docs/track-car-lists-test-plan.md.

Loaded by `python3 docs/qa_server.py reset track_car_lists`. `qa` is the qa_server
module; the base data already exists. The live files hold 23 values that the lists
do not have, or that are absent, all of which the save check accepts. Everything
else is written the way the forms write it, so saving a form unchanged must not
change its file at all.
"""

HTML = "<img src=x onerror=window.PWN=1>"


def driver(n, **more):
    return {"playerID": f"S7656119800000{n:04d}", "firstName": f"Driver{n}", "lastName": "Test", "shortName": "TST", **more}


def entry(n, *drivers, **more):
    return {"drivers": list(drivers), "raceNumber": n, "overrideDriverInfo": 0, "isServerAdmin": 0, **more}


def seed(qa):
    live = qa.configs("LIVE", HTML, "LMP", 0, 17, 9500)
    event = live["event"]
    event.update(cloudLevel=0.37, weatherRandomness=9, metaData="", futureKey={"a": [1, None]})
    event["sessions"][0]["dayOfWeekend"] = 0
    del event["sessions"][1]["dayOfWeekend"]
    live["eventRules"] = {
        "qualifyStandingType": 7, "mandatoryPitstopCount": 1, "tyreSetCount": 4, "isRefuellingAllowedInRace": 1,
        "isRefuellingTimeFixed": 0, "isMandatoryPitstopRefuellingRequired": 0,
        "isMandatoryPitstopTyreChangeRequired": 0, "isMandatoryPitstopSwapDriverRequired": 0}
    live["entrylist"]["entries"] = [
        entry(1, driver(1, driverCategory=0), forcedCarModel=99),                    # both unlisted
        entry(2, driver(2, driverCategory=4), forcedCarModel=36),                    # listed by this design
        entry(3, driver(3)),                                                         # both absent
        entry(4, driver(4, driverCategory=7), driver(5, driverCategory=2), forcedCarModel=-1),
        entry(5, driver(6, driverCategory=2), forcedCarModel=0, customCar=HTML),     # 0 is a real car
    ]
    live["bop"] = {"futureKey": "keep", "entries": [
        {**row, "ballastKg": 1, "restrictor": 2} for row in (
            {"track": "red_bull_ring", "carModel": 99}, {"track": "monza_2020", "carModel": -1},
            {"track": "2024", "carModel": 0}, {"track": "", "carModel": 81}, {"track": " spa", "carModel": 36},
            {"carModel": 3}, {"track": "spa"}, {"track": "x" * 80, "carModel": 86}, {"track": HTML, "carModel": 3})]}
    for name, value in live.items():
        qa.put_json(qa.DATA / "cfg" / f"{name}.json", value)
    # What the running game server reports, for the dashboard.
    for name in ("event", "settings", "entrylist"):
        qa.put_json(qa.DATA / "cfg/current" / f"{name}.txt", live[name])

    # A preset with other unlisted values, and one with listed values only.
    qa.preset("unlisted", "unlisted", "Unlisted", {
        "settings": {"carGroup": "GT5"}, "event": {"track": "other_track", "cloudLevel": 0.25},
        "entrylist": {"entries": [entry(8, driver(8, driverCategory=0), forcedCarModel=98)]},
        "bop": {"entries": [{"track": "spa_2021", "carModel": 97, "ballastKg": 1, "restrictor": 2}]}})
    qa.preset("listed", "listed", "Listed", {
        "settings": {"carGroup": "GT3"}, "event": {"track": "spa", "cloudLevel": 0.3},
        "eventRules": {"qualifyStandingType": 1}})
