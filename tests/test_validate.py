import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from validate import load_models, slugify, validate_entry  # noqa: E402

BASE = {
    "key": "acme-cam-1", "type": "cam_dome", "manufacturer": "Acme", "name": "Cam 1",
    "source_url": "https://example.com/datasheet.pdf", "verified_on": "2026-01-31",
}


def entry(**kw):
    e = dict(BASE)
    e.update(kw)
    return {k: v for k, v in e.items() if v is not ...}


class EntryTests(unittest.TestCase):
    def test_minimal_entry_is_valid(self):
        self.assertEqual(validate_entry(entry()), [])

    def test_price_is_rejected(self):
        self.assertTrue(any("price" in p for p in validate_entry(entry(price=10))))

    def test_provenance_required(self):
        self.assertTrue(validate_entry(entry(source_url=...)))
        self.assertTrue(validate_entry(entry(verified_on=...)))

    def test_source_url_must_be_https(self):
        self.assertTrue(validate_entry(entry(source_url="http://example.com/x")))
        self.assertTrue(validate_entry(entry(source_url="https://user:pw@example.com/x")))

    def test_verified_on_must_be_a_real_past_date(self):
        self.assertTrue(validate_entry(entry(verified_on="2026-02-30")))
        self.assertTrue(validate_entry(entry(verified_on="2999-01-01")))
        self.assertTrue(validate_entry(entry(verified_on="20260131")))

    def test_unknown_type_and_field(self):
        self.assertTrue(validate_entry(entry(type="cam_nope")))
        self.assertTrue(validate_entry(entry(colour="red")))

    def test_field_must_suit_type(self):
        self.assertTrue(validate_entry(entry(type="net_switch", fov=90)))
        self.assertEqual(validate_entry(entry(fov=90, res_w=1920, res_h=1080)), [])

    def test_ranges_and_integers(self):
        self.assertTrue(validate_entry(entry(fov=0)))
        self.assertTrue(validate_entry(entry(fov=361)))
        self.assertTrue(validate_entry(entry(res_w=1920.5)))
        self.assertTrue(validate_entry(entry(poe_w=True)))
        self.assertTrue(validate_entry(entry(poe_w=float("nan"))))

    def test_radios(self):
        ap = entry(type="ap_ceiling", radios={"5": {"tx": 20, "gain": 4}})
        self.assertEqual(validate_entry(ap), [])
        self.assertTrue(validate_entry(entry(type="ap_ceiling", radios={"60": {"tx": 20}})))
        self.assertTrue(validate_entry(entry(type="ap_ceiling", radios={"5": {"tx": 99}})))

    def test_text_limits(self):
        self.assertTrue(validate_entry(entry(notes="x" * 201)))
        self.assertTrue(validate_entry(entry(name=" padded ")))

    def test_protocol(self):
        for ok in ("zigbee", "zwave", "thread", "matter", "wifi", "bluetooth"):
            self.assertEqual(validate_entry(entry(type="sm_lock", protocol=ok)), [], ok)
        self.assertEqual(validate_entry(entry(type="cam_dome", protocol="wifi")), [])  # any type may carry one
        for bad in ("Zigbee", "z-wave", "", 5, ["zigbee"]):
            self.assertTrue(validate_entry(entry(protocol=bad)), repr(bad))

    def test_not_an_object(self):
        self.assertTrue(validate_entry([]))


class LoadTests(unittest.TestCase):
    def write(self, root, rel, data):
        p = Path(root) / "models" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def test_valid_tree(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "acme/acme-cam-1.json", entry())
            entries, problems = load_models(Path(d))
            self.assertEqual(problems, [])
            self.assertEqual(len(entries), 1)

    def test_layout_rules(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "wrong/acme-cam-1.json", entry())
            self.write(d, "acme/other-name.json", entry(key="acme-cam-2"))
            self.write(d, "acme/nokeyprefix.json", entry(key="nokeyprefix"))
            _, problems = load_models(Path(d))
            self.assertEqual(len({p.split(":")[0] for p in problems}), 3)

    def test_duplicate_key(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "acme/acme-cam-1.json", entry())
            self.write(d, "acme/sub/acme-cam-1.json", entry())
            _, problems = load_models(Path(d))
            self.assertTrue(problems)

    def test_bad_json(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "acme/acme-cam-1.json", "{not json")
            _, problems = load_models(Path(d))
            self.assertTrue(any("not valid" in p for p in problems))

    def test_slugify(self):
        self.assertEqual(slugify("TP-Link  (Omada)"), "tp-link-omada")


if __name__ == "__main__":
    unittest.main()
