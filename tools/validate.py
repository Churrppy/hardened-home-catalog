"""Validate catalog model files (stdlib only).

The rules mirror the designer's feed importer (schema "hh-catalog/1"), but are stricter on purpose:
unknown fields, fields that do not apply to the device type, and entries without provenance are errors
here, even though the designer would silently ignore them. If the designer's limits change, change
RANGES / the caps below to match (the README says where to look).

Layout enforced:  models/<manufacturer-slug>/<key>.json
  - <manufacturer-slug> is the slug of the entry's "manufacturer"
  - <key> equals the entry's "key" and starts with "<manufacturer-slug>-"
"""

from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

FEED_SCHEMA = "hh-catalog/1"
MAX_ENTRIES = 2000          # the designer refuses feeds with more models
MAX_FEED_BYTES = 2 * 1024 * 1024  # ...or larger than 2 MB

# Device type keys the designer understands that make sense for a hardware catalog -> spec group.
# Keep in step with blueprint-app/blueprints/catalog.py (DEVICE_TYPES, spec_group).
DEVICE_GROUPS = {
    "cam_turret": "camera", "cam_dome": "camera", "cam_bullet": "camera", "cam_ptz": "camera", "cam_doorbell": "camera",
    "ap_ceiling": "ap", "ap_wall": "ap", "ap_outdoor": "ap", "ap_mesh": "ap",
    "net_switch_poe": "switch", "net_switch": "switch",
    "net_nvr": "nvr",
    "net_modem": None, "net_gateway": None, "net_ups": None, "net_patch": None, "net_hub": None, "net_jack": None,
    "iot_hub": None, "iot_plug": None, "iot_thermostat": None, "iot_tv": None, "iot_speaker": None, "iot_generic": None,
    "sm_lock": None, "sm_contact": None, "sm_motion": None, "sm_smoke": None, "sm_leak": None,
    "sm_light": None, "sm_garage": None, "sm_siren": None, "sm_keypad": None,
}
WIFI_BANDS = ("2.4", "5", "6")
# Radio protocols the designer accepts in a feed's "protocol" field. Keep in step with PROTOCOLS in
# blueprint-app/blueprints/catalog.py.
PROTOCOLS = ("zigbee", "zwave", "thread", "matter", "wifi", "bluetooth")

