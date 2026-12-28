# How much of a forest do its crowns remember?

**Decision.** Is it worth testing a second saved quantity per species alongside crown area for predicting cover after ten years?

From the repository root run `uv run --frozen python -m winnow.forest_memory > runs/forest.json` after creating `runs/`. A fresh run writes one JSON report to standard output and diagnostics to standard error. It needs no downloads beyond the locked dependencies.

## Design · building

Grow birch and oak for 20 years on three 32 × 32 invented islands in Palimpsest with Weald's light model, annual exchanges, float64, no deer and no random stand resets. Give each species 20% of habitable area where vigour reaches 0.1. Start with the opening rule for a 60-year mean reset interval. These are synthetic contrasts chosen to put different sizes on the same ground.

Fork the resulting forest three ways on the same island. **Intact** carries all tree size classes across. **Short** and **long** rebuild from crown area by species, habitat and cell using 10 and 300 years as the mean intervals between resets. Those assumptions determine the initial size mix only. Keep the spatial information fixed to isolate stand structure. This omits the normal zoom procedure's redistribution and 150 years of settling.

Repeat each branch with and without removing every birch at the fork. Use the same two future tree seeds for every branch. Record the sum of absolute opening crown errors across cells and species divided by total target crown area, since whole stems require rounding. Compare land means for canopy cover, basal area and stems per hectare at the fork, one year later and ten years later.

Compare the paired change from intact with the difference between the two intact draws on the same island. Check both the quiet trajectories and the loss of cover due to removal. These are deliberately contrasting reconstructions, with no claim that they sample the true frequency of forest structures.
