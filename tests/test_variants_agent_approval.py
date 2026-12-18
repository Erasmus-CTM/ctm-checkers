"""Agent approval of generated variants: the `agent` level, who decided, and the agent path."""
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "authoring"))
from ctm_variants import agent, history
from ctm_variants import checklist, producer
from ctm_variants.bot import plan, token
from ctm_variants.model import VariantError, candidate, classify, content_hash, digest, is_agent, snapshot, validate_entries
from ctm_variants.review import apply_decisions, document, request

CLI = str(ROOT / "authoring" / "ctm-variants.py")
AGENT = "Claude Opus 5.5 via Claude Code"


def record(locator, value, *, passed=True, solution="worked solution"):
    return candidate(locator, snapshot([value], {"answer": value}, {"mode": "equivalent"}, {"a": value}), note="note " + value,
                     data={"options": {"question": "Compute " + value + " [[answer]]", "solution": solution + " " + value,
                                       "translations": {"nb": {"question": "Regn ut " + value, "solution": "løsning " + value}}}},
                     tests={"passed": passed, "cases": [{"input": value, "verdict": "correct"}]})


def proposed(*records):
    return history.append_proposals(history.empty("q"), [{"record": item, "tape": []} for item in records])


def person(value, records, locator, status="approved", **extra):
    return history.decision(value, records, locator, status, by="ac", date="2026-12-01", **extra)


def by_agent(value, records, locator, status="approved", reason="fits the template", **extra):
    return history.decision(value, records, locator, status, agent=AGENT, date="2026-12-16", reason=reason, **extra)


class Levels(unittest.TestCase):
    """Each level against decisions of a person only, an agent only, and both."""

    def setUp(self):
        self.items = [record(name, str(n)) for n, name in enumerate("abcd", 2)]
        self.base = proposed(*self.items)

    def publish(self, value, level, mode="publish", target=1):
        return history.publication(value["decisions"], self.items, approval=level, render_mode=mode, target=target)

    def test_required_counts_only_person_decisions(self):
        value = person(self.base, self.items, "a")
        value = by_agent(value, self.items, "b")
        self.assertEqual(self.publish(value, "required")["ids"], ["a"])
        self.assertEqual(self.publish(value, "required")["warnings"],
                         ["1 current variant approved by an agent only is not published at approval: required"])
        only_agent = by_agent(self.base, self.items, "b")
        with self.assertRaisesRegex(VariantError, "needs at least one current approved variant.*1 current variant has only an agent"):
            self.publish(only_agent, "required")
        self.assertEqual(self.publish(only_agent, "required", mode="review")["ids"], ["a", "b", "c", "d"])

    def test_agent_level_counts_person_or_agent_decisions(self):
        value = by_agent(person(self.base, self.items, "a"), self.items, "b")
        self.assertEqual(self.publish(value, "agent")["ids"], ["a", "b"])
        # An agent-only approval at this level is chosen on purpose: a note, never a warning (a strict build stops on warnings).
        chosen = self.publish(value, "agent")
        self.assertEqual(chosen["notes"], ["1 of 2 published variants was approved by an agent only"])
        self.assertFalse(any("agent" in w for w in chosen["warnings"]), chosen["warnings"])
        self.assertEqual(self.publish(person(self.base, self.items, "a"), "agent")["notes"], [])
        # Where it is a real problem the warning stays: at required they are left out; at optional there is no note.
        self.assertTrue(any("not published at approval: required" in w for w in self.publish(value, "required")["warnings"]))
        self.assertEqual(self.publish(value, "required")["notes"], [])
        self.assertEqual(self.publish(value, "optional")["notes"], [])
        self.assertEqual(self.publish(by_agent(self.base, self.items, "c"), "agent")["ids"], ["c"])
        self.assertEqual(self.publish(person(self.base, self.items, "d"), "agent")["ids"], ["d"])
        with self.assertRaisesRegex(VariantError, "agent variants publishing needs at least one"):
            self.publish(self.base, "agent")

    def test_messages_agree_with_the_count_without_changing_approval_levels(self):
        first = by_agent(self.base, self.items, "a")
        both = by_agent(first, self.items, "b")
        self.assertEqual(self.publish(self.base, "optional")["warnings"][0], "0 current approved variants; target 1")
        self.assertEqual(self.publish(first, "agent")["notes"], ["1 of 1 published variant was approved by an agent only"])
        self.assertEqual(self.publish(both, "agent")["notes"], ["2 of 2 published variants were approved by an agent only"])
        self.assertEqual(self.publish(both, "agent", target=3)["warnings"], ["2 current approved variants; target 3"])
        with self.assertRaisesRegex(VariantError, "2 current variants have only an agent"):
            self.publish(both, "required")
        mixed = person(both, self.items, "c")
        self.assertEqual(self.publish(mixed, "required", target=2)["warnings"],
                         ["1 current approved variant; target 2",
                          "2 current variants approved by an agent only are not published at approval: required"])

    def test_rejection_by_anyone_keeps_a_variant_out_of_every_level(self):
        value = by_agent(self.base, self.items, "a", "rejected", reason="a = b")
        value = person(value, self.items, "b", "rejected", reason="too easy")
        value = person(value, self.items, "c")
        for level in ("required", "agent", "optional"):
            self.assertEqual(self.publish(value, level)["ids"] if level != "optional" else
                             [i for i in self.publish(value, level)["ids"] if i in "ab"], [] if level == "optional" else ["c"])
        self.assertEqual(self.publish(value, "optional")["ids"], ["c", "d"])

    def test_optional_is_unchanged_by_who_decided(self):
        for value in (self.base, person(self.base, self.items, "a"), by_agent(self.base, self.items, "a")):
            self.assertEqual(self.publish(value, "optional")["ids"], ["a", "b", "c", "d"])
        self.assertEqual(self.publish(by_agent(self.base, self.items, "a", "rejected"), "optional")["ids"], ["b", "c", "d"])

    def test_unknown_level_is_refused(self):
        with self.assertRaisesRegex(VariantError, "invalid approval"):
            self.publish(self.base, "robot")

    def test_changed_content_is_stale_for_an_agent_decision_too(self):
        value = by_agent(self.base, self.items, "a")
        changed = [record("a", "9")] + self.items[1:]
        value = by_agent(value, self.items, "b")
        self.assertEqual(history.publication(value["decisions"], self.items, approval="agent")["ids"], ["a", "b"])
        self.assertEqual(history.publication(value["decisions"], changed, approval="agent")["ids"], ["b"])
        only = by_agent(self.base, self.items, "a")
        with self.assertRaisesRegex(VariantError, "needs at least one"):
            history.publication(only["decisions"], changed, approval="agent", render_mode="publish")


