"""`harness content check [<path> ...] [--history] [--range <range>] [--json]`: private terms kept out of a repository (D96 (D8)).

A person keeps a list of terms that must not appear in a repository other people can read: an
account name, a home path, the name of a private project. The list is itself the private
information, so it lives only in the personal layer, `~/.config/harness/content.json` (or
HARNESS_CONFIG_HOME), which is never committed. This command looks for the terms and says where
each was found by file, line and the term's number in that list. It never prints a term: where a
path holds one, the path is printed with `<term N>` in its place, and where terms overlap or touch
there, all of them are covered by one mark. A character that is not printable is written as an
escape. No message names this machine's path to a layer: a home folder may itself be private.

`content.json`, in the three layers of `harness config`:
  terms    personal layer only. A list; each item is a string, or {"term": "...", "word": true,
           "case_sensitive": true}. A term matches anywhere in a line, in either case of the ASCII
           letters (any other letter matches only as written, so list both forms of such a term); `word`
           asks that no ASCII letter, digit or underscore touch it on either side; `case_sensitive`
           asks for the exact case. At least 3 characters, no space at an end, no line break.
           Numbered from 1 in the order written.
           A term that is public by nature in one repository (the owner's account in its address,
           the author's name on its commits) says so itself: "public_in": [{"repository": "<that
           repository's first commit, 40 lower-case hex digits>", "where": ["commit-identities",
           "README.md"]}]. `commit-identities` is the first author and committer line of a commit
           and the tagger line of a tag, when the line has an identity's form and nothing more.
           An identity line is one in its own place (a commit's author and committer straight
           after its tree and parents, a tag's tagger straight after its first three lines) with
           a name, a space, <an address>, a time and a zone, and no control character.
           Any other entry is a path pattern from the checkout's top for a file's content and
           its path: matched in the exact case, `*` any run of characters (it crosses folders),
           `?` any one; `[` is not taken, so a name that holds one is written with `?`. Items
           that name one repository add up. A hit there is not a finding; the result line counts
           such hits ("public here"). The rule is that anything unsure stays a finding:
             - a file as git stores it is public only if every path it was ever kept under is
               named, so a copy elsewhere, or a private file renamed to a public name, is not.
               Every path means in any commit of any branch or tag, whatever `--range` says,
               and in what is staged; a file a tag names directly has no path, so it is not,
               unless a commit holds the same file at a path that is named;
             - a folder's name is public only if every file under it, by the same measure, is named;
             - no term is public anywhere unless the root is the top of a git checkout that is
               not shallow, and HEAD and every commit read descend from that one first commit
               and from no other (an unrelated history in the same repository is not it).
  exclude  harness and project layers only. A list of path patterns (as fnmatch, on the path from
           the root with `/`; `*` crosses folders) that are not read. A personal layer cannot
           add one: skipping a file is a project change, made in a commit that is reviewed.
  notes    free text. `harness config show content` prints neither the terms nor the notes.

What is read, in a git checkout: every file git tracks under the root (or under the paths given),
binary files included, as it is staged, which is what the next commit will hold; and, where the
file on disk differs from that (a change not yet staged, or a filter), as it is on disk too. The
staged form is then reported as `<path> (staged)`, or `<path> (staged, not on disk)` when the file
is gone from disk or its folder has become a link. A tracked link is read as the path it points
at, not followed. Each file's own path is read as well. Files git does not track are not read. A
root that is not a git checkout is walked instead (`.git` folders skipped; a link to a folder is
read as a link). A path given is taken from the current directory and must be under the root, with
no link among the folders on the way to it. git is run on the repository at the root, whatever
GIT_DIR and the like say. A submodule is another repository: it is
an ERROR unless a committed layer excludes it. Reading nothing is an ERROR, never a PASS.

With --history, what git holds is read as well, each object once: every commit (author, committer,
other headers, message), every file as stored, so one that was later removed is still found and
so is a binary one, every full path a commit held (a term of several folders is found in a path
later removed), every annotated tag, and the name of every ref. The default is every branch and
tag, local and remote-tracking, and HEAD; `--range` narrows it to a commit or a range such as
`A..B`, and `--range=--all` adds the other refs (notes, the stash). A range with no commit in it
is an ERROR. A range gives the commits and the files it adds; each of its commits' folders is read
whole all the same, so a path made of a folder kept from before the range is still found. A file
still in the tree is then reported twice: as the file, and as history. A commit or tag that names
an encoding for its text is read as its bytes and as that text; an encoding that cannot be read
is an ERROR. Replaced objects and grafts are not followed, and a shallow clone is an ERROR, as is
a clone that lacks an object it is asked for: what is not here cannot be read.

Findings, each with an id a control can assert: private-term (file:line), private-term-path,
private-term-history (a commit and which part of it, a stored file and line, a name in a folder,
a tag, a ref's name), committed-terms (a harness or project layer holds terms: remove them, and
treat them as published if the commit was pushed), bad-term, bad-exclude, bad-shape, unknown-key,
personal-not-allowed.

Result line `PASS|FAIL|ERROR content: ...`; exit 0 PASS, 1 FAIL (a term was found, or a committed
layer holds terms), 3 ERROR (nothing could be judged: no terms in effect, the config is wrong or
cannot be read, the arguments were not understood, a path given does not exist, nothing was read,
a submodule, a shallow clone, git failed).
"""
from __future__ import annotations

import codecs
import fnmatch
import functools
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

from harnesslib import config
from harnesslib import result as r
from harnesslib.config import Finding

