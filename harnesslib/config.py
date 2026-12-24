"""`harness config [show|check] [<name>] [--json]`: every harness setting, in three layers (D50).

A config name (`content`, `gate`, `lint`, `project`, `registry`; later `routing`, `lobes`) is looked up in three places
and merged in order, later wins; objects merge by key, `null` removes a key, anything else
(lists included) replaces:
  harness   harnesslib/policy/<name>.json (or HARNESS_POLICY_DIR): what ships with the harness
  project   <project root>/.harness/<name>.json, committed with the project
  personal  ~/.config/harness/<name>.json (or HARNESS_CONFIG_HOME), never committed: one
            person's machine, applied to every project on it
A harness or project layer that is a link, or sits in a folder that is one (harnesslib/policy/, the
project's .harness/), is refused: ERROR for every command that loads the name (`layer-link`,
D105). A commit shows a link's target, not the settings it points at. A personal layer may be a link.

The ownership rule: each name has one owning module (NAMES), and the loader has no other
per-name code. The owner provides
  config_check(merged)                             findings on the merged result
  config_personal_check(committed, personal, merged)  what a personal layer may not do: it
                                                   may not loosen enforcement (§16 rule 2, D63)
  config_prepare(layer_data, layer_dir)            optional: annotate a layer as it is read
  CONFIG_OPT_IN = True                             optional: nothing is in effect unless the
                                                   project layer exists, so a personal layer
                                                   never opts a project in (§16 rule 1)
  CONFIG_KEYS = (key, ...)                         optional, with CONFIG_PRIVATE: the top-level keys the
                                                   owner knows; any other is counted, never named
  config_layers_check(layers) -> [Finding]         optional: rules on one layer as read, before a merge
  CONFIG_PRIVATE = ((key, ...), ...)               optional: paths whose values `show` and --json
                                                   never print, only how many there are (the
                                                   content gate's terms, D96)

At run time a personal layer that breaks a rule, makes the merged result invalid, or cannot
be read is not applied: the committed layers are used. So no personal file can switch a
gate off, or make a hook ERROR (which fails open). `harness config check` FAILs such a layer
with its reason (ERROR when it cannot be read).

`show` prints the values in effect, each with the layer that set it, then the findings;
`check` prints the findings only. With no name, every name. Result line `PASS|FAIL|ERROR
config: ...`; exit 0 PASS, 1 FAIL, 3 ERROR (a layer that cannot be read, an unknown name).
"""
from __future__ import annotations

import importlib
import json
import os
import re
import sys
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

from harnesslib import result as r
from harnesslib import strictjson

# The tool's own settings and rules sit inside the package, so that an installed copy finds them.
HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
POLICY_DIR = os.path.join(HARNESS_DIR, "policy")
PERSONAL_DIR = os.path.join("~", ".config", "harness")
NAMES = {"content": "harnesslib.content", "gate": "harnesslib.gate", "lint": "harnesslib.lint",
         "project": "harnesslib.project", "registry": "harnesslib.registry"}
SAFE_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")

Path = Tuple[str, ...]


class LoadError(Exception):
    """A committed layer cannot be read, or the name is unknown: the config cannot be judged (exit 3)."""


class Finding:
    def __init__(self, fid: str, where: str, message: str, severity: str = "error"):
        self.id, self.where, self.message, self.severity = fid, where, message, severity

    def __str__(self) -> str:
        return f"{self.severity} {self.where}: {self.message} [{self.id}]"


def errors(findings: List[Finding]) -> List[Finding]:
    return [f for f in findings if f.severity == "error"]


def merge(base: Dict[str, Any], over: Dict[str, Any], layer: str = "", sources: Optional[Dict[Path, str]] = None,
          removed: Optional[List[Tuple[Path, str]]] = None, at: Path = ()) -> Dict[str, Any]:
    """base overlaid by over. When sources is given, it maps each leaf's path to the layer that set it."""
    out = dict(base)
    for key, val in over.items():
        path = at + (key,)
        if val is None:
            out.pop(key, None)
            forget(sources, path)
            if removed is not None:
                removed.append((path, layer))
        elif isinstance(val, dict):
            if not isinstance(out.get(key), dict):
                forget(sources, path)
                out[key] = {}
            out[key] = merge(out[key], val, layer, sources, removed, path)
            if not val and sources is not None and not out[key]:
                sources[path] = layer
        else:
            forget(sources, path)
            out[key] = val
            if sources is not None:
                sources[path] = layer
    return out


