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
import hashlib
import json
import os
from pathlib import Path
import re
import time

from ctm_variants.model import VariantError

COMPONENTS = {"math-exercise": "math exercise", "ctm-stack": "STACK question"}
# Folders that never hold the author's pages (those that start with _ or . are left out as well).
SKIPPED = {"node_modules", "site_libs", "venv", "env", "renv", "packrat", "rsconnect"}
# Folders that are left out of the change check as well: output and caches of the build.
# Outside these build folders, the change check also sees potential includes and explicitly named pages.
GENERATED = {"node_modules", "site_libs", "_site", "_book", "_freeze", ".quarto", ".git", "_extensions"}
PAGE_SUFFIXES = (".qmd", ".md", ".Rmd", ".rmd", ".ipynb")
# Intermediate Markdown that Quarto or knitr can leave beside a rendered page (keep-md: true).
# Built-in output names follow Quarto 1.8's format aliases; an exact render-list name is still allowed.
_INTERMEDIATE_MD = re.compile(
    r"[.-](?:knit|utf8|asciidoc|asciidoctor|beamer|biblatex|bibtex|chunkedhtml|commonmark(?:_x)?|context|"
    r"csljson|dashboard|docbook[45]?|docx|dokuwiki|dzslides|epub[23]?|fb2|gfm|haddock|html[45]?|icml|ipynb|"
    r"jats(?:_archiving|_articleauthoring|_publishing)?|jira|json|latex|man|markdown(?:_github|_mmd|_phpextra|_strict)?|"
    r"markua|md|mediawiki|ms|muse|native|odt|opendocument|opml|org|pdf|plain|pptx|revealjs|rst|rtf|s5|slideous|"
    r"slidy|tei|texinfo|textile|typst|xwiki|zimwiki)\.md$", re.I)
MAX_FILES, MAX_BYTES = 50000, 4 * 1024 * 1024
CACHE = Path(".quarto") / "ctm-variant-labels.json"
CACHE_VERSION = 4

_FENCE = re.compile(r"^(?P<indent>[ \t]*)(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>.*?)\s*$")
_QUOTE = re.compile(r"^(?: {0,3}>[ ]?)*")
_LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d{1,9}[.)])(?:[ \t]+|$)")
_KEY = re.compile(r"^#\| ?(?! )([^:]+?):\s*(.*?)\s*$")
_FILE_OPTION = re.compile(r"^#\|\s*file:\s*(.*?)\s*$")
_HTML_RAW = re.compile(r"^ {0,3}<(pre|script|style|textarea)(?:[\s>]|$)", re.I)
_INCLUDE = re.compile(r"(?<!\{)\{\{<\s*include\s+[\"']?([^\s>\"']+)[\"']?\s*>\}\}")
_CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", re.S)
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


def _mask_code_spans(text):
    """Hide code spans but retain line breaks and real HTML comments, even if a span crosses a line."""
    pieces, pos = [], 0
    while pos < len(text):
        comment = text.find("<!--", pos)
        span = _CODE_SPAN.search(text, pos)
        if span and (comment == -1 or span.start() < comment):
            pieces.append(text[pos:span.start()])
            pieces.append(re.sub(r"[^\n]", " ", span.group()))
            pos = span.end()
        elif comment != -1:
            close = text.find("-->", comment + 4)
            if close == -1:
                pieces.append(text[pos:])
                break
            pieces.append(text[pos:close + 3])
            pos = close + 3
        else:
            pieces.append(text[pos:])
            break
    return "".join(pieces)


def _inline_paragraph(lines, index):
    """Code spans can cross lines within a paragraph but not blank lines or fenced blocks."""
    end = index + 1
    while end < len(lines) and lines[end].strip():
        line = lines[end][_QUOTE.match(lines[end]).end():]
        if _FENCE.match(line) or _HTML_RAW.match(line):
            break
        end += 1
    return end, _mask_code_spans("\n".join(lines[index:end])).split("\n")