# `harness config show` prints how many values these hold, never the values. The notes are a person's own
# words about their list, so they are held back with it.
CONFIG_PRIVATE = (("terms",), ("notes",))
CONFIG_KEYS = ("terms", "exclude", "notes")  # any other key is counted, never named: it may be a misspelt `terms`
MIN_TERM = 3
MAX_LISTED = 200  # finding lines printed; the rest are counted (the JSON carries them all)
TERM_KEYS = {"term", "word", "case_sensitive", "public_in"}
IDENTITIES = "commit-identities"  # in a term's public_in: the author, committer and tagger lines
NOWHERE = ""  # among the paths a stored file was kept under: a place with no path from the top (a folder only a tag holds)
REPOSITORY = re.compile(r"[0-9a-f]{40}\Z")
ALLOWED = "a personal layer may set only terms and notes"
# Every git call: no replaced objects and no grafts (history is read as stored), paths taken as written
# (no pathspec magic), and no lock taken in a repository this command only reads.
# Nothing is fetched and nobody is asked for a password: in a partial clone, what is not here is an ERROR.
GIT_ENV = {"GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": os.devnull, "GIT_LITERAL_PATHSPECS": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
# Taken out of what git inherits: each would point git at another repository, index or set of refs than
# the one at the root, or change how a path given is read. A hook and `git rebase -x` set some of them.
GIT_DROPPED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
               "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS",
               "GIT_SHALLOW_FILE")  # the last: it would say where a clone's edge is written, and so hide one
EMPTY_BLOB = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"  # `git add -N` names it without always storing it
DEFAULT_RANGE = ("--branches", "--tags", "--remotes", "HEAD")
REF_SETS = ("--all", "--branches", "--tags", "--remotes")
OBJECT_NAME = re.compile(rb"[0-9a-f]{40}( |$)")


def git_env() -> Dict[str, str]:
    return dict({k: v for k, v in os.environ.items() if k not in GIT_DROPPED}, **GIT_ENV)


def git(root: str, *args: str, given: Optional[bytes] = None) -> Tuple[int, bytes]:
    """git's exit code and what it printed; `given` is what it reads."""
    try:
        feed: Dict[str, Any] = {"stdin": subprocess.DEVNULL} if given is None else {"input": given}
        p = subprocess.run(["git", "-C", root] + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           env=git_env(), **feed)
    except OSError:
        return 127, b""
    return p.returncode, p.stdout


def checkout_root(start: str) -> Optional[str]:
    """The top of the git checkout holding start, as git prints it (a name may end in a space); None outside one."""
    code, out = git(start, "rev-parse", "--show-toplevel")
    if code != 0 or not out.strip(b"\r\n"):
        return None
    return os.fsdecode(out[:-1] if out.endswith(b"\n") else out)


def usable_place(where: str) -> bool:
    """Whether an entry of a public_in's `where` could ever match a path from the top: one that could not would
    read as a decision and do nothing."""
    try:
        where.encode("utf-8")
    except UnicodeEncodeError:
        return False
    # No `[`: fnmatch would read a set of characters there, and a set can stand for `/` or `.`, or for nothing,
    # so what the parts below say about the pattern would not be what it matches.
    return (where == where.strip() and "[" not in where
            and not any(ord(c) < 32 or 127 <= ord(c) < 160 for c in where)
            and all(part not in ("", ".", "..") for part in where.split("/")))


def term_problem(item: Any) -> Optional[str]:
    """What is wrong with one item of `terms`, in words that do not repeat it; None when it is right."""
    if isinstance(item, str):
        text: Any = item
    elif isinstance(item, dict):
        if set(item) - TERM_KEYS:
            return "has a key other than term, word, case_sensitive and public_in"
        public = item.get("public_in", [])
        if not isinstance(public, list) or not all(
                isinstance(p, dict) and set(p) == {"repository", "where"}
                and isinstance(p["repository"], str) and REPOSITORY.match(p["repository"])
                and isinstance(p["where"], list) and p["where"]
                and all(isinstance(w, str) and usable_place(w) for w in p["where"])
                for p in public):
            return ('has a public_in that is not a list of {"repository": "<its first commit, 40 lower-case hex '
                    'digits>", "where": ["commit-identities" or a path pattern from the top, ...]}; a pattern has '
                    'no `/` at an end, no empty, `.` or `..` part, no space at an end, no control character and no '
                    '`[` (write `?` for a character a pattern cannot hold)')
        if any(not isinstance(item.get(k, False), bool) for k in ("word", "case_sensitive")):
            return "word and case_sensitive must be true or false"
        text = item.get("term")
    else:
        return 'must be a string or {"term": "...", "word": true, "case_sensitive": true}'
    if not isinstance(text, str):
        return "has no term"
    if text != text.strip() or "\n" in text or "\r" in text:
        return "has a space at an end, or a line break"
    if len(text) < MIN_TERM:
        return f"is shorter than {MIN_TERM} characters, which would match almost anywhere"
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return "is not text that can be written as UTF-8"
    return None


def config_check(cfg: Dict[str, Any]) -> List[Finding]:
    out: List[Finding] = []
    terms = cfg.get("terms", [])
    if not isinstance(terms, list):
        out.append(Finding("bad-shape", "terms", "must be a list"))
    else:
        for i, item in enumerate(terms):
            problem = term_problem(item)
            if problem:
                out.append(Finding("bad-term", f"terms[{i + 1}]", f"term {i + 1} {problem}"))
    exclude = cfg.get("exclude", [])
    if not isinstance(exclude, list):
        out.append(Finding("bad-shape", "exclude", "must be a list of path patterns"))
    else:
        for i, pat in enumerate(exclude):
            if not (isinstance(pat, str) and pat.strip() and not pat.startswith("/")):
                out.append(Finding("bad-exclude", f"exclude[{i + 1}]", "must be a non-empty path pattern from the "
                                   "root, with no leading /"))
    if "notes" in cfg and not isinstance(cfg["notes"], str):
        out.append(Finding("bad-shape", "notes", "must be text"))
    other = [k for k in cfg if k not in CONFIG_KEYS and not k.startswith("_")]
    if other:  # counted, not named: a misspelt `terms` in a committed layer would otherwise pass, and be printed
        out.append(Finding("unknown-key", "content.json", f"{len(other)} key(s) are not ones this config has "
                           f"({', '.join(CONFIG_KEYS)}); they are not named here, since one could be a private term"))
    return out


def config_layers_check(layers: Dict[str, Dict[str, Any]]) -> List[Finding]:
    """A committed layer that holds terms, whatever a later layer sets or takes away: the commit still shows them."""
    out: List[Finding] = []
    for layer in ("harness", "project"):
        held = layers.get(layer, {}).get("terms")
        if held not in (None, [], {}, ""):
            count = f"{len(held)} term(s)" if isinstance(held, list) else "terms"
            out.append(Finding("committed-terms", f"the {layer} layer", f"holds {count}: the list is itself private, so it "
                               "belongs only in the personal layer. Remove them, and if that commit was pushed, "
                               "treat them as published"))
    return out


