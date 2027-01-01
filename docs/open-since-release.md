# Open since the release

What was read before this repository was opened on 27 December 2026, and is not yet mended. This is a reading, not legal advice.

- **The pollen file.** `checks/data/pollen_england.csv`, 241 rows of 37 sites (nine of them kept back) made by `tools/pollen_sites.py`, is from the Neotoma Paleoecology Database, CC BY 4.0, and credited in `NOTICE`. Neotoma also asks for a table of each dataset, its DOI, first publication and constituent database. The file has site names only; the script reads the dataset numbers and drops them.
- **The Plant Atlas.** `src/palimpsest/models/native.py` quotes a few words each from the accounts of beech, lime and pine, with their addresses, and draws its regions by hand. No map or record is copied. Our own words would be better.
- **Runs that are not here.** `landsim`, a private forerunner, is named in checks 3.1 and 3.2, `checks/woods.py` and some of `tools/`; those need runs that are not in git. `tools/` holds records of what was run, and works in part only where our own runs are kept.
- **What needs raw maps.** Cells of 100 m and 250 m, recorded weather, dates of the past, bogs, rivers and finding a place by name. The page says so and offers only what the machine can do.
- **Old commit ids.** The history was rewritten once, to take out addresses, private folders and five figures whose source states no licence. Files and messages from before go on naming old ids; `docs/old-commits.txt` pairs them with the new. Old commits also pin wold, weald and wights by ids from before their own histories were cleaned, so they cannot be installed.
