# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Lists every function and method of Stim's library that has no counterpart by name in the port.

Run from the repository root: python3 -I tools/port_inventory.py [--raw | --check]
Needs universal-ctags and STIM_SOURCE (default third_party/stim).
"""
import collections, glob, os, re, subprocess, sys

S = os.environ.get("STIM_SOURCE", "third_party/stim") + "/src/stim"


def stim_items():
    files = [os.path.relpath(p, S) for p in glob.glob(S + "/**/*", recursive=True)
             if re.search(r"\.(h|cc|inl)$", p)
             and not re.search(r"\.(test|perf|pybind)\.|/py/|/diagram/|/test_util", p)]
    out = subprocess.run(["ctags", "--language-force=C++", "--kinds-C++=fp", "--fields=+neS", "-f", "-"]
                         + sorted(files), cwd=S, capture_output=True, text=True, check=True,
                         stdin=subprocess.DEVNULL).stdout
    items = set()
    for line in out.splitlines():
        f = line.split("\t")
        name, path = f[0], f[1]
        cls = ""
        for x in f:
            m = re.match(r"(struct|class):(.*)", x)
            if m:
                cls = m.group(2).split("::")[-1].split("<")[0]
        items.add((re.sub(r"\.(h|cc|inl)$", "", path), cls, name))
    return items


def port_names():
    by_stem, everywhere = collections.defaultdict(set), set()
    for p in glob.glob("src/**/*.r[ts]", recursive=True):
        stem = re.sub(r"\.r[ts]$", "", p.replace("src/stim/", "").replace("src/", ""))
        for n in re.findall(r"\bfn\s+(?:r#)?(\w+)", open(p).read()):
            by_stem[stem].add(n.lower())
            everywhere.add(n.lower())
    return by_stem, everywhere


def main():
    items = stim_items()
    by_stem, everywhere = port_names()
    # Anonymous namespaces, constructors and destructors are not functions to port (Rattle has `new` and `Drop`).
    items = {i for i in items if not i[2].startswith("__anon") and i[2].lstrip("~") != i[1]
             and not (i[1] == "" and i[0] + i[2] == "")}
    items = {(a, "" if b == "stim" or b.startswith("impl_") else b, c) for a, b, c in items}
    missing = sorted(i for i in items if i[2].lower() not in by_stem[i[0]])
    if "--raw" in sys.argv:
        print(len(items), "items;", len(missing), "with no fn of that name in the matching file")
        grouped = collections.defaultdict(list)
        for stem, cls, name in missing:
            mark = "" if name not in everywhere else "~"
            grouped[stem].append(mark + (cls + "." if cls else "") + name.replace("operator ", "op"))
        for stem, names in grouped.items():
            print(stem, ":", " ".join(names))
        return
    report(items, missing, "--check" in sys.argv)


def report(items, missing, check):
    """Writes the list, or with `--check` holds it against `docs/PORT-INVENTORY.md`. Fails if a function is
    undecided, a named place is not there, or (with `--check`) the file is not what the port gives now."""
    import port_disposition as d

    bad, undecided = [], []
    places = collections.defaultdict(list)
    todo = []

    def one(label, place, group):
        if place is None:
            undecided.append(label)
        elif place == "port":
            todo.append((group, label))
        else:
            for p in [place] if place.startswith(("lang:", "none:")) else place.split(","):
                if not d.exists(p):
                    bad.append(f"{label}: {p}")
            places[group].append((label, place))

    for stem, cls, name in missing:
        one(f"{cls + '.' if cls else ''}{name}", d.decide(stem, cls, name), f"`{stem}`")
    pyi = d.pyi_names(os.path.dirname(os.path.dirname(S)) + "/doc/stim.pyi")
    n_own = sum(len(v) for v in places.values())
    n_todo_own = len(todo)
    for cls, name in pyi:
        if cls in d.PYI_CLASSES:
            label = f"{cls + '.' if cls else 'stim.'}{name}"
            one(label, d.decide_pyi(cls, name), f"stim.pyi: {cls or 'module functions'}")
        else:
            undecided.append(f"stim.pyi class {cls}")
    out = ["# Where Stim 1.16.0's functions are in the port", "",
           "Made by `python3 -I tools/port_inventory.py`; `--check` holds this file against the port. Two lists are",
           "walked: the functions of Stim's C++ source (ctags) that have no `fn` of the same name in the matching file",
           "of the port, and the methods `doc/stim.pyi` offers. Each is given its place in `tools/port_disposition.py`",
           "and the script checks that every place named is there. A place found by name is not a claim that the two",
           "behave the same; the check scripts are for that. Constructors, destructors, anonymous namespaces,",
           "`.pybind.`, `.perf.`, `py/` and `diagram/` files are not counted.", "",
           f"{len(items)} C++ functions, {len(missing)} without a `fn` of their name: {n_todo_own} to port, "
           f"{n_own} placed. {len(pyi)} entries of `stim.pyi`: {len(todo) - n_todo_own} to port.",
           "", "## To port", ""]
    groups = collections.defaultdict(list)
    for group, label in todo:
        groups[group].append(label)
    out += [f"- {g}: " + ", ".join(f"`{n}`" for n in v) for g, v in groups.items()] or ["Nothing."]
    out += ["", "## Placed"]
    for group, v in places.items():
        out += ["", f"**{group}**", ""]
        by_place = collections.defaultdict(list)
        for label, place in v:
            by_place[place].append(label)
        for place, labels in by_place.items():
            out.append("- " + ", ".join(f"`{n}`" for n in labels) + ": " + place)
    if undecided:
        out += ["", "## Undecided", ""] + [f"- `{k}`" for k in undecided]
    text = "\n".join(out) + "\n"
    for b in bad:
        print("not there:", b, file=sys.stderr)
    for u in undecided:
        print("undecided:", u, file=sys.stderr)
    if check:
        try:
            old = open("docs/PORT-INVENTORY.md").read()
        except OSError:
            old = ""
        stale = old != text
        if stale:
            print("docs/PORT-INVENTORY.md is not what the port gives now", file=sys.stderr)
        print(f"{len(bad)} places not there, {len(undecided)} undecided, {len(todo)} still to port")
        sys.exit(1 if bad or undecided or stale else 0)
    sys.stdout.write(text)
    sys.exit(1 if bad or undecided else 0)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
