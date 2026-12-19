# Hardened Home hardware catalog

An open, community-maintained list of security and network hardware (cameras, access points,
switches, NVRs and so on) with specs taken from manufacturers' own datasheets. Every entry links to
its source.

The build turns `models/` into one file, [`catalog.json`](catalog.json), in the `hh-catalog/1` feed
format. The Hardened Home blueprint designer fetches that file on a schedule; anything else that can
read JSON can use it too.

- **Data:** CC BY 4.0 (`models/`, `catalog.json`). See [LICENSE-DATA.md](LICENSE-DATA.md).
- **Code:** MIT (`tools/`, `tests/`, `.github/`). See [LICENSE](LICENSE).
- **Add or fix a model:** [CONTRIBUTING.md](CONTRIBUTING.md).

No prices, no vendor photos or PDFs, and no value without a source.

## Layout

```
models/<manufacturer-slug>/<key>.json   one file per product (what contributors edit)
catalog.json                            generated feed (don't edit by hand)
tools/validate.py                       the rules; tools/build.py builds and checks the feed
tests/                                  unit tests for the validator
examples/                               a format example (not part of the catalog)
```

## Using the feed

Raw URL (once the repo is published):
`https://raw.githubusercontent.com/<owner>/<repo>/main/catalog.json`

In the designer: add a catalog source with that URL and leave **auto-apply off**, so each batch of
new, changed and removed models waits for review. The designer rejects feeds over 2 MB or 2,000
models; the build enforces the same limits. Fields the designer does not use (`source_url`,
`verified_on`) are ignored by it.

## Keeping this in step with the designer

The validator's ranges and device type keys mirror `blueprints/catalog_feed.py` and
`blueprints/catalog.py` in the designer app. If the designer adds a device type or changes a limit,
update `DEVICE_GROUPS` / `RANGES` / `PROTOCOLS` in `tools/validate.py` to match. The two projects share no code
on purpose.

## Maintainer notes

- `main` has a ruleset that blocks deleting the branch and force-pushing. It deliberately does
  **not** require pull requests: the `publish` job regenerates `catalog.json` after each merge and
  pushes it with the workflow token, and on a personal-account repo GitHub does not let Actions
  bypass a PR requirement. Outside contributors can't push here anyway; their PRs are validated by
  CI and merged by a maintainer.
- If the repo moves to an organization, or gains maintainers with write access, require PRs and the
  **validate** check on `main` and let GitHub Actions bypass the rule (or have `publish` open a PR).