def _scan(text):
    """Yield what a page holds that matters here: ``("block", line, component, lines)`` and ``("include", name)``.

    A block shown as an example inside another (longer) fence, inside an HTML comment (also one that starts in
    the middle of a line) or inside a raw HTML block (``<pre>``, ``<script>``, ``<style>``, ``<textarea>``) is not a
    question of the page and is skipped, and so is an include written there. A fence may be indented in a list item
    or follow ``>`` in a block quote. Four spaces of indent outside a list make a code block, which is skipped as well.
    """
    lines = text.splitlines()
    index, list_indent = 0, None
    paragraph_start, paragraph_end, paragraph = 0, 0, []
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
        if index >= paragraph_end:
            paragraph_start = index
            paragraph_end, paragraph = _inline_paragraph(lines, index)
        line = _COMMENT.sub("", paragraph[index - paragraph_start])
        if "<!--" in line:
            index += 1
            while index < len(lines) and "-->" not in lines[index]:
                index += 1
            index += 1
            continue
        if rest.strip():
            indent = len(rest.expandtabs(4)) - len(rest.expandtabs(4).lstrip())
            if _LIST_ITEM.match(rest):
                list_indent = indent
            elif indent == 0:
                list_indent = None
            if indent < 4 or list_indent is not None:
                for name in _INCLUDE.findall(line):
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


def _page_name(path):
    name = path.name
    if (not name.endswith(PAGE_SUFFIXES) or name.startswith((".", "_"))
            or name.lower() in ("readme.md", "readme.qmd") or name in ("README.Rmd", "README.rmd")):
        return False
    match = _INTERMEDIATE_MD.search(name)
    if not match:
        return True
    # Quarto also treats e.g. page-html.md as an intermediate of page.qmd. Without such a companion,
    # a hyphenated name may simply be an ordinary document.
    return name[match.start()] == "-" and not any(path.with_name(name[:match.start()] + suffix).is_file()
                                                  for suffix in PAGE_SUFFIXES)


def _candidates(root):
    """The files eligible for implicit rendering, including pages named by a glob or by a folder."""
    found = []
    for folder, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in SKIPPED and not name.startswith((".", "_"))
                          and not name.endswith("_files"))
        for name in sorted(files):
            path = Path(folder) / name
            if _page_name(path):
                found.append(path)
    return found


def _expand(root, patterns, candidates):
    """The files that a ``render:`` list names. A name that begins with ``!`` takes files out again.

    The rules follow Quarto's smart globs (``resolveGlobs``). An exact include name is a path from the project folder,
    one file or every page in a folder. Globs without a leading ``/`` match at every depth, including ones with a slash
    (``lessons/*.qmd`` can match ``year/lessons/a.qmd``); ``*`` does not itself cross a slash (use ``**`` for that).
    Globs and folder names find only the implicit page candidates; an exact file name can name an otherwise skipped page.
    Exclusions are always smart, even plain names. A folder with a trailing slash or an existing directory at the named
    path expands to its descendants before matching; a leading slash anchors the match to the root. Quarto removes matched
    entries before expanding included directories, so pages of a selected directory stay unless the directory itself was removed.
    """
    chosen, removed = set(), set()
    candidates = set(candidates)
    for pattern in patterns if isinstance(patterns, list) else [patterns]:
        if not isinstance(pattern, str):
            continue
        negative = pattern.startswith("!")
        pattern = pattern.lstrip("!").strip()
        anchored = pattern.startswith("/")
        pattern = pattern.lstrip("/")
        slash = pattern.endswith("/")
        pattern = pattern.rstrip("/")
        if not pattern or ".." in Path(pattern).parts:
            continue
        plain = not any(mark in pattern for mark in "*?[")
        if plain and not negative:
            paths = [root / pattern]
        else:
            if slash or (root / pattern).is_dir():
                pattern += "/**/*"
            paths = root.glob(pattern if anchored else "**/" + pattern)
        for path in paths:
            if negative:
                removed.add(path)
            elif path.is_dir() or (path.suffix in PAGE_SUFFIXES and path.is_file() and (plain or path in candidates)):
                chosen.add(path)
    found = set()
    for path in chosen - removed:
        if path.is_dir():
            found.update(item for item in candidates if item.is_relative_to(path))
        else:
            found.add(path)
    return found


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
    nothing, the Markdown, R Markdown and notebook pages outside folders that begin with ``_`` or ``.`` (a folder of drafts, tests or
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
        found |= set(candidates)
    for config in sorted(root.glob("_quarto-*.y*ml")):
        found |= _listed(root, config, candidates)[0]
    # Quarto treats a notebook beside a same-named .qmd as intermediate output.
    # An explicitly built standalone notebook is still checked by _uses.
    return sorted(path.resolve() for path in found
                  if path.suffix != ".ipynb" or not path.with_suffix(".qmd").is_file())


def _signature(root):
    """A short code for the files that decide the answer (path, size, modification and status change times)."""
    # A new implementation must not reuse the old index, even when the project files are unchanged.
    digest, count, newest = hashlib.sha256(Path(__file__).read_bytes()), 0, 0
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
                        "The project has more than {} page or configuration files, so the check that every variant label is "
                        "used only once cannot finish. Move files that are not used in the course (old copies, documentation "
                        "from installed tools) outside the project folder, then build again.".format(MAX_FILES))
                newest = max(newest, stat.st_mtime_ns)
                digest.update("{}\0{}\0{}\0{}\n".format(path.relative_to(root).as_posix(), stat.st_size,
                                                        stat.st_mtime_ns, stat.st_ctime_ns).encode())
    return digest.hexdigest(), newest


