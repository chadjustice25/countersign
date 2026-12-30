"""The controls archive (harnesslib/controls.py): what it carries, what it refuses, what a comparison sees,
and what a folder holds beside or short of a list.

Every `*-controls-*` case of this group links to this one file; the folder's name picks the check.
A negative case's control passes when the archive, the folder or the difference is refused or seen
for the stated reason: the probe prints that reason as its own FAIL line. If nothing is refused,
the probe says PASS and the control is wrong.
"""
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import warnings
import zipfile

from harnesslib import controls
from harnesslib import result as r

CASE = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
FILES = {"plain.txt": b"plain\n", "empty": b"", "run.sh": b"#!/bin/sh\necho ok\n", "twin-a.txt": b"twin\n",
         "twin-b.txt": b"twin\n", "bin.dat": bytes(range(256)), ".hidden/config.json": b"{}\n", "deep/er/file.txt": b"deep\n"}
LINKS = {"deep/er/up": "../../plain.txt", "deep/gone": "nowhere.txt", "dirlink": "deep", "only-links/a": "../plain.txt"}


def done(code: int, text: str) -> None:
    print(f"{r.NAMES[code]} module: {text}"[:300])
    sys.exit(code)


def make_tree(root: str, backwards: bool = False, private: bool = False) -> str:
    """The same folder however it is made: in either order, with any dates, readable by all or by the owner."""
    for rel in sorted(FILES, reverse=backwards):
        full = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(FILES[rel])
        os.chmod(full, (0o700 if private else 0o755) if rel == "run.sh" else (0o600 if private else 0o644))
        if backwards:
            os.utime(full, (1_000_000_000, 1_000_000_000))
    for rel in sorted(LINKS, reverse=backwards):
        full = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        os.symlink(LINKS[rel], full)
    return root


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def entry(m: dict, path: str) -> dict:
    return next(e for e in m["entries"] if e["path"] == path)


def write_archive(path: str, manifest: object, members: list) -> str:
    """An archive exactly as given: `manifest` is a dict, raw text, or None for no manifest at all."""
    compressed = zipfile.ZIP_DEFLATED if CASE == "negative-controls-member-compressed" else zipfile.ZIP_STORED
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # a member written twice is one of the cases
        with zipfile.ZipFile(path, "w", compressed) as zf:
            if manifest is not None:
                zf.writestr("manifest.json", manifest if isinstance(manifest, str) else json.dumps(manifest))
            for name, data in members:
                zf.writestr(name, data)
    if CASE == "negative-controls-member-encrypted":  # the "encrypted" bit of the first member, in both its headers
        with open(path, "rb") as fh:
            data = bytearray(fh.read())
        data[6] |= 1
        data[data.index(b"PK\x01\x02") + 8] |= 1
        with open(path, "wb") as fh:
            fh.write(data)
    return path


def add(m: dict, new: dict) -> None:
    m["entries"] = sorted(m["entries"] + [new], key=lambda e: e["path"])


def rename(m: dict, old: str, new: str) -> None:
    entry(m, old)["path"] = new
    m["entries"].sort(key=lambda e: e["path"])


def a_file(path: str) -> dict:
    return {"path": path, "kind": "file", "sha256": sha(b"plain\n"), "size": 6, "exec": False}


def a_link(path: str, target: str) -> dict:
    return {"path": path, "kind": "link", "target": target}


