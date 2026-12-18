"""One review history per label for the whole project: a label used twice is refused before anything changes."""
import json
from pathlib import Path
import shutil
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "authoring"))

from ctm_variants import history, identity, producer
from ctm_variants.model import VariantError
from ctm_variants.stack_component import parse_source, request

XML = Path(__file__).resolve().parents[1] / "examples/stack/polynomial-expansion.xml"
STACK_BLOCK = "```{.stack-question}\n#| label: %s\n#| file: question.xml\n#| question: Expand a product (form-sensitive)\n#| review: true\n```\n"
MATH_BLOCK = "```{math-exercise}\n#| label: %s\n#| variables: |\n#|   a = pick([1, 2, 3])\n#| field-labels: Answer\nFind _[{@a@}].\n```\n"
MATH_OTHER = MATH_BLOCK.replace("pick([1, 2, 3])", "pick([4, 5, 6])")
MATH_POOL = "```{math-exercise}\n#| label: %s\n#| field-labels: Answer\nFind _[2].\n```\n"


def page(root, name, *blocks):
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Page\n\n" + "\n".join(blocks))
    return path


def notebook(root, name, *cells):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    cells = [item if isinstance(item, dict) else {"cell_type": "markdown", "source": item, "metadata": {}}
             for item in cells]
    path.write_text(json.dumps({"nbformat": 4, "nbformat_minor": 4, "cells": cells, "metadata": {}}))
    return path


def test_notebook_markdown_cells_only_and_distinct_locations(tmp_path):
    example = STACK_BLOCK % "x"
    notebook(tmp_path, "lesson.ipynb",
             {"cell_type": "code", "source": example, "outputs": [{"text": example}], "metadata": {"example": example}},
             {"cell_type": "raw", "source": example},
             "````markdown\n" + example,  # an open example in this cell cannot hide the next cell
             ("# Exercise\n\n" + MATH_BLOCK % "x").splitlines(keepends=True), MATH_OTHER % "x")
    assert [item[1] for item in identity.uses(tmp_path, "x")] == ["math-exercise", "math-exercise"]
    with pytest.raises(VariantError) as caught:
        build(tmp_path, "x", "lesson.ipynb")
    assert "lesson.ipynb (math exercise, cell 4, line 3)" in str(caught.value)
    assert "lesson.ipynb (math exercise, cell 5, line 1)" in str(caught.value)


def test_notebook_outputs_do_not_hide_a_clash_with_r_markdown(tmp_path):
    page(tmp_path, "a.Rmd", MATH_BLOCK % "x")
    notebook(tmp_path, "b.ipynb", {"cell_type": "code", "source": "", "outputs": [{"text": "x" * (4 * 1024 * 1024)}]},
             STACK_BLOCK % "x")
    with pytest.raises(VariantError, match=r"a\.Rmd \(math exercise, line 3\).*b\.ipynb \(STACK question, cell 2, line 1\)"):
        build(tmp_path, "x", "a.Rmd")


@pytest.mark.parametrize("name", ["lesson.Rmd", "lesson.rmd", "lesson.md", "lesson.qmd"])
def test_a_large_markdown_page_still_checks_labels_after_four_mib(tmp_path, name):
    page(tmp_path, "a.qmd", MATH_BLOCK % "x")
    page(tmp_path, name, "x" * (4 * 1024 * 1024) + "\n", MATH_OTHER % "x")
    with pytest.raises(VariantError, match="more than one question"):
        build(tmp_path, "x", "a.qmd")


def test_notebook_and_r_markdown_follow_render_selection_includes_and_standalone_builds(tmp_path):
    page(tmp_path, "_includes/lesson.rmd", MATH_BLOCK % "x")
    page(tmp_path, "chapter/a.Rmd", MATH_BLOCK % "x")
    notebook(tmp_path, "chapter/b.ipynb", "{{< include ../_includes/lesson.rmd >}}")
    notebook(tmp_path, "chapter/old.ipynb", MATH_OTHER % "x")
    notebook(tmp_path, ".ipynb_checkpoints/draft.ipynb", MATH_OTHER % "x")
    page(tmp_path, "chapter/README.Rmd", MATH_OTHER % "x")
    (tmp_path / "_quarto.yml").write_text("project:\n  render: ['*.Rmd', '*.ipynb', '!old.ipynb']\n")
    save(tmp_path, "x", "chapter/a.Rmd", "math-exercise")
    assert [row[0] for row in identity.uses(tmp_path, "x")] == ["_includes/lesson.rmd", "chapter/a.Rmd"]
    assert build(tmp_path, "x", "chapter/b.ipynb") == "chapter/a.Rmd"
    with pytest.raises(VariantError, match="chapter/old.ipynb") as caught:
        build(tmp_path, "x", "chapter/old.ipynb")
    assert "The saved history belongs to chapter/a.Rmd" in str(caught.value)


def test_a_notebook_beside_a_matching_qmd_is_an_intermediate_until_built_directly(tmp_path):
    page(tmp_path, "a.qmd", MATH_BLOCK % "x")
    notebook(tmp_path, "a.ipynb", MATH_OTHER % "x")
    assert identity.uses(tmp_path, "x") == [("a.qmd", "math-exercise", 3)]
    with pytest.raises(VariantError, match="more than one question"):
        build(tmp_path, "x", "a.ipynb")