def forget(sources: Optional[Dict[Path, str]], path: Path) -> None:
    if sources:
        for p in [p for p in sources if p[:len(path)] == path]:
            del sources[p]


def leaves(data: Any, at: Path = ()) -> Iterator[Tuple[Path, Any]]:
    """Every leaf of a layer as (path, value); null and empty objects count as leaves."""
    if isinstance(data, dict) and data:
        for key, val in data.items():
            yield from leaves(val, at + (key,))
    elif at:
        yield at, data


def dotted(path: Path) -> str:
    out = ""
    for key in path:
        out += (f".{key}" if out else key) if SAFE_KEY.match(key) else f"[{json.dumps(key)}]"
    return out


def public(data: Any) -> Any:
    """Without the keys a layer's owner added while reading (they start with `_`)."""
    if isinstance(data, dict):
        return {k: public(v) for k, v in data.items() if not k.startswith("_")}
    return data


class Loaded:
    """One config name, read from its layers and checked."""

    def __init__(self, name: str):
        self.name = name
        self.layers: List[Dict[str, Any]] = []
        self.opted_in = True
        self.committed: Dict[str, Any] = {}      # harness + project
        self.merged: Dict[str, Any] = {}         # + personal: what the person configured
        self.committed_sources: Dict[Path, str] = {}
        self.sources: Dict[Path, str] = {}
        self.removed: List[Tuple[Path, str]] = []
        self.personal_present = False
        self.personal_error: Optional[str] = None
        self.personal_applied = False
        self.findings: List[Finding] = []
        self.data: Dict[str, Dict[str, Any]] = {}  # each layer as read, before any merge

    @property
    def values(self) -> Dict[str, Any]:
        """What runs in an opted-in project: the personal layer only if it was applied."""
        return self.merged if self.personal_applied else self.committed

    @property
    def effective(self) -> Optional[Dict[str, Any]]:
        """What runs here: None when the project has not opted in."""
        return self.values if self.opted_in else None

    def value_sources(self) -> Dict[Path, str]:
        return self.sources if self.personal_applied else self.committed_sources

    def value_removals(self) -> List[Tuple[Path, str]]:
        return [(p, l) for p, l in self.removed if self.personal_applied or l != "personal"]


class KeyTwice(Exception):
    pass


def layer_label(name: str, layer: str) -> str:
    """A name for a layer's file that holds no path of this machine."""
    if layer == "harness":
        return f"harnesslib/policy/{name}.json"
    if layer == "project":
        return f".harness/{name}.json"
    return ("$HARNESS_CONFIG_HOME" if os.environ.get("HARNESS_CONFIG_HOME") else PERSONAL_DIR.replace(os.sep, "/")) + f"/{name}.json"


def without_paths(name: str, root: str, text: str) -> str:
    """text with each layer's path replaced by its label. For an owner with CONFIG_PRIVATE: a home
    folder or a checkout's folder may itself be what the person keeps private."""
    for layer, path in layer_paths(name, root):
        label = layer_label(name, layer)
        for real in sorted({path, os.path.realpath(path)}, key=len, reverse=True):
            text = text.replace(real, label)
        for folder in sorted({os.path.dirname(path), os.path.realpath(os.path.dirname(path))}, key=len, reverse=True):
            text = text.replace(folder, os.path.dirname(label))
    return text


def owner(name: str) -> Any:
    if name not in NAMES:
        raise LoadError(f"no config named '{name}'; known: {', '.join(sorted(NAMES))}")
    return importlib.import_module(NAMES[name])