# Each returns the manifest to write (a dict, raw text, or None) after changing the members in place.
ARCHIVES = {
    "negative-controls-no-manifest": lambda m, mem: None,
    "negative-controls-manifest-not-json": lambda m, mem: (mem.clear(), '{"format": NaN, "entries": []}')[1],
    "negative-controls-manifest-key-twice": lambda m, mem: (mem.clear(), '{"format": 1, "format": 1, "entries": []}')[1],
    "negative-controls-format-other": lambda m, mem: dict(m, format=2),
    "negative-controls-format-true": lambda m, mem: (mem.clear(), '{"format": true, "entries": []}')[1],
    "negative-controls-no-entries": lambda m, mem: (mem.clear(), dict(m, entries=[]))[1],
    "negative-controls-link-extra-key": lambda m, mem: (entry(m, "deep/gone").update(exec=True), m)[1],
    "negative-controls-path-dot": lambda m, mem: (rename(m, "plain.txt", "./plain.txt"), m)[1],
    "negative-controls-unpack-into-a-link": lambda m, mem: m,
    "negative-controls-entries-out-of-order": lambda m, mem: dict(m, entries=m["entries"][::-1]),
    "negative-controls-path-twice": lambda m, mem: dict(m, entries=m["entries"][:1] + m["entries"]),
    "negative-controls-path-absolute": lambda m, mem: (rename(m, "plain.txt", "/tmp/plain.txt"), m)[1],
    "negative-controls-path-parent": lambda m, mem: (rename(m, "plain.txt", "../plain.txt"), m)[1],
    "negative-controls-path-backslash": lambda m, mem: (rename(m, "plain.txt", "deep\\plain.txt"), m)[1],
    "negative-controls-path-drive-letter": lambda m, mem: (rename(m, "plain.txt", "C:plain.txt"), m)[1],
    "negative-controls-path-control-character": lambda m, mem: (rename(m, "plain.txt", "plain\n.txt"), m)[1],
    "negative-controls-entry-below-a-link": lambda m, mem: (add(m, a_file("dirlink/inside.txt")), m)[1],
    "negative-controls-entry-below-a-file": lambda m, mem: (add(m, a_file("plain.txt/inside.txt")), m)[1],
    "negative-controls-entry-unknown-kind": lambda m, mem: (add(m, {"path": "folder", "kind": "dir"}), m)[1],
    "negative-controls-entry-extra-key": lambda m, mem: (entry(m, "plain.txt").update(mode=511), m)[1],
    "negative-controls-sha-not-hex": lambda m, mem: (entry(m, "plain.txt").update(sha256=sha(b"plain\n").upper()), m)[1],
    "negative-controls-exec-not-true-or-false": lambda m, mem: (entry(m, "run.sh").update(exec=1), m)[1],
    "negative-controls-content-missing": lambda m, mem: (mem.remove(("blobs/" + sha(b"plain\n"), b"plain\n")), m)[1],
    "negative-controls-member-extra": lambda m, mem: (mem.append(("blobs/" + sha(b"extra\n"), b"extra\n")), m)[1],
    "negative-controls-member-twice": lambda m, mem: (mem.append(("blobs/" + sha(b"plain\n"), b"plain\n")), m)[1],
    "negative-controls-content-changed": lambda m, mem: (mem.remove(("blobs/" + sha(b"plain\n"), b"plain\n")),
                                                         mem.append(("blobs/" + sha(b"plain\n"), b"other\n")), m)[2],
    "negative-controls-size-wrong": lambda m, mem: (entry(m, "plain.txt").update(size=7), m)[1],
    "negative-controls-size-true": lambda m, mem: (entry(m, "empty").update(size=False), m)[1],  # False counts as 0
    "negative-controls-manifest-nested-deep": lambda m, mem: (mem.clear(), "[" * 100000 + "]" * 100000)[1],
    "negative-controls-member-compressed": lambda m, mem: m,
    "negative-controls-member-encrypted": lambda m, mem: m,
    # Two names that a disk which ignores case, or the way a letter is composed, keeps as one.
    "negative-controls-names-differ-in-case": lambda m, mem: (add(m, a_file("Plain.txt")), m)[1],
    "negative-controls-folders-differ-in-case": lambda m, mem: (add(m, a_file("Deep/other.txt")), m)[1],
    "negative-controls-names-differ-in-composition": lambda m, mem: (add(m, a_file("caf\u00e9.txt")), add(m, a_file("cafe\u0301.txt")), m)[2],
    # On such a disk X/y is the link X/Y, so the second link would sit one folder higher than its path
    # says, in deep/, and its text would lead out of the folder.
    "negative-controls-link-under-other-spelling": lambda m, mem: (add(m, a_link("X/Y", "../deep")),
                                                                   add(m, a_link("X/y/p", "../../outside")), m)[2],
    "negative-controls-link-absolute": lambda m, mem: (entry(m, "deep/gone").update(target="/etc/hosts"), m)[1],
    "negative-controls-link-above-the-top": lambda m, mem: (entry(m, "deep/er/up").update(target="../../../plain.txt"), m)[1],
    "negative-controls-link-up-after-a-name": lambda m, mem: (entry(m, "deep/gone").update(target="er/../er/file.txt"), m)[1],
    "negative-controls-unpack-into-used-folder": lambda m, mem: m,
}


