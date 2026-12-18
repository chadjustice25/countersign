#!/usr/bin/env python3
"""Mutation proof for a term's `public_in` (the content gate).

Each mutation breaks one rule of harnesslib/content.py in a copy of the repository and runs the
content controls there. The proof passes when every mutation turns exactly the expected controls red,
and the unmutated copy turns none red. Run from the repository's root: python3 proofs/content-public-terms-mutations.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

MUTATIONS = {
    "any repository counts": (
        "for repo in repositories for w in by_number[hit.term].public.get(repo, ())",
        "for ws in by_number[hit.term].public.values() for w in ws",
        {"negative-public-identities-other-repository", "negative-public-not-a-git-checkout"}),
    "identities are public wherever anything is": (
        "        return IDENTITIES in where\n", "        return bool(where)\n",
        {"negative-public-file-not-identities"}),
    "files are public wherever anything is": (
        "return any(w != IDENTITIES and fnmatch.fnmatchcase(hit.place[1], w) for w in where)", "return bool(where)",
        {"negative-public-file-elsewhere", "negative-public-identities-not-files"}),
    "the message counts as an identity": (
        'who = ("identity", "") if part in ("author", "committer") else None', 'who = ("identity", "")',
        {"negative-public-identities-not-the-message"}),
    "the tagger is not told apart": (
        'hits.append(Hit("private-term-history", f"tag {short} tagger", number, place=("identity", "")))',
        'hits.append(Hit("private-term-history", f"tag {short} tagger", number))',
        {"positive-public-tagger"}),
    "one term's places serve every term": (
        "where = [w for repo in repositories for w in by_number[hit.term].public.get(repo, ())]",
        "where = [w for repo in repositories for t in by_number.values() for w in t.public.get(repo, ())]",
        {"negative-public-another-term"}),
}


def red(source: str) -> set:
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("bin", "harnesslib", "fixtures"):
            shutil.copytree(name, os.path.join(tmp, name), symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        with open(os.path.join(tmp, "harnesslib", "content.py"), "w", encoding="utf-8") as fh:
            fh.write(source)
        out = subprocess.run([sys.executable, os.path.join(tmp, "bin", "harness"), "selftest", "content"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode()
    return {line.split()[1].rstrip(":").split("/")[1] for line in out.split("\n") if line.startswith("BAD ")}


def main() -> int:
    with open(os.path.join("harnesslib", "content.py"), encoding="utf-8") as fh:
        source = fh.read()
    wrong = 0
    clean = red(source)
    print(f"{'ok  ' if not clean else 'BAD '} unmutated: {len(clean)} red")
    wrong += bool(clean)
    for name, (old, new, expected) in MUTATIONS.items():
        if source.count(old) != 1:
            print(f"BAD  {name}: the text to change is there {source.count(old)} time(s), not once")
            wrong += 1
            continue
        got = red(source.replace(old, new))
        ok = got == expected
        wrong += not ok
        print(f"{'ok  ' if ok else 'BAD '} {name}: red {', '.join(sorted(got)) or 'none'}"
              + ("" if ok else f"; expected {', '.join(sorted(expected))}"))
    print(f"{'PASS' if not wrong else 'FAIL'} public-terms mutation proof: {len(MUTATIONS)} mutation(s), {wrong} wrong")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