def layer_paths(name: str, root: str) -> List[Tuple[str, str]]:
    policy = os.environ.get("HARNESS_POLICY_DIR") or POLICY_DIR
    home = os.path.expanduser(os.environ.get("HARNESS_CONFIG_HOME") or PERSONAL_DIR)
    return [("harness", os.path.join(policy, f"{name}.json")),
            ("project", os.path.join(root, ".harness", f"{name}.json")),
            ("personal", os.path.join(home, f"{name}.json"))]


def committed_link(path: str) -> Optional[str]:
    """The part of a committed layer's way that is a link, or None: its folder (harnesslib/policy/,
    the project's .harness/), then the file. A dangling link counts: it is not an absent layer."""
    for part in (os.path.dirname(path), path):
        if os.path.islink(part):
            return part
    return None


def read_layer(name: str, layer: str, path: str) -> Dict[str, Any]:
    def once(items: List[Tuple[str, Any]]) -> Dict[str, Any]:
        if len({k for k, _ in items}) != len(items):
            raise KeyTwice()
        return dict(items)

    # for an owner with CONFIG_PRIVATE only: JSON keeps the last of two, so a private list could go unread
    hook = once if getattr(owner(name), "CONFIG_PRIVATE", ()) else None
    try:
        with open(path, encoding="utf-8") as fh:
            data = strictjson.loads(fh.read(), object_pairs_hook=hook)  # no NaN or Infinity: `config show --json` writes what it read
    except OSError as exc:
        raise LoadError(f"cannot read {layer} {name}.json {path}: {exc.strerror}")
    except KeyTwice:  # JSON keeps the last, so a setting written twice would be half ignored and say nothing
        raise LoadError(f"{layer} {name}.json {path} names a key twice in one object; only the last would count, so keep one [key-twice]")
    except strictjson.TooLarge:  # its message repeats the number as written, and a private layer's text is private
        raise LoadError(f"{layer} {name}.json {path} is not valid JSON: a number in it is too large to be a finite number")
    except RecursionError:  # Python's own report would print where the harness is installed, line by line
        raise LoadError(f"{layer} {name}.json {path} is not valid JSON for this reader: it is nested too deeply")
    except ValueError as exc:  # where it stops, or `NaN` or `Infinity` by name: never what the layer itself holds
        raise LoadError(f"{layer} {name}.json {path} is not valid JSON: {exc}")
    if not isinstance(data, dict):
        raise LoadError(f"{layer} {name}.json {path} is not a JSON object")
    return data


def load(name: str, root: str) -> Loaded:
    """Read, merge and check one config name. Raises LoadError when a committed layer is unreadable."""
    mod = owner(name)
    if getattr(mod, "CONFIG_PRIVATE", ()):
        try:
            out = load_layers(name, root, mod)
        except LoadError as exc:
            raise LoadError(without_paths(name, root, str(exc)))
        if out.personal_error:
            out.personal_error = without_paths(name, root, out.personal_error)
        return out
    return load_layers(name, root, mod)