def spoil_tree(tree: str) -> None:
    """One thing in the folder that must not be packed."""
    if CASE == "negative-controls-pack-link-outside":
        os.symlink("/etc/hosts", os.path.join(tree, "hosts"))
    elif CASE == "negative-controls-pack-link-above-the-top":
        os.symlink("../../elsewhere.txt", os.path.join(tree, "deep", "above"))
    elif CASE == "negative-controls-pack-not-a-file":
        os.mkfifo(os.path.join(tree, "pipe"))
    elif CASE == "negative-controls-pack-odd-name":
        with open(os.path.join(tree, "C:plain.txt"), "wb") as fh:
            fh.write(b"plain\n")
    elif CASE == "negative-controls-pack-unreadable-folder":
        os.chmod(os.path.join(tree, "deep", "er"), 0)
    elif CASE == "negative-controls-pack-unreadable-file":
        os.chmod(os.path.join(tree, "deep", "er", "file.txt"), 0)
    elif CASE == "negative-controls-pack-names-differ-in-case":
        # A disk that ignores case cannot hold the two, so the listing is given as a disk that tells
        # them apart would give it: what is tested is that packing refuses what unpacking would.
        scan = controls.scan

        def listing(root: str) -> tuple:
            entries, blobs, folders = scan(root)
            return sorted(entries + [a_file("Plain.txt")], key=lambda e: e["path"]), blobs, folders
        controls.scan = listing
    else:
        raise KeyError(CASE)


def change_copy(copy: str) -> None:
    """One difference a comparison must see."""
    at = lambda rel: os.path.join(copy, *rel.split("/"))  # noqa: E731
    if CASE == "negative-controls-compare-contents":
        with open(at("plain.txt"), "wb") as fh:
            fh.write(b"plaim\n")
    elif CASE == "negative-controls-compare-executable-flag":
        os.chmod(at("run.sh"), 0o644)
    elif CASE == "negative-controls-compare-link-text":
        os.unlink(at("deep/gone"))
        os.symlink("somewhere.txt", at("deep/gone"))
    elif CASE == "negative-controls-compare-extra-file":
        with open(at("deep/extra.txt"), "wb") as fh:
            fh.write(b"extra\n")
    elif CASE == "negative-controls-compare-missing-file":
        os.unlink(at(".hidden/config.json"))
        with open(at(".hidden/other.json"), "wb") as fh:  # the folder stays, so only the file is missing
            fh.write(b"{}\n")
        os.unlink(at(".hidden/other.json"))
        os.rmdir(at(".hidden"))
        os.mkdir(at(".hidden"))
    elif CASE == "negative-controls-compare-link-made-a-file":
        os.unlink(at("deep/er/up"))
        with open(at("deep/er/up"), "wb") as fh:
            fh.write(b"plain\n")
    elif CASE == "negative-controls-compare-empty-folder":
        os.mkdir(at("deep/hollow"))
    else:
        raise KeyError(CASE)


