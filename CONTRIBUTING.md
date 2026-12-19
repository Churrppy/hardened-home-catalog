# Contributing a model

One product = one small JSON file at `models/<manufacturer-slug>/<key>.json`.

## The rules that matter

1. **Facts from a source, nothing else.** Every value must come from the manufacturer's datasheet or
   product page, and that page goes in `source_url` (https). Put the date you checked it in
   `verified_on` (`YYYY-MM-DD`). **If you don't know a value, leave the field out.** Do not estimate,
   round up, or copy a "typical" figure from a similar model. A missing value is fine; a wrong one
   is not.
2. **No prices.** Prices change and belong to whoever sells the product. `price` is rejected.
3. **No copied assets.** Don't add datasheet PDFs, photos, logos or pasted marketing copy. Link
   instead. Keep `notes` short and in your own words (200 characters max).
4. **Keys are permanent.** `key` identifies the model in people's libraries. Renaming it makes
   every downstream library see "removed" plus "new". Fix typos in the other fields instead.

## File layout

- Folder: the manufacturer name lower-cased with runs of other characters turned into `-`
  (`TP-Link` → `tp-link`, `Ubiquiti Inc.` → `ubiquiti-inc`).
- File and `key`: `<manufacturer-slug>-<model>` using lowercase letters, digits, `.`, `_`, `-`,
  e.g. `models/acme/acme-dome-4k.json` with `"key": "acme-dome-4k"`. The file name must be `<key>.json`.

## Fields

Always: `key`, `type`, `manufacturer`, `name`, `source_url`, `verified_on`. Optional everywhere:
`notes`, `poe_w`, `protocol`. Then, by `type`:

| Type | Extra fields |
|---|---|
| `cam_*` (turret, dome, bullet, ptz, doorbell) | `fov` (°, 1–360), `range_m` (0.1–500), `res_w`, `res_h` (whole px), `bitrate_mbps` (0–1000) |
| `ap_*` (ceiling, wall, outdoor, mesh) | `radios`: `{"2.4": {"tx": dBm, "gain": dBi}, "5": {...}, "6": {...}}`. Omit a band the AP lacks |
| `net_switch`, `net_switch_poe` | `ports` (1–512), `poe_budget_w` (0–10000) |
| `net_nvr` | `storage_tb` (0–10000) |
| any other type | none |

`protocol` is the radio the device uses to reach its hub: `zigbee`, `zwave`, `thread`, `matter`,
`wifi` or `bluetooth`. Set it for wireless devices and hub adapters when the manufacturer's page
states the protocol. Put details the field can't carry (Z-Wave series or Long Range, Zigbee 3.0,
the region the model is sold for) in `notes`; Z-Wave radios are region-specific, so say which.

Units: `ports` is the total physical port count as the product page counts it (RJ45 plus SFP; a
combo RJ45/SFP slot counts once). If the page's own figures don't agree on a total, leave `ports`
out and quote the page title in `notes`. `poe_budget_w` is the total PoE budget as printed; if the
page calls it "up to" or lab-tested, say so in `notes`. `poe_w` is the device's PoE draw in watts. `bitrate_mbps` is a recording bitrate; only enter
it if the manufacturer publishes one for a stated setting, and say which setting in `notes`.
Allowed `type` values are listed in `tools/validate.py`. See [examples/example-model.json](examples/example-model.json).

## Checking your change

```
python tools/build.py --out NUL        # validate everything (Windows)
python tools/build.py --out /dev/null  # validate everything (macOS / Linux)
python -m unittest discover -s tests   # the validator's own tests
```

`build.py` prints every problem with the file it is in. CI runs the same checks on your pull request.
Don't edit `catalog.json` by hand or in a PR; it is regenerated automatically when your PR is merged.

## Reviewing

Reviewers check each value against the linked source. A PR that adds a value the source doesn't
show will be asked to remove it.
