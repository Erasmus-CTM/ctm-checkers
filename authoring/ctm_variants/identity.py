"""Which question a variant history belongs to. AGPL-3.0-or-later.

A generated question keeps its review history in one file per label,
``_variants/<label>.yml``, for the whole project. Two questions with the same
label would therefore share one history and mix up their approvals. This module
finds such a clash before anything is generated or saved, and records which
question wrote a history (its page and component), so that a later build can
tell which page holds the history.

A history saved before this record existed has no owner. It keeps working and its
approvals are kept: the owner is added the next time the history is saved.

The same question may stand on several pages (one page per language, say). For a
math exercise "the same" means the same block text (spaces do not count). For a STACK
card it means the same XML file and the same options, including multi-line ones such
as ``checker:`` and ``tests:``. A translated copy is another question and needs its own label.
"""
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import time

from ctm_variants.model import VariantError

COMPONENTS = {"math-exercise": "math exercise", "ctm-stack": "STACK question"}
# Folders that never hold the author's pages (those that start with _ or . are left out as well).
SKIPPED = {"node_modules", "site_libs"}
# Folders that are left out of the change check as well: output and caches of the build.
GENERATED = SKIPPED | {"_site", "_book", "_freeze", ".quarto", ".git", "_extensions"}
PAGE_SUFFIXES = (".qmd", ".md")
MAX_FILES, MAX_BYTES = 50000, 4 * 1024 * 1024
CACHE = Path(".quarto") / "ctm-variant-labels.json"
CACHE_VERSION = 2

_FENCE = re.compile(r"^(?P<indent>[ \t]*)(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>.*?)\s*$")
_QUOTE = re.compile(r"^(?: {0,3}>[ ]?)*")
_LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d{1,9}[.)])(?:[ \t]+|$)")
_KEY = re.compile(r"^#\| ?(?! )([^:]+?):\s*(.*?)\s*$")
_FILE_OPTION = re.compile(r"^#\|\s*file:\s*(.*?)\s*$")
_HTML_RAW = re.compile(r"^ {0,3}<(pre|script|style|textarea)(?:[\s>]|$)", re.I)
_INCLUDE = re.compile(r"(?<!\{)\{\{<\s*include\s+[\"']?([^\s>\"']+)[\"']?\s*>\}\}")
_CODE_SPAN = re.compile(r"`[^`\n]*`")
_COMMENT = re.compile(r"<!--.*?-->")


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


def _component(info):
    """``math-exercise``, ``ctm-stack`` or None for the info string of a fence (``{.wide .math-exercise}`` and so on)."""
    inner = info[1:-1] if info.startswith("{") and info.endswith("}") else info
    names = {token.lstrip(".") for token in inner.replace(",", " ").split()}
    return "math-exercise" if "math-exercise" in names else "ctm-stack" if "stack-question" in names else None


def _scan(text):
    """Yield what a page holds that matters here: ``("block", line, component, lines)`` and ``("include", name)``.

    A block shown as an example inside another (longer) fence, inside an HTML comment (also one that starts in
    the middle of a line) or inside a raw HTML block (``<pre>``, ``<script>``, ``<style>``, ``<textarea>``) is not a
    question of the page and is skipped, and so is an include written there. A fence may be indented in a list item
    or follow ``>`` in a block quote. Four spaces of indent outside a list make a code block, which is skipped as well.
    """
    lines = text.splitlines()
    index, list_indent = 0, None
    while index < len(lines):
        line = lines[index]
        rest = line[_QUOTE.match(line).end():]
        if _HTML_RAW.match(rest):
            closing = "</" + _HTML_RAW.match(rest).group(1).lower() + ">"
            while index < len(lines) and closing not in lines[index].lower():
                index += 1
            index += 1
            continue
        fence = _FENCE.match(rest)
        width = len(fence.group("indent").expandtabs(4)) if fence else 0
        if fence and (width <= 3 or (list_indent is not None and width > list_indent)):
            marks, info = fence.group("fence"), fence.group("info")
            end = index + 1
            while end < len(lines):
                tail = lines[end][_QUOTE.match(lines[end]).end():]
                close = _FENCE.match(tail)
                if close and close.group("fence")[0] == marks[0] and len(close.group("fence")) >= len(marks) and not close.group("info"):
                    break
                end += 1
            component = _component(info)
            if component:
                body = []
                for row in lines[index + 1:end]:
                    row = row[_QUOTE.match(row).end():]
                    body.append(row[min(width, len(row) - len(row.lstrip(" "))):] if width else row)
                yield "block", index + 1, component, body
            index = end + 1
            continue
        if "<!--" in line:
            plain = _COMMENT.sub("", line)
            if "<!--" in plain:
                index += 1
                while index < len(lines) and "-->" not in lines[index]:
                    index += 1
                index += 1
                continue
            line = plain
        if rest.strip():
            indent = len(rest.expandtabs(4)) - len(rest.expandtabs(4).lstrip())
            if _LIST_ITEM.match(rest):
                list_indent = indent
            elif indent == 0:
                list_indent = None
            if indent < 4 or list_indent is not None:
                for name in _INCLUDE.findall(_CODE_SPAN.sub("", line)):
                    yield "include", name
        index += 1