def held_against_a_list(tree: str) -> None:
    """A folder held against the list of what belongs in it, as the build holds fixtures/ against what git tracks."""
    at = lambda rel: os.path.join(tree, *rel.split("/"))  # noqa: E731
    names = sorted(list(FILES) + list(LINKS))
    if CASE == "negative-controls-listed-extra-file":
        with open(at("deep/stray.txt"), "wb") as fh:
            fh.write(b"stray\n")
    elif CASE == "negative-controls-listed-extra-link":
        os.symlink("er", at("deep/stray"))  # a link to a folder: it is an entry like a file, and is not entered
    elif CASE == "negative-controls-listed-missing-file":
        os.unlink(at("plain.txt"))
    elif CASE == "negative-controls-listed-missing-folder":
        shutil.rmtree(at("deep"))  # as a sparse checkout leaves a group out: git calls none of it deleted
    elif CASE == "negative-controls-listed-both-ways":
        # As many come as go, one of them by a change of letter case only: a count would not tell.
        os.rename(at("plain.txt"), at("Plain.txt"))
        os.unlink(at("empty"))
        with open(at("deep/stray.txt"), "wb") as fh:
            fh.write(b"stray\n")
    elif CASE == "negative-controls-listed-space-after-name":
        names = sorted(n + " " if n == "plain.txt" else n for n in names)  # a name is its every character: git tracks `a` and `a ` apart
    elif CASE == "negative-controls-listed-space-before-name":
        names = sorted(" " + n if n == "plain.txt" else n for n in names)  # nor does a space in front fall away
    elif CASE == "negative-controls-listed-other-composition":
        # The folder has the letter as e and a mark; the list has it as one character. Git can track both
        # names, so to take them for one could lose a tracked file unseen. They are two names.
        with open(at("cafe\u0301.txt"), "wb") as fh:
            fh.write(b"one file\n")
        names = sorted(names + ["caf\u00e9.txt"])
        try:
            controls.build(tree, os.path.join(os.path.dirname(tree), "listed.zip"), names)
        except controls.NotAsListed as exc:
            done(r.FAIL, str(exc).encode("ascii", "backslashreplace").decode("ascii"))
        done(r.PASS, "the folder was packed")
    elif CASE == "negative-controls-listed-when-packing":
        # What is packed is held against the list, not only what was looked at before.
        with open(at("deep/stray.txt"), "wb") as fh:
            fh.write(b"stray\n")
        try:
            controls.build(tree, os.path.join(os.path.dirname(tree), "listed.zip"), names)
        except controls.NotAsListed as exc:
            done(r.FAIL, f"not packed: not in the list {exc.extra}; listed and not there {exc.gone}")
        done(r.PASS, "the folder was packed")
    elif CASE == "negative-controls-listed-when-packing-missing":
        # The same for a listed file that is gone by the time the folder is packed.
        os.unlink(at("plain.txt"))
        try:
            controls.build(tree, os.path.join(os.path.dirname(tree), "listed.zip"), names)
        except controls.NotAsListed as exc:
            done(r.FAIL, f"not packed: not in the list {exc.extra}; listed and not there {exc.gone}")
        done(r.PASS, "the folder was packed")
    elif CASE == "positive-controls-listed-one-use":
        # The list may be something that can be read once only, as a generator is.
        extra, gone = controls.not_as_listed(tree, iter(names))
        if extra or gone:
            done(r.FAIL, f"not in the list: {extra}; listed and not there: {gone}")
        controls.build(tree, os.path.join(os.path.dirname(tree), "listed.zip"), iter(names))
    elif CASE != "positive-controls-listed-agrees":
        raise KeyError(CASE)
    extra, gone = controls.not_as_listed(tree, names)
    if extra or gone:
        done(r.FAIL, f"not in the list: {extra}; listed and not there: {gone}")
    done(r.PASS, f"the folder holds the {len(names)} listed paths and nothing else")


def of_this_copy(tmp: str) -> None:
    """The real controls: what the selftest reads here survives packing and unpacking, byte for byte."""
    from harnesslib import selftest

    with selftest.controls_here() as problem:
        if problem:
            done(r.FAIL, problem)
        source, came_from = selftest.FIXTURES_DIR, selftest.CONTROLS_FROM
        archive, copy = os.path.join(tmp, "controls.zip"), os.path.join(tmp, "copy")
        manifest = controls.build(source, archive)
        controls.unpack(archive, copy)
        told_apart = controls.differences(source, copy)
        if told_apart:
            done(r.FAIL, f"{len(told_apart)} difference(s) after packing and unpacking; first: {told_apart[0]}")
        entries = manifest["entries"]
        groups = {e["path"].split("/")[0] for e in entries}
        with_positive = {e["path"].split("/")[0] for e in entries if e["path"].split("/")[1:2] == ["positive"]}
        if len(groups) < 2 or groups != with_positive:
            done(r.FAIL, f"the archive's groups are not the controls': {sorted(groups ^ with_positive)[:4]}")
        note = ""
        if came_from != "the checkout":  # an installed copy: what was unpacked packs back into the very archive it came in
            with open(archive, "rb") as one, open(os.path.join(selftest.PACKAGE_DIR, controls.ARCHIVE_NAME), "rb") as other:
                if one.read() != other.read():
                    done(r.FAIL, "the controls unpacked from the package do not pack back into the package's archive")
            note = ", and they pack back into the package's own archive"
        files = sum(e["kind"] == "file" for e in entries)
        done(r.PASS, f"{files} files and {len(entries) - files} links in {len(groups)} groups, read from {came_from}, "
                     f"survive packing and unpacking byte for byte{note}")


