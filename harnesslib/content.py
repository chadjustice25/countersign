"""`harness content check [<path> ...] [--history] [--range <range>] [--json]`: private terms kept out of a repository (D96 (D8)).

A person keeps a list of terms that must not appear in a repository other people can read: an
account name, a home path, the name of a private project. The list is itself the private
information, so it lives only in the personal layer, `~/.config/harness/content.json` (or
HARNESS_CONFIG_HOME), which is never committed. This command looks for the terms and says where
each was found by file, line and the term's number in that list. It never prints a term: where a
path holds one, the path is printed with `<term N>` in its place, and where terms overlap or touch
there, all of them are covered by one mark. Covering takes no account of the case of any letter;
a letter written as other characters (an accent apart from its letter) is not covered, apart from
what its own lower case is written with. Two places
that then read alike are numbered. A character that is not printable is written as an
escape. No message names this machine's path to a layer: a home folder may itself be private.

`content.json`, in the three layers of `harness config`:
  terms    personal layer only. A list; each item is a string, or {"term": "...", "word": true,
           "case_sensitive": true}. A term matches anywhere in a line, in either case of the ASCII
           letters (any other letter matches only as written, so list both forms of such a term); `word`
           asks that no ASCII letter, digit or underscore touch it on either side; `case_sensitive`
           asks for the exact case. At least 3 characters, no space at an end, no line break.
           Numbered from 1 in the order written.
  exclude  harness and project layers only. A list of path patterns (as fnmatch, on the path from
           the root with `/`; `*` crosses folders) that are not read. A personal layer cannot
           add one: skipping a file is a project change, made in a commit that is reviewed. So in a
           git checkout the patterns must be the project's own, in a content.json that is staged just
           as it is on disk. Anything else is an ERROR, a change to its notes that is not staged
           included: the next commit could hold the file and not the reason it was skipped.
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
GIT_DIR and the like say; only an index in that repository's own git folder, where git makes one
for a hook of `git commit -a` or of a commit of some paths, is followed, since the commit is made of it.
One elsewhere is an ERROR, unless GIT_DIR says it is another repository's. A submodule is another repository: it is
an ERROR unless a committed layer excludes it. Reading nothing is an ERROR, never a PASS.

With --history, what git holds is read as well, each object once: every commit (author, committer,
other headers, message), every file as stored, so one that was later removed is still found and
so is a binary one, every full path a commit held (a term of several folders is found in a path
later removed), every annotated tag, and the name of every ref. The default is every branch and
tag, local and remote-tracking, and HEAD; `--range` narrows it to a commit or a range such as
`A..B`, and `--range=--all` adds the other refs (notes, the stash). A range with no commit in it
is an ERROR. The names of all refs are read whatever the range. A range gives the commits and the files it adds; each of its commits' folders is read
whole all the same, so a path made of a folder kept from before the range is still found. A file
whose content was there before the range is not read again under a name the range gives it: check
the whole history, not a range, before a repository is made public. A file still in the tree is
then reported twice: as the file, and as history. A commit or tag that names an encoding for its
text is read as its bytes and as that text. The encodings read are UTF-8 and those of one byte a
letter (ASCII, ISO-8859, Windows-125x, KOI8-R, -T and -U); any other is an ERROR, and so are bytes that are no
letter in the one named. Replaced objects and grafts are not followed, and a shallow clone is an
ERROR, as is a clone that lacks an object it is asked for: what is not here cannot be read. Only a
repository that names its objects by SHA-1 (git's default) has its history read; one that uses SHA-256 is an ERROR.

A term is looked for as the bytes it has in UTF-8. In a file kept in an encoding that writes its
letters otherwise, such as UTF-16, it is not found.

Findings, each with an id a control can assert: private-term (file:line), private-term-path,
private-term-history (a commit and which part of it, a stored file and line, a name in a folder,
a tag, a ref's name), committed-terms (a harness or project layer holds terms: remove them, and
treat them as published if the commit was pushed), bad-term, bad-exclude, bad-shape, unknown-key,
personal-not-allowed.

Result line `PASS|FAIL|ERROR content: ...`; exit 0 PASS, 1 FAIL (a term was found, or a committed
layer holds terms), 3 ERROR (nothing could be judged: no terms in effect, the config is wrong or
cannot be read, an exclusion is not staged, the arguments were not understood, a path given does not exist, nothing was read,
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
CONFIG_PRIVATE = (("terms",), ("notes",), ("exclude",))  # a pattern often names what is private: a folder called after a project
CONFIG_KEYS = ("terms", "exclude", "notes")  # any other key is counted, never named: it may be a misspelt `terms`
MIN_TERM = 3
MAX_LISTED = 200  # finding lines printed; the rest are counted (the JSON carries them all)
TERM_KEYS = {"term", "word", "case_sensitive"}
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


@functools.lru_cache(maxsize=None)
def commit_index(root: str) -> Optional[str]:
    """The index GIT_INDEX_FILE names, when it lies in the git folder of the checkout at root; else None.

    git makes one there for `git commit -a`, `-p` or with paths, and names it to the hook: that index, not the usual
    one, is what the commit will hold."""
    index, folder = named_index(root)
    return index if index and os.path.realpath(os.path.dirname(index)) == folder else None


def index_elsewhere(root: str) -> bool:
    """Whether GIT_INDEX_FILE names an index outside this checkout's git folder that a commit here could be made of.

    When GIT_DIR names another repository the setting is that one's (its hook called this command), and is not followed.
    Without GIT_DIR, which git leaves out in a main checkout's hook, it is another's when this command was started in
    another checkout and the index lies in that one's git folder: a hook there that checks a linked worktree (--root)."""
    index, folder = named_index(root)
    if not index or commit_index(root):
        return False
    other = os.environ.get("GIT_DIR")
    if other:
        return os.path.realpath(other) == folder
    here, here_folder = named_index(os.getcwd())
    return not here or here_folder == folder or os.path.realpath(os.path.dirname(here)) != here_folder


