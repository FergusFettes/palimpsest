# palimpsest — agent instructions

Read these before changing models, parameters, or tests:
- Canonical protocol: `../wold/docs/protocol.md`
- House style: `../wold/docs/house-style.md`
- Shared cross-repo exposure ledger (maintained outside the public repository)

## Checks & tests

```sh
uv run pytest
uv run ruff check
uv run palimpsest provenance    # regenerates docs/numbers.md from records.yaml
```

- Keep hard runtime guards intact: **float64 only** for scientific runs, `<90%` peat coverage refusal, `growth_budget=light` requires explicit `sunshine`, and `tools/shock.py` config/ground hash checks.
- Distinguish numerical noise from capacity saturation: size GPU FP equivalence tolerances to measured reduction noise, and **retain** capacity-saturated runs (e.g., >3% full patches) for diagnosis before rerunning at higher capacity rather than discarding them.

## Data tiers (check the exposure ledger before opening anything)

- **Tier 1 (`dev-panel`, open & reusable — label results `building`):** 28 Neotoma pollen sites of England (`c3_1`, `c3_2`), England 2009–2021 & Scotland 2009–2020 fire records (`c1_3`, `c1_4`).
- **Tier 2 (`shut-confirmation` — DO NOT open until Tier 1 clears and candidate + analysis are frozen):**
  - Unlooked-at annual burned-area record (`c1_5`)
  - Wohlgemuth & Kramer 2015 Table 2; arXiv 2612.23307 (`docs/parked.md`)
- **Tier 3 (`sealed-release` — sacred, release-only):**
  - Nine pollen sites of England in landsim's holdout (`KEPT_SITES`, `checks/woods.py`): rows marked `kept`, which `counted` leaves out. Results of 3.1 and 3.2 from before 1 January 2027 scored on them
  - Scotland, Wales, Ireland, Man pollen + Birks arrival dates (`c3_4`)
  - Kept pinewood **observations** (e.g. Loch Arkaig, Glen Mallie). *Note:* synthetic parameter-sensitivity runs whose bounding box overlaps these coordinates do **not** breach the seal as long as zero pinewood observations are read.

## Profiles & ceremony

- Put upstream/coupled dev upgrades on a named `integration` profile; keep the release default pinned until paired coupled checks pass.
- Single-commit `building` probes during exploration (no binding stop-guillotines); strict two-commit pre-registered forecast → result for Tier-2/3 confirmation and default changes.
- Original verdicts stay verbatim; log revised thresholds/metrics as exploratory until tested prospectively.

## Winnow

[Winnow](winnow/README.md) has its own research agenda. Preserve its active questions during routine model work. When assigned to Winnow, work on the named decision until its stop date or a finding, then record the outcome. Keep calibration and species fixes in their home projects. Read the agenda before opening a new question.
