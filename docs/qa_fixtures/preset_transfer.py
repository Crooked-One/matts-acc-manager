"""Seed data for docs/preset-import-export-test-plan.md.

Loaded by `python3 docs/qa_server.py reset preset_transfer`. `qa` is the
qa_server module; the base data (live config, preset "source") already exists.
"""
import json


def seed(qa):
    source = qa.configs("SECRET", "spa", "GT3", 1, 23, 9700)
    qa.preset("network-only", "network-only", "Network Only", {"configuration": source["configuration"]})
    qa.preset("bop-error", "bop-error", "BoP Error", {"event": source["event"], "bop": {"_error": "Invalid JSON: QA"}})
    qa.preset("cup-a-b", "Cup A/B", "Cup A/B", {"event": source["event"]})
    (qa.DATA / "presets" / "unreadable.json").write_bytes("\ufeffnot json".encode("utf-16-le"))

    # Files to import: a friend's preset, and one that still holds server values.
    def doc(cfg: dict, name: str, label: str) -> bytes:
        return json.dumps({"format": "acc-manager-preset", "formatVersion": 1, "exportedAt": "2026-12-21T16:00:00+00:00",
                           "appVersion": "0.2.7", "preset": {"name": name, "label": label}, "configs": cfg},
                          indent=2, ensure_ascii=False).encode("utf-8")

    portable = {k: v for k, v in qa.configs("FRIEND", "suzuka", "GT2", 0, 31, 9900).items() if k != "configuration"}
    keep = ("carGroup", "safetyRatingRequirement", "racecraftRatingRequirement", "trackMedalsRequirement",
            "isRaceLocked", "isPrepPhaseLocked", "shortFormationLap", "formationLapType",
            "doDriverSwapBroadcast", "allowAutoDQ", "randomizeTrackWhenEmpty")
    portable["settings"] = {k: portable["settings"][k] for k in keep}
    (qa.FIXTURES / "valid.accpreset.json").write_bytes(doc(portable, "league-night", "League Night"))
    (qa.FIXTURES / "hostile-secrets.accpreset.json").write_bytes(
        doc(qa.configs("EVIL", "zolder", "GTC", 1, 99, 6666), "hostile", "Hostile"))
