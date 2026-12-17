"""Which question a variant history belongs to. AGPL-3.0-or-later.

A generated question keeps its review history in one file per label,
``_variants/<label>.yml``, for the whole project. Two questions with the same
label would therefore share one history and mix up their approvals. This module
finds such a clash before anything is generated or saved, and records which
question wrote a history (its page and component), so that a later build can
tell when a history belongs to another question.

A history saved before this record existed has no owner. It keeps working and its
approvals are kept: the owner is added the next time the history is saved.
"""
import json
import os
from pathlib import Path
import re

from ctm_variants.model import VariantError

COMPONENTS = {"math-exercise": "math exercise", "ctm-stack": "STACK question"}
# Folders that hold generated or installed files, never the author's pages.
SKIPPED = {".git", ".quarto", "_site", "_freeze", "_extensions", "_book", "node_modules", "site_libs", "_variants"}
MAX_FILES, MAX_BYTES = 20000, 4 * 1024 * 1024

_FENCE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})\s*(.*?)\s*$")
_MATH = re.compile(r"^\{\.?math-exercise(?:\s[^}]*)?\}$")
_STACK = re.compile(r"^\{[^}]*\.stack-question(?:[\s}][^}]*)?\}$")
_KEY = re.compile(r"^#\| ?(?! )([^:]+?):\s*(.*?)\s*$")


def _options(lines):
    """The first-level ``#| key: value`` options at the top of a block."""
    found = {}
    for line in lines:
        if not line.startswith("#|"):
            break
        match = _KEY.match(line)
        if match:
            found.setdefault(match.group(1).strip(), match.group(2).strip().strip("\"'"))
    return found


def _blocks(text):
    """Yield (line number, component, options) of the question blocks in a page.

    A block shown as an example inside a longer fence, or inside a block of some
    other kind, is not a question of the page and is skipped.
    """
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        match = _FENCE.match(lines[index])
        if not match:
            index += 1
            continue
        fence, info = match.group(2), match.group(3)
        end = index + 1
        while end < len(lines):
            close = _FENCE.match(lines[end])
            if close and close.group(2)[0] == fence[0] and len(close.group(2)) >= len(fence) and not close.group(3):
                break
            end += 1
        component = "math-exercise" if _MATH.match(info) else "ctm-stack" if _STACK.match(info) else None
        if component:
            yield index + 1, component, _options(lines[index + 1:end])
        index = end + 1


def uses(project_root, label):
    """Every question of the project that keeps a variant history under ``label``.

    A math exercise has a history only when it generates variables; every STACK
    question has one. Returns a sorted list of (file, component, line), with the
    file as a path relative to the project.
    """
    root = Path(project_root).resolve()
    found, seen = [], 0
    for folder, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in SKIPPED and not name.startswith(".")
                          and not name.endswith("_files"))
        for name in sorted(files):
            if not name.endswith(".qmd"):
                continue
            seen += 1
            path = Path(folder) / name
            if seen > MAX_FILES or path.stat().st_size > MAX_BYTES:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if label not in text:
                continue
            for line, component, options in _blocks(text):
                if options.get("label") == label and (component == "ctm-stack" or "variables" in options):
                    found.append((path.relative_to(root).as_posix(), component, line))
    return sorted(found)


def relative(project_root, file):
    """The page's path relative to the project, as written in the message and the history."""
    root = Path(project_root).resolve()
    path = Path(file)
    try:
        return (path if path.is_absolute() else root / path).resolve().relative_to(root).as_posix()
    except ValueError:
        return Path(file).as_posix()


def _place(file, component, line=None):
    return "{} ({}{})".format(file, COMPONENTS.get(component, component), "" if line is None else ", line {}".format(line))


def _clash(label, places, manifest):
    names = ", ".join(places[:-1]) + " and " + places[-1] if len(places) > 2 else " and ".join(places)
    return VariantError(
        "The label \"{label}\" is used by more than one question: {names}. They would share one review history "
        "({manifest}), and their approvals would get mixed up. Rename the label in one of them (a new label "
        "starts with an empty history for that question), then build again. No history was changed.".format(
            label=label, names=names, manifest=manifest))


def guard(project_root, label, *, file, component, manifest=None):
    """Stop, before anything is generated or saved, when two questions use this label.

    ``file`` is the page that is being built and ``component`` is ``math-exercise`` or
    ``ctm-stack``. ``manifest`` is the history file (a path, absolute or relative to the project).
    Returns the file that holds the question, relative to the project: the page itself, or the
    included file when the question is written in a file that pages include.
    """
    root = Path(project_root).resolve()
    here = relative(root, file)
    history = Path(manifest) if manifest else Path("_variants") / (label + ".yml")
    shown = relative(root, history) if history.is_absolute() else history.as_posix()
    places = uses(root, label)
    if len(places) > 1:
        raise _clash(label, [_place(*item) for item in places], shown)
    home = places[0][0] if places else here
    owner = _recorded_owner(history if history.is_absolute() else root / history)
    # A history saved for another file that still has this label (a file the scan above cannot read, such as a
    # Markdown file): the history is that question's. A file that has moved or no longer uses the label hands it over.
    if owner and owner["file"] != home:
        try:
            text = (root / owner["file"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = ""
        if re.search(r"^#\|\s*label:\s*[\"']?" + re.escape(label) + r"[\"']?\s*$", text, re.M):
            raise _clash(label, [_place(home, component), _place(owner["file"], owner["component"])], shown)
    return home


def _recorded_owner(path):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    owner = value.get("owner") if isinstance(value, dict) else None
    if (isinstance(owner, dict) and set(owner) == {"file", "component"}
            and all(isinstance(item, str) and item for item in owner.values())):
        return owner
    return None


def stamp(value, file, component):
    """A copy of a history that records the question it belongs to (its page and component)."""
    return dict(value, owner={"file": file, "component": component})