@functools.lru_cache(maxsize=None)
def named_index(root: str) -> Tuple[Optional[str], str]:
    """The index GIT_INDEX_FILE names and the git folder of the checkout at root; (None, "") without either."""
    named = os.environ.get("GIT_INDEX_FILE")
    if not named:
        return None, ""
    found = []
    for ask in ("--show-toplevel", "--absolute-git-dir"):
        try:
            p = subprocess.run(["git", "-C", root, "rev-parse", ask], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               stdin=subprocess.DEVNULL, env=clean_env())
        except OSError:
            return None, ""
        if p.returncode != 0:
            return None, ""
        found.append(os.fsdecode(p.stdout[:-1]))
    return os.path.join(found[0], named), os.path.realpath(found[1])  # git takes a relative one from the checkout's top


def clean_env() -> Dict[str, str]:
    return dict({k: v for k, v in os.environ.items() if k not in GIT_DROPPED}, **GIT_ENV)


def git_env(root: str) -> Dict[str, str]:
    index = commit_index(root)
    return dict(clean_env(), GIT_INDEX_FILE=index) if index else clean_env()


def git(root: str, *args: str) -> Tuple[int, bytes]:
    try:
        p = subprocess.run(["git", "-C", root] + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           stdin=subprocess.DEVNULL, env=git_env(root))
    except OSError:
        return 127, b""
    return p.returncode, p.stdout


def checkout_root(start: str) -> Optional[str]:
    """The top of the git checkout holding start, as git prints it (a name may end in a space); None outside one."""
    code, out = git(start, "rev-parse", "--show-toplevel")
    if code != 0 or not out.strip(b"\r\n"):
        return None
    return os.fsdecode(out[:-1] if out.endswith(b"\n") else out)


def term_problem(item: Any) -> Optional[str]:
    """What is wrong with one item of `terms`, in words that do not repeat it; None when it is right."""
    if isinstance(item, str):
        text: Any = item
    elif isinstance(item, dict):
        if set(item) - TERM_KEYS:
            return "has a key other than term, word and case_sensitive"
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
        plain = re.escape(text.encode("utf-8"))
        body = edge % plain
        # on bytes, re.IGNORECASE folds the ASCII letters only: any other letter of a term matches as written
        flags = 0 if exact else re.IGNORECASE
        self.pattern = re.compile(body, flags)
        # For covering a term in what is printed: every place it starts, overlapping ones too, and inside a longer
        # word or in the other case as well, of any letter. `word` and `case_sensitive` say what is a finding;
        # neither makes a term fit to print.
        self.folded = "".join(fold(c) for c in text)
        self.every = re.compile("(?=(" + re.escape(self.folded) + "))")


class Hit:
    """One finding. `where` is what is printed, with terms covered, so two places can read alike there;
    `place` is the path or name as it is, which tells them apart. It is never printed."""
    def __init__(self, fid: str, where: str, term: int, line: Optional[int] = None, place: str = ""):
        self.id, self.where, self.term, self.line, self.place = fid, where, term, line, place

    def text(self) -> str:
        at = f"{self.where}:{self.line}" if self.line is not None else self.where
        return f"error {at}: term {self.term} [{self.id}]"

    def obj(self) -> Dict[str, Any]:
        return {"id": self.id, "where": self.where, "line": self.line, "term": self.term}