def _config(path):
    """The parsed Quarto configuration file (empty when it cannot be read)."""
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


def _candidates(root):
    """Every page file of the project outside folders (and files) whose names start with ``_`` or ``.``."""
    found = []
    for folder, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in SKIPPED and not name.startswith((".", "_"))
                          and not name.endswith("_files"))
        for name in sorted(files):
            if name.endswith(PAGE_SUFFIXES) and not name.startswith((".", "_")):
                found.append(Path(folder) / name)
    return found


def _expand(root, patterns, candidates):
    """The files that a ``render:`` list names. A name that begins with ``!`` takes files out again.

    The rules are Quarto's own (checked with ``quarto inspect``). For a name that adds pages: without ``*``, ``?`` or ``[`` it
    is a path from the project folder, one file or every page in a folder (``examples.qmd`` is the file at the top, not one in
    a subfolder); a pattern with one of those characters and no ``/`` (``*.qmd``) is matched against the file name at every
    depth; a pattern with a ``/`` (``lessons/*.qmd``) is matched from the project folder, and ``*`` does not cross a ``/``.
    A name that takes pages out matches a file name at every depth, a folder written with a closing ``/`` (``drafts/``) at every
    depth, and otherwise a path from the project folder. Pages of a folder that the list adds by its plain name stay.
    """
    chosen, removed, folders = set(), set(), set()
    for pattern in patterns if isinstance(patterns, list) else [patterns]:
        if not isinstance(pattern, str):
            continue
        negative = pattern.startswith("!")
        pattern = pattern.lstrip("!").strip().lstrip("/")
        slash = pattern.endswith("/")
        pattern = pattern.rstrip("/")
        if not pattern or ".." in Path(pattern).parts:
            continue
        plain = not any(mark in pattern for mark in "*?[")
        found = set()
        if negative and "/" not in pattern:
            found |= {path for path in candidates if fnmatch.fnmatch(path.name, pattern)}
            found |= {path for path in candidates if slash and any(fnmatch.fnmatch(part, pattern) for part in path.relative_to(root).parts[:-1])}
            paths = [root / pattern]
        elif plain:
            paths = [root / pattern]
        elif "/" not in pattern:
            paths = [path for path in candidates if fnmatch.fnmatch(path.name, pattern)]
        else:
            paths = list(root.glob(pattern))
        for path in paths:
            if path.is_dir():
                pages = {item for item in path.rglob("*") if item.suffix in PAGE_SUFFIXES and item.is_file()}
                (folders if plain and not negative else found).update(pages)
            elif path.suffix in PAGE_SUFFIXES and path.is_file():
                found.add(path)
        (removed if negative else chosen).update(found)
    return (chosen - removed) | folders


def _listed(root, config, candidates):
    """(pages, whether the file lists any) for one Quarto configuration file."""
    value = _config(config) if config.is_file() else {}
    project = value.get("project") if isinstance(value.get("project"), dict) else {}
    found, listed = set(), False
    render = project.get("render")
    if isinstance(render, (list, str)):
        listed = True
        found |= _expand(root, render, candidates)
    book = value.get("book") if isinstance(value.get("book"), dict) else {}
    for key in ("chapters", "appendices"):
        for name in _chapters(book.get(key)):
            if isinstance(name, str) and name.endswith(PAGE_SUFFIXES) and (root / name).is_file():
                listed = True
                found.add(root / name)
    return found, listed