def load_layers(name: str, root: str, mod: Any) -> Loaded:
    out = Loaded(name)
    data: Dict[str, Dict[str, Any]] = {}
    for layer, path in layer_paths(name, root):
        linked = committed_link(path) if layer != "personal" else None
        if linked:  # D105: what a commit shows is what runs; a link could point anywhere
            # the linked path once, and first: a result line is cut at 300 characters
            raise LoadError(f"{layer} {name}.json: {linked} is a link; a {layer} layer is a file in its "
                            "repository, not a link, so that a commit shows the settings that run "
                            "(a personal layer may be a link) [layer-link]")
        # a personal layer that is a link is there even when its target is not: read, so a dangling one
        # is reported unreadable rather than taken for no layer at all (LF-4)
        present = os.path.isfile(path) or (layer == "personal" and os.path.islink(path))
        out.layers.append({"layer": layer, "path": path, "present": present})
        if layer == "project":
            out.opted_in = present or not getattr(mod, "CONFIG_OPT_IN", False)
        if layer == "personal":
            out.personal_present = present
        if not present:
            if layer == "harness":
                raise LoadError(f"no harness {name}.json at {path}")
            continue
        try:
            data[layer] = read_layer(name, layer, path)
        except LoadError as exc:
            if layer != "personal":
                raise
            out.personal_error = str(exc)
            continue
        prepare = getattr(mod, "config_prepare", None)
        if prepare:
            prepare(data[layer], os.path.dirname(path))

    out.data = data
    committed = merge({}, data["harness"], "harness", out.sources, out.removed)
    if "project" in data:
        committed = merge(committed, data["project"], "project", out.sources, out.removed)
    out.committed, out.committed_sources = committed, dict(out.sources)
    personal = data.get("personal")
    out.merged = merge(committed, personal, "personal", out.sources, out.removed) if personal is not None else committed
    out.findings = mod.config_check(out.merged)
    if personal is not None:
        rules = mod.config_personal_check(committed, personal, out.merged)
        out.findings = rules + out.findings
        broke_merge = bool(errors(out.findings)) and not errors(mod.config_check(committed))
        out.personal_applied = not errors(rules) and not broke_merge
    layers_check = getattr(mod, "config_layers_check", None)
    if layers_check:  # what one layer may not hold, whatever a later layer does to it
        out.findings = layers_check(data) + out.findings
    return out


OTHER_KEYS = "(other keys)"
NOT_SHOWN = "<not shown>"


def not_shown(val: Any) -> str:
    return f"<{len(val) if isinstance(val, (list, dict)) else 1} value(s), not shown>"  # a text's length is not given either


def without_private(data: Any, private: List[Path], at: Path = ()) -> Any:
    """data with each private path's value replaced by a count of what it holds."""
    if at in private:
        return not_shown(data)
    if isinstance(data, dict):
        return {k: without_private(v, private, at + (k,)) for k, v in data.items()}
    return data


def report(loaded: Loaded, show: bool) -> Tuple[int, List[str], Dict[str, Any]]:
    """Exit code, text lines and the JSON object for one loaded name."""
    lines: List[str] = []
    private = [tuple(p) for p in getattr(owner(loaded.name), "CONFIG_PRIVATE", ())]
    known = getattr(owner(loaded.name), "CONFIG_KEYS", None) if private else None
    layers = [dict(l, path=layer_label(loaded.name, l["layer"])) for l in loaded.layers] if private else loaded.layers

    def printed(path: Path) -> Tuple[Path, bool]:
        """The path as it may be printed, and whether its value may be. Under a private path, keys are
        not printed either: a list written in the wrong shape has its values for keys. Nor is a key
        the owner does not know: it may be a misspelt private one."""
        for p in private:
            if path[:len(p)] == p:
                return p, False
        if known is not None and path[0] not in known:
            return (OTHER_KEYS,), False
        return path, True

    errs = errors(loaded.findings)
    if loaded.personal_error:
        personal = f"unreadable, not applied: {loaded.personal_error}"
    elif not loaded.personal_present:
        personal = "absent"
    elif loaded.personal_applied:
        personal = "applied"
    else:
        personal = "not applied at run time: it breaks the rule(s) below"
    if show:
        lines.append(f"{loaded.name}: " + "; ".join(
            f"{l['layer']} {l['path']}{'' if l['present'] else ' (absent)'}" for l in layers))
        if not loaded.opted_in:
            lines.append("  not in effect here: this project has no .harness/" + loaded.name +
                         ".json, so it has not opted in, whatever the personal layer says (§16 rule 1)")
        lines.append(f"  personal layer: {personal}")
        rows: Dict[Path, Tuple[bool, Set[str]]] = {}
        for path, layer in loaded.value_sources().items():
            if any(k.startswith("_") for k in path) or path[0] == "notes":
                continue  # owner annotations, and each layer's own notes
            where, open_value = printed(path)
            rows.setdefault(where, (open_value, set()))[1].add(layer)
        for where, (open_value, from_layers) in sorted(rows.items()):
            val: Any = loaded.values
            for key in where:
                val = val.get(key) if isinstance(val, dict) else None
            shown = json.dumps(val, ensure_ascii=False) if open_value else NOT_SHOWN if where == (OTHER_KEYS,) else not_shown(val)
            lines.append(f"  {dotted(where)} = {shown}  [{', '.join(sorted(from_layers))}]")
        for where, layer in sorted({(printed(path)[0], layer) for path, layer in loaded.value_removals()}):
            lines.append(f"  {dotted(where)} removed by {layer}")
    lines.extend(str(f) for f in loaded.findings)
    if loaded.personal_error:
        code = r.ERROR
    else:
        code = r.FAIL if errs else r.PASS
    values = without_private(public(loaded.values), private)
    if known is not None and set(values) - set(known):
        values = dict({k: v for k, v in values.items() if k in known}, **{OTHER_KEYS: NOT_SHOWN})
    sources: Dict[str, str] = {}
    for path, layer in sorted(loaded.value_sources().items()):
        if not any(k.startswith("_") for k in path):
            where = dotted(printed(path)[0])
            sources[where] = ", ".join(sorted(set(sources.get(where, layer).split(", ")) | {layer}))
    obj = {"verdict": r.NAMES[code], "in_effect": loaded.opted_in, "personal": personal,
           "personal_applied": loaded.personal_applied, "layers": layers,
           "values": values, "sources": sources,
           "removed": [{"path": dotted(p), "layer": l}
                       for p, l in sorted({(printed(path)[0], layer) for path, layer in loaded.value_removals()})],
           "findings": [vars(f) for f in loaded.findings]}
    return code, lines, obj