def test_page_suffixes_ignore_case_but_readme_exclusions_use_exact_names(tmp_path):
    # Quarto 1.8.27 on Linux. Separate folders keep the cases distinct on case-insensitive systems.
    skipped = ("README.md", "README.qmd", "README.Rmd", "README.rmd")
    active = ("README.MD", "README.QMD", "README.RMD", "Readme.md", "readme.md", "readme.qmd", "lesson.RMd")
    for n, name in enumerate(skipped + active):
        page(tmp_path, f"p{n}/{name}", MATH_BLOCK % "x")
    assert sorted(Path(file).name for file, _, _ in identity.uses(tmp_path, "x")) == sorted(active)
    notebook(tmp_path, "cap.IPYNB", MATH_OTHER % "x")
    with pytest.raises(VariantError, match=r"cap\.IPYNB .*cell 1, line 1"):
        build(tmp_path, "x", "p10/lesson.RMd")


def test_mixed_case_includes_render_lists_and_companions(tmp_path):
    page(tmp_path, "_includes/source.RMD", MATH_BLOCK % "x")
    notebook(tmp_path, "chapter.IpYnB", "{{< include _includes/source.RMD >}}")
    page(tmp_path, "chapter-html.md", MATH_OTHER % "x")
    page(tmp_path, "a.QMD", MATH_BLOCK % "x")
    notebook(tmp_path, "a.ipynb", MATH_BLOCK % "x")
    page(tmp_path, "b.qmd", MATH_BLOCK % "x")
    notebook(tmp_path, "b.IPYNB", MATH_OTHER % "x")
    active = ["_includes/source.RMD", "a.QMD", "b.qmd"]
    if not (tmp_path / "a.qmd").exists():
        active.append("a.ipynb")
    assert [item[0] for item in identity.uses(tmp_path, "x")] == sorted(active)
    (tmp_path / "_quarto.yml").write_text("project:\n  render: ['*.IpYnB', 'a.QMD']\n")
    assert [item[0] for item in identity.uses(tmp_path, "x")] == ["_includes/source.RMD", "a.QMD"]
    with pytest.raises(VariantError, match="b.IPYNB"):
        build(tmp_path, "x", "b.IPYNB")


@pytest.mark.parametrize("content", ["invalid JSON", "{}", '{"cells":[{"cell_type":"markdown","source":[1]}]}'])
def test_a_selected_unreadable_notebook_does_not_silently_bypass_the_check(tmp_path, content):
    (tmp_path / "bad.ipynb").write_text(content)
    page(tmp_path, "a.qmd", MATH_BLOCK % "x")
    with pytest.raises(VariantError, match="bad.ipynb.*valid Jupyter notebook"):
        build(tmp_path, "x", "a.qmd")
    (tmp_path / "_quarto.yml").write_text("project:\n  render: [a.qmd]\n")
    assert build(tmp_path, "x", "a.qmd") == "a.qmd"


def test_stack_source_discovery_and_save_find_only_notebook_markdown(tmp_path):
    shutil.copy2(XML, tmp_path / "question.xml")
    notebook(tmp_path, "stack.ipynb", "````markdown\n" + STACK_BLOCK % "unclosed-example",
             (STACK_BLOCK % "real").splitlines(keepends=True), {"cell_type": "code", "source": STACK_BLOCK % "example"})
    found = producer.discover(tmp_path, ["*.ipynb"], parse_source)
    assert [item["label"] for item in found] == ["real"]
    payload = dict(found[0], version=1, projectRoot=str(tmp_path), sourceFile="stack.ipynb",
                   manifest="_variants/real.yml", action="generate", baseHash=None, renderMode="review")
    saved = request(payload)
    assert saved["manifest"]["owner"] == {"file": "stack.ipynb", "component": "ctm-stack"}
    path = tmp_path / payload["manifest"]
    before = path.read_bytes()
    page(tmp_path, "exercise.Rmd", MATH_BLOCK % "real")
    with pytest.raises(VariantError, match="more than one question"):
        request(dict(payload, baseHash=saved["baseHash"]))
    assert path.read_bytes() == before


def test_two_pages_with_one_label_are_found_and_named(tmp_path):
    page(tmp_path, "lessons/a.qmd", MATH_BLOCK % "triangle")
    page(tmp_path, "lessons/b.qmd", STACK_BLOCK % "triangle")
    with pytest.raises(VariantError) as caught:
        identity.guard(tmp_path, "triangle", file="lessons/b.qmd", component="ctm-stack")
    message = str(caught.value)
    assert "lessons/a.qmd (math exercise, line 3)" in message and "lessons/b.qmd (STACK question, line 3)" in message
    assert "Rename the label in one of them" in message and "No history was changed" in message
    assert "_variants/triangle.yml" in message


def test_two_different_questions_with_one_label_on_one_page_are_a_clash_too(tmp_path):
    page(tmp_path, "a.qmd", MATH_BLOCK % "t", MATH_OTHER % "t")
    with pytest.raises(VariantError, match="more than one question"):
        identity.guard(tmp_path, "t", file="a.qmd", component="math-exercise")


