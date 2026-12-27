# What stands between palimpsest and a release

Checked on 26 December 2026 at `11c43c4`, over that day's files and the history of every branch on GitHub (768 commits, 741 of them on main). Licence pages were read that day. This is a reading, not legal advice. Nothing was rewritten, pushed or published.

## Must be settled first

### 1. wights is private

- **weald is done:** public since 27 December 2026, and taken from its `https://` address. wold comes from PyPI as `wold-ground`.
- **wights** may stay private. It is the extra `deer`, and without it worlds have no deer or wolves. But `uv.lock` names its private address, and `uv lock` run by a stranger will fail on it. Opening wights, or leaving the extra out of the public `pyproject.toml`, clears that.

### 2. The Canadian fire equations

- **Holds it:** `_dry`, `_wind`, `_canadian` and the ellipse in `src/palimpsest/models/fire.py`.
- **Found:** `docs/sources.tsv` says the equations were "read from the code of cffdrs", which is under GPL-2. Equations and constants published in the FWI and FBP reports are not anybody's code, but a translation of cffdrs' code would be, and could not go out under Apache-2.0. The code here is short and laid out in its own way; it was not compared with cffdrs line by line.
- **Clears it:** hold each equation against the reports (Van Wagner 1987; Forestry Canada 1992, ST-X-3; Wotton et al. 2009, GLC-X-10), cite those, and mend anything that follows cffdrs' code and not the report.

### 3. The history

- **Work address:** every commit on every branch has a work address as author and committer, and `pyproject.toml` had it until today.
- **Home folder:** in old `pyproject.toml`, `uv.lock` and `tools/rannoch/dams.py`, and in `data/raw/.hashes.json`, committed by mistake in `04d6985` and taken out when that branch was merged.
- **Private folders:** `~/worldtree`, `~/tmp`, `~/wkt`, `~/orchestrator` and agents' scratch folders in old files; `~/orchestrator` in the words of commits too.
- **Inside talk:** some 34 lines of commit messages name the librarian and 66 the orchestrator. The cleaner leaves them.
- **Secrets:** none found by pattern: keys, tokens, passwords, private keys, addresses of machines.
- **Large files:** none. The largest is the built page, 391 KB.
- **Sealed data:** none found, today or in the history.

**The cleaner is `scripts/clean_history.py`**, after weald's (tried on 26 December 2026: 740 commits in, 740 out, three seconds, nothing found afterwards). It copies main to a new folder and changes nothing here:

```
uv run python scripts/clean_history.py ../palimpsest-clean "Name <address>"
```

- **Only main goes.** `feat/rannoch-boxes` is merged, and with it `feat/ground-holds`, `feat/rannoch-singles` and `feat/rannoch-entry`, which it holds. Three are left for the old repository: `feat/rannoch-curve`, a forecast whose runs were replaced by those on mended bracken; `feat/notes`, half done and not tested; `feat/ground-view`, 711 commits behind, 19 files in conflict.
- **Old pins stay as written.** Old commits name commits of wold and weald from before their own histories were cleaned, so they cannot be installed.

## Should be mended

### 4. Credits: settled

`NOTICE` names everyone whose data or code comes with palimpsest or is drawn by it, wold's whole list and the licences of Svelte and esm-env among them, and goes into the package. The page names them on the map of Britain and in "What this world rests on". **Left:** the Scottish fire records' own page and licence (checks 1.3 and 1.4, `tools/fire_record.py`).

### 5. The pollen file

- **Holds it:** `checks/data/pollen_england.csv`, 241 rows of 37 sites, made by `tools/pollen_sites.py`.
- **Origin and licence:** Neotoma Paleoecology Database, CC BY 4.0, confirmed on its site. It may be redistributed with credit.
- **No sealed site is in it.** By their coordinates all 37 are in England or on the shelf off it; Scotland, Wales, Ireland and Man, which are shut, are absent. Checks 3.1 and 3.2 use every row and have been scored.
- **Owed:** Neotoma asks for a table that names each dataset, its DOI, its first publication and its constituent database. The file has site names only. The script reads the dataset numbers and drops them, so it can write them out where the raw files are.

### 6. The Plant Atlas

`src/palimpsest/models/native.py` quotes a few words each from the accounts of beech, lime and pine, gives the address of 14 accounts, and draws its regions by hand. No map or record of the Atlas is copied. No page of terms was found on its site. Short, credited quotations are a small risk; putting them in our own words would end it.

### 7. Names only we understand

- **Notes nobody else can open:** no longer named, and nor is the librarian, outside this file.
- **`landsim`**, a private forerunner, is named in checks 3.1 and 3.2, `checks/woods.py` and seven files of `tools/`. Checks 3.1 and 3.2 also need runs that are not in git.
- **`tools/`:** scripts for one laptop and one rented machine, with `/work/...` paths. They no longer name a home folder, but few would run for anyone else. Simplest is to leave `arran/box`, `beech`, `clock`, `night` and `drop_test.sh` out of the copy.

### 8. What a stranger gets

- **The first try works,** tried on 27 December 2026 in Chrome with nothing but the published data (181 MB, fetched once): the page opened blank where no history of Britain is kept, and now asks for a place; Glen Affric at 1 km then grew.
- **Not without raw maps and records:** cells of 100 m and 250 m, recorded weather, dates of the past, bogs, rivers and finding a place by name. The page says so and offers only what the machine can do. A world asked to have recorded weather is still refused where there is none.
- `.github/workflows/quick.yaml` runs nightly since 27 December 2026, without deer.

## Done on 26 December 2026

- Apache-2.0 `LICENSE`, licence and author in `pyproject.toml`, no address.
- wold from PyPI. A saved run now names wold by its version where it named a commit.
- wights is an extra; the tests about deer are left out without it.
- Home folders and private paths are out of today's files. Outside files are named by variables, listed in `README.md`.
- The national store and the river lines fall back on wold's published data. The river lines there have the very checksum palimpsest was tested with.
- Lint rules, a pre-commit file and a workflow, as weald has them.

## On the day

1. Settle items 1 and 2, write the credits, and merge what should go.
2. `git bundle create ../palimpsest-before-clean.bundle --all`, and `git bundle verify` it.
3. Run the cleaner; it must say "nothing found that must not be shown". Run the tests in the copy.
4. Copy `.git/filter-repo/commit-map` to `docs/old-commits.txt` in the copy and commit it, for files and messages go on naming old marks.
5. Rename the old GitHub repository to `palimpsest-archive` and keep it private. Push the copy to a new `palimpsest`. A force-push over the old one will not do: GitHub goes on serving old commits by their marks.
6. Every other clone must be cloned afresh. One push from an old clone brings the old history back.

## Yours alone

Whether to publish, under which name, and with which history.
