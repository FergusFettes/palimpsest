# How much of a forest do its crowns remember?

**Decision.** Is it worth testing a second saved quantity per species alongside crown area for predicting cover after ten years?

From the repository root run `uv run --frozen python -m winnow.forest_memory > runs/forest.json` after creating `runs/`. A fresh run writes one JSON report to standard output and diagnostics to standard error. It needs no downloads beyond the locked dependencies.

## Design · building

Grow birch and oak for 20 years on three 32 × 32 invented islands in Palimpsest with Weald's light model, annual exchanges, float64, no deer and no random stand resets. Give each species 20% of habitable area where vigour reaches 0.1. Start with the opening rule for a 60-year mean reset interval. These are synthetic contrasts chosen to put different sizes on the same ground.

Fork the resulting forest three ways on the same island. **Intact** carries all tree size classes across. **Short** and **long** rebuild from crown area by species, habitat and cell using 10 and 300 years as the mean intervals between resets. Those assumptions determine the initial size mix only. Keep the spatial information fixed to isolate stand structure. This omits the normal zoom procedure's redistribution and 150 years of settling.

Repeat each branch with and without removing every birch at the fork. Use the same two future tree seeds for every branch. Record the sum of absolute opening crown errors across cells and species divided by total target crown area, since whole stems require rounding. Compare land means for canopy cover, basal area and stems per hectare at the fork, one year later and ten years later.

Compare the paired change from intact with the difference between the two intact draws on the same island. Check both the quiet trajectories and the loss of cover due to removal. These are deliberately contrasting reconstructions, with no claim that they sample the true frequency of forest structures.

## 28 December 2026 · building · [3374d07](3374d07.json)

**Test a second quantity.** Island 1 opens at 55.8% cover in all three cases. Behind those crowns stand 697 stems/ha in the reference, 4,446 in the short reconstruction and 268 in the long one. Ten years later the three covers are 65%, 100% and 50%. Try retaining stems per species alongside crowns before changing any history format.

Each row averages two future draws on the same ground. The gap is the absolute difference between intact draws. The last two columns subtract the paired intact continuation from the reconstruction. All differences are percentage points of canopy cover after ten years.

| Island | Treatment | Intact (%) | Draw gap | Short − intact | Long − intact |
|---|---|---:|---:|---:|---:|
| 1 | undisturbed | 65.36 | 0.02 | 34.64 | -15.37 |
| 1 | birch removed | 41.97 | 0.03 | 41.99 | -10.24 |
| 2 | undisturbed | 65.27 | 0.02 | 34.73 | -15.44 |
| 2 | birch removed | 42.06 | 0.03 | 42.10 | -10.33 |
| 3 | undisturbed | 64.22 | 0.04 | 35.78 | -15.28 |
| 3 | birch removed | 41.07 | 0.05 | 40.40 | -10.12 |

Removing birch cost the intact forests about 23 points of cover after a decade. Both reconstructions understated that loss. The short reconstruction reaches the 100% cover ceiling without removal, masking any further crown growth. The largest opening error in crown area was 0.46% or less for short and 1.65% or less for long.

These two assumed age distributions are a stress test of lost size information. The draw gap from two runs is only a scale for comparison. This experiment cannot estimate the error of a settled zoom in Britain.
