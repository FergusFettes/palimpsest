"""A copy of main whose history can be shown: no work address, no home folder, no private folder. Changes nothing here and sends nothing.

uv run python scripts/clean_history.py NEW_DIR "Name <address>"     git-filter-repo is fetched by uvx.
Commits get new marks. Old ones named in files and messages stay as written: NEW_DIR/.git/filter-repo/commit-map says which is which.
After weald's scripts/clean_history.py; palimpsest holds no sealed rows, so nothing is cut out of a table here."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

LEFT_OUT = (
    "data/raw",  # a lock and a list of checksums under a home folder's paths, committed once by mistake
    # scripts that run only on one laptop and one rented machine
    *("tools/arran/box", "tools/beech", "tools/clock", "tools/night"),
    *("tools/drop_test.sh", "tools/drop_table.py", "tools/fast_britain.sh", "tools/steps_table.sh"),
)
HOME = r"/(?:Users|home)/[A-Za-z][\w.-]*"
FOLDER = r"(?:(?:~|\$HOME|\$\{HOME\})/(?:orchestrator|worldtree|wkt|tmp)|\bworldtree/personal)/(?:[\w.-]+/)*"  # goes, and the file's own name stays
UNLICENSED = r"(8,500 and 8,000 BP: )[-\d][-\d, ]*\d(, against)"  # five sums in the words of one commit, from a climate file that states no licence
SESSION = r"/private/tmp/claude-\d+/(?:[\w.-]+/)*"  # a scratch folder of one of the agents


def git(at: Path, *how: str, said: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(at), *how], input=said, capture_output=True, check=True).stdout


def blobs(at: Path) -> dict[str, tuple[str, bytes]]:
    """Every file ever held, by its mark: one of its paths, and what it says."""
    paths = dict(row.split(" ", 1) for row in git(at, "rev-list", "--objects", "--all").decode().splitlines() if " " in row)
    raw, out, i = git(at, "cat-file", "--batch", said="\n".join(paths).encode()), {}, 0
    for mark, path in paths.items():
        end = raw.index(b"\n", i)
        _, kind, size = raw[i:end].split()
        i = end + int(size) + 2
        if kind == b"blob":
            out[mark] = path, raw[end + 1 : i - 1]
    return out


def people(at: Path) -> set[str]:
    tags = git(at, "for-each-ref", "--format=%(taggername) %(taggeremail)", "refs/tags").decode().splitlines()
    return set(git(at, "log", "--all", "--format=%an <%ae>%n%cn <%ce>").decode().splitlines()) | {t for t in tags if t.strip()}


def faults(at: Path, who: str, never: re.Pattern[bytes]) -> list[str]:
    """What must not be in the history of `at`, if any is."""
    held = blobs(at).values()
    out = [f"by {p}" for p in sorted(people(at) - {who})]
    out += sorted({f"left out, yet here: {p}" for p, _ in held if p.startswith(LEFT_OUT)})
    out += sorted({f"address or private folder in {p}" for p, text in held if never.search(text)})
    said = git(at, "log", "--all", "--format=%h %B%x00").split(b"\0")
    return out + [f"address or private folder in the words of {m.split()[0].decode()}" for m in said if never.search(m)]


def main(new: str, who: str) -> None:
    here, new = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip()), Path(new).resolve()
    if not re.fullmatch(r".+ <\S+@\S+>", who):
        sys.exit('say who as "Name <address>"')
    if new.exists():
        sys.exit(f"{new} is there already; give a new name")
    subprocess.run(["git", "clone", "-q", "--no-local", "--single-branch", "--branch", "main", str(here), str(new)], check=True)
    git(new, "remote", "remove", "origin")
    was = people(new)
    old = sorted({p[p.index("<") + 1 : -1] for p in was} - {who[who.index("<") + 1 : -1]})
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        words = f"regex:{SESSION}==>\nregex:{HOME}==>~\nregex:{FOLDER}==>\nregex:{UNLICENSED}==>\\1[left out: the source states no licence]\\2\n" + "".join(f"literal:{a}==>\n" for a in old)
        (t / "people").write_text("".join(f"{who} {p}\n" for p in sorted(was)))
        (t / "words").write_text(words)
        without = [x for p in LEFT_OUT for x in ("--path", p)]
        subprocess.run(["uvx", "git-filter-repo", "--force", "--quiet", "--preserve-commit-hashes", "--prune-empty", "never", *without, "--invert-paths", "--mailmap", t / "people", "--replace-text", t / "words", "--replace-message", t / "words"], cwd=new, check=True)
    n = [int(git(r, "rev-list", "--count", "main")) for r in (here, new)]
    a, b = (set(git(r, "-c", "core.quotePath=off", "ls-tree", "-r", "main").decode().splitlines()) for r in (here, new))
    print(f"commits {n[0]} before, {n[1]} after; of today's files changed or left out: {', '.join(sorted(x.split(chr(9))[1] for x in a - b)) or 'none'}")
    never = re.compile("|".join([SESSION, FOLDER, HOME, UNLICENSED, *map(re.escape, old)]).encode())
    bad = faults(new, who, never)
    print("\n".join(bad) if bad else "nothing found that must not be shown")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main(*sys.argv[1:])