def fold(letter: str) -> str:
    """One letter with its case taken away. By way of the upper case, since folding alone keeps two letters apart that
    share one: a dotless `ı` is written `I` in capitals. Every letter's lower, upper and title case fold as it does."""
    return letter.upper().casefold()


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
    reach = text if text.endswith("/") else text + "/"
    # Letter by letter, with where each came from: one letter can fold to several (`İ` to an `i` and a dot).
    folded, came_from = [], []
    for i, letter in enumerate(reach):
        for part in fold(letter):
            folded.append(part)
            came_from.append(i)
    spans = sorted((came_from[m.start(1)], min(came_from[m.end(1) - 1] + 1, len(text)), t.number)
                   for t in terms for m in t.every.finditer("".join(folded)))
    out, at, i = [], 0, 0
    while i < len(spans):
        start, end, number = spans[i]
        i += 1
        while i < len(spans) and spans[i][0] <= end:
            end, number = max(end, spans[i][1]), min(number, spans[i][2])
            i += 1
        out.append(text[at:start] + "<term %d>" % number)
        at = end
    out.append(text[at:])
    return printable("".join(out).encode("utf-8", "surrogateescape").decode("utf-8", "replace"))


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


def exclude_is_staged(root: str, loaded: Any) -> bool:
    """Whether the `exclude` in effect is the project's own, in a content.json that is staged just as it is on disk.

    The two are compared as bytes (but for line ends), and the staged one is not read as settings: whatever a second
    reader let through that the first refuses (a key written twice, a list of terms) would be an exclusion nobody
    checked. A link, a file in a merge conflict and one git does not track are not staged files."""
    if "exclude" not in loaded.data.get("project", {}):
        return False  # the harness's own layer: no commit of this project shows it
    rel = ".harness/content.json"
    code, out = git(root, "ls-files", "-s", "-z", "--", rel)
    # the path too: asked for a name that is a folder in the index, git lists what the folder holds
    entry = re.fullmatch(rb"100(?:644|755) ([0-9a-f]+) 0\t" + re.escape(rel.encode()) + rb"\0", out) if code == 0 else None
    if entry is None:
        return False
    code, staged = git(root, "cat-file", "blob", entry.group(1).decode())
    disk = on_disk(root, rel, rel)
    return code == 0 and disk is not None and disk.replace(b"\r\n", b"\n") == staged.replace(b"\r\n", b"\n")


def tell_apart(hits: List[Hit]) -> None:
    """Numbers the places that are printed alike once their terms are covered, in both forms of output."""
    places: Dict[str, List[str]] = {}
    for h in hits:
        held = places.setdefault(h.where, [])
        if h.place not in held:
            held.append(h.place)
    used, names = set(places), {}
    for where, held in places.items():
        for i, place in enumerate(held if len(held) > 1 else []):
            name = f"{where} (place {i + 1} of {len(held)})"
            while name in used:  # a file may be called just that
                name += "*"
            used.add(name)
            names[(where, place)] = name
    for h in hits:
        h.where = names.get((h.where, h.place), h.where)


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
                    hits.append(Hit("private-term-path", masked(rel, terms), number, place=rel))
        return not seen[rel]

    def lines(data: bytes, where: str, rel: str) -> None:
        for line, number in scan(data, terms):
            hits.append(Hit("private-term", where, number, line, rel))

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
                    lines(disk, shown, rel)  # the same but for line ends (git on Windows): one report, not two
                elif disk is None:
                    lines(data, f"{shown} (staged, not on disk)", rel)
                else:
                    lines(disk, shown, rel)
                    lines(data, f"{shown} (staged)", rel)
    read = sum(1 for excluded in seen.values() if not excluded)
    skipped = len(seen) - read
    if not read:
        raise ContentError(f"no file was read ({skipped} excluded), so nothing was judged [nothing-read]")
    once = {(h.where, h.place, h.line or 0, h.term, h.id): h for h in hits}  # a merge under way lists one path three times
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
                                 stderr=subprocess.DEVNULL, env=git_env(root))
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


