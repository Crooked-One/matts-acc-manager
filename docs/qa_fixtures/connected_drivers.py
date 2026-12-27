"""Seed data for docs/connected-drivers-test-plan.md.

Loaded by `python3 docs/qa_server.py reset connected_drivers`. `qa` is the qa_server module; the base
data already exists. The files say what must not decide who is listed: an entry list with a blank row
and a reserved place, and a server log that is late and still counts 1 client. Who is really online
comes from the fake game container: `python3 docs/qa_server.py game join "Jane Doe" 64 36`.
"""


def seed(qa):
    live = qa.configs("LIVE", "monza", "GT4", 1, 17, 9500)
    live["entrylist"]["entries"].insert(0, {"drivers": [{"playerID": ""}], "raceNumber": -1, "forcedCarModel": -1,
                                            "overrideDriverInfo": 0, "isServerAdmin": 0})
    for name in ("event", "settings", "entrylist"):
        qa.put_json(qa.DATA / "cfg" / f"{name}.json", live[name])
        qa.put_json(qa.DATA / "cfg/current" / f"{name}.txt", live[name])
    (qa.DATA / "log/server.log").write_text(
        "1000: Server starting with version 256\n1900: New connection received 184\n2000: New connection request: id 0 Late Larry "
        "S76561190000000099 on car model 3\n2100: 1 client(s) online\n")
    qa.put_json(qa.DATA / "results/260101_200000_R.json", {"trackName": "monza"})
