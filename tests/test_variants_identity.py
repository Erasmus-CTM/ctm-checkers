"""One review history per label for the whole project: a label used twice is refused before anything changes."""
import json
from pathlib import Path
import shutil
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "authoring"))

from ctm_variants import history, identity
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


def test_a_history_saved_for_another_page_that_still_uses_the_label_is_refused(tmp_path):
    # The other page is not a page the scan can read (here: a Markdown file), but the history says it owns the label.
    old = tmp_path / "old.md"
    old.write_text("```{math-exercise}\n#| label: moved\n#| variables: a\n```\n")
    page(tmp_path, "new.qmd", MATH_BLOCK % "moved")
    manifest = tmp_path / "_variants/moved.yml"
    manifest.parent.mkdir()
    manifest.write_text(json.dumps(identity.stamp(history.empty("moved"), "old.md", "math-exercise")))
    with pytest.raises(VariantError, match=r"old\.md \(math exercise\)"):
        identity.guard(tmp_path, "moved", file="new.qmd", component="math-exercise", manifest="_variants/moved.yml")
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