def test_the_same_question_on_several_pages_is_one_question(tmp_path):
    # One page per language, or a copy of a page: the same card and the same exercise share one history, and that is right.
    for name in ("de.qmd", "lessons/nb.qmd"):
        page(tmp_path, name, MATH_BLOCK % "m", STACK_BLOCK.replace("file: question.xml", "file: " + ("../" if "/" in name else "") + "question.xml") % "s")
    for label, component in (("m", "math-exercise"), ("s", "ctm-stack")):
        assert len(identity.uses(tmp_path, label)) == 2
        assert identity.guard(tmp_path, label, file="lessons/nb.qmd", component=component) == "de.qmd"
        assert identity.guard(tmp_path, label, file="de.qmd", component=component) == "de.qmd"
    # The same label on a card that asks another question, or checks with another checker, is a different question.
    page(tmp_path, "other.qmd", STACK_BLOCK.replace("Expand a product (form-sensitive)", "Another question") % "s")
    with pytest.raises(VariantError, match="more than one question"):
        identity.guard(tmp_path, "s", file="de.qmd", component="ctm-stack")


def test_unique_labels_pass_and_return_the_page_path(tmp_path):
    page(tmp_path, "a.qmd", MATH_BLOCK % "one")
    page(tmp_path, "b.qmd", MATH_BLOCK % "two", STACK_BLOCK % "three")
    assert identity.guard(tmp_path, "one", file=str(tmp_path / "a.qmd"), component="math-exercise") == "a.qmd"
    assert identity.guard(tmp_path, "three", file="b.qmd", component="ctm-stack") == "b.qmd"


def test_a_question_in_an_included_file_is_one_question_however_many_pages_use_it(tmp_path):
    page(tmp_path, "_includes/variants/t.qmd", MATH_BLOCK % "inc")
    for name in ("a.qmd", "b.qmd"):
        page(tmp_path, name, "{{< include _includes/variants/t.qmd >}}\n")
    for name in ("a.qmd", "b.qmd"):
        assert identity.guard(tmp_path, "inc", file=name, component="math-exercise") == "_includes/variants/t.qmd"


def test_only_questions_that_keep_a_history_count(tmp_path):
    # A handwritten exercise (no variables) and an example shown inside a longer fence have no history.
    page(tmp_path, "a.qmd", MATH_BLOCK % "shared")
    page(tmp_path, "b.qmd", MATH_POOL % "shared")
    page(tmp_path, "docs.qmd", "````markdown\n" + STACK_BLOCK % "shared" + "````\n")
    assert identity.uses(tmp_path, "shared") == [("a.qmd", "math-exercise", 3)]
    identity.guard(tmp_path, "shared", file="a.qmd", component="math-exercise")


def test_generated_and_installed_folders_are_not_pages(tmp_path):
    page(tmp_path, "a.qmd", STACK_BLOCK % "x")
    page(tmp_path, "_site/a.qmd", STACK_BLOCK % "x")
    page(tmp_path, "_extensions/e/a.qmd", STACK_BLOCK % "x")
    page(tmp_path, "node_modules/p/a.qmd", STACK_BLOCK % "x")
    assert identity.uses(tmp_path, "x") == [("a.qmd", "ctm-stack", 3)]


def test_folder_and_glob_render_lists_skip_files_that_are_not_pages(tmp_path):
    page(tmp_path, "lesson/active.qmd", MATH_BLOCK % "shared")
    paths = ("lesson/_draft.qmd", "lesson/.draft.qmd", "lesson/_drafts/old.qmd",
             "lesson/.drafts/old.qmd", "lesson/active_files/old.qmd", "lesson/venv/old.qmd",
             "lesson/env/old.qmd", "lesson/renv/old.qmd", "lesson/README.md",
             "lesson/active.html.md", "lesson/active.pdf.md", "lesson/active.knit.md",
             "lesson/active.dashboard.md", "lesson/active-html.md")
    for name in paths:
        page(tmp_path, name, MATH_OTHER % "shared")
    page(tmp_path, "lesson/notes.en.md", MATH_BLOCK % "ordinary")
    page(tmp_path, "lesson/notes-html.md", MATH_BLOCK % "ordinary-hyphen")
    config = tmp_path / "_quarto.yml"
    for patterns in (["lesson"], ["lesson/**/*.qmd", "lesson/**/*.md"], ["*.qmd", "*.md"]):
        config.write_text("project:\n  render: " + json.dumps(patterns) + "\n")
        assert identity.uses(tmp_path, "shared") == [("lesson/active.qmd", "math-exercise", 3)]
        assert identity.uses(tmp_path, "ordinary") == [("lesson/notes.en.md", "math-exercise", 3)]
        assert identity.uses(tmp_path, "ordinary-hyphen") == [("lesson/notes-html.md", "math-exercise", 3)]
    # An exact file name is a deliberate selection, even when ignored by an implicit scan.
    config.write_text("project:\n  render: [lesson/active.qmd, lesson/_draft.qmd]\n")
    assert [use[0] for use in identity.uses(tmp_path, "shared")] == ["lesson/_draft.qmd", "lesson/active.qmd"]
    with pytest.raises(VariantError, match="more than one question"):
        identity.guard(tmp_path, "shared", file="lesson/active.qmd", component="math-exercise")


def test_default_render_ignores_readme_and_kept_markdown_but_not_normal_names(tmp_path):
    page(tmp_path, "page.qmd", MATH_BLOCK % "same")
    for name in ("page.html.md", "page.knit.md", "page.typst.md", "README.md"):
        page(tmp_path, name, MATH_OTHER % "same")
    page(tmp_path, "page.en.md", MATH_OTHER % "translation")
    assert identity.uses(tmp_path, "same") == [("page.qmd", "math-exercise", 3)]
    assert identity.uses(tmp_path, "translation") == [("page.en.md", "math-exercise", 3)]


