#!/usr/bin/env python3
"""Mutation proof for a term's `public_in` (the content gate).

Each mutation breaks one rule of harnesslib/content.py in a copy of the repository and runs the
content controls there. The proof passes when every mutation turns exactly the expected controls red,
and the unmutated copy turns none red. A run counts only if it finished: the selftest's own result
line is there, its exit code is pass or fail, its count of controls run and wrong is the count of the
lines it printed, and it ran the same controls as the unmutated copy. A mutation is of
harnesslib/content.py unless it names another file there.
Run from the repository's root: python3 proofs/content-public-terms-mutations.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

MUTATIONS = {
    "any repository counts": (
        "where = term.public.get(repository, ())",
        "where = [w for ws in term.public.values() for w in ws]",
        {"negative-public-identities-other-repository", "negative-public-other-history-checked-out"}),
    "identities are public wherever anything is": (
        "        return IDENTITIES in where\n", "        return bool(where)\n",
        {"negative-public-file-not-identities"}),
    "files are public wherever anything is": (
        "return bool(files) and all(named(f) for f in files)", "return bool(where)",
        {"negative-public-file-called-commit-identities", "negative-public-file-elsewhere",
         "negative-public-folder-a-tag-holds", "negative-public-folder-mode-written-long",
         "negative-public-folder-not-its-files", "negative-public-identities-not-files",
         "negative-public-path-shown-alike", "negative-public-path-with-a-line-break",
         "negative-public-range-copy-on-another-branch", "negative-public-range-folder-kept-from-before",
         "negative-public-range-renamed-before-it", "negative-public-staged-copy-elsewhere",
         "negative-public-stored-copy-elsewhere", "negative-public-stored-renamed",
         "negative-public-tag-names-a-file"}),
    "one named path is enough": (
        "all(named(f) for f in files)", "any(named(f) for f in files)",
        {"negative-public-folder-mode-written-long", "negative-public-range-copy-on-another-branch",
         "negative-public-range-folder-kept-from-before", "negative-public-range-renamed-before-it",
         "negative-public-staged-copy-elsewhere", "negative-public-stored-copy-elsewhere",
         "negative-public-stored-renamed"}),
    "what has no path is public": (
        "return bool(files) and all(", "return all(",
        {"negative-public-tag-names-a-file"}),
    "the word commit-identities also names a file": (
        "patterns = [w for w in where if w != IDENTITIES]", "patterns = list(where)",
        {"negative-public-file-called-commit-identities"}),
    "every part of a commit is an identity": (
        'who = ("identity", frozenset()) if part in ("author", "committer") else None', 'who = ("identity", frozenset())',
        {"negative-public-author-no-space-before-address", "negative-public-author-with-control-character",
         "negative-public-committer-after-author-not-in-form", "negative-public-identities-not-the-message",
         "negative-public-second-author-line", "negative-public-second-author-line-well-formed",
         "negative-public-second-committer-line", "negative-public-text-after-identity"}),
    # --- lines by their place (rewritten after the second outside review, 2026-12-18)
    "an author or committer line counts wherever it stands": (
        '    for line in lines[at:]:\n        yield "header", line\n    yield "message", message',
        '    for line in lines[at:]:\n        key = line.split(b" ", 1)[0].decode("ascii", "replace")\n'
        '        yield (key if key in ("author", "committer") and IDENTITY_LINE.match(line) else "header"), line\n'
        '    yield "message", message',
        {"negative-public-committer-after-author-not-in-form",
         "negative-public-second-author-line-well-formed", "negative-public-second-committer-line"}),
    "a parent line counts wherever it stands": (
        '    for line in lines[at:]:\n        yield "header", line\n    yield "message", message',
        '    for line in lines[at:]:\n        if not (line.startswith(b"parent ") and NAMES_AN_OBJECT.match(line)):\n'
        '            yield "header", line\n    yield "message", message',
        {"negative-history-parent-line-out-of-place"}),
    "an author line's form is not asked": (
        'lines[at].startswith(key.encode() + b" ") and IDENTITY_LINE.match(lines[at])):',
        'lines[at].startswith(key.encode() + b" ")):',
        {"negative-public-author-no-space-before-address", "negative-public-author-with-control-character",
         "negative-public-committer-after-author-not-in-form", "negative-public-text-after-identity"}),
    "the committer is taken after an author not in form": (
        '                break\n            yield key, lines[at]\n',
        '                if at < len(lines):\n                    yield "header", lines[at]\n                    at += 1\n'
        '                continue\n            yield key, lines[at]\n',
        {"negative-public-committer-after-author-not-in-form"}),
    "a tagger line counts wherever it stands": (
        '    if (len(lines) > 3 and lines[0].startswith(b"object ") and NAMES_AN_OBJECT.match(lines[0]) and TAG_TYPE.match(lines[1])\n'
        '            and lines[2].startswith(b"tag ") and lines[3].startswith(b"tagger ") and IDENTITY_LINE.match(lines[3])):\n'
        '        yield "tagger", lines.pop(3)\n',
        '    first = [i for i, line in enumerate(lines) if line.startswith(b"tagger ") and IDENTITY_LINE.match(line)]\n'
        '    if first:\n        yield "tagger", lines.pop(first[0])\n',
        {"negative-public-tagger-after-bare-tagger"}),
    "a tagger line's form is not asked": (
        'and lines[3].startswith(b"tagger ") and IDENTITY_LINE.match(lines[3])):', 'and lines[3].startswith(b"tagger ")):',
        {"negative-public-tagger-no-space-before-address"}),
    "a name may run into its address": (
        '[^<>\\x00-\\x1f\\x7f]+ <', '[^<>\\x00-\\x1f\\x7f]*<', {"negative-public-author-no-space-before-address",
         "negative-public-committer-after-author-not-in-form",
         "negative-public-tagger-no-space-before-address"}),
    "a control character in a name": (
        '(author|committer|tagger) [^<>\\x00-\\x1f\\x7f]+ <', '(author|committer|tagger) [^<>\\n]+ <', {"negative-public-author-with-control-character"}),
    # --- every path, whatever the range
    "a range's folders are not read whole": (
        "    read_folders(root, trees, roots + listed)  # and those its commits kept from before it\n", "", {"negative-history-range-path-kept-from-before", "negative-public-range-folder-kept-from-before",
         "positive-public-range"}),
    "the other branches' paths are not asked": (
        "    if whole and rev_range is not None:\n", "    if False:\n", {"negative-public-range-copy-on-another-branch", "negative-public-range-renamed-before-it"}),
    "what is staged is not asked": (
        'for entry in out.split(b"\\0") if whole else ():', "for entry in ():", {"negative-public-staged-copy-elsewhere"}),
    "a file as it is now is judged by the path it has now": (
        "if h.stored and h.place:  # a file as it is now, by every path it was stored under", "if False:", {"negative-public-folder-mode-written-long", "negative-public-range-copy-on-another-branch",
         "negative-public-range-renamed-before-it", "negative-public-staged-copy-elsewhere",
         "negative-public-stored-copy-elsewhere", "negative-public-stored-renamed"}),
    "a stored file is where git lists it first": (
        "places[sha] = (label, frozenset(at))", "places[sha] = (label, frozenset([paths[sha]]))", {"negative-public-folder-a-tag-holds", "negative-public-folder-mode-written-long",
         "negative-public-path-with-a-line-break", "negative-public-range-copy-on-another-branch",
         "negative-public-staged-copy-elsewhere", "negative-public-stored-copy-elsewhere",
         "negative-public-stored-renamed", "positive-public-tag-names-a-file-a-commit-holds"}),
    "a folder is its own name": (
        'below = [f for f in files if f.startswith(full)] if full.endswith(b"/") else [full]', 'below = [full.rstrip(b"/")]', {"negative-public-folder-not-its-files", "positive-public-folder-all-its-files"}),
    "a folder only a tag holds is not read": (
        "loose = [sha for sha in listed if sha not in walked and sha not in inside]", "loose = []", {"negative-history-name-in-a-folder-a-tag-holds"}),
    "a folder's mode is read as it is written": (
        "stat.S_ISDIR(int(mode, 8))", 'mode == b"40000"', {"negative-public-folder-mode-written-long"}),
    "a clone's edge can be named elsewhere": (
        '               "GIT_SHALLOW_FILE")  # the last', "               )  # the last", {"error-history-shallow-edge-named-elsewhere", "negative-public-shallow-edge-named-elsewhere"}),
    # --- what is read, and what is shown
    "a named encoding is not read": (
        "    for name in encodings:\n        numbers |=", "    for name in ():\n        numbers |=", {"negative-history-message-in-named-encoding"}),
    "an encoding that cannot be read is passed over": (
        '            except (LookupError, ValueError, TypeError):\n                raise ContentError(',
        '            except (LookupError, ValueError, TypeError):\n                continue\n                raise ContentError(', {"error-history-encoding-not-readable"}),
    "a term's last / is not reached for": (
        'reach = data if data.endswith(b"/") else data + b"/"', "reach = data", {"error-path-given-term-ends-in-slash", "negative-history-path-term-ends-in-slash"}),
    "a set of characters in a place": (
        'return (where == where.strip() and "[" not in where', "return (where == where.strip()", {"error-public-in-where-with-a-set"}),
    "a C1 control character in a place": (
        "127 <= ord(c) < 160", "ord(c) == 127", {"error-public-in-where-c1-control-character"}),
    "a number too large is repeated": (
        "    except strictjson.TooLarge:", "    except KeyTwice:", {"error-personal-layer-number-too-large"}, "config.py"),
    "the tagger is not told apart": (
        '                    if part == "tagger":\n', '                    if False:\n',
        {"positive-public-tagger", "negative-history-tagger"}),  # the older control asks for the tagger's label
    "a folder under the top can be the root": (
        "if top is None or os.path.realpath(top) != os.path.realpath(root):", "if top is None:",
        {"negative-public-from-a-subfolder"}),
    "a shallow clone is asked": (
        '(("--is-inside-work-tree", b"true"), ("--is-bare-repository", b"false"),\n'
        '                      ("--is-shallow-repository", b"false")):',
        '(("--is-inside-work-tree", b"true"), ("--is-bare-repository", b"false")):',
        {"negative-public-shallow", "negative-public-shallow-edge-named-elsewhere"}),
    "one of several first commits will do": (
        "return next(iter(found)) if found is not None and len(found) == 1 else None",
        "return None if found is None else sorted(found)[0]",
        # Which of two first commits sorts first follows from the fixtures' fixed dates and names. The control
        # that names both goes red whichever it is.
        {"negative-public-two-first-commits-both-named", "negative-public-two-first-commits",
         "negative-public-other-history"}),
    "the other of several first commits will do": (
        "return next(iter(found)) if found is not None and len(found) == 1 else None",
        "return None if found is None else sorted(found)[-1]",
        {"negative-public-two-first-commits-both-named"}),
    "only HEAD's first commit is asked": (
        'given="".join(s + "\\n" for s in [head] + commits).encode())', 'given=(head + "\\n").encode())',
        {"negative-public-other-history"}),
    "HEAD is asked by name": (
        'code, out = git(root, "rev-list", "--max-parents=0", "--stdin", "--",\n'
        '                    given="".join(s + "\\n" for s in [head] + commits).encode())',
        'code, out = git(root, "rev-list", "--max-parents=0", "HEAD")',
        {"positive-public-file-called-head", "negative-public-other-history"}),
    "two paths shown alike are one": (
        "once = {(h.where, h.line or 0, h.term, h.id, tuple(sorted(h.place[1])) if h.place else ()): h for h in hits}",
        "once = {(h.where, h.line or 0, h.term, h.id): h for h in hits}",
        {"negative-public-path-shown-alike"}),
    "a folder only a tag holds has paths from the top": (
        "stored.setdefault(child, set()).add(NOWHERE)",
        'stored.setdefault(child, set()).add("somewhere")',
        {"negative-public-folder-a-tag-holds"}),
    "one term's places serve every term": (
        "public_here(h, by_number[h.term], repository)", "public_here(h, terms[0], repository)",
        {"negative-public-another-term"}),
    "a pattern that can match nothing is accepted": (
        'and all(part not in ("", ".", "..") for part in where.split("/")))', ")",
        {"error-public-in-where-leaves-the-top", "error-public-in-where-ends-in-slash"}),
    "upper-case hex names a repository": (
        'REPOSITORY = re.compile(r"[0-9a-f]{40}\\Z")', 'REPOSITORY = re.compile(r"[0-9a-fA-F]{40}\\Z")',
        {"error-public-in-repository-upper-case"}),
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
        print(f"ERROR public-terms mutation proof: unmutated, {exc}")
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
    print(f"{'PASS' if not wrong else 'FAIL'} public-terms mutation proof: {len(chosen)} mutation(s){part}, {wrong} wrong")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
