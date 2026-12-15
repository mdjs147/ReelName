"""Run on the host against the loopback-only published port."""
import json
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

base = "http://127.0.0.1:8776"
for n in range(90):
    try:
        with urlopen(base + "/health", timeout=4) as res:
            assert json.load(res) == {"ready": True, "version": "1.3.0", "model": "R283"}
        break
    except OSError:
        time.sleep(1)
else:
    raise RuntimeError("Service did not start")


def post(obj):
    request = Request(base + "/parse", json.dumps(obj).encode("ascii"), {"Content-Type": "application/json"})
    with urlopen(request, timeout=25) as res:
        return json.load(res)


rows = [
    {"filename": "Example.Show.S02E03-E05.1080p.mkv"},
    {"filename": "News.2025.12.14.1080p.mkv"},
    {"filename": "07.mkv", "parent": "Green Lake/Season 02"},
    {"filename": "[制作组][银河机甲3][Galaxy Racer 3][2021][12][GB][1080P].mp4"},
    {"filename": "[Anime Time] Series no Mayo - 12.5.mkv"},
]
items = post({"items": rows})["results"]
assert items[0]["title"] == "Example Show" and items[0]["episodes"] == [3, 4, 5] and items[0]["season"] == 2
assert items[1]["airDate"] == "2025-12-14"
assert items[2]["episodes"] == [7] and items[2]["season"] == 2
assert items[3]["aliases"] == ["Galaxy Racer 3"] and items[3]["title"] == "银河机甲3"
assert items[4]["episodes"] == [12.5]
assert [post(i) for i in rows] == items
for invalid in [{"items": rows * 26}, {"filename": 2}, {"items": []}]:
    try:
        post(invalid)
    except HTTPError as err:
        assert err.code == 400
    else:
        raise AssertionError("Invalid request accepted")
assert post(rows[0]) == items[0]
print("HTTP health, parent, dates, multi-episodes, aliases, decimal ordinals, batch parity and errors OK")
