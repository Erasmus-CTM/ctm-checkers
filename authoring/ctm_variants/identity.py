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
# Folders that never hold the author's pages (those that start with _ or . are left out as well).
SKIPPED = {"node_modules", "site_libs"}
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


_HTML_COMMENT = re.compile(r"^ {0,3}<!--")
_HTML_RAW = re.compile(r"^ {0,3}<(pre|script|style|textarea)(?:[\s>]|$)", re.I)


def _blocks(text):
    """Yield (line number, component, options, block lines) of the question blocks in a page.

    A block shown as an example inside a longer fence, inside an HTML comment or inside a raw HTML block
    (``<pre>``, ``<script>``, ``<style>``, ``<textarea>``) is not a question of the page and is skipped.
    """
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if _HTML_COMMENT.match(line):
            while index < len(lines) and "-->" not in lines[index].split("<!--", 1)[-1]:
                index += 1
            index += 1
            continue
        raw = _HTML_RAW.match(line)
        if raw:
            closing = "</" + raw.group(1).lower() + ">"
            while index < len(lines) and closing not in lines[index].lower():
                index += 1
            index += 1
            continue
        match = _FENCE.match(line)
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
            yield index + 1, component, _options(lines[index + 1:end]), lines[index + 1:end]
        index = end + 1


_INCLUDE = re.compile(r"\{\{<\s*include\s+[\"']?([^\s>\"']+)[\"']?\s*>\}\}")


def _config(path):
    """The ``project:`` and ``book:`` parts of a Quarto configuration file (empty when it cannot be read)."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    try:
        import yaml
        value = yaml.safe_load(text)
        return value if isinstance(value, dict) else {}
    except ImportError:
        pass
    except Exception:
        return {}
    # Without PyYAML: read only a `render:` list (block or inline), which is all that matters here.
    items, inside = [], False
    for line in text.splitlines():
        inline = re.match(r"^\s+render:\s*\[(.*)\]\s*$", line)
        if inline:
            items += [item.strip().strip("\"'") for item in inline.group(1).split(",") if item.strip()]
        elif re.match(r"^\s+render:\s*$", line):
            inside = True
        elif inside and re.match(r"^\s+-\s+\S", line):
            items.append(line.split("-", 1)[1].strip().strip("\"'"))
        elif inside and line.strip() and not line.lstrip().startswith("#"):
            inside = False
    return {"project": {"render": items}} if items else {}


def _chapters(value):
    """Every file name inside a ``book:`` chapters list, however it is nested in parts."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _chapters(item)
    elif isinstance(value, dict):
        for key in ("file", "href", "chapters"):
            yield from _chapters(value.get(key))


def _expand(root, patterns):
    """The files that a ``render:`` list names. A name that begins with ``!`` takes files out again."""
    chosen, removed = set(), set()
    for pattern in patterns:
        if not isinstance(pattern, str):
            continue
        negative = pattern.startswith("!")
        pattern = pattern.lstrip("!").strip()
        if not pattern or pattern.startswith("/") or ".." in Path(pattern).parts:
            continue
        found = set()
        for path in root.glob(pattern):
            if path.is_dir():
                found.update(path.rglob("*.qmd"))
            elif path.suffix == ".qmd":
                found.add(path)
        (removed if negative else chosen).update(found)
    return chosen - removed


def _walk(root):
    """Quarto's own default: every .qmd file, except in folders (and files) whose names start with ``_`` or ``.``."""
    for folder, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in SKIPPED and not name.startswith((".", "_"))
                          and not name.endswith("_files"))
        for name in sorted(files):
            if name.endswith(".qmd") and not name.startswith((".", "_")):
                yield Path(folder) / name


def pages(project_root, also=()):
    """The files that Quarto builds for a project, and the files they include.

    The pages are those that ``project: render:`` lists in ``_quarto.yml`` or in a profile file
    (``_quarto-<profile>.yml``). With no such list they are all ``.qmd`` files outside folders that begin with
    ``_`` or ``.`` (a folder of drafts, tests or old copies that the project does not render is therefore not
    searched). ``also`` names pages that are built on their own (``quarto render page.qmd``). Included files
    (``{{< include file >}}``) are followed.
    """
    root = Path(project_root).resolve()
    listed, found = False, set()
    configs = [root / "_quarto.yml", root / "_quarto.yaml"] + sorted(root.glob("_quarto-*.y*ml"))
    for config in configs:
        value = _config(config) if config.is_file() else {}
        project = value.get("project") if isinstance(value.get("project"), dict) else {}
        render = project.get("render")
        if isinstance(render, list):
            listed = True
            found |= _expand(root, render)
        book = value.get("book") if isinstance(value.get("book"), dict) else {}
        for key in ("chapters", "appendices"):
            for name in _chapters(book.get(key)):
                if isinstance(name, str) and name.endswith(".qmd") and (root / name).is_file():
                    listed = True
                    found.add(root / name)
    if not listed:
        found |= set(_walk(root))
    for name in also:
        path = Path(name)
        path = path if path.is_absolute() else root / path
        if path.suffix == ".qmd" and path.is_file():
            found.add(path.resolve())
    result, queue, count = [], sorted(found), 0
    seen = set()
    while queue and count < MAX_FILES:
        path = queue.pop(0).resolve()
        if path in seen:
            continue
        seen.add(path)
        count += 1
        try:
            path.relative_to(root)
        except ValueError:
            continue
        result.append(path)
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for name in _INCLUDE.findall(text):
            target = (root / name.lstrip("/")) if name.startswith("/") else path.parent / name
            if target.suffix in (".qmd", ".md") and target.is_file():
                queue.append(target)
    return sorted(result)


def _same_question(component, options, lines, page):
    """What makes two blocks the same question: the same text for a math exercise, the same XML question and checks for a STACK card.

    The same card may stand on several pages (one page per language, say): they share one history, and that is right,
    because it is one question. Only different questions with one label are a clash.
    """
    if component == "math-exercise":
        return " ".join(" ".join(lines).split())
    xml = os.path.normpath(str(page.parent / options.get("file", ""))) if options.get("file") else ""
    return json.dumps([xml, options.get("question"), options.get("cas"), options.get("checker"), options.get("checker-value"),
                       options.get("tests"), " ".join(" ".join(line for line in lines if not line.startswith("#|")).split())])


def _uses(root, label, also=()):
    found = []
    for path in pages(root, also):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if label not in text:
            continue
        for line, component, options, lines in _blocks(text):
            if options.get("label") == label and (component == "ctm-stack" or "variables" in options):
                found.append((path.relative_to(root).as_posix(), component, line, _same_question(component, options, lines, path)))
    return sorted(found)


def uses(project_root, label, also=()):
    """Every question of the project that keeps a variant history under ``label``.

    A math exercise has a history only when it generates variables; every STACK
    question has one. Only the files that Quarto builds count (see ``pages``).
    Returns a sorted list of (file, component, line), with the file as a path
    relative to the project.
    """
    return [item[:3] for item in _uses(Path(project_root).resolve(), label, also)]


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
    found = _uses(root, label, also=[here])
    places = [item[:3] for item in found]
    different = {}
    for item in found:
        different.setdefault(item[3], item[:3])
    if len(different) > 1:
        raise _clash(label, [_place(*item) for item in different.values()], shown)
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
