#!/usr/bin/env python3
"""Mutation proof for the controls archive (harnesslib/controls.py).

Each mutation breaks one rule of harnesslib/controls.py in a copy of the repository and runs the
`module` controls there. The proof passes when every mutation turns exactly the expected controls
red, and the unmutated copy turns none red. A run counts only if it finished: the selftest's own
result line is there, its exit code is pass or fail, its count of controls run and wrong is the
count of the lines it printed, and it ran the same controls as the unmutated copy. Control names are
printed without their `negative-controls-` or `positive-controls-` start.
Run it from anywhere: python3 proofs/controls-archive-mutations.py [--show] [part of a mutation's name ...]
With a name, only those mutations run; that is no proof, says so, and exits 3.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N, P = "negative-controls-", "positive-controls-"
MUTATIONS = {
    # what a path may be
    "a control character in a path": (
        'if any(ord(c) < 32 or ord(c) == 127 or c in "\\\\:" for c in path):', 'if any(c in "\\\\:" for c in path):',
        {N + "path-control-character"}),
    "a backslash in a path": (
        'or c in "\\\\:" for c in path):', 'or c in ":" for c in path):', {N + "path-backslash"}),
    "a drive letter in a path": (
        'or c in "\\\\:" for c in path):', 'or c in "\\\\" for c in path):', {N + "path-drive-letter", N + "pack-odd-name"}),
    "a parent part in a path": (
        'return all(part not in ("", ".", "..") for part in path.split("/"))', 'return all(part not in ("", ".") for part in path.split("/"))',
        {N + "path-parent", N + "link-up-after-a-name"}),
    "an absolute path": (
        'return all(part not in ("", ".", "..") for part in path.split("/"))', 'return all(part not in (".", "..") for part in path.split("/"))',
        {N + "path-absolute", N + "link-absolute", N + "pack-link-outside", N + "list-link-outside"}),
    "paths are not checked when unpacking": (
        'if not isinstance(entry, dict) or not usable_path(entry.get("path")):', "if not isinstance(entry, dict):",
        {N + "path-absolute", N + "path-dot", N + "path-parent", N + "path-backslash", N + "path-drive-letter", N + "path-control-character"}),
    "paths are not checked when packing": (
        "            if not usable_path(path):\n", "            if False:\n", {N + "pack-odd-name"}),
    # what a link may say
    "a link may go above the top": (
        'return ups <= path.count("/") and usable_path(', "return usable_path(",
        {N + "link-above-the-top", N + "pack-link-above-the-top"}),
    "links are not checked when unpacking": (
        'if not link_stays_inside(path, entry["target"]):', "if False:",
        {N + "link-absolute", N + "link-above-the-top", N + "link-up-after-a-name"}),
    "links are not checked when packing": (
        "if not link_stays_inside(path, target):", "if False:", {N + "list-link-outside"}),  # packing checks its manifest again
    # what is packed
    "what is not a file is left out": (
        '                raise Refused(f"{shown(path)} is not a file, a folder or a link")', "                pass",
        {N + "pack-not-a-file"}),
    "a folder that cannot be listed is left out": (
        "os.walk(root, onerror=unreadable)", "os.walk(root)", {N + "pack-unreadable-folder"}),
    "a file that cannot be read ends in a traceback": (
        '            except OSError as exc:\n                raise Refused(f"cannot read', '            except ZeroDivisionError as exc:\n                raise Refused(f"cannot read',
        {N + "pack-unreadable-file"}),
    "the executable flag is not recorded": (
        '"exec": bool(mode & 0o100)}', '"exec": False}', {P + "round-trip", N + "compare-executable-flag"}),
    "the executable flag is read from the others' bit": (
        '"exec": bool(mode & 0o100)}', '"exec": bool(mode & 0o001)}', {P + "same-bytes-each-time"}),
    # compare-empty-folder too: its copy then differs in a second way, which the comparison names first
    "the executable flag is not applied": (
        'os.chmod(full, 0o755 if entry["exec"] else 0o644)', "os.chmod(full, 0o644)",
        {P + "round-trip", P + "of-this-copy", N + "compare-empty-folder"}),
    # the manifest
    "the manifest may repeat a key": (
        "object_pairs_hook=no_repeats)", "object_pairs_hook=None)", {N + "manifest-key-twice"}),
    "the manifest is read loosely": (
        "manifest = strictjson.loads(", "manifest = json.loads(", {N + "manifest-not-json"}),
    "any format number": (
        'or manifest["format"] != FORMAT or not', "or not", {N + "format-other"}),
    "true is format 1": (
        'type(manifest["format"]) is not int', 'not isinstance(manifest["format"], int)', {N + "format-true"}),
    "the order of entries is not checked": (
        "if last is not None and path <= last:", "if False:", {N + "entries-out-of-order", N + "path-twice"}),
    "a path may be there twice": (
        "if last is not None and path <= last:", "if last is not None and path < last:", {N + "path-twice"}),
    "an entry may sit below a file or a link": (
        'if "/".join(parts[:n]) in paths:', "if False:", {N + "entry-below-a-link", N + "entry-below-a-file"}),
    "a file entry may have other keys": (
        'if entry.get("kind") == "file" and set(entry) == FILE_KEYS:', 'if entry.get("kind") == "file":', {N + "entry-extra-key"}),
    "an entry of no known kind is passed over": (
        '            raise Refused(f"{shown(path)}: not a file or a link entry with exactly the keys of one")', "            pass",
        {N + "entry-unknown-kind", N + "entry-extra-key", N + "link-extra-key"}),
    "a link entry may have other keys": (
        'elif entry.get("kind") == "link" and set(entry) == LINK_KEYS:', 'elif entry.get("kind") == "link":', {N + "link-extra-key"}),
    "an archive of nothing is taken": (
        '    if not manifest["entries"]:\n', "    if False:\n", {N + "no-entries"}),
    "a dot may be a part of a path": (
        'part not in ("", ".", "..")', 'part not in ("", "..")', {N + "path-dot"}),
    "a sha256 may be any text": (
        "if not isinstance(sha, str) or len(sha) != 64 or not set(sha) <= HEX:", "if False:", {N + "sha-not-hex"}),
    "the exec flag may be anything": (
        'if type(size) is not int or size < 0 or type(entry["exec"]) is not bool:', "if type(size) is not int or size < 0:",
        {N + "exec-not-true-or-false"}),
    # the members
    "no manifest is not looked for": (
        "if MANIFEST not in names:", "if False:", {N + "no-manifest"}),
    "what is not a zip is not told so": (
        'raise Refused(f"it is not a zip archive that can be read ({str(exc)[:80]})") from None', "raise", {N + "not-a-zip"}),
    "the members are not compared with the manifest": (
        "if set(names) != wanted:", "if False:", {N + "content-missing", N + "member-extra"}),
    "a member may be there twice": (
        "if len(set(names)) != len(names):", "if False:", {N + "member-twice"}),
    "contents are not hashed": (
        'if hashlib.sha256(data).hexdigest() != name[len("blobs/"):]:', "if False:", {N + "content-changed"}),
    "sizes are not compared": (
        'if entry["kind"] == "file" and len(blobs[str(entry["sha256"])]) != entry["size"]:', "if False:", {N + "size-wrong"}),
    "a used folder is unpacked into": (
        "if os.path.lexists(dest) and (os.path.islink(dest) or not os.path.isdir(dest) or os.listdir(dest)):", "if False:",
        {N + "unpack-into-used-folder", N + "unpack-into-a-link"}),
    "a link to a folder is unpacked into": (
        "(os.path.islink(dest) or not os.path.isdir(dest)", "(not os.path.isdir(dest)", {N + "unpack-into-a-link"}),
    # what a comparison sees
    "a comparison does not see contents": (
        'elif one["kind"] == "file" and one["sha256"] != other["sha256"]:', "elif False:", {N + "compare-contents"}),
    "a comparison does not see the executable flag": (
        'elif one["kind"] == "file" and one["exec"] != other["exec"]:', "elif False:", {N + "compare-executable-flag"}),
    "a comparison does not see a link's text": (
        'elif one["kind"] == "link" and one["target"] != other["target"]:', "elif False:", {N + "compare-link-text"}),
    "a comparison does not see a link made a file": (
        'if one["kind"] != other["kind"]:', "if False:", {N + "compare-link-made-a-file"}),
    "a comparison does not see what only the copy has": (
        'out += [f"only in the copy: {shown(p)}" for p in sorted(set(b) - set(a))]', "out += []", {N + "compare-extra-file"}),
    "a comparison does not see what only the source has": (
        'out = [f"only in the source: {shown(p)}" for p in sorted(set(a) - set(b))]', "out = []", {N + "compare-missing-file"}),
    "a comparison does not see an empty folder": (
        'out += [f"folder only in the copy: {shown(p)}" for p in sorted(b_folders - a_folders)]', "out += []",
        {N + "compare-empty-folder"}),
    # names that are one name on some disks (from the outside review's probes, 2026-12-18)
    "two spellings of one name are let through": (
        '    one_spelling(sorted(paths))\n    return manifest["entries"]', '    return manifest["entries"]',
        {N + "names-differ-in-case", N + "folders-differ-in-case", N + "names-differ-in-composition",
         N + "link-under-other-spelling", N + "pack-names-differ-in-case"}),
    "letter case is not folded": (
        'unicodedata.normalize("NFD", name).casefold()', 'unicodedata.normalize("NFD", name)',
        {N + "names-differ-in-case", N + "folders-differ-in-case", N + "link-under-other-spelling", N + "pack-names-differ-in-case"}),
    "the way a letter is composed is not folded": (
        'return unicodedata.normalize("NFC", unicodedata.normalize("NFD", name).casefold())', "return name.casefold()",
        {N + "names-differ-in-composition"}),
    "only whole paths are compared, not the folders above": (
        "for n in range(1, len(parts) + 1):\n            written, key", "for n in range(len(parts), len(parts) + 1):\n            written, key",
        {N + "folders-differ-in-case", N + "link-under-other-spelling"}),
    "a folder is made through a link": (
        "        if os.path.islink(here):\n", "        if False:\n", {N + "folder-through-a-link"}),
    "packing writes what unpacking would refuse": (
        "    checked_entries(manifest)  # never write an archive that unpacking would refuse\n", "", {N + "pack-names-differ-in-case"}),
    # members the build never makes
    "a compressed or encrypted member is read": (
        "if any(info.compress_type != zipfile.ZIP_STORED or info.flag_bits & 0x1 for info in zf.infolist()):", "if False:",
        {N + "member-compressed", N + "member-encrypted"}),
    "an encrypted member is not looked for": (
        "info.compress_type != zipfile.ZIP_STORED or info.flag_bits & 0x1 for", "info.compress_type != zipfile.ZIP_STORED for",
        {N + "member-encrypted"}),
    "a manifest nested too deep ends in a traceback": (
        "except (ValueError, zipfile.BadZipFile, OSError, RuntimeError, EOFError) as exc:  # RuntimeError: nested too deep",
        "except (ValueError, zipfile.BadZipFile, OSError, EOFError) as exc:", {N + "manifest-nested-deep"}),
    "true or false passes for a size": (
        "if type(size) is not int or size < 0", "if not isinstance(size, int) or size < 0", {N + "size-true"}),
    # a folder held against the list of what belongs in it (the build: fixtures/ against what git tracks)
    "what the list does not name is not looked for": (
        "    return sorted(there - wanted), ", "    return [], ",
        {N + "listed-extra-file", N + "listed-extra-link", N + "listed-both-ways", N + "listed-when-packing", N + "listed-other-composition",
         N + "listed-space-after-name", N + "listed-space-before-name"}),
    "what the folder lacks is not looked for": (
        ", sorted(wanted - there)", ", []",
        {N + "listed-missing-file", N + "listed-missing-folder", N + "listed-both-ways", N + "listed-when-packing-missing",
         N + "listed-other-composition", N + "listed-space-after-name", N + "listed-space-before-name"}),
    "only the first path the list does not name is told": (
        "    return sorted(there - wanted), ", "    return sorted(there - wanted)[:1], ", {N + "listed-both-ways"}),
    "as many paths as the list has is taken for agreement": (
        "    return sorted(there - wanted), ",
        "    if len(there) == len(wanted):\n        return [], []\n    return sorted(there - wanted), ",
        {N + "listed-both-ways", N + "listed-other-composition", N + "listed-space-after-name", N + "listed-space-before-name"}),
    "names are compared as composed, not as they are spelt": (
        "    there, wanted = set(paths), set(listed)",
        '    there, wanted = ({unicodedata.normalize("NFC", p) for p in x} for x in (paths, listed))',
        {N + "listed-other-composition"}),
    "what is packed is not held against the list": (
        "    if listed is not None:\n        extra, gone = apart(", "    if False:\n        extra, gone = apart(",
        {N + "listed-when-packing", N + "listed-when-packing-missing", N + "listed-other-composition"}),
    "what is packed is refused only for what the list does not name": (
        "        if extra or gone:\n            raise NotAsListed(extra, gone)", "        if extra:\n            raise NotAsListed(extra, gone)",
        {N + "listed-when-packing-missing"}),
    "the two lists change places in the refusal": (
        "        self.extra, self.gone = extra, gone", "        self.extra, self.gone = gone, extra",
        {N + "listed-when-packing", N + "listed-when-packing-missing"}),
    "the list is read twice": (
        '    return apart([str(e["path"]) for e in entries_of(root)], listed)',
        '    list(listed)\n    return apart([str(e["path"]) for e in entries_of(root)], listed)',
        {P + "listed-one-use"}),
    "names lose the spaces around them": (
        "    there, wanted = set(paths), set(listed)", "    there, wanted = {p.strip() for p in paths}, {p.strip() for p in listed}",
        {N + "listed-space-after-name", N + "listed-space-before-name"}),
    "names lose the spaces in front of them": (
        "    there, wanted = set(paths), set(listed)", "    there, wanted = {p.lstrip() for p in paths}, {p.lstrip() for p in listed}",
        {N + "listed-space-before-name"}),
    "another composition is not told of": (
        '+ (f"; {alike} of them differ from a listed name only in how a letter is composed" if alike else ""))', ')',
        {N + "listed-other-composition"}),
}


class Unfinished(Exception):
    pass


def run(source: str) -> tuple:
    """(the controls that went red, every control that ran) with this text as harnesslib/controls.py."""
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("bin", "harnesslib", "fixtures"):
            shutil.copytree(os.path.join(REPO, name), os.path.join(tmp, name), symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "controls.zip"))
        with open(os.path.join(tmp, "harnesslib", "controls.py"), "w", encoding="utf-8") as fh:
            fh.write(source)
        # The two streams are read apart: merged, a FAIL's result line lands in the middle of a control's line.
        p = subprocess.run([sys.executable, os.path.join(tmp, "bin", "harness"), "selftest", "module"],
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
    show = "--show" in sys.argv[1:]  # print what went red beside what was expected, for every mutation
    only = [a for a in sys.argv[1:] if not a.startswith("--")]  # a mutation is run if its name holds one of these
    with open(os.path.join(REPO, "harnesslib", "controls.py"), encoding="utf-8") as fh:
        source = fh.read()
    chosen = {name: m for name, m in MUTATIONS.items() if not only or any(o in name for o in only)}
    if not chosen or any(a.startswith("--") and a != "--show" for a in sys.argv[1:]):
        print("ERROR controls-archive mutation proof: no mutation has such a name, or an option other than --show was given")
        return 3
    wrong = 0
    try:
        clean, inventory = run(source)
    except Unfinished as exc:
        print(f"ERROR controls-archive mutation proof: unmutated, {exc}")
        return 3
    print(f"{'ok  ' if not clean else 'BAD '} unmutated: {len(clean)} red of {len(inventory)} control(s)")
    wrong += bool(clean)

    def broken(mutation: tuple) -> tuple:
        """(what went red, what ran, None), or why there is no answer in the last place."""
        old, new, _ = mutation
        if source.count(old) != 1:
            return set(), set(), f"the text to change is there {source.count(old)} time(s), not once"
        try:
            return (*run(source.replace(old, new)), None)
        except Unfinished as exc:
            return set(), set(), str(exc)

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(broken, chosen.values()))
    for (name, (_, _, expected)), (got, ran, why) in zip(chosen.items(), results):
        if why:
            print(f"BAD  {name}: {why}")
            wrong += 1
            continue
        if ran != inventory:
            print(f"BAD  {name}: ran {len(ran)} control(s), the unmutated copy ran {len(inventory)}")
            wrong += 1
            continue
        ok = got == expected and bool(got)
        wrong += not ok
        short = lambda names: ", ".join(sorted(n.replace(N, "").replace(P, "+") for n in names)) or "none"  # noqa: E731
        print(f"{'ok  ' if ok else 'BAD '} {name}: red {short(got)}" + ("" if ok and not show else f"; expected {short(expected)}"))
    if len(chosen) != len(MUTATIONS):
        print(f"PART controls-archive mutation proof: {len(chosen)} of {len(MUTATIONS)} mutation(s), {wrong} wrong; a part is not the proof")
        return 1 if wrong else 3
    print(f"{'PASS' if not wrong else 'FAIL'} controls-archive mutation proof: {len(chosen)} mutation(s), {wrong} wrong")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