def test_only_the_pages_that_quarto_builds_are_searched(tmp_path):
    # A project that lists what it renders: a drafts folder or a test fixture is not part of the build.
    page(tmp_path, "index.qmd", STACK_BLOCK % "same")
    page(tmp_path, "tests/fixture.qmd", STACK_BLOCK % "same")
    page(tmp_path, "drafts/old.qmd", STACK_BLOCK % "same")
    (tmp_path / "_quarto.yml").write_text("project:\n  type: website\n  render:\n    - index.qmd\n    - tests/*.qmd\n    - '!tests/fixture.qmd'\n")
    assert identity.uses(tmp_path, "same") == [("index.qmd", "ctm-stack", 3)]
    identity.guard(tmp_path, "same", file="index.qmd", component="ctm-stack")
    # A page that is built on its own (quarto render drafts/old.qmd) counts, with the page it clashes with.
    with pytest.raises(VariantError, match=r"drafts/old\.qmd .*index\.qmd|index\.qmd .*drafts/old\.qmd"):
        identity.guard(tmp_path, "same", file="drafts/old.qmd", component="ctm-stack")


def test_a_profile_file_adds_its_pages_and_a_list_in_the_page_form_works_without_pyyaml(tmp_path, monkeypatch):
    page(tmp_path, "index.qmd", STACK_BLOCK % "p")
    page(tmp_path, "review.qmd", STACK_BLOCK % "p")
    (tmp_path / "_quarto.yml").write_text("project:\n  render:\n    - index.qmd\n")
    (tmp_path / "_quarto-review.yml").write_text("project:\n  render:\n    - review.qmd\n")
    assert [item[0] for item in identity.uses(tmp_path, "p")] == ["index.qmd", "review.qmd"]
    monkeypatch.setitem(sys.modules, "yaml", None)  # an import of PyYAML now fails
    assert [item[0] for item in identity.uses(tmp_path, "p")] == ["index.qmd", "review.qmd"]


def test_book_chapters_are_pages(tmp_path):
    page(tmp_path, "one.qmd", MATH_BLOCK % "ch")
    page(tmp_path, "two.qmd", MATH_OTHER % "ch")
    page(tmp_path, "notes.qmd", MATH_BLOCK % "ch")
    (tmp_path / "_quarto.yml").write_text("project:\n  type: book\nbook:\n  chapters:\n    - index.qmd\n    - part: Part\n      chapters:\n        - one.qmd\n        - two.qmd\n")
    assert [item[0] for item in identity.uses(tmp_path, "ch")] == ["one.qmd", "two.qmd"]


def test_dot_form_and_attributes_of_the_fence_are_read(tmp_path):
    page(tmp_path, "a.qmd", "```{.math-exercise}\n#| label: d\n#| variables: |\n#|   a = 1\nx\n```\n",
         "```{.stack-question #card .wide}\n#| label: e\n```\n")
    assert identity.uses(tmp_path, "d") == [("a.qmd", "math-exercise", 3)]
    assert identity.uses(tmp_path, "e") == [("a.qmd", "ctm-stack", 10)]


def test_a_history_that_belongs_to_another_page_with_another_question_is_named_in_the_message(tmp_path):
    old = tmp_path / "old.md"
    old.write_text("```{math-exercise}\n#| label: moved\n#| variables: a\n```\n")
    page(tmp_path, "new.qmd", MATH_BLOCK % "moved")
    manifest = tmp_path / "_variants/moved.yml"
    manifest.parent.mkdir()
    manifest.write_text(json.dumps(identity.stamp(history.empty("moved"), "old.md", "math-exercise")))
    with pytest.raises(VariantError) as caught:
        identity.guard(tmp_path, "moved", file="new.qmd", component="math-exercise", manifest="_variants/moved.yml")
    assert "new.qmd (math exercise, line 3)" in str(caught.value) and "old.md (math exercise, line 1)" in str(caught.value)
    assert "The saved history belongs to old.md (math exercise, line 1), so rename the label in the other one" in str(caught.value)
    # Once the old page no longer uses the label, the history goes with the question that is moved.
    old.write_text("nothing here\n")
    assert identity.guard(tmp_path, "moved", file="new.qmd", component="math-exercise", manifest="_variants/moved.yml") == "new.qmd"


def test_the_owner_is_part_of_a_valid_history_and_old_histories_stay_valid():
    old = history.empty("q")
    assert "owner" not in old and history.validate(old) == old
    stamped = identity.stamp(old, "a.qmd", "ctm-stack")
    assert history.validate(stamped)["owner"] == {"file": "a.qmd", "component": "ctm-stack"}
    assert "owner" not in old
    for bad in ({"file": "a.qmd"}, {"file": "", "component": "x"}, {"file": "a", "component": 1}, "a.qmd"):
        with pytest.raises(VariantError, match="owner"):
            history.validate(dict(old, owner=bad))