def counts(findings: List[Finding]) -> str:
    tally: Dict[str, int] = {}
    for f in errors(findings):
        tally[f.id] = tally.get(f.id, 0) + 1
    return ", ".join(f"{k} x{v}" for k, v in sorted(tally.items()))


def main(argv: List[str]) -> int:
    import argparse

    from harnesslib.repo import find_root

    ap = argparse.ArgumentParser(prog="harness config", description=__doc__.splitlines()[0])
    ap.add_argument("action", nargs="?", default="show", choices=("show", "check"))
    ap.add_argument("name", nargs="?", help=f"one of {', '.join(sorted(NAMES))} (default: all)")
    ap.add_argument("--json", action="store_true", help="print one JSON object: verdict and, per name, "
                    "values, the layer of each, removals and findings")
    ap.add_argument("--root", help="project root (default: the git checkout holding the current directory)")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root or find_root(os.getcwd()) or os.getcwd())
    names = [args.name] if args.name else sorted(NAMES)
    worst, lines, configs, summary = r.PASS, [], {}, []
    for name in names:
        try:
            loaded = load(name, root)
        except LoadError as exc:  # load() has already taken this machine's paths out for an owner with CONFIG_PRIVATE
            if args.json:
                print(json.dumps({"verdict": "ERROR", "error": str(exc)}))
            else:
                print(f"ERROR config: {r.clip_ids(str(exc))}", file=sys.stderr)
            return r.ERROR
        code, text, obj = report(loaded, args.action == "show")
        worst = max(worst, code)
        lines.extend(text)
        configs[name] = obj
        if loaded.personal_error:
            summary.append(f"{name}: {loaded.personal_error} (not applied at run time)")
        elif errors(loaded.findings):
            summary.append(f"{name} {len(errors(loaded.findings))} error(s): {counts(loaded.findings)}")
        else:
            summary.append(f"{name} ok" + ("" if loaded.opted_in else " (not opted in)"))
    verdict = r.NAMES[worst]
    tail = {r.PASS: "", r.FAIL: "; fix the layer that sets them (a personal layer that breaks a rule is not applied)",
            r.ERROR: ""}[worst]
    result = r.clip_ids(f"{verdict} config: {'; '.join(summary)}{tail}")
    if args.json:
        print(json.dumps({"verdict": verdict, "result": result, "configs": configs}))
        return worst
    stream = sys.stdout if worst == r.PASS else sys.stderr
    for line in lines:
        print(line, file=stream)
    print(result, file=stream)
    return worst
