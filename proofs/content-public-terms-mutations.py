#!/usr/bin/env python3
"""Mutation proof for a term's `public_in` (the content gate).

Each mutation breaks one rule of harnesslib/content.py in a copy of the repository and runs the
content controls there. The proof passes when every mutation turns exactly the expected controls red,
and the unmutated copy turns none red. A run counts only if it finished: the selftest's own result
line is there, its exit code is pass or fail, and it ran the same controls as the unmutated copy.
Run from the repository's root: python3 proofs/content-public-terms-mutations.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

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
         "negative-public-folder-a-tag-holds", "negative-public-folder-not-its-files",
         "negative-public-identities-not-files", "negative-public-path-shown-alike",
         "negative-public-path-with-a-line-break", "negative-public-stored-copy-elsewhere",
         "negative-public-stored-renamed", "negative-public-tag-names-a-file"}),
    "one named path is enough": (
        "all(named(f) for f in files)", "any(named(f) for f in files)",
        {"negative-public-stored-copy-elsewhere", "negative-public-stored-renamed"}),
    "what has no path is public": (
        "return bool(files) and all(", "return all(",
        {"negative-public-tag-names-a-file"}),
    "the word commit-identities also names a file": (
        "patterns = [w for w in where if w != IDENTITIES]", "patterns = list(where)",
        {"negative-public-file-called-commit-identities"}),
    "every part of a commit is an identity": (
        'who = ("identity", frozenset()) if part in ("author", "committer") else None', 'who = ("identity", frozenset())',
        {"negative-public-identities-not-the-message", "negative-public-second-author-line",
         "negative-public-second-author-line-well-formed", "negative-public-text-after-identity"}),
    "any author line is an identity": (
        'first = key in ("author", "committer") and key not in seen and IDENTITY_LINE.match(line)',
        'first = key in ("author", "committer")',
        {"negative-public-second-author-line", "negative-public-second-author-line-well-formed",
         "negative-public-text-after-identity"}),
    "a second author line is an identity": (
        'first = key in ("author", "committer") and key not in seen and IDENTITY_LINE.match(line)',
        'first = key in ("author", "committer") and IDENTITY_LINE.match(line)',
        {"negative-public-second-author-line-well-formed"}),
    "any tagger line is an identity": (
        'if line.startswith(b"tagger ") and not seen and IDENTITY_LINE.match(line):', 'if line.startswith(b"tagger "):',
        {"negative-public-second-tagger-line", "negative-public-second-tagger-line-well-formed"}),
    "a second tagger line is an identity": (
        'if line.startswith(b"tagger ") and not seen and IDENTITY_LINE.match(line):',
        'if line.startswith(b"tagger ") and IDENTITY_LINE.match(line):',
        {"negative-public-second-tagger-line-well-formed"}),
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
        {"negative-public-shallow"}),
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
    "a stored file is where git lists it first": (
        'hit.place = ("files", frozenset(kept))', 'hit.place = ("files", frozenset([paths[sha]]))',
        # A file only a tag points at has no listed path either, so it stays a finding here: "what has no path
        # is public" is the mutation that covers it.
        {"negative-public-stored-copy-elsewhere", "negative-public-stored-renamed",
         "negative-public-path-with-a-line-break", "negative-public-folder-a-tag-holds"}),
    "a folder is its own name": (
        'under = [f for f in files if f.startswith(full)] if full.endswith(b"/") else [full]',
        'under = [full.rstrip(b"/")]',
        {"negative-public-folder-not-its-files", "positive-public-folder-all-its-files"}),
    "a folder only a tag holds is not read": (
        "loose = sorted(sha for sha in trees if sha not in walked and sha not in inside)", "loose = []",
        {"negative-history-name-in-a-folder-a-tag-holds"}),
    "a folder only a tag holds has paths from the top": (
        "stored.setdefault(child, set()).add(NOWHERE)",
        'stored.setdefault(child, set()).add(full.decode("utf-8", "surrogateescape"))',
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


def run(source: str) -> tuple:
    """(the controls that went red, every control that ran) with this text as harnesslib/content.py."""
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("bin", "harnesslib", "fixtures"):
            shutil.copytree(name, os.path.join(tmp, name), symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        with open(os.path.join(tmp, "harnesslib", "content.py"), "w", encoding="utf-8") as fh:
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
    name = lambda line: line.split()[1].rstrip(":").split("/")[1]
    red = {name(line) for line in lines if line.startswith("BAD ")}
    return red, red | {name(line) for line in lines if line.startswith("ok ")}


def main() -> int:
    learn = "--show" in sys.argv[1:]  # print what went red beside what was expected, for every mutation
    only = [a for a in sys.argv[1:] if not a.startswith("--")]  # a mutation is run if its name holds one of these
    with open(os.path.join("harnesslib", "content.py"), encoding="utf-8") as fh:
        source = fh.read()
    wrong = 0
    try:
        clean, inventory = run(source)
    except Unfinished as exc:
        print(f"ERROR public-terms mutation proof: unmutated, {exc}")
        return 3
    print(f"{'ok  ' if not clean else 'BAD '} unmutated: {len(clean)} red of {len(inventory)} control(s)")
    wrong += bool(clean)
    chosen = {name: m for name, m in MUTATIONS.items() if not only or any(o in name for o in only)}
    for name, (old, new, expected) in chosen.items():
        if source.count(old) != 1:
            print(f"BAD  {name}: the text to change is there {source.count(old)} time(s), not once")
            wrong += 1
            continue
        try:
            got, ran = run(source.replace(old, new))
        except Unfinished as exc:
            print(f"BAD  {name}: {exc}")
            wrong += 1
            continue
        if ran != inventory:
            print(f"BAD  {name}: ran {len(ran)} control(s), the unmutated copy ran {len(inventory)}")
            wrong += 1
            continue
        ok = got == expected and bool(got)
        wrong += not ok
        print(f"{'ok  ' if ok else 'BAD '} {name}: red {', '.join(sorted(got)) or 'none'}"
              + ("" if ok and not learn else f"; expected {', '.join(sorted(expected)) or 'none'}"))
    part = "" if len(chosen) == len(MUTATIONS) else f" of {len(MUTATIONS)} (a part: this is not the proof)"
    print(f"{'PASS' if not wrong else 'FAIL'} public-terms mutation proof: {len(chosen)} mutation(s){part}, {wrong} wrong")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