def test_an_old_history_without_an_owner_keeps_its_approvals_and_gets_an_owner_when_saved(tmp_path):
    source = STACK_BLOCK.split("\n", 1)[1].rsplit("\n```", 1)[0] % "stack-one"
    shutil.copy2(XML, tmp_path / "question.xml")
    page(tmp_path, "page.qmd", STACK_BLOCK % "stack-one")
    options, question = parse_source(source)
    base = dict(version=1, projectRoot=str(tmp_path), file="page.qmd", sourceFile="page.qmd", label="stack-one",
                manifest="_variants/stack-one.yml", source=source, options=options, question=question)
    generated = request(dict(base, action="generate", baseHash=None, renderMode="review"))
    first = generated["records"][0]
    request(dict(base, action="decide", baseHash=generated["baseHash"],
                 decision={"id": first["id"], "hash": first["hash"], "status": "approved", "by": "teacher"}))
    path = tmp_path / "_variants/stack-one.yml"
    saved = json.loads(path.read_text())
    assert saved["owner"] == {"file": "page.qmd", "component": "ctm-stack"}
    # Make it a history from before the owner was recorded.
    del saved["owner"]
    path.write_text(json.dumps(saved, indent=2) + "\n")
    before = path.read_bytes()
    published = request(base)
    assert published["deployableIds"] == [first["id"]] and path.read_bytes() == before
    assert [e["status"] for e in published["manifest"]["decisions"]] == ["approved"]
    # Saving again adds the owner and keeps the approval.
    again = request(dict(base, action="generate", baseHash=published["baseHash"], renderMode="review"))
    assert json.loads(path.read_text())["owner"]["file"] == "page.qmd"
    assert [e["status"] for e in json.loads(path.read_text())["decisions"]] == ["approved"]
    assert again["deployableIds"]
    before = path.read_bytes()
    notebook(tmp_path, "other.ipynb", MATH_BLOCK % "stack-one")
    with pytest.raises(VariantError, match="more than one question"):
        request(dict(base, action="generate", baseHash=again["baseHash"], renderMode="review"))
    assert path.read_bytes() == before


def test_a_stack_request_with_a_label_used_elsewhere_stops_before_any_history_is_written(tmp_path):
    source = STACK_BLOCK.split("\n", 1)[1].rsplit("\n```", 1)[0] % "dup"
    shutil.copy2(XML, tmp_path / "question.xml")
    page(tmp_path, "page.qmd", STACK_BLOCK % "dup")
    page(tmp_path, "other/lesson.qmd", MATH_BLOCK % "dup")
    options, question = parse_source(source)
    base = dict(version=1, projectRoot=str(tmp_path), file="page.qmd", sourceFile="page.qmd", label="dup",
                manifest="_variants/dup.yml", source=source, options=options, question=question)
    for action in ("resolve", "generate"):
        with pytest.raises(VariantError) as caught:
            request(dict(base, action=action, baseHash=None, renderMode="review"))
        assert "page.qmd (STACK question, line 3)" in str(caught.value)
        assert "other/lesson.qmd (math exercise, line 3)" in str(caught.value)
    assert not (tmp_path / "_variants").exists()


def test_examples_in_comments_and_raw_html_are_not_questions(tmp_path):
    example = MATH_BLOCK % "shown"
    page(tmp_path, "a.qmd", "<!--\n" + example + "-->\n", "<pre>\n" + example + "</pre>\n", "<!-- one line -->\n", example)
    assert identity.uses(tmp_path, "shown") == [("a.qmd", "math-exercise", 25)]
    identity.guard(tmp_path, "shown", file="a.qmd", component="math-exercise")


def save(root, label, file, component):
    path = Path(root) / "_variants" / (label + ".yml")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(identity.stamp(history.empty(label), file, component)))
    return "_variants/%s.yml" % label


def build(root, label, file, component="math-exercise"):
    return identity.guard(root, label, file=file, component=component, manifest="_variants/%s.yml" % label)


def test_the_same_question_added_on_an_earlier_page_after_a_save_is_not_a_clash(tmp_path):
    page(tmp_path, "test.qmd", MATH_BLOCK % "m", STACK_BLOCK % "s")
    save(tmp_path, "m", "test.qmd", "math-exercise")
    save(tmp_path, "s", "test.qmd", "ctm-stack")
    page(tmp_path, "a-english.qmd", MATH_BLOCK % "m", STACK_BLOCK % "s")
    for name in ("test.qmd", "a-english.qmd"):
        assert build(tmp_path, "m", name) == "test.qmd"
        assert build(tmp_path, "s", name, "ctm-stack") == "test.qmd"


def test_a_page_that_held_the_history_but_is_not_built_any_more_hands_it_over(tmp_path):
    (tmp_path / "_quarto.yml").write_text("project:\n  render: ['*.qmd', '!old.qmd']\n")
    page(tmp_path, "old.qmd", MATH_BLOCK % "m")
    page(tmp_path, "new.qmd", MATH_BLOCK % "m")
    save(tmp_path, "m", "old.qmd", "math-exercise")
    assert build(tmp_path, "m", "new.qmd") == "new.qmd"
    # The old page keeps the block only as an example, or in a comment.
    page(tmp_path, "old.qmd", "````markdown\n" + MATH_BLOCK % "m" + "````\n")
    (tmp_path / "_quarto.yml").unlink()
    assert build(tmp_path, "m", "new.qmd") == "new.qmd"
    page(tmp_path, "old.qmd", "<!--\n" + MATH_BLOCK % "m" + "-->\n")
    assert build(tmp_path, "m", "new.qmd") == "new.qmd"


def test_a_saved_history_names_its_owner_in_the_message(tmp_path):
    page(tmp_path, "a.qmd", MATH_BLOCK % "t")
    page(tmp_path, "b.qmd", MATH_OTHER % "t")
    save(tmp_path, "t", "b.qmd", "math-exercise")
    with pytest.raises(VariantError, match=r"The saved history belongs to b\.qmd \(math exercise, line 3\), so rename the label in the other one"):
        build(tmp_path, "t", "a.qmd")