def config_personal_check(committed: Dict[str, Any], personal: Dict[str, Any],
                          merged: Dict[str, Any]) -> List[Finding]:
    """Keys are counted, not named: a list written in the wrong shape has terms for keys."""
    other = sorted(k for k in personal if k not in ("notes", "terms"))
    if not other:
        return []
    return [Finding("personal-not-allowed", "the personal layer",
                    f"{ALLOWED}; it sets {len(other)} other key(s), and those are project changes, made in a commit")]


class Term:
    def __init__(self, number: int, item: Any):
        self.number = number
        text = item if isinstance(item, str) else item["term"]
        word = isinstance(item, dict) and item.get("word", False)
        exact = isinstance(item, dict) and item.get("case_sensitive", False)
        edge = rb"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" if word else b"%s"
        body = edge % re.escape(text.encode("utf-8"))
        # on bytes, re.IGNORECASE folds the ASCII letters only: any other letter of a term matches as written
        flags = 0 if exact else re.IGNORECASE
        self.pattern = re.compile(body, flags)
        # repository (its first commit) -> where the term is public there: this person's decision, kept with the term
        self.public: Dict[str, List[str]] = {}
        for p in (item.get("public_in") or []) if isinstance(item, dict) else []:
            self.public.setdefault(p["repository"], []).extend(p["where"])
        self.every = re.compile(b"(?=(" + body + b"))", flags)  # every place it starts, overlapping ones too


class Hit:
    def __init__(self, fid: str, where: str, term: int, line: Optional[int] = None,
                 place: Optional[Tuple[str, Any]] = None):
        self.id, self.where, self.term, self.line = fid, where, term, line
        # What a term's public_in can name: ("identity", -) for an author, committer or tagger line, or
        # ("files", every path from the root that this was found under). None: nowhere it can name.
        self.place = place
        self.stored: Optional[str] = None  # a hit in a tracked file as staged: the object git stores it as

    def text(self) -> str:
        at = f"{self.where}:{self.line}" if self.line is not None else self.where
        return f"error {at}: term {self.term} [{self.id}]"

    def obj(self) -> Dict[str, Any]:
        return {"id": self.id, "where": self.where, "line": self.line, "term": self.term}


def printable(text: str) -> str:
    """text with each character that is not printable written as an escape: a path cannot start a new line of output."""
    return "".join(c if c.isprintable() else
                   ("\\x%02x" if ord(c) < 256 else "\\u%04x" if ord(c) < 65536 else "\\U%08x") % ord(c) for c in text)


def masked(text: str, terms: List[Term]) -> str:
    """text with every term in it covered by `<term N>`: a path may be printed, a term never.

    Every match is found in the text as written, then stretches that touch or overlap are covered
    as one, under the lowest number among them: nothing of a longer term shows beside a shorter one.
    A term that ends in `/` is covered too where the text stops just short of that `/`: a folder's
    path is printed without one, and all but the last character of a term would be the term."""
    data = text.encode("utf-8", "surrogateescape")
    reach = data if data.endswith(b"/") else data + b"/"
    spans = sorted((m.start(1), min(m.end(1), len(data)), t.number) for t in terms for m in t.every.finditer(reach))
    out, at, i = [], 0, 0
    while i < len(spans):
        start, end, number = spans[i]
        i += 1
        while i < len(spans) and spans[i][0] <= end:
            end, number = max(end, spans[i][1]), min(number, spans[i][2])
            i += 1
        out.append(data[at:start] + b"<term %d>" % number)
        at = end
    out.append(data[at:])
    return printable(b"".join(out).decode("utf-8", "replace"))


def scan(data: bytes, terms: List[Term]) -> Iterator[Tuple[int, int]]:
    """(line number, term number) for each term on each line of data; a term is reported once a line."""
    if not any(t.pattern.search(data) for t in terms):
        return
    for n, line in enumerate(data.split(b"\n"), 1):
        for t in terms:
            if t.pattern.search(line):
                yield n, t.number


class ContentError(Exception):
    """Nothing could be judged (exit 3)."""


def staged_files(root: str, paths: List[str], terms: List[Term]) -> Optional[List[Tuple[str, str, str]]]:
    """(path, mode, object name) of each entry git has staged under root (limited to `paths`); None when root is not in a checkout.

    A path with a merge under way has one entry a side, and each is read."""
    if checkout_root(root) is None:
        return None
    found: Dict[Tuple[str, str], str] = {}
    for start in paths or ["."]:
        code, out = git(root, "ls-files", "-s", "-z", "--", start)
        if code != 0:
            raise ContentError("git ls-files failed; the tracked files cannot be listed")
        entries = [e for e in out.split(b"\0") if e]
        if not entries:
            what = f"at {masked(start, terms)}" if paths else "here"
            raise ContentError(f"git tracks nothing {what}, so nothing would be read [nothing-read]")
        for entry in entries:
            head, _, name = entry.partition(b"\t")
            mode, sha = head.split()[:2]
            found[(name.decode("utf-8", "surrogateescape"), sha.decode())] = mode.decode()
    return sorted((path, mode, sha) for (path, sha), mode in found.items())