class Decisions(unittest.TestCase):
    def setUp(self):
        self.items = [record("a", "2"), record("b", "3")]
        self.base = proposed(*self.items)

    def test_an_agent_decision_records_by_agent_name_and_reason(self):
        entry = by_agent(self.base, self.items, "a")["decisions"][0]
        self.assertEqual((entry["by"], entry["agent"], entry["reason"], entry["date"]), ("agent", AGENT, "fits the template", "2026-12-16"))
        self.assertTrue(is_agent(entry))
        rejected = by_agent(self.base, self.items, "b", "rejected", reason="a = b")["decisions"][0]
        self.assertEqual((rejected["status"], rejected["reason"]), ("rejected", "a = b"))

    def test_a_reason_is_required_for_an_agent_approval_and_rejection(self):
        for status in ("approved", "rejected"):
            for reason in ("", "   "):
                with self.assertRaisesRegex(VariantError, "needs the agent's name and a reason"):
                    history.decision(self.base, self.items, "a", status, agent=AGENT, reason=reason)
        with self.assertRaisesRegex(VariantError, "name and a reason"):
            history.decision(self.base, self.items, "a", "approved", agent=" ", reason="ok")
        # A person whose login is "agent" is still a person.
        login = history.decision(self.base, self.items, "a", "approved", by="agent")["decisions"][0]
        self.assertEqual((login["by"], is_agent(login)), ("agent", False))
        failing = [record("a", "2", passed=False)]
        with self.assertRaisesRegex(VariantError, "tests did not pass"):
            history.decision(proposed(*failing), failing, "a", "approved", agent=AGENT, reason="ok")
        self.assertEqual(history.decision(proposed(*failing), failing, "a", "rejected", agent=AGENT, reason="fails")["decisions"][0]["status"], "rejected")
        with self.assertRaisesRegex(VariantError, "another by value"):
            history.decision(self.base, self.items, "a", "approved", by="ac", agent=AGENT, reason="ok")

    def test_a_hand_written_agent_record_without_a_reason_is_invalid(self):
        value = by_agent(self.base, self.items, "a")
        broken = copy.deepcopy(value["decisions"])
        del broken[0]["reason"]
        with self.assertRaisesRegex(VariantError, "agent decision needs"):
            validate_entries(broken)
        broken = copy.deepcopy(value["decisions"])
        broken[0]["by"] = "ac"
        with self.assertRaisesRegex(VariantError, "agent decision needs"):
            validate_entries(broken)

    def test_a_person_overrides_an_agent(self):
        value = by_agent(self.base, self.items, "a")
        value = person(value, self.items, "a", "rejected", reason="I do not like it")
        entry = value["decisions"][0]
        self.assertEqual((entry["n"], entry["status"], entry["by"], is_agent(entry)), (1, "rejected", "ac", False))
        self.assertNotIn("agent", entry)
        self.assertEqual(len(value["events"]), 2)
        self.assertEqual(history.publication(value["decisions"], self.items, approval="optional")["ids"], ["b"])

    def test_a_person_confirms_an_agent_approval_and_it_then_counts_for_required(self):
        value = by_agent(self.base, self.items, "a")
        with self.assertRaises(VariantError):
            history.publication(value["decisions"], self.items, approval="required")
        value = person(value, self.items, "a")
        self.assertEqual(history.publication(value["decisions"], self.items, approval="required")["ids"], ["a"])

    def test_an_agent_cannot_change_a_persons_decision(self):
        approved = person(self.base, self.items, "a")
        with self.assertRaisesRegex(VariantError, "person's decision stands"):
            by_agent(approved, self.items, "a", "rejected")
        rejected = person(self.base, self.items, "b", "rejected", reason="no")
        with self.assertRaisesRegex(VariantError, "person's decision stands"):
            by_agent(rejected, self.items, "b")
        self.assertEqual(rejected["decisions"][0]["by"], "ac")

    def test_a_persons_rejection_stands_when_the_content_changes_but_a_stale_approval_may_be_replaced(self):
        rejected = person(self.base, self.items, "a", "rejected", reason="no")
        newer = [record("a", "7"), self.items[1]]
        rejected = history.append_proposals(rejected, [{"record": newer[0], "tape": []}])
        with self.assertRaisesRegex(VariantError, "person's decision stands"):
            by_agent(rejected, newer, "a")
        approved = history.append_proposals(person(self.base, self.items, "a"), [{"record": newer[0], "tape": []}])
        value = by_agent(approved, newer, "a")
        self.assertEqual((value["decisions"][0]["n"], is_agent(value["decisions"][0])), (1, True))

    def test_an_agent_may_decide_again_after_an_agent(self):
        value = by_agent(self.base, self.items, "a")
        value = by_agent(value, self.items, "a", "rejected", reason="second look: a = b")
        self.assertEqual((value["decisions"][0]["status"], value["decisions"][0]["reason"]), ("rejected", "second look: a = b"))

    def test_retiring_a_gone_person_approval_is_not_for_an_agent(self):
        value = person(self.base, self.items, "a")
        with self.assertRaisesRegex(VariantError, "person's decision stands"):
            history.retire(value, [self.items[1]], "a", self.items[0]["hash"], agent=AGENT, reason="removed")