def test_a_profile_file_never_replaces_the_pages_of_the_project(tmp_path):
    # The review layout: a profile that renders one page, and a base configuration without a list.
    page(tmp_path, "a.qmd", MATH_BLOCK % "p")
    page(tmp_path, "b.qmd", MATH_OTHER % "p")
    page(tmp_path, "review.qmd", "# Review\n")
    (tmp_path / "_quarto.yml").write_text("project:\n  type: website\n")
    (tmp_path / "_quarto-variants-review.yml").write_text("project:\n  render: [review.qmd]\n")
    assert [item[0] for item in identity.uses(tmp_path, "p")] == ["a.qmd", "b.qmd"]
    with pytest.raises(VariantError, match="more than one question"):
        build(tmp_path, "p", "a.qmd")


def test_markdown_pages_and_globs_without_a_slash_are_pages(tmp_path):
    page(tmp_path, "c.md", MATH_BLOCK % "g")
    page(tmp_path, "sub/deep/b.qmd", MATH_OTHER % "g")
    assert [item[0] for item in identity.uses(tmp_path, "g")] == ["c.md", "sub/deep/b.qmd"]
    (tmp_path / "_quarto.yml").write_text("project:\n  render: ['*.qmd']\n")
    assert [item[0] for item in identity.uses(tmp_path, "g")] == ["sub/deep/b.qmd"]
    (tmp_path / "_quarto.yml").write_text("project:\n  render: ['*.qmd', '*.md', '!sub/deep']\n")
    assert [item[0] for item in identity.uses(tmp_path, "g")] == ["c.md"]


def test_fences_in_lists_and_quotes_and_other_class_forms_are_read(tmp_path):
    indented = "1. Step\n\n   ```{math-exercise}\n   #| label: i\n   #| variables: |\n   #|   a = pick([1, 2])\n   Find _[1].\n   ```\n"
    quoted = "> ```{.stack-question}\n> #| label: q\n> #| file: question.xml\n> ```\n"
    wide = "```{.wide .math-exercise}\n#| label: w\n#| variables: a\nx\n```\n"
    bare = "```math-exercise\n#| label: b\n#| variables: a\nx\n```\n"
    page(tmp_path, "a.qmd", indented, quoted, wide, bare)
    assert identity.uses(tmp_path, "i") == [("a.qmd", "math-exercise", 5)]
    assert identity.uses(tmp_path, "q")[0][:2] == ("a.qmd", "ctm-stack")
    assert identity.uses(tmp_path, "w") and identity.uses(tmp_path, "b")
    # Four spaces outside a list are a code block, not a question.
    page(tmp_path, "code.qmd", "Text\n\n    ```{math-exercise}\n    #| label: c\n    #| variables: a\n    ```\n")
    assert identity.uses(tmp_path, "c") == []


def test_stack_cards_that_differ_in_a_multi_line_option_are_different_questions(tmp_path):
    card = "```{.stack-question}\n#| label: k\n#| file: question.xml\n#| checker: |\n#|   def check(response, symbols):\n#|     return %s\n```\n"
    page(tmp_path, "a.qmd", card % "True")
    page(tmp_path, "b.qmd", card % "True")
    build(tmp_path, "k", "a.qmd", "ctm-stack")
    page(tmp_path, "c.qmd", card % "False")
    with pytest.raises(VariantError, match="more than one question"):
        build(tmp_path, "k", "a.qmd", "ctm-stack")
    tests = "```{.stack-question}\n#| label: k2\n#| file: question.xml\n#| tests:\n#|   - name: one\n#|     answers: [%s]\n```\n"
    page(tmp_path, "d.qmd", tests % "x")
    page(tmp_path, "e.qmd", tests % "y")
    with pytest.raises(VariantError, match="more than one question"):
        build(tmp_path, "k2", "d.qmd", "ctm-stack")


def test_a_comment_that_starts_in_the_middle_of_a_line_hides_a_question(tmp_path):
    page(tmp_path, "a.qmd", "Text <!-- hidden\n" + MATH_BLOCK % "h" + "-->\n", "Text <!-- note --> more\n", MATH_BLOCK % "h")
    assert identity.uses(tmp_path, "h") == [("a.qmd", "math-exercise", 15)]


def test_comment_delimiter_in_a_code_span_does_not_hide_later_questions(tmp_path):
    page(tmp_path, "a.qmd", "Type `<!--` to start a comment.\n", MATH_BLOCK % "one",
         "A longer span ``text ` <!--`` does not start a comment either.\n", MATH_BLOCK % "two",
         "A span can cross a line: `code\n<!-- inside span` yes.\n", MATH_BLOCK % "three",
         "<!-- A real comment with a backtick `\n" + MATH_OTHER % "hidden" + "-->\n")
    assert identity.uses(tmp_path, "one")
    assert identity.uses(tmp_path, "two")
    assert identity.uses(tmp_path, "three")
    assert not identity.uses(tmp_path, "hidden")