def _markdown_parts(path):
    """Yield (cell number, Markdown) without interpreting notebook code, metadata or output."""
    text = path.read_text(encoding="utf-8")
    if path.suffix != ".ipynb":
        yield None, text
        return
    try:
        cells = json.loads(text)["cells"]
        if not isinstance(cells, list):
            raise ValueError
        for number, cell in enumerate(cells, 1):
            if cell["cell_type"] != "markdown":
                continue
            source = cell["source"]
            if isinstance(source, list):
                source = "".join(source)
            if not isinstance(source, str):
                raise ValueError
            yield number, source
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise VariantError("Cannot check variant labels in {}. Save a valid Jupyter notebook and try again.".format(path)) from exc


def markdown_source(path):
    """The authored Markdown to pass to Pandoc for an explicitly selected source file."""
    return "\n\n".join(source for _, source in _markdown_parts(path))


def _scan_file(path, memo):
    """The question blocks and includes of one file (read once per build)."""
    if path not in memo:
        blocks, includes, offset = [], [], 0
        try:
            # A small notebook page can have megabytes of embedded images and other outputs.
            if path.suffix != ".ipynb" and path.stat().st_size > MAX_BYTES:
                memo[path] = (blocks, includes)
                return memo[path]
            for cell, text in _markdown_parts(path):
                # Fences and comments in one cell must not swallow questions in another.
                for item in _scan(text):
                    if item[0] == "block":
                        blocks.append((cell, offset, *item[1:]))
                    else:
                        includes.append(item[1])
                if cell is not None:
                    offset += text.count("\n") + 2
        except (OSError, UnicodeDecodeError) as exc:
            raise VariantError("Cannot read {} to check variant labels.".format(path)) from exc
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
        for cell, offset, line, component, lines in blocks:
            options = _options(lines)
            label = options.get("label")
            if label and (component == "ctm-stack" or "variables" in options):
                found.append({"file": path.relative_to(root).as_posix(), "via": top.relative_to(root).as_posix(),
                              "component": component, "line": offset + line, "label": label, "key": _key(component, lines, top)})
                if cell is not None:
                    found[-1].update(cell=cell, cell_line=line)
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
    relative to the project. Notebook lines refer to the Markdown returned by
    markdown_source. The same question reached through several pages is listed once.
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
    location = ("cell {}, line {}".format(item["cell"], item["cell_line"]) if "cell" in item
                else "line {}".format(item["line"]))
    where = "{} ({}, {}".format(item["file"], COMPONENTS.get(item["component"], item["component"]), location)
    return where + (", included in {})".format(item["via"]) if item["via"] != item["file"] else ")")


def _clash(label, items, manifest, owner):
    """The message for a label that two different questions use."""
    places = [_place(item) for item in items]
    names = ", ".join(places[:-1]) + " and " + places[-1] if len(places) > 2 else " and ".join(places)
    kept = [item for item in items if owner and item["file"] == owner["file"] and item["component"] == owner["component"]]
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
        # When several pages copy one question, name the owner in any clash message.
        key = item["component"], item["key"]
        if key not in different or (owner and item["file"] == owner["file"] and item["component"] == owner["component"]):
            different[key] = item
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