def through_a_link(tmp: str) -> None:
    """A folder on the way that is a link: nothing is made past it."""
    top = os.path.realpath(os.path.join(tmp, "top"))
    os.makedirs(os.path.join(top, "elsewhere"))
    os.symlink("elsewhere", os.path.join(top, "a"))
    try:
        made = controls.plain_folder(top, ["a", "b"])
    except controls.Refused as exc:
        if os.listdir(os.path.join(top, "elsewhere")):
            done(r.PASS, "refused, but only after something was made past the link")
        done(r.FAIL, str(exc))
    done(r.PASS, f"a folder was made through a link: {os.path.relpath(os.path.realpath(made), top)}")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        if CASE == "positive-controls-of-this-copy":
            of_this_copy(tmp)
        if CASE == "negative-controls-folder-through-a-link":
            through_a_link(tmp)
        tree = make_tree(os.path.join(tmp, "tree"))
        good, copy = os.path.join(tmp, "good.zip"), os.path.join(tmp, "copy")
        if "-controls-listed-" in CASE:
            held_against_a_list(tree)
        if CASE == "negative-controls-list-link-outside":
            # The folder's own listing refuses it, before anything is packed: a comparison lists a folder too.
            os.symlink("/etc/hosts", os.path.join(tree, "hosts"))
            try:
                controls.entries_of(tree)
            except controls.Refused as exc:
                done(r.FAIL, str(exc))
            done(r.PASS, "the folder was listed")
        if CASE.startswith("negative-controls-pack-"):
            spoil_tree(tree)
            try:
                controls.build(tree, good)
            except controls.Refused as exc:
                done(r.FAIL, str(exc))
            finally:
                os.chmod(os.path.join(tree, "deep", "er"), 0o755)
            done(r.PASS, "the folder was packed")
        manifest = controls.build(tree, good)
        if CASE == "positive-controls-same-bytes-each-time":
            again = controls.build(make_tree(os.path.join(tmp, "again"), backwards=True, private=True), os.path.join(tmp, "again.zip"))
            with open(good, "rb") as one, open(os.path.join(tmp, "again.zip"), "rb") as other, zipfile.ZipFile(good) as zf:
                plain = all(i.compress_type == zipfile.ZIP_STORED and i.date_time == (1980, 1, 1, 0, 0, 0) for i in zf.infolist())
                if one.read() != other.read() or again != manifest or not plain:
                    done(r.FAIL, "the same folder, made another way, did not give the same archive")
            done(r.PASS, "the same folder gives the same archive whatever its dates, its order of making and its owner-only modes")
        if CASE == "negative-controls-not-a-zip":
            with open(os.path.join(tmp, "bad.zip"), "wb") as fh:
                fh.write(b"this is not a zip archive\n")
        elif CASE in ARCHIVES:
            with zipfile.ZipFile(good) as zf:
                members = [(n, zf.read(n)) for n in zf.namelist() if n != "manifest.json"]
            write_archive(os.path.join(tmp, "bad.zip"), ARCHIVES[CASE](json.loads(json.dumps(manifest)), members), members)
            if CASE == "negative-controls-unpack-into-used-folder":
                os.mkdir(copy)
                with open(os.path.join(copy, "already-here.txt"), "wb") as fh:
                    fh.write(b"mine\n")
            if CASE == "negative-controls-unpack-into-a-link":
                os.mkdir(os.path.join(tmp, "elsewhere"))
                os.symlink("elsewhere", copy)
        if os.path.exists(os.path.join(tmp, "bad.zip")):
            try:
                controls.unpack(os.path.join(tmp, "bad.zip"), copy)
            except controls.Refused as exc:
                done(r.FAIL, str(exc))
            done(r.PASS, "the archive was unpacked")
        controls.unpack(good, copy)
        if CASE.startswith("negative-controls-compare-"):
            change_copy(copy)
            told_apart = controls.differences(tree, copy)
            done(r.FAIL if told_apart else r.PASS, "; ".join(told_apart) or "the comparison saw no difference")
        if CASE != "positive-controls-round-trip":
            raise KeyError(CASE)
        told_apart = controls.differences(tree, copy)
        modes = {rel: stat.S_IMODE(os.lstat(os.path.join(copy, *rel.split("/"))).st_mode) for rel in FILES}
        wrong_modes = sorted(rel for rel, mode in modes.items() if mode != (0o755 if rel == "run.sh" else 0o644))
        links = {rel: os.readlink(os.path.join(copy, *rel.split("/"))) for rel in LINKS}
        with zipfile.ZipFile(good) as zf:
            contents = len(zf.namelist()) - 1
        kinds = [e["kind"] for e in manifest["entries"]]
        if told_apart or wrong_modes or links != LINKS or (kinds.count("file"), kinds.count("link"), contents) != (8, 4, 7):
            done(r.FAIL, f"not carried whole: {told_apart[:2]} modes {wrong_modes} links {links} counts {kinds.count('file')}/{kinds.count('link')}/{contents}")
        done(r.PASS, "8 files (one executable, two alike, one empty, one binary, one under a dot folder) and 4 links "
                     "(one upward, one to a folder, one to nothing, one alone in its folder) are carried whole in 7 contents")


main()