def walked_files(root: str, paths: List[str], terms: List[Term]) -> List[str]:
    def unreadable(exc: OSError) -> None:
        raise ContentError(f"cannot read the folder {masked(os.path.relpath(exc.filename or root, root), terms)}: {exc.strerror}")

    found: List[str] = []
    for start in paths or ["."]:
        full = os.path.join(root, start)
        if os.path.islink(full) or not os.path.isdir(full):
            found.append(os.path.relpath(full, root).replace(os.sep, "/"))
            continue
        before = len(found)
        for dirpath, dirnames, names in os.walk(full, onerror=unreadable):
            # os.walk lists a link to a folder among the folders and does not enter it: read here as a link
            links = [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]
            dirnames[:] = sorted(d for d in dirnames if d != ".git" and d not in links)
            for name in sorted(names + links):
                found.append(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
        if len(found) == before:
            what = f"under {masked(start, terms)}" if paths else "here"
            raise ContentError(f"there is no file {what}, so nothing would be read [nothing-read]")
    return sorted(set(found))


@functools.lru_cache(maxsize=None)
def under_a_link(root: str, folder: str) -> bool:
    """Whether folder (from the root, with `/`; "" is the root) or a folder above it is a link on disk."""
    if not folder:
        return False
    return under_a_link(root, folder.rpartition("/")[0]) or os.path.islink(os.path.join(root, *folder.split("/")))


def on_disk(root: str, rel: str, shown: str) -> Optional[bytes]:
    """The file as it is on disk (a link: the path it points at); None when nothing is there.

    A tracked file whose folder is now a link is not there, as git sees it too: what the link leads
    to is another file, and may be outside the repository."""
    if under_a_link(root, rel.rpartition("/")[0]):
        return None
    full = os.path.join(root, *rel.split("/"))
    try:
        kind = os.lstat(full).st_mode
        if stat.S_ISLNK(kind):
            return os.readlink(full).encode("utf-8", "surrogateescape")
        if not stat.S_ISREG(kind):
            raise ContentError(f"{shown} is not a file or a link, so it cannot be read")
        with open(full, "rb") as fh:
            return fh.read()
    except FileNotFoundError:
        return None
    except NotADirectoryError:
        return None
    except OSError as exc:
        raise ContentError(f"cannot read {shown}: {exc.strerror}")


def from_root(root: str, p: str) -> Optional[str]:
    """p (taken from the current directory) as a path from the root with `/`; None when it is not under the root.

    The root may be reached through a link (/tmp on a Mac), so the folder above p that IS the root is
    looked for; nothing inside the root is resolved, so a link inside it stays in the path and is seen."""
    full = os.path.normpath(os.path.join(os.path.realpath(os.getcwd()), p))
    parts = full.split(os.sep)
    want = os.path.normcase(root)
    for i in range(1, len(parts) + 1):
        above = os.sep.join(parts[:i]) or os.sep
        if os.path.normcase(os.path.realpath(above)) == want:
            return "/".join(parts[i:]) or "."
    return None


def check_tree(root: str, paths: List[str], terms: List[Term], exclude: List[str]) -> Tuple[List[Hit], int, int]:
    """Hits in the files under root, how many files were read, and how many were excluded."""
    cwd_paths = []
    for p in paths:
        shown_p = masked(p.replace(os.sep, "/"), terms)
        rel = from_root(root, p)
        if rel is None:
            raise ContentError(f"{shown_p} is not under the root [bad-path]")
        if not os.path.lexists(os.path.join(root, *rel.split("/"))):
            raise ContentError(f"no file or folder at {shown_p} [bad-path]")
        if under_a_link(root, rel.rpartition("/")[0]):
            raise ContentError(f"a folder on the way to {shown_p} is a link, so what is there is not what git tracks under "
                               "that name. Give the path the link leads to [bad-path]")
        if p.endswith(("/", os.sep)) and rel != "." and os.path.islink(os.path.join(root, *rel.split("/"))):
            raise ContentError(f"{shown_p} is a link, and the / after it asks for the folder it leads to. "
                               "Give that folder's own path, or the link without the / [bad-path]")
        cwd_paths.append(rel)
    hits: List[Hit] = []
    seen: Dict[str, bool] = {}  # path -> excluded

    def included(rel: str) -> bool:
        if rel not in seen:
            seen[rel] = any(fnmatch.fnmatchcase(rel, pat) for pat in exclude)
            if not seen[rel]:
                for _, number in scan(rel.encode("utf-8", "surrogateescape"), terms):
                    hits.append(Hit("private-term-path", masked(rel, terms), number, place=("files", frozenset([rel]))))
        return not seen[rel]

    def lines(data: bytes, where: str, rel: str, stored: Optional[str] = None) -> None:
        for line, number in scan(data, terms):
            hit = Hit("private-term", where, number, line, place=("files", frozenset([rel])))
            hit.stored = stored  # with --history, every other path that object was kept under counts too
            hits.append(hit)

    entries = staged_files(root, cwd_paths, terms)
    if entries is None:
        for rel in walked_files(root, cwd_paths, terms):
            if included(rel):
                shown = masked(rel, terms)
                data = on_disk(root, rel, shown)
                if data is None:
                    raise ContentError(f"cannot read {shown}: it is no longer there")
                lines(data, shown, rel)
    else:
        holders: Dict[str, List[str]] = {}
        for rel, mode, sha in entries:
            if not included(rel):
                continue
            if mode == "160000":
                raise ContentError(f"{masked(rel, terms)} is a submodule: its files belong to another repository and are not "
                                   "read here. Check it there, and name it in `exclude` in the project's content.json [submodule]")
            holders.setdefault(sha, []).append(rel)
        for sha, _, data in objects(root, sorted(holders, key=lambda s: holders[s])):
            for rel in holders[sha]:
                shown = masked(rel, terms)
                disk = on_disk(root, rel, shown)
                if disk == data or (disk is not None and disk.replace(b"\r\n", b"\n") == data):
                    lines(disk, shown, rel, sha)  # the same but for line ends (git on Windows): one report, not two
                elif disk is None:
                    lines(data, f"{shown} (staged, not on disk)", rel, sha)
                else:
                    lines(disk, shown, rel)
                    lines(data, f"{shown} (staged)", rel, sha)
    read = sum(1 for excluded in seen.values() if not excluded)
    skipped = len(seen) - read
    if not read:
        raise ContentError(f"no file was read ({skipped} excluded), so nothing was judged [nothing-read]")
    # A merge under way lists one path three times. The path itself is in the key: two names that differ only
    # inside a term are shown alike, and are still two files.
    once = {(h.where, h.line or 0, h.term, h.id, tuple(sorted(h.place[1])) if h.place else ()): h for h in hits}
    return [once[k] for k in sorted(once)], read, skipped


def objects(root: str, shas: List[str]) -> Iterator[Tuple[str, bytes, bytes]]:
    """(sha, type, content) of each object named, read from one `git cat-file --batch`, one object in memory at a time."""
    try:
        names = tempfile.TemporaryFile()
    except OSError:
        raise ContentError("no temporary file could be made (is the temporary folder there, and writable?)")
    with names:
        names.write("".join(s + "\n" for s in shas).encode())
        names.seek(0)
        try:
            p = subprocess.Popen(["git", "-C", root, "cat-file", "--batch"], stdin=names, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, env=git_env())
        except OSError:
            raise ContentError("git could not be started")
        assert p.stdout is not None
        finished = False
        try:
            for sha in shas:
                header = p.stdout.readline().split()
                if header == [sha.encode(), b"missing"] and sha == EMPTY_BLOB:
                    yield sha, b"blob", b""
                    continue
                if len(header) != 3 or header[0] != sha.encode() or not header[2].isdigit():
                    raise ContentError("git cat-file could not read an object git names; is this a partial clone, or a damaged one?")
                size = int(header[2])
                data = p.stdout.read(size)
                if len(data) != size or p.stdout.read(1) != b"\n":  # a line break ends each object
                    raise ContentError("git cat-file stopped before the end of an object")
                yield sha, header[1], data
            finished = True
        finally:
            p.stdout.close()
            if p.wait() != 0 and finished:
                raise ContentError("git cat-file failed after the last object, so what it gave is not trusted")


# A name, a space, <an address>, a time and a zone, and no control character: `name<address>` is not one.
IDENTITY_LINE = re.compile(rb"(author|committer|tagger) [^<>\x00-\x1f\x7f]+ <[^<>\x00-\x1f\x7f]*> [0-9]+ [+-][0-9]{4}\Z")
NAMES_AN_OBJECT = re.compile(rb"(tree|parent|object) [0-9a-f]{40}\Z")
TAG_TYPE = re.compile(rb"type (commit|tree|blob|tag)\Z")


def commit_parts(data: bytes) -> Iterator[Tuple[str, bytes]]:
    """A commit object as (part, bytes): its tree's name, author, committer, any other header line, then the message.

    A commit starts with its tree, its parents, its author and its committer, in that order, and a line is
    taken for what it says it is only in that place. A `parent` line anywhere else is a `header`, and is read:
    git follows no object from it. `author` and `committer` are given only to the line in its own place, when
    it has an identity's form; if the author's line does not, the committer's is not taken either. git can read
    an object written otherwise, and what it holds is not an identity (a term's public_in asks which lines are)."""
    head, _, message = data.partition(b"\n\n")
    lines = head.split(b"\n")
    at = 0
    if lines[0].startswith(b"tree ") and NAMES_AN_OBJECT.match(lines[0]):
        yield "tree", lines[0][5:]
        at = 1
        while at < len(lines) and lines[at].startswith(b"parent ") and NAMES_AN_OBJECT.match(lines[at]):
            at += 1  # holds only an object name
        for key in ("author", "committer"):
            if not (at < len(lines) and lines[at].startswith(key.encode() + b" ") and IDENTITY_LINE.match(lines[at])):
                break
            yield key, lines[at]
            at += 1
    for line in lines[at:]:
        yield "header", line
    yield "message", message


def tag_parts(data: bytes) -> Iterator[Tuple[str, bytes]]:
    """A tag object as (part, bytes): `tagger` for the tagger line in its own place (the fourth line, after the
    object, its type and the tag's name) when it has an identity's form, `rest` for every other line and the message."""
    head, _, message = data.partition(b"\n\n")
    lines = head.split(b"\n")
    if (len(lines) > 3 and lines[0].startswith(b"object ") and NAMES_AN_OBJECT.match(lines[0]) and TAG_TYPE.match(lines[1])
            and lines[2].startswith(b"tag ") and lines[3].startswith(b"tagger ") and IDENTITY_LINE.match(lines[3])):
        yield "tagger", lines.pop(3)
    yield "rest", b"\n".join(lines) + b"\n\n" + message


def other_encodings(data: bytes, what: str, terms: List["Term"]) -> List[str]:
    """The encodings, apart from UTF-8, that a commit or tag names for its text in an `encoding` header.

    A term is listed as UTF-8, so a letter the other encoding writes with other bytes would not be found
    in the bytes as stored. One that cannot be read as text here is an ERROR, never a guess."""
    found: List[str] = []
    for line in data.partition(b"\n\n")[0].split(b"\n"):
        if line.startswith(b"encoding "):
            name = line[9:].decode("utf-8", "surrogateescape")
            try:
                if codecs.lookup(name).name != "utf-8":
                    b"".decode(name)  # a codec that is not for text, or that reads nothing, says so here
                    found.append(name)
            except (LookupError, ValueError, TypeError):
                raise ContentError(f"{what} names an encoding for its text that cannot be read here "
                                   f"({masked(name, terms)}), so a term in it could be missed [encoding]")
    return found


def found_in(text: bytes, terms: List["Term"], encodings: List[str]) -> List[int]:
    """The number of each term in text: in its bytes as stored, and in what each encoding named makes of them."""
    numbers = {n for _, n in scan(text, terms)}
    for name in encodings:
        numbers |= {n for _, n in scan(text.decode(name, "replace").encode("utf-8", "replace"), terms)}
    return sorted(numbers)


def tree_entries(data: bytes) -> Iterator[Tuple[bytes, str, bool]]:
    """(name, object name, whether it is a folder) for each entry of a tree object: `<mode> <name>\\0<object name, raw>`.
    The mode is read as git reads it, as a number: `040000` names a folder as `40000` does."""
    width = 20  # a SHA-1 object name; check_history refuses a repository with another object format
    at = 0
    try:
        while at < len(data):
            end = data.index(b"\0", at)
            space = data.index(b" ", at, end)
            mode, child = data[at:space], data[end + 1:end + 1 + width]
            if len(child) != width or not mode or mode.strip(b"01234567"):
                raise ValueError
            yield data[space + 1:end], child.hex(), stat.S_ISDIR(int(mode, 8))
            at = end + 1 + width
    except ValueError:
        raise ContentError("a folder's list of names, as git stores it, could not be read")


Trees = Dict[str, List[Tuple[bytes, str, bool]]]


def read_folders(root: str, trees: Trees, start: List[str]) -> None:
    """Read into `trees` every folder at or under the ones named that is not there yet.

    A range lists only the folders it adds: one kept as it was from before the range is not among its
    objects, and still gives the range's commits their paths. A folder that is not here is an ERROR."""
    done: Set[str] = set()
    pending = list(dict.fromkeys(start))
    while pending:
        absent = sorted(sha for sha in pending if sha not in trees)
        for sha, kind, data in objects(root, absent) if absent else ():
            if kind != b"tree":
                raise ContentError("git names as a folder an object that is not one")
            trees[sha] = list(tree_entries(data))
        done.update(pending)
        pending = list(dict.fromkeys(child for sha in pending for _, child, folder in trees[sha]
                                     if folder and child not in done))


def history_paths(roots: List[str], trees: Trees,
                  seen: Optional[Set[Tuple[str, bytes]]] = None) -> Iterator[Tuple[bytes, bytes, str, str]]:
    """(the path of the folder above with its `/`, the full path, the tree that names it, the object it names)
    for every path under the folders given: a folder's path ends in `/`. Each folder is walked once per place
    it stood, and not again where `seen` says an earlier walk stood there."""
    seen = set() if seen is None else seen
    stack = [(sha, b"") for sha in reversed(roots)]
    while stack:
        sha, above = stack.pop()
        if (sha, above) in seen:
            continue
        seen.add((sha, above))
        if sha not in trees:
            raise ContentError("a folder a commit names was not read, so its paths are not known")
        for name, child, folder in trees[sha]:
            full = above + name + (b"/" if folder else b"")
            yield above, full, sha, child
            if folder:
                stack.append((child, full))


def files_under(top: str, trees: Trees) -> Set[str]:
    """The object name of every file at or below a folder."""
    found: Set[str] = set()
    done: Set[str] = set()
    stack = [top]
    while stack:
        sha = stack.pop()
        if sha not in done:
            done.add(sha)
            for _, child, folder in trees[sha]:
                (stack.append if folder else found.add)(child)
    return found


def first_commits(root: str, commits: List[str]) -> Optional[Set[str]]:
    """The commits with no parent that HEAD and every commit named descend from; None when git cannot say.
    The names are given on git's input, after HEAD is resolved: a file called HEAD cannot be taken for it."""
    code, out = git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    head = out.strip().decode("ascii", "replace")
    if code != 0 or not REPOSITORY.match(head):
        return None
    code, out = git(root, "rev-list", "--max-parents=0", "--stdin", "--",
                    given="".join(s + "\n" for s in [head] + commits).encode())
    found = set(out.decode("ascii", "replace").split())
    return found if code == 0 and found and all(REPOSITORY.match(s) for s in found) else None


def public_repository(root: str, commits: List[str]) -> Optional[str]:
    """The one first commit that names this repository for a term's public_in; None when that is unsure, and
    then no term is public anywhere.

    Unsure is: the root is not the top of a git checkout (from a subfolder every path pattern would name another
    file; a bare repository has no files of its own); the clone is shallow (its edge is not a first commit, and
    what lies past it cannot be asked); or HEAD, or a commit read for --history, descends from another first
    commit or from more than one (an unrelated history kept in the same repository is not this repository's)."""
    top = checkout_root(root)
    if top is None or os.path.realpath(top) != os.path.realpath(root):
        return None
    for ask, want in (("--is-inside-work-tree", b"true"), ("--is-bare-repository", b"false"),
                      ("--is-shallow-repository", b"false")):
        code, out = git(root, "rev-parse", ask)
        if code != 0 or out.strip() != want:
            return None
    found = first_commits(root, commits)
    return next(iter(found)) if found is not None and len(found) == 1 else None


def public_here(hit: Hit, term: "Term", repository: str) -> bool:
    """Whether this person has said the hit's term is public at the hit's place in this repository: at every
    path the hit was found under, when it has paths. One path they did not name keeps it a finding."""
    if hit.place is None:
        return False
    where = term.public.get(repository, ())
    if hit.place[0] == "identity":
        return IDENTITIES in where
    patterns = [w for w in where if w != IDENTITIES]  # that word names the identity lines, never a file called so
    files = hit.place[1]

    def named(path: str) -> bool:
        return path != NOWHERE and any(fnmatch.fnmatchcase(path, w) for w in patterns)
    return bool(files) and all(named(f) for f in files)


def range_args(rev_range: Optional[str], terms: List[Term]) -> List[str]:
    """What `git rev-list` is given. An option is refused, apart from the four that name sets of refs: one could write a file."""
    if rev_range is None:
        return list(DEFAULT_RANGE)
    if not rev_range.strip() or rev_range.startswith("^") or (rev_range.startswith("-") and rev_range not in REF_SETS):
        raise ContentError("--range takes a commit, a range such as A..B, or one of " + ", ".join(REF_SETS) + " [bad-range]")
    return [rev_range]


def check_history(root: str, rev_range: Optional[str],
                  terms: List[Term]) -> Tuple[List[Hit], List[str], Optional[Dict[str, Set[str]]]]:
    """Hits in everything git holds for rev_range, the commits that is, and (for a term's public_in) every
    path each stored file was kept under, in any commit of any branch or tag and in what is staged; None
    for that when no term asks or it could not all be read, and then nothing is public.

    Every object git would send for the range is read once: each commit (author, committer, other
    headers, message), each file as stored (so one that was later removed, and a binary one, are
    read), each folder's list of names, and each annotated tag. So is every ref's name."""
    if checkout_root(root) is None:
        raise ContentError("--history needs a git checkout")
    code, out = git(root, "rev-parse", "--show-object-format")
    if code == 0 and out.strip() not in (b"sha1", b""):
        raise ContentError("--history reads SHA-1 repositories only; this one uses " + out.decode().strip())
    code, out = git(root, "rev-parse", "--is-shallow-repository")
    if out.strip() == b"true":
        raise ContentError("this clone is shallow, so the history past its edge is not here to read. Fetch all of it first: "
                           "`git fetch --unshallow`, or `fetch-depth: 0` in a GitHub Actions checkout [shallow]")
    code, out = git(root, "rev-list", "--objects", *range_args(rev_range, terms), "--")
    if code != 0:
        shown = masked(rev_range, terms) if rev_range is not None else "of every branch and tag (is there a commit yet?)"
        raise ContentError(f"git rev-list failed for the range {shown}; is it a commit or a range?")
    paths: Dict[str, str] = {}
    for line in out.split(b"\n"):  # a path that holds a line break leaves a line with no object name: skipped
        if OBJECT_NAME.match(line):
            paths.setdefault(line[:40].decode(), line[41:].decode("utf-8", "surrogateescape"))
    hits: List[Hit] = []
    code, out = git(root, "for-each-ref", "--format=%(refname)")
    if code != 0:
        raise ContentError("git for-each-ref failed; the names of the branches and tags cannot be listed")
    for name in out.split(b"\n"):
        for number in sorted({n for _, n in scan(name, terms)}):
            hits.append(Hit("private-term-history", f"ref {masked(name.decode('utf-8', 'surrogateescape'), terms)}", number))
    commits: List[str] = []
    roots: List[str] = []
    trees: Trees = {}
    for sha, kind, data in objects(root, list(paths)):
        short = sha[:10]
        if kind == b"commit":
            commits.append(sha)
            also = other_encodings(data, f"commit {short}", terms)
            for part, text in commit_parts(data):
                if part == "tree":
                    roots.append(text.decode("ascii"))
                    continue
                who = ("identity", frozenset()) if part in ("author", "committer") else None
                for number in found_in(text, terms, also):
                    hits.append(Hit("private-term-history", f"commit {short} {part}", number, place=who))
        elif kind == b"blob":
            where = f"history {masked(paths[sha], terms)} (blob {short})"
            for line_no, number in scan(data, terms):
                hits.append(Hit("private-term-history", where, number, line_no, place=("blob", sha)))
        elif kind == b"tree":
            trees[sha] = list(tree_entries(data))
        elif kind == b"tag":
            also = other_encodings(data, f"tag {short}", terms)
            for part, text in tag_parts(data):
                for number in found_in(text, terms, also):
                    if part == "tagger":
                        hits.append(Hit("private-term-history", f"tag {short} tagger", number, place=("identity", frozenset())))
                    else:
                        hits.append(Hit("private-term-history", f"tag {short}", number))
    if not commits:
        raise ContentError("the range holds no commit, so no history was read (a range written backwards, an empty "
                           "one, or a set of refs with nothing in it) [nothing-read]")
    listed = sorted(trees)  # the folders the range itself holds
    read_folders(root, trees, roots + listed)  # and those its commits kept from before it
    # Every full path a commit held, so a term of several folders is found in a path that was later removed.
    # A term already in the folder above was reported there, once, and is not repeated for all it holds.
    files: Set[bytes] = set()  # every file's full path
    stored: Dict[str, Set[str]] = {}  # a stored file -> every full path it was kept under
    here: Dict[str, str] = {}  # a stored file -> the first of its paths in the commits read, to report it by
    named: List[Tuple[Hit, bytes]] = []
    seen: Set[Tuple[str, bytes]] = set()

    def names(above: bytes, full: bytes, tree: str, note: str) -> List[Hit]:
        found = [t.number for t in terms if t.pattern.search(full) and not t.pattern.search(above)]
        shown = masked(full.rstrip(b"/").decode("utf-8", "surrogateescape"), terms) if found else ""
        return [Hit("private-term-history", f"history path {shown} (tree {tree[:10]}{note})", number) for number in found]

    def kept(full: bytes, child: str) -> str:
        path = full.decode("utf-8", "surrogateescape")
        files.add(full)
        stored.setdefault(child, set()).add(path)
        return path
    for above, full, tree, child in history_paths(roots, trees, seen):
        if not full.endswith(b"/"):
            path = kept(full, child)
            here[child] = min(path, here.get(child, path))
        for hit in names(above, full, tree, ""):
            hits.append(hit)
            named.append((hit, full))
    # A folder that no commit read holds, only a tag: its names are read too.
    walked = {sha for sha, _ in seen}
    inside = {child for entries in trees.values() for _, child, folder in entries if folder}
    loose = [sha for sha in listed if sha not in walked and sha not in inside]
    for above, full, tree, child in history_paths(loose, trees):
        hits.extend(names(above, full, tree, ", held by a tag"))
    # What a term's public_in is asked about is every path, not the ones this range shows: a stored file by all
    # the names it was kept under in any commit of any branch or tag, and in what is staged; a folder by all the
    # files in it, by the same measure. None of it is read for a finding: only to keep one a finding.
    whole = any(t.public for t in terms)
    if whole and rev_range is not None:
        code, out = git(root, "rev-list", "--format=%T", *DEFAULT_RANGE, "--")
        others = [line.decode() for line in out.split(b"\n") if re.fullmatch(rb"[0-9a-f]{40}", line)]
        whole = code == 0 and bool(others)
        if whole:
            read_folders(root, trees, others)
            for above, full, tree, child in history_paths(others, trees, seen):
                if not full.endswith(b"/"):
                    kept(full, child)
    if whole:
        code, out = git(root, "ls-files", "-s", "-z")
        whole = code == 0
        for entry in out.split(b"\0") if whole else ():
            head, tab, name = entry.partition(b"\t")
            if tab and len(head.split()) == 3:
                kept(name, head.split()[1].decode("ascii", "replace"))
    # A tag gives a folder no path from the top: where its files stand is not known, so nothing in a folder
    # that no commit holds anywhere can be public.
    everywhere = {sha for sha, _ in seen}
    for top in loose:
        if top not in everywhere:
            for child in files_under(top, trees):
                stored.setdefault(child, set()).add(NOWHERE)
    under: Dict[bytes, Any] = {}
    for hit, full in named:
        if full not in under:  # once a path, not once a hit
            below = [f for f in files if f.startswith(full)] if full.endswith(b"/") else [full]
            under[full] = frozenset(f.decode("utf-8", "surrogateescape") for f in below)
        hit.place = ("files", under[full])
    places: Dict[str, Tuple[Optional[str], Any]] = {}
    for hit in hits:
        if hit.place and hit.place[0] == "blob":
            sha = hit.place[1]
            if sha not in places:  # once a stored file, not once a line of it
                at = stored.get(sha, set())
                label = None
                if sha in here:  # the name as a folder holds it: git's own list cuts a name at a line break
                    more = f", and at {len(at - {NOWHERE}) - 1} other path(s)" if len(at - {NOWHERE}) > 1 else ""
                    label = f"history {masked(here[sha], terms)} (blob {sha[:10]}{more})"
                places[sha] = (label, frozenset(at))
            if places[sha][0]:
                hit.where = places[sha][0]
            hit.place = ("files", places[sha][1])
    return hits, commits, (stored if whole else None)


def main(argv: List[str]) -> int:
    import argparse

    class Parser(argparse.ArgumentParser):
        def error(self, message: str) -> Any:  # argparse would repeat the argument it did not understand
            raise ContentError("the arguments were not understood. They are not repeated here, since one could be a "
                               "private term; see `harness content --help` [bad-arguments]")

    ap = Parser(prog="harness content", description=__doc__.splitlines()[0], allow_abbrev=False)
    ap.add_argument("action", choices=("check",))
    ap.add_argument("paths", nargs="*", help="files or folders under the root to read (default: the whole root)")
    ap.add_argument("--history", action="store_true",
                    help="also read what git holds: commits, files as stored, names, tags, and the names of refs")
    ap.add_argument("--range", default=None, metavar="RANGE", dest="rev_range",
                    help="what --history reads: a commit, a range such as A..B, or one of --all, --branches, --tags, "
                         "--remotes (default: every branch and tag, and HEAD)")
    ap.add_argument("--json", action="store_true", help="print one JSON object: verdict, result, counts and every hit")
    ap.add_argument("--root", help="project root (default: the git checkout holding the current directory)")
    as_json = "--json" in argv

    def done(code: int, text: str, lines: List[str], extra: Dict[str, Any]) -> int:
        result = r.clip_ids(f"{r.NAMES[code]} content: {text}")
        if as_json:
            print(json.dumps(dict({"verdict": r.NAMES[code], "result": result}, **extra)))
            return code
        stream = sys.stdout if code == r.PASS else sys.stderr
        for line in lines[:MAX_LISTED]:
            print(line, file=stream)
        if len(lines) > MAX_LISTED:
            print(f"... and {len(lines) - MAX_LISTED} more (use --json for all)", file=stream)
        print(result, file=stream)
        return code

    try:
        args = ap.parse_args(argv)
    except ContentError as exc:
        return done(r.ERROR, str(exc), [], {})
    as_json = args.json
    root = os.path.realpath(args.root or checkout_root(os.getcwd()) or os.getcwd())
    try:
        loaded = config.load("content", root)  # its messages name a layer, never this machine's path to it
    except config.LoadError as exc:
        return done(r.ERROR, str(exc), [], {})
    held = [f for f in loaded.findings if f.id == "committed-terms"]
    if held:  # before any other fault: this one is a FAIL, whatever else is wrong with the layers
        return done(r.FAIL, "a committed content.json holds terms (" + " and ".join(f.where for f in held) + "): "
                    "the list is itself private, so it belongs only in the personal layer. Remove them, and if "
                    "that commit was pushed, treat them as published [committed-terms]", [str(f) for f in held], {"hits": []})
    if loaded.personal_error:
        return done(r.ERROR, f"the personal layer cannot be read: {loaded.personal_error}", [], {})
    wrong = config.errors(loaded.findings)
    if wrong:
        return done(r.ERROR, f"the content config is wrong, so nothing was read: {config.counts(loaded.findings)}; "
                    "see `harness config check content`", [str(f) for f in wrong], {"findings": [str(f) for f in wrong]})
    terms = [Term(i + 1, item) for i, item in enumerate(loaded.effective.get("terms") or [])]
    if not terms:
        return done(r.ERROR, "no terms in effect, so nothing can be judged: list them in the personal layer, "
                    f"{config.layer_label('content', 'personal')} [no-terms]", [], {})
    try:
        hits, read, skipped = check_tree(root, args.paths, terms, list(loaded.effective.get("exclude") or []))
        commits: List[str] = []
        kept_under: Optional[Dict[str, Set[str]]] = None
        if args.history:
            more, commits, kept_under = check_history(root, args.rev_range, terms)
            for h in hits if kept_under is not None else ():
                if h.stored and h.place:  # a file as it is now, by every path it was stored under
                    h.place = ("files", h.place[1] | frozenset(kept_under.get(h.stored, ())))
            hits += more
        elif args.rev_range is not None:
            raise ContentError("--range says what --history reads, and --history was not given [bad-arguments]")
    except ContentError as exc:
        return done(r.ERROR, str(exc), [], {})
    let_through: List[Hit] = []
    if hits and any(t.public for t in terms) and (kept_under is not None or not args.history):
        repository = public_repository(root, commits)
        if repository is not None:
            by_number = {t.number: t for t in terms}
            kept: List[Hit] = []
            said: Dict[Tuple[int, Any], bool] = {}  # once a term and place, not once a hit
            for h in hits:
                if (h.term, h.place) not in said:
                    said[(h.term, h.place)] = public_here(h, by_number[h.term], repository)
                (let_through if said[(h.term, h.place)] else kept).append(h)
            hits = kept
    scope = f"{read} file(s)" + (f", {skipped} excluded" if skipped else "") + \
        (f", {len(commits)} commit(s)" if args.history else "") + \
        (f", {len(let_through)} hit(s) of {len({h.term for h in let_through})} term(s) public here" if let_through else "")
    extra = {"files": read, "excluded": skipped, "commits": len(commits) if args.history else None,
             "terms": len(terms), "hits": [h.obj() for h in hits],
             "public_here": {"hits": len(let_through), "terms": sorted({h.term for h in let_through})}}
    if not hits:
        return done(r.PASS, f"{scope}, {len(terms)} term(s), 0 hits", [], extra)
    tally: Dict[str, int] = {}
    for h in hits:
        tally[h.id] = tally.get(h.id, 0) + 1
    places = len({h.where for h in hits})
    found = len({h.term for h in hits})
    return done(r.FAIL, f"{len(hits)} hit(s) of {found} term(s) in {places} place(s), in {scope}: "
                + ", ".join(f"{k} x{v}" for k, v in sorted(tally.items())), [h.text() for h in hits], extra)