TREE_LINE = re.compile(rb"tree ([0-9a-fA-F]{40})\Z")  # git reads an object's name in either case
PARENT_LINE = re.compile(rb"parent [0-9a-fA-F]{40}\Z")
# The encodings read: UTF-8, and those of one byte a letter, and the same letters in Python as in git. In others the
# two can differ (0x5C in Shift_JIS is a yen sign to one and a backslash to the other), so a term could be missed.
READ_ENCODINGS = re.compile(r"(utf-8|ascii|iso8859-[0-9]+|cp125[0-8]|koi8-[rtu])\Z")


def commit_parts(data: bytes) -> Iterator[Tuple[str, bytes]]:
    """A commit object as (part, bytes): its tree's name, author, committer, any other header line, then the message.

    A commit starts with its tree and then its parents. A `parent` line anywhere else is a `header`, and is
    read: git follows no object from it. A commit whose tree cannot be told is an ERROR: its paths would be missed."""
    head, _, message = data.partition(b"\n\n")
    lines = head.split(b"\n")
    tree = TREE_LINE.match(lines[0])
    if tree is None:
        raise ContentError("a commit does not start with the name of its tree, so its paths are not known")
    yield "tree", tree.group(1).lower()
    at = 1
    while at < len(lines) and PARENT_LINE.match(lines[at]):  # holds only an object name
        at += 1
    for line in lines[at:]:
        key = line.split(b" ", 1)[0].decode("ascii", "replace")
        yield (key if key in ("author", "committer") else "header"), line
    yield "message", message


def other_encodings(data: bytes, what: str, terms: List["Term"]) -> List[str]:
    """The encodings that a commit or tag names for its text in an `encoding` header.

    A term is listed as UTF-8, so a letter the other encoding writes with other bytes would not be found
    in the bytes as stored. One that is not among those read here is an ERROR, never a guess."""
    found: List[str] = []
    for line in data.partition(b"\n\n")[0].split(b"\n"):
        if line.startswith(b"encoding "):
            name = line[9:].decode("utf-8", "surrogateescape")
            try:
                known = codecs.lookup(name).name
            except (LookupError, ValueError, TypeError):
                known = ""
            if not READ_ENCODINGS.match(known):
                raise ContentError(f"{what} names an encoding for its text that is not read here "
                                   f"({masked(name, terms)}), so a term in it could be missed [encoding]")
            found.append(known)
    return found


def found_in(text: bytes, what: str, terms: List["Term"], encodings: List[str]) -> List[int]:
    """The number of each term in text: in its bytes as stored, and in what each encoding named makes of them."""
    numbers = {n for _, n in scan(text, terms)}
    for name in encodings:
        try:
            numbers |= {n for _, n in scan(text.decode(name).encode("utf-8"), terms)}
        except UnicodeDecodeError:
            raise ContentError(f"{what} holds bytes that are no letter in the encoding it names for its text, "
                               "so a term in it could be missed [encoding]")
    return sorted(numbers)