def test_an_include_in_code_or_a_comment_is_not_followed(tmp_path):
    page(tmp_path, "_inc/t.qmd", MATH_OTHER % "n")
    page(tmp_path, "a.qmd", MATH_BLOCK % "n", "````markdown\n{{< include _inc/t.qmd >}}\n````\n", "<!-- {{< include _inc/t.qmd >}} -->\n",
         "Use `{{< include _inc/t.qmd >}}` or {{{< include _inc/t.qmd >}}} to include.\n")
    assert identity.uses(tmp_path, "n") == [("a.qmd", "math-exercise", 3)]
    page(tmp_path, "b.qmd", "{{< include _inc/t.qmd >}}\n")
    assert [item[0] for item in identity.uses(tmp_path, "n")] == ["_inc/t.qmd", "a.qmd"]


def test_an_included_card_loads_its_xml_from_the_page_that_includes_it(tmp_path):
    page(tmp_path, "_inc/card.qmd", STACK_BLOCK % "x")
    page(tmp_path, "one/a.qmd", "{{< include ../_inc/card.qmd >}}\n")
    page(tmp_path, "one/b.qmd", "{{< include ../_inc/card.qmd >}}\n")
    assert build(tmp_path, "x", "one/a.qmd", "ctm-stack") == "_inc/card.qmd"
    page(tmp_path, "two/c.qmd", "{{< include ../_inc/card.qmd >}}\n")
    with pytest.raises(VariantError, match=r"_inc/card\.qmd \(STACK question, line 3, included in one/a\.qmd\) and _inc/card\.qmd \(STACK question, line 3, included in two/c\.qmd\)"):
        build(tmp_path, "x", "one/a.qmd", "ctm-stack")


def old_times(root):
    for path in Path(root).rglob("*"):
        if path.is_file():
            import os
            os.utime(path, (1_000_000_000, 1_000_000_000))


def test_the_project_is_scanned_once_and_again_when_a_page_changes(tmp_path, monkeypatch):
    page(tmp_path, "a.qmd", MATH_BLOCK % "c1")
    old_times(tmp_path)
    assert identity.uses(tmp_path, "c1") == [("a.qmd", "math-exercise", 3)]
    assert (tmp_path / ".quarto/ctm-variant-labels.json").is_file()
    monkeypatch.setattr(identity, "_pages", lambda root: (_ for _ in ()).throw(AssertionError("scanned again")))
    assert identity.uses(tmp_path, "c1") == [("a.qmd", "math-exercise", 3)]
    monkeypatch.undo()
    page(tmp_path, "b.qmd", MATH_OTHER % "c1")
    assert [item[0] for item in identity.uses(tmp_path, "c1")] == ["a.qmd", "b.qmd"]
    # A page changed a moment ago is never kept, so a quick edit of the same size is seen.
    page(tmp_path, "a.qmd", MATH_BLOCK.replace("pick([1, 2, 3])", "pick([1, 2, 4])") % "c1")
    assert len(identity.uses(tmp_path, "c1")) == 2
    with pytest.raises(VariantError, match="more than one question"):
        build(tmp_path, "c1", "a.qmd")


@pytest.mark.parametrize("name", ["lesson.ipynb", "lesson.IPYNB", "lesson.Rmd", "lesson.rmd", "lesson.RMD", "lesson.QMD", "lesson.MD"])
def test_project_cache_tracks_new_edited_and_removed_notebooks_and_r_markdown(tmp_path, name):
    write = notebook if name.lower().endswith(".ipynb") else page
    page(tmp_path, "a.qmd", MATH_BLOCK % "x")
    old_times(tmp_path)
    assert len(identity.uses(tmp_path, "x")) == 1
    assert (tmp_path / identity.CACHE).is_file()
    path = write(tmp_path, name, MATH_BLOCK % "x")
    old_times(tmp_path)
    assert len(identity.uses(tmp_path, "x")) == 2
    write(tmp_path, name, MATH_OTHER % "x")
    old_times(tmp_path)  # same file size and restored modification time
    with pytest.raises(VariantError, match="more than one question"):
        build(tmp_path, "x", "a.qmd")
    path.unlink()
    assert len(identity.uses(tmp_path, "x")) == 1


def test_a_project_with_too_many_page_files_is_reported(tmp_path, monkeypatch):
    for name in ("a.qmd", "_drafts/old.qmd", ".venv/lib/help.md"):
        page(tmp_path, name, MATH_BLOCK % "a")
    monkeypatch.setattr(identity, "MAX_FILES", 2)
    with pytest.raises(VariantError, match="more than 2 page or configuration files.*outside the project folder"):
        build(tmp_path, "a", "a.qmd")


def test_a_new_identity_implementation_invalidates_an_old_cache(tmp_path):
    page(tmp_path, "a.qmd", MATH_BLOCK % "t")
    old_times(tmp_path)
    assert identity.uses(tmp_path, "t") == [("a.qmd", "math-exercise", 3)]
    cache = tmp_path / identity.CACHE
    previous = json.loads(cache.read_text())
    previous["version"] -= 1
    previous["entries"] = []
    cache.write_text(json.dumps(previous))
    assert identity.uses(tmp_path, "t") == [("a.qmd", "math-exercise", 3)]


def test_the_cache_signature_includes_the_identity_implementation(tmp_path, monkeypatch):
    page(tmp_path, "a.qmd", MATH_BLOCK % "t")
    implementation = tmp_path / "implementation.py"
    implementation.write_text("# old version\n")
    monkeypatch.setattr(identity, "__file__", str(implementation))
    previous = identity._signature(tmp_path)[0]
    implementation.write_text("# new version\n")
    assert identity._signature(tmp_path)[0] != previous


