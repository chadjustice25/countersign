"""The selftest's controls as one archive, so that an installed copy can run them.

A checkout has the controls as a folder, `fixtures/`. A wheel cannot carry that folder as it is:
the build leaves out files under dot folders, follows a link to a folder and drops a link that
points nowhere, and an installer may add byte-code caches beside the files. So the build
(setup.py) packs the folder into `harnesslib/controls.zip`, and `harness selftest` in an installed
copy unpacks that into a private temporary folder and runs from there. Nothing is written beside
the installed code.

The archive is a zip, stored without compression and with fixed dates, so that the same folder
gives the same bytes on any machine:

    manifest.json     {"format": 1, "entries": [...]}, the entries sorted by path
    blobs/<sha256>    each distinct file content, once

An entry is `{"path", "kind": "file", "sha256", "size", "exec"}` or
`{"path", "kind": "link", "target"}`. A path is relative, with `/` between its parts. Folders are
not entries: git keeps no empty one, so a clone has none to carry. No two paths, and no two of the
folders above them, may differ only in letter case or in how a letter is composed: on some disks
they would be one name, and the second would land on the first. Each member is stored as it is,
neither compressed nor encrypted.

The archive is part of the package and is trusted as much as the code beside it. The checks here
are against a damaged or wrongly built archive, not a hostile one; anything they are unsure of
is refused (`Refused`), when packing and when unpacking, and nothing is written until every
byte has been checked.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import tempfile
import unicodedata
import zipfile
from typing import BinaryIO, Dict, Iterable, List, Optional, Set, Tuple, Union

from harnesslib import strictjson

ARCHIVE_NAME = "controls.zip"
MANIFEST = "manifest.json"
FORMAT = 1
FILE_KEYS = {"path", "kind", "sha256", "size", "exec"}
LINK_KEYS = {"path", "kind", "target"}
ZIP_DATE = (1980, 1, 1, 0, 0, 0)
HEX = frozenset("0123456789abcdef")

Entry = Dict[str, object]


class Refused(Exception):
    """A folder that cannot be packed, or an archive that will not be unpacked."""


class NotAsListed(Refused):
    """A folder that does not hold exactly what the list given with it names."""

    def __init__(self, extra: List[str], gone: List[str]):
        alike = composed_alike(extra, gone)
        super().__init__(f"{len(extra)} path(s) are not in the list ({', '.join(shown(p) for p in extra[:3])}) and "
                         f"{len(gone)} listed path(s) are not there ({', '.join(shown(p) for p in gone[:3])})"
                         + (f"; {alike} of them differ from a listed name only in how a letter is composed" if alike else ""))
        self.extra, self.gone = extra, gone


def usable_path(path: object) -> bool:
    """A relative path from the top that cannot leave it. Names Windows cannot hold are not looked for."""
    if not isinstance(path, str) or not path:
        return False
    if any(ord(c) < 32 or ord(c) == 127 or c in "\\:" for c in path):
        return False  # a backslash or a drive letter means another place on Windows
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        return False  # a name that is not text
    return all(part not in ("", ".", "..") for part in path.split("/"))


def link_stays_inside(path: str, target: object) -> bool:
    """A link's text: up at most as far as the top, then down by plain names.

    With every link of that shape, and no link above any entry, following links never leaves the top.
    """
    if not isinstance(target, str):
        return False
    parts = target.split("/")
    ups = 0
    while ups < len(parts) and parts[ups] == "..":
        ups += 1
    return ups <= path.count("/") and usable_path("/".join(parts[ups:]))


def shown(path: object) -> str:
    return repr(path)[:80]


def folded(name: str) -> str:
    """A name as a disk that ignores letter case and the way a letter is composed would keep it."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFD", name).casefold())


def one_spelling(paths: List[str]) -> None:
    """Refused when two names, of entries or of the folders above them, are one name on such a disk.

    There the two would be one file or one folder, so the copy would not be the source; and a link
    reached under its other spelling sits at another depth than its path says, where its text can
    lead out of the folder.
    """
    spelt: Dict[str, str] = {}
    for path in sorted(paths):
        parts = path.split("/")
        for n in range(1, len(parts) + 1):
            written, key = "/".join(parts[:n]), "/".join(folded(part) for part in parts[:n])
            if spelt.setdefault(key, written) != written:
                raise Refused(f"{shown(spelt[key])} and {shown(written)} differ only in letter case or in how a "
                              "letter is composed; on some disks they are one name")


def plain_folder(top: str, parts: List[str]) -> str:
    """Make the folder `parts` under `top` one name at a time, and return it. Refused if a name on the way is a link."""
    here = top
    for part in parts:
        here = os.path.join(here, part)
        if os.path.islink(here):
            raise Refused(f"{shown('/'.join(parts))} would be reached through a link")
        if not os.path.isdir(here):
            os.mkdir(here)
    return here


