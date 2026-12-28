"""scripts/osm_places.py: OpenStreetMap extract -> place files for the admin loader (owner yes 14 Dec). Nothing invented; only the kinds the app shows."""
import importlib.util, json, pathlib

from app import travel as T

_p = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "osm_places.py"
_s = importlib.util.spec_from_file_location("osm_places", _p); O = importlib.util.module_from_spec(_s); _s.loader.exec_module(O)

XML = """<?xml version='1.0'?><osm>
<node id='1' lat='9.97' lon='76.28'><tag k='place' v='city'/><tag k='name' v='Kochi'/><tag k='is_in:state' v='Kerala'/></node>
<node id='2' lat='9.971' lon='76.281'><tag k='amenity' v='charging_station'/><tag k='socket:type2_combo' v='2'/><tag k='motorcar' v='yes'/><tag k='opening_hours' v='24/7'/></node>
<node id='3' lat='9.972' lon='76.282'><tag k='amenity' v='motorcycle_rental'/><tag k='name' v='Bike Hire'/><tag k='rental' v='scooter;motorcycle'/><tag k='charge' v='500 INR/day'/></node>
<node id='4' lat='9.973' lon='76.283'><tag k='amenity' v='restaurant'/></node>
<node id='5' lat='9.974' lon='76.284'><tag k='amenity' v='fuel'/><tag k='brand' v='Indian Oil'/><tag k='fuel:diesel' v='yes'/><tag k='fuel:octane_91' v='yes'/></node>
<node id='6' lat='9.975' lon='76.285'><tag k='shop' v='hairdresser'/><tag k='name' v='Cuts'/></node>
<node id='7' lat='28.6' lon='77.2'><tag k='amenity' v='hospital'/><tag k='name' v='Far Hospital'/></node>
<node id='8' lat='9.9761' lon='76.2861'/><node id='9' lat='9.9763' lon='76.2863'/>
<way id='20'><nd ref='8'/><nd ref='9'/><tag k='amenity' v='hospital'/><tag k='name' v='General Hospital'/><tag k='phone' v='0484 000000'/><tag k='website' v='ftp://x'/></way>
<node id='11' lat='9.9755' lon='76.2855'><tag k='amenity' v='veterinary'/><tag k='name' v='Animal Clinic'/></node>
<node id='10' lat='9.9' lon='76.2'><tag k='amenity' v='bar'/><tag k='name' v='Harbour Bar'/></node>
</osm>"""


def test_only_known_kinds_and_only_what_the_data_says(tmp_path):
    src = tmp_path / "x.osm"; src.write_text(XML); m = O.make(str(src), str(tmp_path / "out"), "2026-12-14")
    assert m["credit"].startswith("© OpenStreetMap contributors") and m["dataDate"] == "2026-12-14" and m["noTownNear"] == 1      # the Delhi hospital has no town in this extract
    f = json.loads((tmp_path / "out" / "kerala" / "district-not-in-the-data" / "kochi.json").read_text()); by = {p["id"]: p for p in f["places"]}
    assert f["area"] == "Kochi" and set(by) == {"n2", "n3", "n5", "n6", "w20", "n10", "n11"} and by["n6"]["kind"] == "salon"      # no name: the restaurant is left out
    assert by["n2"]["name"] == "Charging station" and by["n2"]["more"] == {"wheels": [4], "plugs": ["ccs2"]} and by["n2"]["hours"] == "24/7"
    assert by["n3"]["kind"] == "scooter_rental" and by["n3"]["more"] == {"wheels": [2], "rent": "500 INR/day"}
    assert by["n5"]["name"] == "Indian Oil" and by["n5"]["more"] == {"fuel": ["petrol", "diesel"]}
    assert by["w20"]["kind"] == "hospital" and abs(by["w20"]["lat"] - 9.9762) < 1e-4 and by["w20"]["phone"] and "site" not in by["w20"] and "more" not in by["w20"]
    assert f["places"][0]["id"] == "w20"      # what matters most comes first, so it stays when a town is over the limit
    assert m["states"]["Kerala"]["places"] == 7 and m["states"]["Kerala"]["kinds"]["bar"] == 1


def test_every_kind_the_script_writes_is_one_the_loader_takes(tmp_path, client, admin):
    kinds = O.AMENITY | O.TOURISM | O.SHOP | {"park", "garden", "dog_park", "beach", "peak", "station", "metro", "aerodrome", "speed_camera", "speed_breaker", "toll", "scooter_rental"} | {k for m in O.BUSINESS.values() for k in m.values()}
    assert not kinds - T.ALL_KINDS, sorted(kinds - T.ALL_KINDS)
    src = tmp_path / "x.osm"; src.write_text(XML); O.make(str(src), str(tmp_path / "out"), "2026-12-14")
    body = json.loads((tmp_path / "out" / "kerala" / "district-not-in-the-data" / "kochi.json").read_text())
    assert client.post("/admin/travel/places", headers=admin, json=body).status_code == 200      # the file is exactly what the admin loader reads
    gone = client.delete("/admin/travel/places?area=Kochi", headers=admin); assert gone.status_code == 200