def test_a_history_with_a_key_this_version_does_not_know_still_loads():
    value = dict(history.empty("q"), future={"x": 1})
    assert history.validate(value) == value
    with pytest.raises(VariantError):
        history.validate({k: v for k, v in history.empty("q").items() if k != "events"})


def test_a_saved_stack_history_still_builds_when_the_same_card_is_added_on_an_earlier_page(tmp_path):
    source = STACK_BLOCK.split("\n", 1)[1].rsplit("\n```", 1)[0] % "twin"
    shutil.copy2(XML, tmp_path / "question.xml")
    page(tmp_path, "test.qmd", STACK_BLOCK % "twin")
    options, question = parse_source(source)

    def payload(name, **more):
        return dict(version=1, projectRoot=str(tmp_path), file=name, sourceFile=name, label="twin", manifest="_variants/twin.yml",
                    source=source, options=options, question=question, **more)

    saved = request(payload("test.qmd", action="generate", baseHash=None, renderMode="review"))
    page(tmp_path, "a-english.qmd", STACK_BLOCK % "twin")
    for name in ("test.qmd", "a-english.qmd"):
        assert request(payload(name, action="resolve", baseHash=None, renderMode="review"))["baseHash"] == saved["baseHash"]
    again = request(payload("a-english.qmd", action="generate", baseHash=saved["baseHash"], renderMode="review"))
    assert json.loads((tmp_path / "_variants/twin.yml").read_text())["owner"]["file"] == "test.qmd" and again["records"]


def test_a_render_list_follows_quarto_for_names_globs_and_folders(tmp_path):
    # These lists were checked against `quarto inspect` (1.8.27) on the same files.
    for name in ("examples.qmd", "sub/examples.qmd", "sub/deep/examples.qmd", "sub/other.qmd", "other/x.qmd", "a.qmd"):
        page(tmp_path, name, MATH_BLOCK % "r")

    def listed(*patterns):
        (tmp_path / "_quarto.yml").write_text("project:\n  render: " + json.dumps(list(patterns)) + "\n")
        return [item[0] for item in identity.uses(tmp_path, "r")]

    assert listed("examples.qmd") == ["examples.qmd"]  # a plain name is the file at the top, not one in a subfolder
    assert listed("*.qmd") == ["a.qmd", "examples.qmd", "other/x.qmd", "sub/deep/examples.qmd", "sub/examples.qmd", "sub/other.qmd"]
    assert listed("sub/*.qmd") == ["sub/examples.qmd", "sub/other.qmd"]
    assert listed("sub/**/*.qmd") == ["sub/deep/examples.qmd", "sub/examples.qmd", "sub/other.qmd"]
    assert listed("examples.qmd", "sub") == ["examples.qmd", "sub/deep/examples.qmd", "sub/examples.qmd", "sub/other.qmd"]
    assert listed("ex*.qmd") == ["examples.qmd", "sub/deep/examples.qmd", "sub/examples.qmd"]
    assert listed("*.qmd", "!examples.qmd") == ["a.qmd", "other/x.qmd", "sub/other.qmd"]
    assert listed("*.qmd", "!deep") == listed("*.qmd")  # without a closing / a name is a path from the top: no folder called deep there
    assert listed("*.qmd", "!deep/") == ["a.qmd", "examples.qmd", "other/x.qmd", "sub/examples.qmd", "sub/other.qmd"]
    assert listed("*.qmd", "!sub") == ["a.qmd", "examples.qmd", "other/x.qmd"]
    assert listed("*.qmd", "!x.qmd") == ["a.qmd", "examples.qmd", "sub/deep/examples.qmd", "sub/examples.qmd", "sub/other.qmd"]
    assert listed("*.qmd", "!sub/deep") == ["a.qmd", "examples.qmd", "other/x.qmd", "sub/examples.qmd", "sub/other.qmd"]
    assert listed("*.qmd", "!sub/*.qmd") == ["a.qmd", "examples.qmd", "other/x.qmd", "sub/deep/examples.qmd"]
    assert listed("*.qmd", "!/a.qmd") == ["examples.qmd", "other/x.qmd", "sub/deep/examples.qmd", "sub/examples.qmd", "sub/other.qmd"]


def test_smart_globs_with_slashes_match_at_any_depth_unless_anchored(tmp_path):
    paths = ("a.qmd", "lessons/a.qmd", "lessons/deep/b.qmd", "year/lessons/c.qmd", "year/lessons/deep/d.qmd")
    for name in paths:
        page(tmp_path, name, MATH_BLOCK % "l")

    def listed(*patterns):
        (tmp_path / "_quarto.yml").write_text("project:\n  render: " + json.dumps(patterns) + "\n")
        return [item[0] for item in identity.uses(tmp_path, "l")]

    assert listed("lessons/*.qmd") == ["lessons/a.qmd", "year/lessons/c.qmd"]
    assert listed("/lessons/*.qmd") == ["lessons/a.qmd"]
    assert listed("*.qmd", "!lessons") == ["a.qmd"]
    assert listed("*.qmd", "!/lessons") == ["a.qmd", "year/lessons/c.qmd", "year/lessons/deep/d.qmd"]
    assert listed("*.qmd", "!/a.qmd") == sorted(paths[1:])
    assert listed("lessons", "!lessons") == ["lessons/a.qmd", "lessons/deep/b.qmd"]