def _pages(root):
    """The pages Quarto builds for a project, before includes: the base set plus what profile files add.

    The base set is what ``_quarto.yml`` lists (``project: render:`` or the chapters of a book), or, when it lists
    nothing, every ``.qmd`` and ``.md`` file outside folders that begin with ``_`` or ``.`` (a folder of drafts, tests or
    old copies that the project does not render is therefore not searched). A profile file
    (``_quarto-<profile>.yml``) only adds pages: it never takes the place of the base set.
    """
    candidates = _candidates(root)
    found, listed = set(), False
    for name in ("_quarto.yml", "_quarto.yaml"):
        pages, here = _listed(root, root / name, candidates)
        found |= pages
        listed = listed or here
    if not listed:
        found |= {path for path in candidates if path.name.lower() not in ("readme.md", "readme.qmd")}
    for config in sorted(root.glob("_quarto-*.y*ml")):
        found |= _listed(root, config, candidates)[0]
    return sorted(path.resolve() for path in found)


def _signature(root):
    """A short code for the files that decide the answer (pages and configuration files: path, size, modification time)."""
    digest, count, newest = hashlib.sha256(), 0, 0
    for folder, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in GENERATED)
        for name in sorted(files):
            if name.endswith(PAGE_SUFFIXES) or (name.startswith("_quarto") and name.endswith((".yml", ".yaml"))):
                path = Path(folder) / name
                try:
                    stat = path.stat()
                except OSError:
                    continue
                count += 1
                if count > MAX_FILES:
                    raise VariantError(
                        "The project has more than {} page files, so the check that every variant label is used only once "
                        "cannot finish. Move files that are not pages (old copies, data, tools) into a folder whose name "
                        "starts with an underscore, then build again.".format(MAX_FILES))
                newest = max(newest, stat.st_mtime_ns)
                digest.update("{}\0{}\0{}\n".format(path.relative_to(root).as_posix(), stat.st_size, stat.st_mtime_ns).encode())
    return digest.hexdigest(), newest


def _scan_file(path, memo):
    """The question blocks and includes of one file (read once per build)."""
    if path not in memo:
        blocks, includes = [], []
        try:
            if path.stat().st_size <= MAX_BYTES:
                for item in _scan(path.read_text(encoding="utf-8")):
                    if item[0] == "block":
                        blocks.append(item[1:])
                    else:
                        includes.append(item[1])
        except (OSError, UnicodeDecodeError):
            pass
        memo[path] = (blocks, includes)
    return memo[path]


def _key(component, lines, via):
    """What makes two blocks the same question: the same block text, with the XML file of a STACK card resolved from the page that is built."""
    if component == "math-exercise":
        return " ".join(" ".join(lines).split())
    rows = []
    for line in lines:
        match = _FILE_OPTION.match(line)
        if match:
            line = "#| file: " + os.path.normpath(str(via.parent / match.group(1).strip("\"'"))).replace(os.sep, "/")
        rows.append(line.rstrip())
    return "\n".join(rows).strip()


def _entries(root, top, memo):
    """The labelled questions that building one page shows: those on the page and in the files it includes."""
    found, seen, queue = [], set(), [top]
    while queue:
        path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        blocks, includes = _scan_file(path, memo)
        for line, component, lines in blocks:
            options = _options(lines)
            label = options.get("label")
            if label and (component == "ctm-stack" or "variables" in options):
                found.append({"file": path.relative_to(root).as_posix(), "via": top.relative_to(root).as_posix(),
                              "component": component, "line": line, "label": label, "key": _key(component, lines, top)})
        for name in includes:
            target = ((root / name.lstrip("/")) if name.startswith("/") else path.parent / name).resolve()
            if target.suffix in PAGE_SUFFIXES and target.is_file():
                try:
                    target.relative_to(root)
                except ValueError:
                    continue
                queue.append(target)
    return found