def scan(root: str) -> Tuple[List[Entry], Dict[str, bytes], Set[str]]:
    """Every file and link under the folder as entries sorted by path, the contents by hash, and the folders."""
    if os.path.islink(root) or not os.path.isdir(root):
        raise Refused(f"{shown(root)} is not a folder")
    entries: List[Entry] = []
    blobs: Dict[str, bytes] = {}
    folders: Set[str] = set()
    def unreadable(exc: OSError) -> None:
        raise Refused(f"cannot list {shown(exc.filename)} ({exc.strerror or exc})")

    for here, dirs, files in os.walk(root, onerror=unreadable):  # a link to a folder is listed, never entered
        prefix = os.path.relpath(here, root).replace(os.sep, "/")
        prefix = "" if prefix == "." else prefix + "/"
        if prefix:
            folders.add(prefix[:-1])
        for name in dirs + files:
            path, full = prefix + name, os.path.join(here, name)
            try:
                mode = os.lstat(full).st_mode
                target = os.readlink(full) if stat.S_ISLNK(mode) else ""
                data = b""
                if stat.S_ISREG(mode):
                    with open(full, "rb") as fh:
                        data = fh.read()
            except OSError as exc:
                raise Refused(f"cannot read {shown(path)} ({exc.strerror or exc})") from None
            if stat.S_ISDIR(mode):
                continue
            if not usable_path(path):
                raise Refused(f"{shown(path)} is a path the archive cannot hold")
            if stat.S_ISLNK(mode):
                if not link_stays_inside(path, target):
                    raise Refused(f"the link {shown(path)} points outside the folder, or not by plain names: {shown(target)}")
                entries.append({"path": path, "kind": "link", "target": target})
            elif stat.S_ISREG(mode):
                sha = hashlib.sha256(data).hexdigest()
                blobs[sha] = data
                entries.append({"path": path, "kind": "file", "sha256": sha, "size": len(data), "exec": bool(mode & 0o100)})
            else:
                raise Refused(f"{shown(path)} is not a file, a folder or a link")
    entries.sort(key=lambda e: str(e["path"]))
    return entries, blobs, folders


def entries_of(root: str) -> List[Entry]:
    return scan(root)[0]


def apart(paths: Iterable[str], listed: Iterable[str]) -> Tuple[List[str], List[str]]:
    """The paths the list does not name, and the listed paths that are not among them, each sorted.

    Names are compared as they are spelt. Git can track two names that differ only in how a letter is
    composed, and a disk can give a name in another form than git lists it; to take such names for
    one would let a tracked file go missing unseen, so a build from such a disk stops and says so.
    """
    there, wanted = set(paths), set(listed)
    return sorted(there - wanted), sorted(wanted - there)


def composed_alike(extra: Iterable[str], gone: Iterable[str]) -> int:
    """How many of the paths that are not in the list are a listed path in another composition."""
    wanted = {unicodedata.normalize("NFC", p) for p in gone}
    return sum(1 for p in extra if unicodedata.normalize("NFC", p) in wanted)


# A hook or a file-system monitor the person's settings name is not run to read a list.
QUIET_GIT = ("-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false")