class OldRecords(unittest.TestCase):
    """A manifest written before agent decisions existed (tests/old_records_manifest.json)."""

    def setUp(self):
        fixture = json.loads((ROOT / "tests" / "old_records_manifest.json").read_text(encoding="utf-8"))
        self.fixture, self.manifest, self.records = fixture, fixture["manifest"], fixture["records"]

    def test_an_old_manifest_is_valid_and_its_digest_and_hashes_are_unchanged(self):
        history.validate(self.manifest)
        self.assertEqual(digest(self.manifest), self.fixture["manifestDigest"])
        for item in self.records:
            self.assertEqual(content_hash(item["snapshot"]), self.fixture["hashes"][item["id"]])
        for entry in self.manifest["decisions"]:
            self.assertEqual(entry["hash"], self.fixture["hashes"][entry["id"]])
            self.assertNotIn("agent", entry)
            self.assertFalse(is_agent(entry))

    def test_old_decisions_are_person_decisions_at_every_level(self):
        rows = classify(self.manifest["decisions"], self.records)["entries"]
        self.assertEqual([row["state"] for row in rows], ["current"] * 3)
        for level in ("required", "agent", "optional"):
            selected = history.publication(self.manifest["decisions"], self.records, approval=level, target=1)
            self.assertEqual(selected["ids"][:2], ["choice=0", "choice=1"], level)
            self.assertNotIn("choice=2", selected["ids"])
            self.assertFalse(any("agent" in warning for warning in selected["warnings"]), level)

    def test_old_files_load_and_are_rewritten_byte_for_byte_by_a_new_decision(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old-question.yml"
            text = json.dumps(self.manifest, ensure_ascii=False, indent=2) + "\n"
            path.write_text(text, encoding="utf-8")
            value, token = history.load(path, "old-question")
            self.assertEqual(token, self.fixture["manifestDigest"])
            self.assertEqual(json.dumps(value, ensure_ascii=False, indent=2) + "\n", text)
            # A person adds another decision with the code of this version: the old entries stay as they were.
            again = history.decision(value, self.records, "choice=2", "approved", by="octocat", date="2026-12-16")
            history.write(path, again, base_hash=token)
            written = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(written["decisions"][:2], self.manifest["decisions"][:2])
            self.assertEqual(written["proposals"], self.manifest["proposals"])
            self.assertEqual(written["events"][:3], self.manifest["events"])

    def test_a_legacy_by_agent_login_without_an_agent_name_is_still_a_person(self):
        entries = copy.deepcopy(self.manifest["decisions"])
        entries[0]["by"] = "agent"
        validate_entries(entries)
        self.assertFalse(is_agent(entries[0]))

    def test_an_agent_cannot_overwrite_an_old_person_decision(self):
        with self.assertRaisesRegex(VariantError, "person's decision stands"):
            history.decision(self.manifest, self.records, "choice=0", "rejected", agent=AGENT, reason="x")


class ReviewBot(unittest.TestCase):
    """The bot of the pull request records a person's tick or rejection over an agent's decision."""

    def setUp(self):
        self.row = record("a", "2")
        self.value = proposed(self.row)
        self.args = dict(label="q", records=[self.row], retained=self.value["proposals"], sender="teacher", permission="write",
                         comment_author="bot", bot_login="bot", head_repository_id=1, base_repository_id=1)

    def test_a_ticked_variant_that_an_agent_approved_is_approved_again_by_the_person(self):
        value = by_agent(self.value, [self.row], "a")
        tick = "- [x] " + token("q", "a", self.row["hash"], 1)
        selected = plan(tick, **dict(self.args, decisions=value["decisions"]))["decisions"]
        self.assertEqual(selected, [{"id": "a", "hash": self.row["hash"], "status": "approved", "by": "teacher"}])
        entry = apply_decisions(value, [self.row], selected)["decisions"][0]
        self.assertEqual((entry["n"], entry["by"], is_agent(entry), "agent" in entry), (1, "teacher", False, False))
        again = plan(tick, **dict(self.args, decisions=[entry]))["decisions"]
        self.assertEqual(again, [])

    def test_a_rejection_with_the_agents_own_reason_is_still_recorded_for_the_person(self):
        value = by_agent(self.value, [self.row], "a", "rejected", reason="a = b")
        selected = plan('/variants reject id:"a" "a = b"', **dict(self.args, decisions=value["decisions"]))["decisions"]
        self.assertEqual([(s["status"], s["by"]) for s in selected], [("rejected", "teacher")])
        entry = apply_decisions(value, [self.row], selected)["decisions"][0]
        self.assertFalse(is_agent(entry))
        person_rejected = apply_decisions(self.value, [self.row], selected)["decisions"]
        self.assertEqual(plan('/variants reject id:"a" "a = b"', **dict(self.args, decisions=person_rejected))["decisions"], [])


class Checklist(unittest.TestCase):
    """The pull request checklist gives a person a tick for what an agent decided."""

    def setUp(self):
        self.items = [record("a", "2"), record("b", "3"), record("c", "4")]
        value = proposed(*self.items)
        value = by_agent(value, self.items, "a", reason="fits")
        value = by_agent(value, self.items, "b", "rejected", reason="a = b")
        self.value = person(value, self.items, "c")
        self.cards = {item["id"]: "https://preview.test/" + item["id"] for item in self.items}
        self.args = dict(label="q", records=self.items, decisions=self.value["decisions"], cards=self.cards)

    def test_agent_decisions_have_a_tick_and_a_person_decision_does_not(self):
        body = checklist.render(**self.args)["body"]
        self.assertEqual(body.count("- [ ] "), 2, body)
        self.assertIn("2 need a decision · 1 recorded", body)
        self.assertIn("decided by an agent", body)
        self.assertIn("approved by agent Claude Opus", body)
        self.assertIn("rejected by agent Claude Opus", body)
        self.assertNotIn(token("q", "c", self.items[2]["hash"], 3), body)
        self.assertIn(token("q", "a", self.items[0]["hash"], 1), body)

    def test_the_bulk_row_leaves_agent_decisions_out(self):
        body = checklist.render(**self.args)["body"]
        self.assertNotIn("Approve all passing", body)
        new = record("d", "9")
        again = checklist.render(**dict(self.args, records=self.items + [new], cards=dict(self.cards, d="https://preview.test/d")))["body"]
        row = next(line for line in again.splitlines() if "Approve all passing" in line)
        from ctm_variants.bot import _decode
        identity = _decode(re.search(r"ctm-variant:([A-Za-z0-9_-]+)", row)[1])
        self.assertEqual([i["id"] for i in identity["all"]], ["d"])

    def test_a_tick_confirms_an_agent_approval_or_overrides_an_agent_rejection(self):
        body = checklist.render(**self.args)["body"].replace("- [ ] ", "- [x] ")
        args = dict(label="q", records=self.items, decisions=self.value["decisions"], retained=self.value["proposals"], sender="teacher",
                    permission="write", comment_author="bot", bot_login="bot", head_repository_id=1, base_repository_id=1)
        selected = plan(body, **args)["decisions"]
        self.assertEqual({s["id"]: s["status"] for s in selected}, {"a": "approved", "b": "approved"})
        after = apply_decisions(self.value, self.items, selected)
        self.assertEqual([is_agent(e) for e in after["decisions"]], [False, False, False])
        self.assertEqual(history.publication(after["decisions"], self.items, approval="required", target=1)["ids"], ["a", "b", "c"])

    def test_a_changed_variant_that_only_an_agent_approved_is_marked_and_kept_out_of_the_bulk_tick(self):
        new = candidate("a", snapshot(["2 reworded"], {"answer": "2"}, {"mode": "equivalent"}, {"a": "2"}), note="n",
                        data=self.items[0]["data"], tests={"passed": True})
        value = history.append_proposals(self.value, [{"record": new, "tape": []}])
        records = [new, *self.items[1:]]
        args = dict(label="q", records=records, decisions=value["decisions"], cards={**self.cards, "a": "https://preview.test/a"})
        body = checklist.render(**args)["body"]
        line = next(row for row in body.splitlines() if "Variant 1" in row)
        self.assertIn("approved earlier by agent Claude Opus", line)
        self.assertIn("stale", line)
        self.assertNotIn("decided by an agent · ", line)
        self.assertNotIn("Approve all passing", body)
        # Only the bulk tick: it records nothing for the stale agent approval. The row's own tick approves it as a person.
        plan_args = dict(label="q", records=records, decisions=value["decisions"], retained=value["proposals"], sender="teacher",
                         permission="write", comment_author="bot", bot_login="bot", head_repository_id=1, base_repository_id=1)
        self.assertEqual(plan(body.replace("- [ ] ", "- [x] ").replace("- [x] Variant 1", "- [ ] Variant 1"), **plan_args)["decisions"][0]["id"], "b")
        ticked = plan(body.replace("- [ ] Variant 1", "- [x] Variant 1"), **plan_args)["decisions"]
        self.assertIn("a", [d["id"] for d in ticked])
        extra = record("d", "9")
        with_bulk = checklist.render(**dict(args, records=records + [extra], cards={**args["cards"], "d": "https://preview.test/d"}))["body"]
        bulk_row = next(row for row in with_bulk.splitlines() if "Approve all passing" in row)
        selected = plan(bulk_row.replace("- [ ] ", "- [x] "), **dict(plan_args, records=records + [extra]))["decisions"]
        self.assertEqual([d["id"] for d in selected], ["d"])

    def test_the_guard_refuses_a_plain_decide_request_in_an_agent_session(self):
        payload = {"version": 1, "action": "decide-many"}
        for name in ("CLAUDECODE", "AI_AGENT"):
            with self.assertRaises(VariantError) as caught:
                agent.refuse_person_request(payload, {name: "1"})
            message = str(caught.exception)
            self.assertIn("--agent NAME", message)
            self.assertIn("own terminal or on the review page", message)
            for hint in ("CLAUDECODE", "AI_AGENT", "unset", "without"):
                self.assertNotIn(hint, message)
        agent.refuse_person_request(payload, {})
        agent.refuse_person_request({"version": 1, "action": "resolve"}, {"CLAUDECODE": "1"})

    def test_ticks_survive_a_refresh(self):
        first = checklist.render(**self.args)["body"].replace("- [ ] ", "- [x] ", 1)
        second = checklist.render(**dict(self.args, previous_body=first, comment_author="bot", bot_login="bot"))
        self.assertEqual([i["id"] for i in second["preserved"]], ["a"])


class StrictCheck(unittest.TestCase):
    def test_the_check_follows_the_level_of_the_trusted_configuration(self):
        items = [record("a", "2")]
        value = by_agent(proposed(*items), items, "a")
        report = {"questions": [{"label": "q", "manifest": value, "records": items}]}
        with self.assertRaisesRegex(VariantError, "only an agent"):
            producer.check(report)
        with self.assertRaisesRegex(VariantError, "needs at least one"):
            producer.check(report, approval="required")
        self.assertEqual(producer.check(report, approval="agent")[0].split(": ", 1)[0], "q")
        person_value = person(proposed(*items), items, "a")
        self.assertEqual(producer.check({"questions": [{"label": "q", "manifest": person_value, "records": items}]}),
                         ["q: 1 current approved variant; target 25"])

    def run_check(self, config, manifest):
        """producer.main in --check mode with GitHub and git stubbed, against a trusted configuration."""
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from unittest import mock
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("project", "trusted", "out"):
                (root / name).mkdir()
            items = [record("a", "2")]
            (root / "out" / "variants-records.json").write_text(json.dumps(
                {"questions": [{"label": "q", "manifest": manifest(items), "records": items}]}), encoding="utf-8")
            if config is not None:
                (root / "trusted" / "config.json").write_text(json.dumps(config), encoding="utf-8")
            (root / "event.json").write_text("{}", encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(root / "event.json"), "GITHUB_STEP_SUMMARY": str(root / "summary.md")}
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.dict(os.environ, env), mock.patch.object(producer, "__file__", str(root / "trusted" / "producer.py")), \
                    mock.patch.object(producer, "GitHubTransport", lambda token: None), \
                    mock.patch.object(producer, "verify_context", lambda *args, **kwargs: {}), \
                    mock.patch.object(producer.subprocess, "check_output", lambda *args, **kwargs: "a" * 40), \
                    redirect_stdout(out), redirect_stderr(err):
                code = producer.main(["--project", str(root / "project"), "--trusted", str(root / "trusted"),
                                      "--output", str(root / "out"), "--config", "config.json", "--check"])
            return code, out.getvalue(), err.getvalue()

    def test_main_check_reads_the_approval_level_of_the_trusted_configuration_only(self):
        agent_only = lambda items: by_agent(proposed(*items), items, "a")
        code, out, err = self.run_check(None, agent_only)
        self.assertEqual(code, 1, err)
        self.assertIn("only an agent", err)
        self.assertEqual(self.run_check({"version": 1}, agent_only)[0], 1)
        code, out, err = self.run_check({"version": 1, "approval": "agent"}, agent_only)
        self.assertEqual(code, 0, err)
        self.assertFalse(any("agent" in warning for warning in json.loads(out)["warnings"]), out)
        self.assertTrue(any("approved by an agent only" in note for note in json.loads(out)["notes"]), out)
        for bad in ({"approval": "optional"}, {"approval": None}):
            code, out, err = self.run_check(bad, agent_only)
            self.assertEqual((code, "approval must be required or agent" in err), (1, True), bad)
        code, out, err = self.run_check([], agent_only)
        self.assertEqual(code, 1)
        self.assertIn("approval must be required or agent", err)

    def test_the_configured_level_is_required_or_agent_and_defaults_to_required(self):
        self.assertEqual(producer.approval_level({}), "required")
        self.assertEqual(producer.approval_level({"approval": "agent"}), "agent")
        for bad in ("optional", "", None, 3):
            with self.assertRaises(VariantError):
                producer.approval_level({"approval": bad})


class Page(unittest.TestCase):
    def setUp(self):
        self.items = [record("a", "2"), record("b", "3", passed=False), record("c", "4")]
        self.value = by_agent(proposed(*self.items), self.items, "a", reason="fits & <nice>")
        self.value = person(self.value, self.items, "c")

    def response(self, value=None):
        return {"manifest": value or self.value, "baseHash": "lease", "records": self.items}

    def test_the_review_page_marks_agent_decisions_with_name_reason_and_override(self):
        page = document(self.response())
        self.assertIn('data-by="agent"', page)
        self.assertIn("Decided by agent: approved", page)
        self.assertIn("<b>" + AGENT + "</b>", page)
        self.assertIn("Reason: <i>fits &amp; &lt;nice&gt;</i>", page)
        self.assertIn("A person can override this", page)
        self.assertIn("1 decided by an agent (a person can override)", page)
        self.assertIn('id="agents"', page)
        self.assertEqual(page.count('data-by="person"'), 2)
        self.assertEqual(page.count('class="agent-decision"'), 1)
        self.assertNotIn("fits & <nice>", page)

    def test_items_say_who_decided_earlier_for_every_state_and_the_default_view_follows_the_level(self):
        page = document(self.response())
        data = json.loads(re.search(r"const base=(\{.*?\});\nlet pending", page, re.S)[1])
        self.assertEqual([(i["id"], i["previousBy"], i["decidedBy"]) for i in data["items"]],
                         [("a", "agent", "agent"), ("b", None, None), ("c", "person", None)])
        self.assertIn("item.previousBy!=='agent'", page)
        self.assertEqual(re.findall(r'data-needs="(\w+)" data-by="(\w+)"', page), [("true", "agent"), ("true", "person"), ("false", "person")])
        level = document(dict(self.response()), approval="agent")
        self.assertEqual(re.findall(r'data-needs="(\w+)" data-by="(\w+)"', level)[0], ("false", "agent"))

    def test_stale_agent_decisions_are_marked_by_agent_and_get_the_filter(self):
        changed = [record("a", "9")] + self.items[1:]
        page = document({"manifest": history.append_proposals(self.value, [{"record": changed[0], "tape": []}]), "baseHash": "lease", "records": changed})
        self.assertEqual(page.count('data-by="agent"'), 1)
        self.assertIn('id="agents"', page)
        self.assertIn('"previousBy": "agent"', page)

    def test_a_page_without_agent_decisions_is_not_changed(self):
        page = document(self.response(person(proposed(*self.items), self.items, "a")))
        self.assertNotIn('class="agent-decision"', page)
        self.assertNotIn('id="agents"', page)
        self.assertNotIn("decided by an agent", page)

    def test_a_stale_agent_decision_is_marked_as_earlier(self):
        changed = [record("a", "9")] + self.items[1:]
        page = document({"manifest": history.append_proposals(self.value, [{"record": changed[0], "tape": []}]),
                         "baseHash": "lease", "records": changed})
        self.assertIn("Earlier decision of agent (stale", page)
        self.assertNotIn("1 decided by an agent", page)

    def test_the_page_download_overrides_an_agent_as_a_person(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "q.yml"
            token = history.write(path, self.value, base_hash=None)
            payload = {"version": 1, "action": "decide-many", "projectRoot": folder, "manifest": "q.yml", "label": "q",
                       "records": self.items, "baseHash": token,
                       "decisions": [{"id": "a", "hash": self.items[0]["hash"], "status": "rejected", "reason": "I disagree"}]}
            decisions = request(payload)["manifest"]["decisions"]
            first = decisions[0]
            self.assertEqual((first["status"], first.get("by"), "agent" in first, is_agent(first)), ("rejected", "", False, False))


class Export(unittest.TestCase):
    def setUp(self):
        self.items = [record("a", "2"), record("b", "3", passed=False), record("c", "4")]
        self.value = by_agent(proposed(*self.items), self.items, "a")
        self.value = person(self.value, self.items, "c", "rejected", reason="too easy")
        self.response = {"manifest": self.value, "baseHash": "lease", "records": self.items}

    def test_the_export_has_what_the_review_page_shows(self):
        page = document(self.response)
        exported = agent.export_proposals(self.response)
        text = re.sub(r"\s+", " ", page)
        self.assertEqual([p["id"] for p in exported["proposals"]], [item["id"] for item in self.items])
        for proposal, item in zip(exported["proposals"], self.items):
            self.assertEqual(proposal["variables"], item["snapshot"]["variables"])
            shown = re.sub(r"\s+", " ", json.dumps(proposal["variables"], ensure_ascii=False, indent=2)).replace('"', "&quot;")
            self.assertIn(shown, text)
            self.assertIn(item["data"]["options"]["question"], page)
            self.assertEqual(proposal["studentView"], item["data"]["options"]["question"])
            self.assertIn(item["data"]["options"]["solution"], page)
            self.assertEqual(proposal["workedSolution"], item["data"]["options"]["solution"])
            self.assertEqual(proposal["modelAnswer"], [{"field": "answer", "input": item["snapshot"]["teacher"][0][1]}])
            self.assertIn("<code>" + item["snapshot"]["teacher"][0][1] + "</code>", page)
            self.assertEqual(proposal["tests"], item["tests"])
            self.assertEqual(proposal["testsPassed"], item["tests"]["passed"])
            self.assertIn("Tests pass" if proposal["testsPassed"] else "Tests failed", page)
            self.assertEqual(proposal["note"], item["note"])
            self.assertEqual(proposal["feedback"], {"translations": item["data"]["options"]["translations"]})
        self.assertEqual([(p["state"], p["status"]) for p in exported["proposals"]],
                         [("current", "approved"), ("new", "undecided"), ("current", "rejected")])
        self.assertEqual(exported["proposals"][0]["decision"], {"status": "approved", "by": "agent", "agent": AGENT,
                                                                 "reason": "fits the template", "date": "2026-12-16"})
        self.assertEqual(exported["proposals"][2]["decision"]["person"], "ac")
        self.assertEqual(exported["baseHash"], "lease")
        self.assertEqual(exported["counts"]["needDecision"], 1)
        self.assertIsNone(exported["rejectionHint"])
        self.assertIn("a = b", " ".join(exported["judge"]))
        self.assertEqual(json.loads(agent.dump(exported)), exported)

    def test_the_export_carries_the_authoring_hint_the_page_shows(self):
        many = [record(str(n), str(n)) for n in range(10, 17)]
        value = proposed(*many)
        for item in many[:6]:
            value = by_agent(value, many, item["id"], "rejected", reason="the answer equals a typical mistake")
        value = by_agent(value, many, many[6]["id"])
        response = {"manifest": value, "baseHash": "lease", "records": many}
        hint = agent.export_proposals(response)["rejectionHint"]
        self.assertEqual((hint["rejected"], hint["decided"], hint["reasons"]), (6, 7, ["the answer equals a typical mistake"]))
        self.assertIn("Rejection reasons", document(response))

    def test_the_export_says_what_an_agent_may_decide(self):
        exported = {p["id"]: p for p in agent.export_proposals(self.response)["proposals"]}
        self.assertTrue(exported["a"]["canDecide"])
        self.assertTrue(exported["a"]["canApprove"])
        self.assertFalse(exported["b"]["canApprove"])
        self.assertFalse(exported["c"]["canDecide"])
        self.assertIn("person's decision on this variant stands", exported["c"]["lockedBy"])
        newer = [self.items[0], self.items[1], record("c", "8")]
        value = history.append_proposals(self.value, [{"record": newer[2], "tape": []}])
        again = {p["id"]: p for p in agent.export_proposals({"manifest": value, "baseHash": "lease", "records": newer})["proposals"]}
        self.assertFalse(again["c"]["canDecide"])
        self.assertIn("a person rejected this variant", again["c"]["lockedBy"])

    def test_a_changed_variant_lists_what_changed(self):
        changed = [record("a", "9")] + self.items[1:]
        value = history.append_proposals(self.value, [{"record": changed[0], "tape": []}])
        exported = agent.export_proposals({"manifest": value, "baseHash": "lease", "records": changed})["proposals"][0]
        self.assertEqual((exported["state"], exported["status"], exported["answersUnchanged"]), ("changed", "undecided", False))
        self.assertIn({"category": "teacher", "name": "answer", "was": "2", "now": "9", "changed": True}, exported["changes"])
        self.assertEqual(exported["decision"]["by"], "agent")

    def test_the_export_lists_gone_approvals_as_not_decidable(self):
        response = {"manifest": self.value, "baseHash": "lease", "records": self.items[1:]}
        gone = agent.export_proposals(response)["gone"]
        self.assertEqual([(g["id"], g["decision"]["by"]) for g in gone], [("a", "agent")])


class DecisionFile(unittest.TestCase):
    def setUp(self):
        self.items = [record("a", "2"), record("b", "3", passed=False), record("c", "4")]
        self.value = person(proposed(*self.items), self.items, "c")
        self.response = {"manifest": self.value, "baseHash": "lease", "records": self.items}

    def document(self, *decisions, base="lease"):
        return {"version": 1, "baseHash": base, "decisions": [
            {"id": item["id"], "hash": item["hash"], "status": status, "reason": reason} for item, status, reason in decisions]}

    def problems(self, document):
        with self.assertRaises(VariantError) as caught:
            agent.decision_selections(self.response, document, AGENT)
        return str(caught.exception)

    def test_valid_decisions_become_agent_selections(self):
        base, selections = agent.decision_selections(self.response, self.document((self.items[0], "approved", " fits ")), AGENT, date="2026-12-16")
        self.assertEqual(base, "lease")
        self.assertEqual(selections, [{"id": "a", "hash": self.items[0]["hash"], "status": "approved", "reason": "fits",
                                       "agent": AGENT, "date": "2026-12-16"}])
        _, rejection = agent.decision_selections(self.response, self.document((self.items[1], "rejected", "a = b")), AGENT)
        self.assertEqual(rejection[0]["status"], "rejected")

    def test_every_decision_needs_a_reason(self):
        for reason in ("", "  ", None, 3):
            self.assertIn("a reason is required", self.problems(self.document((self.items[0], "approved", reason))))
            self.assertIn("a reason is required", self.problems(self.document((self.items[0], "rejected", reason))))
        item = {"id": "a", "hash": self.items[0]["hash"], "status": "approved"}
        self.assertIn("exactly id, hash, status and reason", self.problems({"version": 1, "baseHash": "lease", "decisions": [item]}))

    def test_the_agent_must_be_named(self):
        for name in ("", "  ", None, "two\nlines"):
            with self.assertRaises(VariantError):
                agent.decision_selections(self.response, self.document((self.items[0], "approved", "ok")), name)

    def test_a_failing_variant_cannot_be_approved_but_can_be_rejected(self):
        self.assertIn("tests did not pass", self.problems(self.document((self.items[1], "approved", "looks fine"))))

    def test_a_person_decided_variant_is_refused(self):
        self.assertIn("person's decision stands", self.problems(self.document((self.items[2], "rejected", "no"))))

    def test_stale_unknown_duplicate_and_malformed_input_is_refused_together(self):
        stale = dict(self.document((self.items[0], "approved", "ok"))["decisions"][0], hash="0" * 16)
        unknown = dict(stale, id="zzz")
        message = self.problems({"version": 1, "baseHash": "lease", "decisions": [
            stale, unknown, self.document((self.items[0], "approved", "ok"))["decisions"][0],
            self.document((self.items[0], "rejected", "twice"))["decisions"][0],
            self.document((self.items[0], "maybe", "x"))["decisions"][0]]})
        for part in ("hash differs", "not a current proposal", "decided twice"):
            self.assertIn(part, message)
        self.assertIn("agent decisions not recorded", message)

    def test_the_file_needs_a_base_hash_and_the_right_shape(self):
        document = self.document((self.items[0], "approved", "ok"))
        del document["baseHash"]
        self.assertIn("baseHash", self.problems(document))
        self.assertIn("nonempty decisions", self.problems({"version": 1, "baseHash": "lease", "decisions": []}))
        self.assertIn("decisions file must be", self.problems({"version": 2, "decisions": []}))
        self.assertIn("decisions file must be", self.problems({"version": 1, "baseHash": "x", "decisions": [], "extra": 1}))
        _, selections = agent.decision_selections(self.response, [self.document((self.items[0], "approved", "ok"))["decisions"][0]] and
                                                  {"version": 1, "baseHash": None, "decisions": self.document((self.items[0], "approved", "ok"))["decisions"]}, AGENT)
        self.assertEqual(len(selections), 1)

    def test_approve_again_selects_changed_variants_with_unchanged_answers_and_passing_tests(self):
        old = [record("a", "2"), record("b", "3"), record("c", "4"), record("d", "5")]
        value = proposed(*old)
        for locator in "abcd":
            value = person(value, old, locator)
        # a: the solution text changed, answers unchanged. b: answers changed. c: unchanged answers but tests fail. d: unchanged.
        def edited(item, **kwargs):
            data = copy.deepcopy(item["data"])
            tests = {"passed": kwargs.get("passed", True)}
            new = candidate(item["id"], snapshot(["changed " + item["snapshot"]["math"][0]], dict(item["snapshot"]["teacher"]),
                                                 {"mode": "equivalent"}, item["snapshot"]["variables"]), note=item["note"], data=data, tests=tests)
            return new
        a = edited(old[0])
        b = candidate("b", snapshot(["3"], {"answer": "99"}, {"mode": "equivalent"}, {"a": "3"}), note="n", tests={"passed": True})
        c = edited(old[2], passed=False)
        current = [a, b, c, old[3]]
        value = history.append_proposals(value, [{"record": r, "tape": []} for r in (a, b, c)])
        response = {"manifest": value, "baseHash": "lease", "records": current}
        base, selections = agent.approve_again_selections(response, AGENT, date="2026-12-16")
        self.assertEqual((base, [s["id"] for s in selections]), ("lease", ["a"]))
        self.assertEqual((selections[0]["agent"], selections[0]["status"]), (AGENT, "approved"))
        self.assertIn("Approved again by the bulk action", selections[0]["reason"])
        with self.assertRaisesRegex(VariantError, "no changed variant"):
            agent.approve_again_selections({"manifest": value, "baseHash": "lease", "records": [old[3]]}, AGENT)


class CommandLine(unittest.TestCase):
    """The commands an agent runs, end to end, against a manifest file."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="agent approval ")
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)
        self.items = [record("a", "2"), record("b", "3", passed=False), record("c", "4"), record("d", "5")]
        value = person(proposed(*self.items), self.items, "d", "rejected", reason="a = b")
        self.path = self.folder / "_variants" / "q.yml"
        self.token = history.write(self.path, value, base_hash=None)
        self.payload = {"version": 1, "action": "resolve", "projectRoot": str(self.folder), "manifest": "_variants/q.yml",
                        "label": "q", "records": self.items}
        self.request = self.folder / "request.json"
        self.request.write_text(json.dumps(self.payload), encoding="utf-8")

    def run_cli(self, *arguments, expect=0):
        completed = subprocess.run([sys.executable, CLI, str(self.request), *map(str, arguments)], text=True, encoding="utf-8",
                                   capture_output=True, cwd=str(self.folder), env=dict(os.environ, PYTHONPATH=str(self.folder)), timeout=30)
        self.assertEqual(completed.returncode, expect, completed.stderr)
        return completed

    def manifest(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_export_then_decide_round_trip(self):
        exported = self.folder / "proposals.json"
        summary = json.loads(self.run_cli("--agent-export", exported).stdout)
        self.assertEqual((summary["exported"], summary["baseHash"]), (4, self.token))
        proposals = json.loads(exported.read_text(encoding="utf-8"))
        self.assertEqual(proposals["kind"], agent.EXPORT_KIND)
        verdicts = {"a": ("approved", "fits the template: small numbers, same size"), "b": ("rejected", "the checks would not accept the model answer"),
                    "c": ("approved", "ok")}
        decisions = {"version": 1, "baseHash": proposals["baseHash"], "decisions": [
            {"id": p["id"], "hash": p["hash"], "status": verdicts[p["id"]][0], "reason": verdicts[p["id"]][1]}
            for p in proposals["proposals"] if p["canDecide"] and p["id"] in verdicts]}
        self.assertEqual(len(decisions["decisions"]), 3)
        (self.folder / "decisions.json").write_text(json.dumps(decisions), encoding="utf-8")
        before = self.manifest()
        done = json.loads(self.run_cli("--agent", AGENT, "--decisions", self.folder / "decisions.json").stdout)
        self.assertEqual((done["saved"], done["approved"], done["rejected"], done["stillUndecided"]), (True, ["a", "c"], ["b"], []))
        after = self.manifest()
        entries = {e["id"]: e for e in after["decisions"]}
        self.assertEqual({k: (e["status"], e["by"], e.get("agent")) for k, e in entries.items()},
                         {"a": ("approved", "agent", AGENT), "b": ("rejected", "agent", AGENT), "c": ("approved", "agent", AGENT),
                          "d": ("rejected", "ac", None)})
        self.assertEqual(entries["a"]["reason"], verdicts["a"][1])
        self.assertEqual(entries["d"], before["decisions"][0])
        self.assertEqual(len(after["events"]), len(before["events"]) + 3)
        history.validate(after)
        # The next export shows the agent's decisions, marked.
        again = json.loads(self.run_cli("--agent-export", "-").stdout)
        self.assertEqual([p["decision"]["by"] for p in again["proposals"]], ["agent", "agent", "agent", "person"])
        self.assertEqual(again["counts"]["needDecision"], 0)
        # Publication at each level.
        current = after["decisions"]
        self.assertEqual(history.publication(current, self.items, approval="agent")["ids"], ["a", "c"])
        with self.assertRaises(VariantError):
            history.publication(current, self.items, approval="required")

    def test_a_decision_made_meanwhile_blocks_the_agent_write(self):
        exported = json.loads(self.run_cli("--agent-export", "-").stdout)
        value = person(history.load(self.path, "q")[0], self.items, "a")
        history.write(self.path, value, base_hash=self.token)
        document = {"version": 1, "baseHash": exported["baseHash"], "decisions": [
            {"id": "a", "hash": self.items[0]["hash"], "status": "rejected", "reason": "x"}]}
        (self.folder / "decisions.json").write_text(json.dumps(document), encoding="utf-8")
        failed = self.run_cli("--agent", AGENT, "--decisions", self.folder / "decisions.json", expect=1)
        self.assertIn("variant authoring failed", failed.stderr)
        entry = next(e for e in self.manifest()["decisions"] if e["id"] == "a")
        self.assertEqual((entry["by"], entry["status"]), ("ac", "approved"))

    def test_nothing_is_written_when_a_decision_is_refused(self):
        before = self.path.read_bytes()
        (self.folder / "decisions.json").write_text(json.dumps({"version": 1, "baseHash": self.token, "decisions": [
            {"id": "a", "hash": self.items[0]["hash"], "status": "approved", "reason": "fine"},
            {"id": "c", "hash": self.items[2]["hash"], "status": "approved", "reason": ""}]}), encoding="utf-8")
        failed = self.run_cli("--agent", AGENT, "--decisions", self.folder / "decisions.json", expect=1)
        self.assertIn("a reason is required", failed.stderr)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()), ["q.yml"])

    def test_approve_again_in_agent_mode_is_recorded_as_the_agent(self):
        value = history.load(self.path, "q")[0]
        value = person(value, self.items, "a")
        token = history.write(self.path, value, base_hash=self.token)
        new = record("a", "2", solution="rewritten solution")
        new = candidate("a", snapshot(["2 again"], {"answer": "2"}, {"mode": "equivalent"}, {"a": "2"}), note="n",
                        data=new["data"], tests={"passed": True})
        value = history.append_proposals(history.load(self.path, "q")[0], [{"record": new, "tape": []}])
        history.write(self.path, value, base_hash=token)
        self.payload["records"] = [new] + self.items[1:]
        self.request.write_text(json.dumps(self.payload), encoding="utf-8")
        done = json.loads(self.run_cli("--agent", AGENT, "--approve-again", "--reason", "only the wording changed").stdout)
        self.assertEqual(done["approved"], ["a"])
        entry = next(e for e in self.manifest()["decisions"] if e["id"] == "a")
        self.assertEqual((entry["n"], entry["by"], entry["agent"], entry["reason"]), (2, "agent", AGENT, "only the wording changed"))
        self.run_cli("--agent", AGENT, "--approve-again", expect=1)

    def test_the_export_carries_the_template_the_grading_and_the_text_of_the_variant(self):
        self.payload.update(source="#| question: Compute\n", sourceFile="page.qmd")
        self.request.write_text(json.dumps(self.payload), encoding="utf-8")
        exported = json.loads(self.run_cli("--agent-export", "-").stdout)
        self.assertEqual(exported["template"], {"sourceFile": "page.qmd", "source": "#| question: Compute\n"})
        first = exported["proposals"][0]
        self.assertEqual((first["math"], first["grading"]), (self.items[0]["snapshot"]["math"], {"mode": "equivalent"}))
        self.assertIn("contextText", first)
        self.assertIn("never tick the pull request checklist", exported["howToDecide"])
        self.assertIn("Record decisions only this way", exported["howToDecide"])

    def test_a_stack_record_exports_its_question_and_feedback_text(self):
        stack = candidate("seed=1", snapshot(["3"], {"ans": "3"}, {"component": "ctm-stack", "prts": [{"name": "prt1", "nodes": []}]}, {"a": "3"}),
                          data={"backend": "maxima", "plan": {"seed": 1, "question_html": "<p>Expand</p>", "generalfeedback_html": "<p>Worked</p>",
                                                              "specificfeedback_html": "<p>Fb</p>", "questionnote_html": "n"}}, tests={"passed": True})
        exported = agent.export_proposals({"manifest": proposed(stack), "baseHash": None, "records": [stack]})["proposals"][0]
        self.assertEqual(exported["stack"]["questionHtml"], "<p>Expand</p>")
        self.assertEqual(exported["stack"]["generalFeedbackHtml"], "<p>Worked</p>")
        self.assertEqual(exported["grading"]["prts"], [{"name": "prt1", "nodes": []}])

    def test_an_agent_key_inside_the_decisions_file_is_refused(self):
        (self.folder / "decisions.json").write_text(json.dumps({"version": 1, "baseHash": self.token, "agent": "me", "decisions": [
            {"id": "a", "hash": self.items[0]["hash"], "status": "approved", "reason": "ok"}]}), encoding="utf-8")
        failed = self.run_cli("--agent", AGENT, "--decisions", self.folder / "decisions.json", expect=1)
        self.assertIn("name the agent with --agent", failed.stderr)

    def test_a_stale_lease_says_to_export_again(self):
        stale = history.load(self.path, "q")[0]
        history.write(self.path, person(stale, self.items, "a"), base_hash=self.token)
        (self.folder / "decisions.json").write_text(json.dumps({"version": 1, "baseHash": self.token, "decisions": [
            {"id": "c", "hash": self.items[2]["hash"], "status": "approved", "reason": "ok"}]}), encoding="utf-8")
        failed = self.run_cli("--agent", AGENT, "--decisions", self.folder / "decisions.json", expect=1)
        self.assertIn("export again", failed.stderr)

    def test_a_plain_decide_request_is_refused_in_an_agent_session_but_not_otherwise(self):
        self.payload.update(action="decide-many", baseHash=self.token,
                            decisions=[{"id": "a", "hash": self.items[0]["hash"], "status": "approved"}])
        self.request.write_text(json.dumps(self.payload), encoding="utf-8")
        for name in ("CLAUDECODE", "AI_AGENT"):
            env = dict(os.environ, PYTHONPATH=str(self.folder), **{name: "1"})
            refused = subprocess.run([sys.executable, CLI, str(self.request)], text=True, capture_output=True, env=env, timeout=30)
            self.assertEqual(refused.returncode, 1)
            self.assertIn("--agent", refused.stderr)
        self.assertEqual([e["id"] for e in self.manifest()["decisions"]], ["d"])
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "AI_AGENT")}
        done = subprocess.run([sys.executable, CLI, str(self.request)], text=True, capture_output=True, env=env, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("a", [e["id"] for e in self.manifest()["decisions"]])

    def test_argument_errors_are_clear(self):
        for arguments in (("--decisions", "x.json"), ("--agent", AGENT), ("--agent-export", "p.json", "--approve-again"),
                          ("--agent", AGENT, "--decisions", "x.json", "--approve-again"), ("--reason", "x")):
            failed = subprocess.run([sys.executable, CLI, str(self.request), *arguments], text=True, capture_output=True, timeout=30)
            self.assertEqual(failed.returncode, 2, arguments)

    def test_help_tells_an_agent_what_to_run(self):
        completed = subprocess.run([sys.executable, CLI, "--help"], text=True, capture_output=True, timeout=30)
        for part in ("--agent-export", "--agent NAME", "--decisions", "--approve-again", "baseHash", "never edit the approval files",
                     "a person's decision on the same variant always wins", "reason"):
            self.assertIn(part, completed.stdout)

    def test_the_agent_path_refuses_a_decision_request_and_leaves_the_html_working(self):
        self.payload["action"] = "decide-many"
        self.request.write_text(json.dumps(self.payload), encoding="utf-8")
        self.assertIn("starts from a resolve request", self.run_cli("--agent-export", "-", expect=1).stderr)
        self.payload["action"] = "resolve"
        self.request.write_text(json.dumps(self.payload), encoding="utf-8")
        html = self.folder / "review.html"
        self.run_cli("--agent-export", self.folder / "p.json", "--html", html)
        self.assertIn("<title>Variant review</title>", html.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
