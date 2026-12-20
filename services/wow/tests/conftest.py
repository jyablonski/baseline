import copy
import json
import re
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
# hitTypes of a missed, dodged or parried hit.
AVOIDED = {0, 7, 8}


@pytest.fixture
def raid():
    return json.loads((FIXTURES / "raid.json").read_text())


class FakeClient:
    """Answers each query from the raid fixture by what the query asks for, the way
    the real API would, and records every call. `throttle_on` raises Throttled on a
    report code's metadata request, to stop a run part way."""

    host = "forever.warcraftlogs.com"

    def __init__(self, raid, throttle_on=None):
        self.raid = copy.deepcopy(raid)
        self.throttle_on = throttle_on
        self.calls = []

    def gql(self, query, variables=None):
        from wcl import Throttled

        v = variables or {}
        self.calls.append((query, v))
        r = self.raid
        if "reports(guildID" in query:
            return r["listing"]
        if "masterData" in query:
            if v["c"] == self.throttle_on:
                raise Throttled(600)
            meta = copy.deepcopy(r["meta"])
            listed = next(
                (x for x in r["listing"]["reportData"]["reports"]["data"] if x["code"] == v["c"]),
                None,
            )
            if listed:
                meta["reportData"]["report"].update(
                    title=listed["title"], startTime=listed["startTime"]
                )
            return meta
        if "playerDetails" in query:
            return r["players"]
        if "abilityID:" in query:
            return r["bands"]
        if aliased := re.findall(
            r"(\w\d+): events\(startTime:(\d+), endTime:(\d+), dataType:(\w+), "
            r"hostilityType:\w+, limit:(\d+)",
            query,
        ):
            # Pull starts: one window of events per alias, the first `limit` of them.
            return {
                "reportData": {
                    "report": {
                        alias: {
                            "data": sorted(
                                (
                                    e
                                    for e in r["events"].get(data_type, [])
                                    if int(start) <= e["timestamp"] <= int(end)
                                ),
                                key=lambda e: e["timestamp"],
                            )[: int(limit)]
                        }
                        for alias, start, end, data_type, limit in aliased
                    }
                }
            }
        if "events(" in query:
            data = r["events"].get(v["d"], [])
            # Honour `ability.id in (...)` the way the API does.
            if m := re.search(r"ability\.id in \(([\d,]+)\)", v.get("x") or ""):
                ids = {int(i) for i in m.group(1).split(",")}
                data = [e for e in data if e.get("abilityGameID") in ids]
            if m := re.search(r'type = "(\w+)"', v.get("x") or ""):
                data = [e for e in data if e.get("type") == m.group(1)]
                # Like the API: `type = "damage"` drops missed, dodged and parried hits.
                data = [e for e in data if e.get("hitType") not in AVOIDED]
            return {"reportData": {"report": {"events": {"data": data, "nextPageTimestamp": None}}}}
        if "table(" in query:
            return {"Buffs": r["buffs"], "Deaths": r["deaths"]}[v["d"]]
        raise AssertionError(f"unexpected query: {query}")


@pytest.fixture
def fake_client(raid):
    return FakeClient(raid)
