"""Rebuild the practice-server map (40 stores, 14 zones, 7 suppliers) from a live log, in the
format of simulator.map_loader.load_runtime_map.   python build_map.py   -> map.json"""
import glob
import json
from pathlib import Path

HERE = Path(__file__).parent
RUNS = HERE.parents[3] / "runs" / "live"

zones, stores, suppliers = {}, {}, []
for folder in sorted(glob.glob(str(RUNS / "*-r1"))):
    for line in open(folder + "/events.jsonl"):
        event = json.loads(line)
        if event.get("kind") != "event":
            continue
        parsed = event.get("parsed") or {}
        if event["event"] == "zone-stats":
            for z in parsed["zones"]:
                zones[z["zoneId"]] = {"id": z["zoneId"], "name": z["zoneName"], "population": z["population"],
                                      "storeIds": sorted(s["storeId"] for s in z["stores"])}
        elif event["event"] == "market":
            for s in parsed["stores"]:
                stores.setdefault(s["storeId"], {})["shelfCapacity"] = s["shelfCapacity"]
    for line in open(folder + "/http.jsonl"):
        h = json.loads(line)
        reply = h.get("reply")
        if isinstance(reply, str):
            try:
                reply = json.loads(reply)
            except ValueError:
                continue
        if h["path"] == "/suppliers" and reply and not suppliers:
            suppliers = [{k: s[k] for k in ("id", "name", "pricePerUnit", "capacityPerTick")} for s in reply]
        elif h["path"].startswith("/stores/") and h["method"] == "GET" and reply:
            stores.setdefault(reply["id"], {}).update(name=reply["name"], shelfCapacity=reply["shelfCapacity"])

assert len(stores) == 40 and len(zones) == 14 and len(suppliers) == 7, (len(stores), len(zones), len(suppliers))
out = {"state": {"zones": [zones[i] for i in sorted(zones)],
                 "stores": [{"id": i, "name": stores[i]["name"]} for i in sorted(stores)]},
       "stores": [{"id": i, "shelfCapacity": stores[i]["shelfCapacity"]} for i in sorted(stores)],
       "suppliers": suppliers}
(HERE / "map.json").write_text(json.dumps(out))
print(f"40 stores, 14 zones, suppliers {[(s['pricePerUnit'], s['capacityPerTick']) for s in suppliers]}")