def _index(root):
    """Every labelled question of the project, found once and kept (in ``.quarto``) until a page changes."""
    signature, newest = _signature(root)
    cache = root / CACHE
    try:
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("version") == CACHE_VERSION and saved.get("signature") == signature:
            return saved["pages"], saved["entries"]
    except (OSError, ValueError, AttributeError, KeyError):
        pass
    memo, pages, entries = {}, [], []
    for top in _pages(root):
        try:
            pages.append(top.relative_to(root).as_posix())
        except ValueError:
            continue
        entries += _entries(root, top, memo)
    # A file that changed in the last two seconds could change again without a new modification time: do not keep it.
    if newest < time.time_ns() - 2_000_000_000:
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            temporary = cache.with_name(cache.name + ".{}.tmp".format(os.getpid()))
            temporary.write_text(json.dumps({"version": CACHE_VERSION, "signature": signature, "pages": pages, "entries": entries}),
                                 encoding="utf-8")
            os.replace(temporary, cache)
        except OSError:
            pass
    return pages, entries


def _uses(root, label, also=()):
    """The labelled questions that use this label, as dicts (see ``_entries``); a page built on its own counts too."""
    pages, entries = _index(root)
    found = [item for item in entries if item["label"] == label]
    memo = {}
    for name in also:
        path = Path(name)
        path = (path if path.is_absolute() else root / path)
        if path.suffix in PAGE_SUFFIXES and path.is_file() and path.resolve().is_relative_to(root) \
                and path.resolve().relative_to(root).as_posix() not in pages:
            found += [item for item in _entries(root, path.resolve(), memo) if item["label"] == label]
    return found


def uses(project_root, label, also=()):
    """Every question of the project that keeps a variant history under ``label``.

    A math exercise has a history only when it generates variables; every STACK
    question has one. Only the files that Quarto builds count (see ``_pages``).
    Returns a sorted list of (file, component, line), with the file as a path
    relative to the project. The same question reached through several pages is listed once.
    """
    return sorted({(item["file"], item["component"], item["line"]) for item in _uses(Path(project_root).resolve(), label, also)})


def relative(project_root, file):
    """The page's path relative to the project, as written in the message and the history."""
    root = Path(project_root).resolve()
    path = Path(file)
    try:
        return (path if path.is_absolute() else root / path).resolve().relative_to(root).as_posix()
    except ValueError:
        return Path(file).as_posix()


def _place(item):
    where = "{} ({}, line {}".format(item["file"], COMPONENTS.get(item["component"], item["component"]), item["line"])
    return where + (", included in {})".format(item["via"]) if item["via"] != item["file"] else ")")


def _clash(label, items, manifest, owner):
    """The message for a label that two different questions use."""
    places = [_place(item) for item in items]
    names = ", ".join(places[:-1]) + " and " + places[-1] if len(places) > 2 else " and ".join(places)
    kept = [item for item in items if owner and item["file"] == owner["file"]]
    if len(kept) == 1:
        advice = ("The saved history belongs to {}, so rename the label in the other one to keep its approvals "
                  "(a new label starts with an empty history for that question), then build again.".format(_place(kept[0])))
    else:
        advice = ("Rename the label in one of them (a new label starts with an empty history for that question), "
                  "then build again.")
    return VariantError(
        "The label \"{label}\" is used by more than one question: {names}. They would share one review history "
        "({manifest}), and their approvals would get mixed up. {advice} No history was changed.".format(
            label=label, names=names, manifest=manifest, advice=advice))


def guard(project_root, label, *, file, component, manifest=None):
    """Stop, before anything is generated or saved, when two different questions use this label.

    ``file`` is the page that is being built and ``component`` is ``math-exercise`` or
    ``ctm-stack``. ``manifest`` is the history file (a path, absolute or relative to the project).
    Returns the file that holds the question, relative to the project: the page itself, or the
    included file when the question is written in a file that pages include. When the history
    already names a page that holds this question, that page stays the owner.
    """
    root = Path(project_root).resolve()
    here = relative(root, file)
    history = Path(manifest) if manifest else Path("_variants") / (label + ".yml")
    shown = relative(root, history) if history.is_absolute() else history.as_posix()
    owner = _recorded_owner(history if history.is_absolute() else root / history)
    found = sorted(_uses(root, label, also=[here]), key=lambda item: (item["file"], item["line"], item["via"]))
    different = {}
    for item in found:
        different.setdefault(item["key"], item)
    if len(different) > 1:
        raise _clash(label, list(different.values()), shown, owner)
    files = [item["file"] for item in found]
    # The recorded owner stays the home while it still holds the question; otherwise the history goes with the first page that does
    # (a page that moved, was renamed or is no longer built hands the history over).
    home = owner["file"] if owner and owner["file"] in files else files[0] if files else here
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