def test_two_towns_with_one_name_stay_two(tmp_path):
    """Aurangabad is in Maharashtra and in Bihar: each keeps its own file and its own area name, so the loader never replaces one with the other."""
    import json, os, importlib.util
    spec = importlib.util.spec_from_file_location("osm_places", os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "osm_places.py")); o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)
    src = tmp_path / "x.osm"
    src.write_text("""<osm>
<node id='1' lat='19.87' lon='75.34'><tag k='place' v='city'/><tag k='name' v='Aurangabad'/><tag k='is_in:state' v='Maharashtra'/></node>
<node id='2' lat='24.75' lon='84.37'><tag k='place' v='town'/><tag k='name' v='Aurangabad'/><tag k='is_in:state' v='Bihar'/></node>
<node id='3' lat='19.88' lon='75.35'><tag k='amenity' v='hospital'/><tag k='name' v='City Hospital'/></node>
<node id='4' lat='24.76' lon='84.38'><tag k='amenity' v='hospital'/><tag k='name' v='Sadar Hospital'/></node>
</osm>""")
    out = tmp_path / "out"; o.make(str(src), str(out), "test")
    got = {}
    for root, _, files in os.walk(out):
        for n in files:
            if n == "manifest.json": continue
            with open(os.path.join(root, n)) as fh: f = json.load(fh)
            got[f["area"]] = [p["name"] for p in f["places"]]
    assert got == {"Aurangabad, Maharashtra": ["City Hospital"], "Aurangabad, Bihar": ["Sadar Hospital"]}


def test_a_private_pool_is_left_out_and_a_public_gym_is_kept():
    import os, importlib.util
    spec = importlib.util.spec_from_file_location("osm_places", os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "osm_places.py")); o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)
    from app import travel as T
    assert o.kind_of({"leisure": "swimming_pool", "access": "private"}) is None
    for k in ("fitness_centre", "sports_centre", "swimming_pool", "playground"): assert o.kind_of({"leisure": k}) == k and k in T.MORE["fit"][2] and k in T.ALL_KINDS


def test_a_big_city_is_split_into_files_and_nothing_is_cut(tmp_path):
    import json, os, importlib.util
    spec = importlib.util.spec_from_file_location("osm_places", os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "osm_places.py")); o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)
    o.PER_FILE = 3
    rows = "".join(f"<node id='{10 + i}' lat='9.97' lon='76.28'><tag k='amenity' v='hospital'/><tag k='name' v='H{i}'/></node>" for i in range(7))
    src = tmp_path / "x.osm"; src.write_text("<osm><node id='1' lat='9.97' lon='76.28'><tag k='place' v='city'/><tag k='name' v='Kochi'/></node>" + rows + "</osm>")
    out = tmp_path / "out"; m = o.make(str(src), str(out), "test"); got = {}
    for root, _, files in os.walk(out):
        for n in files:
            if n != "manifest.json": f = json.load(open(os.path.join(root, n))); got.setdefault(f["area"], []).append(len(f["places"]))
    assert {a: sorted(n) for a, n in got.items()} == {"Kochi": [1, 3, 3]} and m["extraFiles"] == 2 and sum(r["places"] for r in m["states"].values()) == 7      # 29 Dec: every file keeps the one name; the loader puts them together


def test_the_same_place_twice_is_one_pin():
    import os, importlib.util
    spec = importlib.util.spec_from_file_location("osm_places", os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "osm_places.py")); o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)
    a = {"id": "n1", "name": "Taj Cafe", "kind": "cafe", "lat": 27.17510, "lng": 78.04210}; b = {**a, "id": "w2", "name": " taj cafe", "lat": 27.17512}; c = {**a, "id": "n3", "kind": "restaurant"}
    assert [p["id"] for p in o.one_of_each([a, b, c])] == ["n1", "n3"]

def test_every_lawful_business_and_nothing_else():
    k = O.kind_of
    assert k({"shop": "tailor"}) == "tailor" and k({"office": "it"}) == "it_office" and k({"amenity": "school"}) == "school" and k({"shop": "car_repair"}) == "repair" and k({"amenity": "doctors"}) == "clinic"
    assert not any(k(t) for t in ({"shop": "alcohol"}, {"shop": "tobacco"}, {"shop": "weapons"}, {"amenity": "gambling"}, {"shop": "erotic"}, {"office": "government"}, {"office": "political_party"}, {"office": "religion"}, {"shop": "tailor", "access": "private"}))
    assert {x for _, v in T.BUSINESS.values() for x in v} <= {x for m in O.BUSINESS.values() for x in m.values()}      # every group has something behind it