def tree_entries(data: bytes) -> Iterator[Tuple[bytes, str, bool]]:
    """(name, object name, whether it is a folder) for each entry of a tree object: `<mode> <name>\\0<object name, raw>`.
    The mode is read as git reads it, as a number whose last bits say the kind: `040000` names a folder as `40000` does."""
    width = 20  # a SHA-1 object name; check_history refuses a repository with another object format
    at = 0
    try:
        while at < len(data):
            end = data.index(b"\0", at)
            space = data.index(b" ", at, end)
            mode, child = data[at:space], data[end + 1:end + 1 + width]
            if len(child) != width or not mode or mode.strip(b"01234567"):
                raise ValueError
            yield data[space + 1:end], child.hex(), int(mode, 8) & 0o170000 == stat.S_IFDIR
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
                  seen: Optional[Set[Tuple[str, bytes]]] = None) -> Iterator[Tuple[bytes, bytes, str]]:
    """(the path of the folder above with its `/`, the full path, the tree that names it)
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
            yield above, full, sha
            if folder:
                stack.append((child, full))


def range_args(rev_range: Optional[str], terms: List[Term]) -> List[str]:
    """What `git rev-list` is given. An option is refused, apart from the four that name sets of refs: one could write a file."""
    if rev_range is None:
        return list(DEFAULT_RANGE)
    if not rev_range.strip() or rev_range.startswith("^") or (rev_range.startswith("-") and rev_range not in REF_SETS):
        raise ContentError("--range takes a commit, a range such as A..B, or one of " + ", ".join(REF_SETS) + " [bad-range]")
    return [rev_range]


def check_history(root: str, rev_range: Optional[str], terms: List[Term]) -> Tuple[List[Hit], int]:
    """Hits in everything git holds for rev_range, and how many commits that is.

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
            hits.append(Hit("private-term-history", f"ref {masked(name.decode('utf-8', 'surrogateescape'), terms)}", number,
                            place=name.decode("utf-8", "surrogateescape")))
    commits = 0
    roots: List[str] = []
    trees: Trees = {}
    for sha, kind, data in objects(root, list(paths)):
        short = sha[:10]
        if kind == b"commit":
            commits += 1
            also = other_encodings(data, f"commit {short}", terms)
            for part, text in commit_parts(data):
                if part == "tree":
                    roots.append(text.decode("ascii"))
                    continue
                for number in found_in(text, f"commit {short}", terms, also):
                    hits.append(Hit("private-term-history", f"commit {short} {part}", number))
        elif kind == b"blob":
            where = f"history {masked(paths[sha], terms)} (blob {short})"
            for line_no, number in scan(data, terms):
                hits.append(Hit("private-term-history", where, number, line_no))
        elif kind == b"tree":
            trees[sha] = list(tree_entries(data))
        elif kind == b"tag":
            for number in found_in(data, f"tag {short}", terms, other_encodings(data, f"tag {short}", terms)):
                hits.append(Hit("private-term-history", f"tag {short}", number))
    if not commits:
        raise ContentError("the range holds no commit, so no history was read (a range written backwards, an empty "
                           "one, or a set of refs with nothing in it) [nothing-read]")
    listed = sorted(trees)  # the folders the range itself holds
    read_folders(root, trees, roots + listed)  # and those its commits kept from before it
    seen: Set[Tuple[str, bytes]] = set()

    def names(tops: List[str], note: str) -> None:
        for above, full, tree in history_paths(tops, trees, seen):
            found = [t.number for t in terms if t.pattern.search(full) and not t.pattern.search(above)]
            if found:
                shown = masked(full.rstrip(b"/").decode("utf-8", "surrogateescape"), terms)
                for number in found:
                    hits.append(Hit("private-term-history", f"history path {shown} (tree {tree[:10]}{note})", number,
                                    place=full.decode("utf-8", "surrogateescape")))
    # Every full path a commit held, so a term of several folders is found in a path that was later removed.
    # A term already in the folder above was reported there, once, and is not repeated for all it holds.
    names(roots, "")
    # A folder that no commit read holds, only a tag: its names are read too.
    walked = {sha for sha, _ in seen}
    inside = {child for entries in trees.values() for _, child, folder in entries if folder}
    names([sha for sha in listed if sha not in walked and sha not in inside], ", held by a tag")
    return hits, commits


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
    exclude = list(loaded.effective.get("exclude") or [])
    try:
        if index_elsewhere(root):
            raise ContentError("GIT_INDEX_FILE names an index outside this repository's git folder, so it cannot be told whether "
                               "the next commit is made of that one or of the usual one. Take the setting out "
                               "(`env -u GIT_INDEX_FILE ...`), or keep that index in the git folder [index-elsewhere]")
        if exclude and checkout_root(root) is not None and not exclude_is_staged(root, loaded):
            raise ContentError(f"{len(exclude)} pattern(s) in `exclude` are not in a project content.json that is staged as it is "
                               "on disk, so the next commit could hold files that were skipped here and not the reason. Stage it "
                               "(`git add .harness/content.json`), or take the patterns out [exclude-not-staged]")
        hits, read, skipped = check_tree(root, args.paths, terms, exclude)
        commits = 0
        if args.history:
            more, commits = check_history(root, args.rev_range, terms)
            hits += more
        elif args.rev_range is not None:
            raise ContentError("--range says what --history reads, and --history was not given [bad-arguments]")
    except ContentError as exc:
        return done(r.ERROR, str(exc), [], {})
    scope = f"{read} file(s)" + (f", {skipped} excluded" if skipped else "") + \
        (f", {commits} commit(s)" if args.history else "")
    places = len({(h.where, h.place) for h in hits})
    tell_apart(hits)
    extra = {"files": read, "excluded": skipped, "commits": commits if args.history else None,
             "terms": len(terms), "hits": [h.obj() for h in hits]}
    if not hits:
        return done(r.PASS, f"{scope}, {len(terms)} term(s), 0 hits", [], extra)
    tally: Dict[str, int] = {}
    for h in hits:
        tally[h.id] = tally.get(h.id, 0) + 1
    found = len({h.term for h in hits})
    return done(r.FAIL, f"{len(hits)} hit(s) of {found} term(s) in {places} place(s), in {scope}: "
                + ", ".join(f"{k} x{v}" for k, v in sorted(tally.items())), [h.text() for h in hits], extra)