REQUIRED = ("key", "type", "manufacturer", "name", "source_url", "verified_on")
COMMON = {"key", "type", "manufacturer", "name", "notes", "poe_w", "protocol", "source_url", "verified_on"}
GROUP_FIELDS = {
    "camera": {"fov", "range_m", "res_w", "res_h", "bitrate_mbps"},
    "ap": {"radios"},
    "switch": {"ports", "poe_budget_w"},
    "nvr": {"storage_tb"},
}
# field -> (min, max, must_be_integer)
RANGES = {
    "poe_w": (0, 1000, False),
    "ports": (1, 512, True), "poe_budget_w": (0, 10000, False),
    "storage_tb": (0, 10000, False),
    "bitrate_mbps": (0, 1000, False), "fov": (1, 360, False), "range_m": (0.1, 500, False),
    "res_w": (1, 20000, True), "res_h": (1, 20000, True),
}
TEXT_LIMITS = {"key": 80, "manufacturer": 60, "name": 80, "notes": 200}
KEY_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate_entry(raw) -> list[str]:
    """Return a list of problems with one entry (empty list = valid)."""
    if not isinstance(raw, dict):
        return ["entry is not a JSON object"]
    problems: list[str] = []

    dtype = raw.get("type")
    if dtype not in DEVICE_GROUPS:
        problems.append(f"unknown type {dtype!r}")
        group = None
    else:
        group = DEVICE_GROUPS[dtype]

    allowed = COMMON | GROUP_FIELDS.get(group, set())
    for f in sorted(set(raw) - allowed):
        if f == "price":
            problems.append("price is not allowed: the public catalog holds datasheet facts only")
        elif dtype in DEVICE_GROUPS:
            problems.append(f"field {f!r} is not valid for type {dtype!r}")
        else:
            problems.append(f"unknown field {f!r}")

    for f in REQUIRED:
        if raw.get(f) in (None, ""):
            problems.append(f"{f} is required")

    for f, limit in TEXT_LIMITS.items():
        v = raw.get(f)
        if v is None:
            continue
        if not isinstance(v, str):
            problems.append(f"{f} must be text")
        elif v != v.strip() or "\x00" in v:
            problems.append(f"{f} has leading/trailing whitespace or a NUL character")
        elif len(v) > limit:
            problems.append(f"{f} is longer than {limit} characters")

    protocol = raw.get("protocol")
    if protocol is not None and not (isinstance(protocol, str) and protocol in PROTOCOLS):
        problems.append(f"protocol must be one of: {', '.join(PROTOCOLS)}")

    key = raw.get("key")
    if isinstance(key, str) and key and not KEY_RE.match(key):
        problems.append("key must be lowercase letters, digits, '.', '_' or '-', starting with a letter or digit")

    for f, (lo, hi, integer) in RANGES.items():
        if f not in raw or raw[f] is None:
            continue
        v = raw[f]
        if not _is_number(v):
            problems.append(f"{f} must be a number")
        elif integer and not isinstance(v, int):
            problems.append(f"{f} must be a whole number")
        elif not lo <= v <= hi:
            problems.append(f"{f} must be between {lo:g} and {hi:g}")

    if "radios" in raw and raw["radios"] is not None:
        radios = raw["radios"]
        if not isinstance(radios, dict):
            problems.append("radios must be an object")
        else:
            for band, r in radios.items():
                if band not in WIFI_BANDS:
                    problems.append(f"radios has unknown band {band!r} (use {', '.join(WIFI_BANDS)})")
                elif not isinstance(r, dict) or set(r) - {"tx", "gain"}:
                    problems.append(f"radios[{band}] must be an object with only 'tx' and 'gain'")
                else:
                    for f, lo, hi in (("tx", -10, 40), ("gain", -10, 30)):
                        v = r.get(f)
                        if v is None:
                            continue
                        if not _is_number(v) or not lo <= v <= hi:
                            problems.append(f"radios[{band}].{f} must be a number between {lo} and {hi}")

    url = raw.get("source_url")
    if isinstance(url, str) and url:
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname:
            problems.append("source_url must be an https:// link to the datasheet or manufacturer page")
        elif parts.username or parts.password:
            problems.append("source_url cannot contain a username or password")
    elif url not in (None, ""):
        problems.append("source_url must be text")

    when = raw.get("verified_on")
    if isinstance(when, str) and when:
        try:
            d = date.fromisoformat(when)
            if len(when) != 10:
                raise ValueError
            if d > date.today():
                problems.append("verified_on is in the future")
        except ValueError:
            problems.append("verified_on must be a date like 2026-01-31")
    elif when not in (None, ""):
        problems.append("verified_on must be text like 2026-01-31")

    return problems


def load_models(root: Path):
    """Read every models/**/*.json under `root`. Returns (entries, problems); problems are 'path: message'."""
    models_dir = Path(root) / "models"
    entries: list[dict] = []
    problems: list[str] = []
    seen: dict[str, Path] = {}
    if not models_dir.is_dir():
        return entries, [f"{models_dir}: folder is missing"]

    for path in sorted(models_dir.rglob("*.json")):
        rel = path.relative_to(root).as_posix()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            problems.append(f"{rel}: not valid UTF-8 JSON ({exc})")
            continue
        file_problems = validate_entry(raw)

        if isinstance(raw, dict):
            maker, key = raw.get("manufacturer"), raw.get("key")
            parts = path.relative_to(models_dir).parts
            if len(parts) != 2:
                file_problems.append("file must be at models/<manufacturer-slug>/<key>.json")
            elif isinstance(maker, str) and maker:
                slug = slugify(maker)
                if parts[0] != slug:
                    file_problems.append(f"folder must be {slug!r} (the slug of manufacturer {maker!r})")
                if isinstance(key, str) and key:
                    if not key.startswith(slug + "-"):
                        file_problems.append(f"key must start with {slug + '-'!r}")
                    if path.stem != key:
                        file_problems.append(f"file name must be {key}.json")
            if isinstance(key, str) and key:
                if key in seen:
                    file_problems.append(f"duplicate key {key!r} (also in {seen[key]})")
                else:
                    seen[key] = rel

        if file_problems:
            problems.extend(f"{rel}: {p}" for p in file_problems)
        else:
            entries.append(raw)

    if len(entries) > MAX_ENTRIES:
        problems.append(f"catalog has {len(entries)} models; the designer accepts at most {MAX_ENTRIES}")
    return entries, problems
