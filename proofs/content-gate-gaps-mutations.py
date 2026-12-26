#!/usr/bin/env python3
"""Mutation proof for the gaps closed in the content gate on 2026-12-23 and 2026-12-26.

Each mutation breaks one rule of harnesslib/content.py in a copy of the repository and runs the
content controls there. The proof passes when every mutation turns exactly the expected controls red,
and the unmutated copy turns none red. A run counts only if it finished: the selftest's own result
line is there, its exit code is pass or fail, its count of controls run and wrong is the count of the
lines it printed, and it ran the same controls as the unmutated copy. A mutation is of
harnesslib/content.py unless it names another file there.
Run from the repository's root: python3 proofs/content-gate-gaps-mutations.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

MUTATIONS = {
    "a range's folders are not read whole": (
        "    read_folders(root, trees, roots + listed)  # and those its commits kept from before it\n",
        "    for sha in roots:\n        trees.setdefault(sha, [])\n    for sha in [c for e in list(trees.values()) for _, c, f in e if f]:\n"
        "        trees.setdefault(sha, [])\n",
        {"negative-history-range-path-kept-from-before", "negative-history-tree-name-upper-case"}),
    "a folder only a tag holds is not read": (
        "names([sha for sha in listed if sha not in walked and sha not in inside], ", "names([], ",
        {"negative-history-name-in-a-folder-a-tag-holds"}),
    "a folder's mode is read as it is written": (
        "int(mode, 8) & 0o170000 == stat.S_IFDIR", 'mode == b"40000"',
        {"negative-history-folder-mode-with-high-bits", "negative-history-folder-mode-written-long"}),
    "a folder's mode is all its bits": (
        "int(mode, 8) & 0o170000 == stat.S_IFDIR", "int(mode, 8) == stat.S_IFDIR",
        {"negative-history-folder-mode-with-high-bits"}),
    "a tree's name is taken as it is written": (
        "tree.group(1).lower()", "tree.group(1)", {"negative-history-tree-name-upper-case"}),
    "a parent line counts wherever it stands": (
        '        key = line.split(b" ", 1)[0].decode("ascii", "replace")\n',
        '        key = line.split(b" ", 1)[0].decode("ascii", "replace")\n        if PARENT_LINE.match(line):\n            continue\n',
        {"negative-history-parent-line-out-of-place"}),
    "a clone's edge can be named elsewhere": (
        '               "GIT_SHALLOW_FILE")  # the last', "               )  # the last",
        {"error-history-shallow-edge-named-elsewhere"}),
    "a named encoding is not read": (
        "    for name in encodings:\n        try:\n", "    for name in ():\n        try:\n",
        {"error-history-encoding-not-its-bytes", "negative-history-message-in-named-encoding",
         "negative-history-tag-in-named-encoding"}),
    "an encoding not read here is passed over": (
        "            if not READ_ENCODINGS.match(known):\n", "            if not READ_ENCODINGS.match(known):\n                continue\n",
        {"error-history-encoding-not-readable", "error-history-encoding-read-otherwise-by-git"}),
    "any encoding Python knows is read": (
        "if not READ_ENCODINGS.match(known):", "if not known:", {"error-history-encoding-read-otherwise-by-git"}),
    "bytes that are no letter are passed over": (
        "text.decode(name).encode", 'text.decode(name, "replace").encode', {"error-history-encoding-not-its-bytes"}),
    "a term's last / is not reached for": (
        'reach = text if text.endswith("/") else text + "/"', "reach = text",
        {"error-path-given-term-ends-in-slash", "negative-history-path-term-ends-in-slash"}),
    "a term inside a longer word is shown": (
        'self.every = re.compile("(?=(" + re.escape(self.folded) + "))")', 'self.every = re.compile("(?=(" + (r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" if word else "%s") % re.escape(self.folded) + "))")',
        {"negative-other-case-of-an-accented-letter-in-a-shown-path", "negative-lower-case-of-two-characters-in-a-shown-path",
         "negative-place-number-already-in-a-name", "negative-two-paths-shown-alike", "negative-word-inside-a-word-in-a-shown-path",
         "negative-upper-case-of-a-dotless-letter-in-a-shown-path"}),
    "a term in the other case is shown": (
        "for part in fold(letter):", "for part in letter:",
        {"negative-place-number-already-in-a-name", "negative-term-in-path", "negative-other-case-of-an-accented-letter-in-a-shown-path",
         "negative-upper-case-of-a-dotless-letter-in-a-shown-path"}),
    "only an ASCII letter is covered in the other case": (
        "for part in fold(letter):", "for part in fold(letter) if letter.isascii() else letter:",
        {"negative-other-case-of-an-accented-letter-in-a-shown-path"}),
    "a term's own accented letters are taken as written": (
        'self.folded = "".join(fold(c) for c in text)', 'self.folded = "".join(fold(c) if c.isascii() else c for c in text)',
        {"negative-other-case-of-an-accented-letter-in-a-shown-path", "negative-lower-case-of-two-characters-in-a-shown-path",
         "negative-upper-case-of-a-dotless-letter-in-a-shown-path"}),
    "a letter is matched by its place, not by what it folds to": (
        'self.folded = "".join(fold(c) for c in text)', 'self.folded = "".join(fold(c)[0] for c in text)',
        {"negative-lower-case-of-two-characters-in-a-shown-path"}),
    "a letter's capital is not looked at": (
        "return letter.upper().casefold()", "return letter.casefold()", {"negative-upper-case-of-a-dotless-letter-in-a-shown-path"}),
    "another checkout's index is taken for a stray one": (
        "    return not here or here_folder == folder or ", "    return True or ", {"positive-index-of-the-checkout-it-was-started-in"}),
    "any index is another checkout's when started in one": (
        "    return not here or here_folder == folder or os.path.realpath(os.path.dirname(here)) != here_folder", "    return not here or here_folder == folder",
        {"error-index-elsewhere-started-in-another-checkout"}),
    "a place's number may repeat a name": (
        "            while name in used:", "            while False:", {"negative-place-number-already-in-a-name"}),
    "an index elsewhere is passed over": (
        "        if index_elsewhere(root):", "        if False:", {"error-index-elsewhere", "error-index-elsewhere-started-in-another-checkout"}),
    "an index elsewhere is always refused": (
        "        return os.path.realpath(other) == folder", "        return True", {"negative-git-environment"}),
    "a folder's one file counts as the staged settings": (
        're.escape(rel.encode()) + rb"\\0"', 'rb"[^\\0]*\\0"', {"error-exclude-staged-under-a-folder-of-that-name"}),
    "two places shown alike are not numbered": (
        "    tell_apart(hits)\n", "", {"negative-two-paths-shown-alike", "negative-place-number-already-in-a-name"}),
    "the JSON drops a second place shown alike": (
        '"hits": [h.obj() for h in hits]', '"hits": [h.obj() for h in hits if "(place 2" not in h.where]',
        {"negative-two-paths-shown-alike"}),
    "two places shown alike are one": (
        "{(h.where, h.place, h.line or 0,", "{(h.where, h.line or 0,", {"negative-two-paths-shown-alike", "negative-place-number-already-in-a-name"}),
    "an exclusion counts before it is staged": (
        "and not exclude_is_staged(root, loaded):", "and False:",
        {"error-exclude-in-untracked-config", "error-exclude-not-staged", "error-exclude-in-the-harness-layer",
         "error-exclude-staged-with-a-key-twice", "error-exclude-staged-with-terms", "error-exclude-staged-as-a-link",
         "error-exclude-not-in-the-index-of-the-commit", "error-exclude-staged-under-a-folder-of-that-name"}),
    "no exclusion counts": (
        "and not exclude_is_staged(root, loaded):", "and True:", {"positive-exclude-staged", "positive-submodule-excluded"}),
    "the harness's own layer may exclude": (
        '    if "exclude" not in loaded.data.get("project", {}):\n        return False', '    if "exclude" not in loaded.data.get("project", {}):\n        return True',
        {"error-exclude-in-the-harness-layer"}),
    "a staged link counts as the file": (
        'rb"100(?:644|755) (', 'rb"1[02]0(?:000|644|755) (', {"error-exclude-staged-as-a-link"}),
    "what is staged is not compared": (
        'return code == 0 and disk is not None and disk.replace(b"\\r\\n", b"\\n") == staged.replace(b"\\r\\n", b"\\n")', "return True",
        {"error-exclude-not-staged", "error-exclude-staged-with-a-key-twice", "error-exclude-staged-with-terms",
         "error-exclude-not-in-the-index-of-the-commit"}),
    "the index of the commit is not followed": (
        "    index = commit_index(root)\n", "    index = None\n",
        {"error-exclude-not-in-the-index-of-the-commit", "negative-term-in-the-index-of-the-commit"}),
    "any index named is followed": (
        "return index if index and os.path.realpath(os.path.dirname(index)) == folder else None", "return index",
        {"error-index-elsewhere", "negative-git-environment", "error-index-elsewhere-started-in-another-checkout",
         "positive-index-of-the-checkout-it-was-started-in"}),
    "how deep a layer nests is not looked at": (
        "        strictjson.shallow(text)", "        pass", {"error-project-layer-nested-too-deeply", "error-project-layer-objects-nested-too-deeply"}, "config.py"),
    "a tag's encoding is not read": (
        'other_encodings(data, f"tag {short}", terms)', "[]", {"negative-history-tag-in-named-encoding"}),
    "the bytes as stored are not read beside a named encoding": (
        "numbers = {n for _, n in scan(text, terms)}", "numbers = set() if encodings else {n for _, n in scan(text, terms)}",
        {"negative-history-utf-8-under-another-name"}),
    "a number too large is repeated": (
        "    except strictjson.TooLarge:", "    except KeyTwice:", {"error-personal-layer-number-too-large"}, "config.py"),
}


class Unfinished(Exception):
    pass


def run(source: str, file: str = "content.py") -> tuple:
    """(the controls that went red, every control that ran) with this text as that file of harnesslib/."""
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("bin", "harnesslib", "fixtures"):
            shutil.copytree(name, os.path.join(tmp, name), symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        with open(os.path.join(tmp, "harnesslib", file), "w", encoding="utf-8") as fh:
            fh.write(source)
        # The two streams are read apart: merged, a FAIL's result line lands in the middle of a control's line.
        p = subprocess.run([sys.executable, os.path.join(tmp, "bin", "harness"), "selftest", "content"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lines = [line for line in p.stdout.decode("utf-8", "replace").split("\n") if line.strip()]
    said = [line for line in p.stderr.decode("utf-8", "replace").split("\n") if line.strip()]
    finished = (p.returncode == 0 and any(line.startswith("PASS selftest:") for line in lines)) or \
        (p.returncode == 1 and any(line.startswith("FAIL selftest:") for line in said))
    if not finished:
        raise Unfinished(f"the selftest did not finish (exit {p.returncode}): {(said or lines or ['no output'])[-1][:160]}")
    name = lambda line: line.split()[1].rstrip(":").split("/")[1]  # noqa: E731
    red = {name(line) for line in lines if line.startswith("BAD ")}
    ran = red | {name(line) for line in lines if line.startswith("ok ")}
    # The selftest's own count is held against the lines read: it also fails for what is no control's
    # doing (a group with no positive/ case), and that must not read as "nothing went red".
    told = re.match(r"FAIL selftest: (\d+) of (\d+) control", next((line for line in said if line.startswith("FAIL selftest:")), "")) \
        if p.returncode else re.match(r"PASS selftest: (\d+)() control", next(line for line in lines if line.startswith("PASS selftest:")))
    if not told or not ran or (int(told.group(1)), int(told.group(2) or told.group(1))) != (len(red) if p.returncode else len(ran), len(ran)):
        raise Unfinished(f"the selftest's count is not the controls it listed ({len(red)} red of {len(ran)}): {(said or lines)[-1][:160]}")
    return red, ran


def main() -> int:
    learn = "--show" in sys.argv[1:]  # print what went red beside what was expected, for every mutation
    only = [a for a in sys.argv[1:] if not a.startswith("--")]  # a mutation is run if its name holds one of these
    sources = {}
    for file in ("content.py", "config.py"):
        with open(os.path.join("harnesslib", file), encoding="utf-8") as fh:
            sources[file] = fh.read()
    source = sources["content.py"]
    wrong = 0
    try:
        clean, inventory = run(source)
    except Unfinished as exc:
        print(f"ERROR content-gate-gaps mutation proof: unmutated, {exc}")
        return 3
    print(f"{'ok  ' if not clean else 'BAD '} unmutated: {len(clean)} red of {len(inventory)} control(s)")
    wrong += bool(clean)
    chosen = {name: m for name, m in MUTATIONS.items() if not only or any(o in name for o in only)}

    def one(item: tuple) -> tuple:
        """One mutation, in its own copy: (right, the line to print)."""
        name, (old, new, expected, *where) = item
        file = where[0] if where else "content.py"
        if sources[file].count(old) != 1:
            return False, f"BAD  {name}: the text to change is there {sources[file].count(old)} time(s), not once"
        try:
            got, ran = run(sources[file].replace(old, new), file)
        except Unfinished as exc:
            return False, f"BAD  {name}: {exc}"
        if ran != inventory:
            return False, f"BAD  {name}: ran {len(ran)} control(s), the unmutated copy ran {len(inventory)}"
        ok = got == expected and bool(got)
        return ok, (f"{'ok  ' if ok else 'BAD '} {name}: red {', '.join(sorted(got)) or 'none'}"
                    + ("" if ok and not learn else f"; expected {', '.join(sorted(expected)) or 'none'}"))

    with ThreadPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:  # each is a process of its own; the threads only wait
        for ok, line in pool.map(one, chosen.items()):
            print(line, flush=True)
            wrong += not ok
    part = "" if len(chosen) == len(MUTATIONS) else f" of {len(MUTATIONS)} (a part: this is not the proof)"
    print(f"{'PASS' if not wrong else 'FAIL'} content-gate-gaps mutation proof: {len(chosen)} mutation(s){part}, {wrong} wrong")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