def git_tracks(repo: str, folder: str) -> Optional[List[str]]:
    """The files git tracks under repo/folder, by their path from there; with "" for the folder, all it
    tracks. None when repo is no clone.

    Asked of the checkout the folder lies in, whatever the environment says: every GIT_ variable is
    left out, since under a git hook they name the caller's repository, and others change how a path
    is matched or have git write a trace. Git is asked for all it tracks and the folder's files are
    picked out here by their exact spelling, so no setting of git's decides what "in the folder"
    means. Refused when git cannot be started or will not say: a clone's folder is packed only when
    it can be held against what git tracks.
    """
    if not os.path.lexists(os.path.join(repo, ".git")):
        return None
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    try:
        p = subprocess.run(["git", "-C", repo, *QUIET_GIT, "ls-files", "-z"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as exc:  # no git on the PATH, as in a slim container image
        raise Refused(f"this is a clone and git cannot be started ({exc.strerror or exc}), so the build cannot tell what "
                      f"belongs in {folder or 'the package'}/. Put git on the PATH, or build from a copy without .git")
    if p.returncode != 0:  # a clone that belongs to somebody else, for one: a folder mounted into a container
        said = (p.stderr.decode("utf-8", "replace").strip().splitlines() or [f"exit {p.returncode}"])[0]
        raise Refused(f"git cannot say what it tracks in {folder}/ ({said[:200]}). Put that right, or build from a copy without .git")
    names = [os.fsdecode(n) for n in p.stdout.split(b"\0") if n]
    return [n[len(folder) + 1:] for n in names if n.startswith(folder + "/")] if folder else names


def not_as_listed(root: str, listed: Iterable[str]) -> Tuple[List[str], List[str]]:
    """The paths in the folder that the list does not name, and the listed paths the folder lacks.

    The list says what belongs in the folder: for a clone, every file git tracks there. The folder is
    held against the whole list. Asking git only for what was deleted is not enough: a sparse
    checkout never wrote the files out, and git does not call them deleted.
    """
    return apart([str(e["path"]) for e in entries_of(root)], listed)


def build(root: str, out: str, listed: Optional[Iterable[str]] = None) -> Dict[str, object]:
    """Pack the folder into an archive at `out`, replacing what is there. Returns the manifest.

    With a list of what belongs in the folder, the entries that are packed are held against it, and
    nothing is written if they differ (`NotAsListed`): a look at the folder beforehand says nothing
    of a file that came or went since.
    """
    entries, blobs, _ = scan(root)
    if listed is not None:
        extra, gone = apart((str(e["path"]) for e in entries), listed)
        if extra or gone:
            raise NotAsListed(extra, gone)
    manifest: Dict[str, object] = {"format": FORMAT, "entries": entries}
    checked_entries(manifest)  # never write an archive that unpacking would refuse
    members = [(MANIFEST, json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("ascii"))]
    members += [(f"blobs/{sha}", blobs[sha]) for sha in sorted(blobs)]
    fd, tmp = tempfile.mkstemp(prefix=".controls-", dir=os.path.dirname(os.path.abspath(out)))
    try:
        with os.fdopen(fd, "wb") as fh, zipfile.ZipFile(fh, "w", zipfile.ZIP_STORED) as zf:
            for name, data in members:
                info = zipfile.ZipInfo(name, ZIP_DATE)
                info.compress_type, info.create_system, info.external_attr = zipfile.ZIP_STORED, 3, 0o644 << 16
                zf.writestr(info, data)
        os.chmod(tmp, 0o644)
        os.replace(tmp, out)  # never written through: `out` may be a hard link to another tree's file
    except BaseException:
        if os.path.lexists(tmp):
            os.unlink(tmp)
        raise
    return manifest


def no_repeats(pairs: List[Tuple[str, object]]) -> Dict[str, object]:
    seen: Dict[str, object] = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(f"the key {shown(key)} is there twice")
        seen[key] = value
    return seen


def checked_entries(manifest: object) -> List[Entry]:
    """The manifest's entries, or Refused: format 1, sorted, each one a whole file or link entry."""
    if (not isinstance(manifest, dict) or set(manifest) != {"format", "entries"} or type(manifest["format"]) is not int
            or manifest["format"] != FORMAT or not isinstance(manifest["entries"], list)):
        raise Refused(f"its manifest is not a format {FORMAT} manifest")
    if not manifest["entries"]:
        raise Refused("it holds no controls")
    last = None
    for entry in manifest["entries"]:
        if not isinstance(entry, dict) or not usable_path(entry.get("path")):
            raise Refused(f"an entry's path is not a plain relative path: {shown(entry.get('path') if isinstance(entry, dict) else entry)}")
        path = entry["path"]
        if last is not None and path <= last:
            raise Refused(f"its entries are out of order, or one path is there twice: {shown(path)}")
        last = path
        if entry.get("kind") == "file" and set(entry) == FILE_KEYS:
            sha, size = entry["sha256"], entry["size"]
            if not isinstance(sha, str) or len(sha) != 64 or not set(sha) <= HEX:
                raise Refused(f"{shown(path)}: its sha256 is not 64 lower-case hex digits")
            if type(size) is not int or size < 0 or type(entry["exec"]) is not bool:
                raise Refused(f"{shown(path)}: its size or its exec flag is not of the right kind")
        elif entry.get("kind") == "link" and set(entry) == LINK_KEYS:
            if not link_stays_inside(path, entry["target"]):
                raise Refused(f"the link {shown(path)} points outside the folder, or not by plain names: {shown(entry['target'])}")
        else:
            raise Refused(f"{shown(path)}: not a file or a link entry with exactly the keys of one")
    paths = {str(e["path"]) for e in manifest["entries"]}
    for path in sorted(paths):
        parts = path.split("/")
        for n in range(1, len(parts)):
            if "/".join(parts[:n]) in paths:  # a folder cannot be made where a file or a link is
                raise Refused(f"{shown(path)} is below {shown('/'.join(parts[:n]))}, which is a file or a link")
    one_spelling(sorted(paths))
    return manifest["entries"]


def read(archive: Union[str, BinaryIO]) -> Tuple[Dict[str, object], Dict[str, bytes]]:
    """The archive's manifest and its contents by hash, every byte checked; or Refused. Writes nothing."""
    try:
        zf = zipfile.ZipFile(archive)
    except (zipfile.BadZipFile, OSError, ValueError, RuntimeError, EOFError) as exc:
        raise Refused(f"it is not a zip archive that can be read ({str(exc)[:80]})") from None
    with zf:
        names = zf.namelist()
        if len(set(names)) != len(names):
            raise Refused("a member is in it twice")
        if any(info.compress_type != zipfile.ZIP_STORED or info.flag_bits & 0x1 for info in zf.infolist()):
            raise Refused("a member is compressed or encrypted; the build stores each one as it is")
        if MANIFEST not in names:
            raise Refused(f"it has no {MANIFEST}")
        try:
            manifest = strictjson.loads(zf.read(MANIFEST).decode("utf-8"), object_pairs_hook=no_repeats)
        except (ValueError, zipfile.BadZipFile, OSError, RuntimeError, EOFError) as exc:  # RuntimeError: nested too deep
            raise Refused(f"its manifest cannot be read as JSON ({str(exc)[:80]})") from None
        entries = checked_entries(manifest)
        wanted = {MANIFEST} | {f"blobs/{e['sha256']}" for e in entries if e["kind"] == "file"}
        if set(names) != wanted:
            odd = sorted(set(names) ^ wanted)[0]
            raise Refused(f"its members are not the manifest and exactly the contents the manifest names: {shown(odd)}")
        blobs: Dict[str, bytes] = {}
        for name in sorted(wanted - {MANIFEST}):
            try:
                data = zf.read(name)
            except (zipfile.BadZipFile, OSError, ValueError, RuntimeError, EOFError) as exc:
                raise Refused(f"the member {name[:24]} cannot be read ({str(exc)[:80]})") from None
            if hashlib.sha256(data).hexdigest() != name[len("blobs/"):]:
                raise Refused(f"the content of the member {name[:24]} is not what its name says")
            blobs[name[len("blobs/"):]] = data
    for entry in entries:
        if entry["kind"] == "file" and len(blobs[str(entry["sha256"])]) != entry["size"]:
            raise Refused(f"{shown(entry['path'])}: its size is not that of its content")
    return manifest, blobs


def unpack(archive: Union[str, BinaryIO], dest: str) -> Dict[str, object]:
    """Unpack into `dest`: a folder that is empty or not there yet. Returns the manifest."""
    manifest, blobs = read(archive)
    entries = checked_entries(manifest)
    doing: object = "the folder itself"
    try:
        if os.path.lexists(dest) and (os.path.islink(dest) or not os.path.isdir(dest) or os.listdir(dest)):
            raise Refused("the place to unpack into is not an empty folder")
        os.makedirs(dest, exist_ok=True)
        top = os.path.realpath(dest)
        for kind in ("file", "link"):  # links last: nothing is ever written through one
            for entry in entries:
                if entry["kind"] != kind:
                    continue
                doing = entry["path"]
                parts = str(entry["path"]).split("/")
                full = os.path.join(plain_folder(top, parts[:-1]), parts[-1])
                if kind == "link":
                    os.symlink(str(entry["target"]), full)
                    continue
                with open(full, "xb") as fh:  # two paths that are one on this disk must not overwrite
                    fh.write(blobs[str(entry["sha256"])])
                os.chmod(full, 0o755 if entry["exec"] else 0o644)
    except OSError as exc:
        raise Refused(f"cannot write {shown(doing)} ({exc.strerror or exc})") from None
    return manifest


def differences(source: str, copy: str) -> List[str]:
    """What tells two folders apart: paths, bytes, executable flags, link texts, folders. Empty if nothing."""
    (a_entries, _, a_folders), (b_entries, _, b_folders) = scan(source), scan(copy)
    a, b = {str(e["path"]): e for e in a_entries}, {str(e["path"]): e for e in b_entries}
    out = [f"only in the source: {shown(p)}" for p in sorted(set(a) - set(b))]
    out += [f"only in the copy: {shown(p)}" for p in sorted(set(b) - set(a))]
    for path in sorted(set(a) & set(b)):
        one, other = a[path], b[path]
        if one["kind"] != other["kind"]:
            out.append(f"{shown(path)}: a {one['kind']} in the source, a {other['kind']} in the copy")
        elif one["kind"] == "link" and one["target"] != other["target"]:
            out.append(f"{shown(path)}: the link's text differs")
        elif one["kind"] == "file" and one["sha256"] != other["sha256"]:
            out.append(f"{shown(path)}: the contents differ")
        elif one["kind"] == "file" and one["exec"] != other["exec"]:
            out.append(f"{shown(path)}: the executable flag differs")
    out += [f"folder only in the source: {shown(p)}" for p in sorted(a_folders - b_folders)]
    out += [f"folder only in the copy: {shown(p)}" for p in sorted(b_folders - a_folders)]
    return out
