"""Tests for the session verdict loop_status.py gives a loop in long-session mode (long-session/session-stops).

- C1: for a loop with `mode: long-session`, the status document's `session` is `stop`, with one reason per cause, when
  an unanswered question blocks one of its concerns that is not done, or when the latest verdict on a claim
  contradicts one of the loop's shared decisions; otherwise it is `continue` (long-session/D5, D14). WorldsTest
  derives a fixture world for each case (tests/fixtures/session_stops/): an open question, a contradiction of a shared
  decision, contradictions local to one concern (which stop nothing), and none. A review item never affects it (D20),
  and a loop without the mode gets no `session`.
- C2: `parked` lists each concern whose next step crosses a LOOP.md §2 gate, with the gate's key and holder, and
  parking never stops the session (D5). The `spending` world has a concern whose effect crosses `spending` beside two
  ready concerns; ParkedTest covers the queue's gated items (a ship, a proof waiting on a gate).

Every document validates against status.schema.json, and `loop_status.py derive --json` prints the same verdict.

Nothing here touches a network: the worlds are supplied facts, whose git questions an independent commit graph
answers (test_loop_status.Mini).

Run from the repository root: python3 -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_loop_status import SCRIPT, Mini, check_document, concern, loop_of, ls  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures", "session_stops")
WORLDS = ("none", "question", "shared-decision", "local-contradiction", "spending")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def world(name, mode=True):
    """A Mini holding one fixture world: the shared LOOP.md, the world's loop documents, a main with one commit, and
    each long-session loop's branch at main. Nothing is built, so a concern's state comes from its documents."""
    m = Mini()
    m.files = {"LOOP.md": read(os.path.join(FIXTURES, "LOOP.md"))}
    root = os.path.join(FIXTURES, name)
    for folder, _, files in os.walk(os.path.join(root, "docs")):
        for f in files:
            path = os.path.join(folder, f)
            text = read(path)
            if not mode:
                text = text.replace("mode: long-session\n", "")
            m.files[os.path.relpath(path, root).replace(os.sep, "/")] = text
    for path, text in m.files.items():
        if path.endswith("/README.md") and "mode: long-session" in text:
            m.branches["loop/%s" % path.split("/")[2]] = m.main
    return m


def expected(name):
    out = json.loads(read(os.path.join(FIXTURES, name, "expected.json")))
    out.pop("comment")
    return out


def sessions(doc):
    return {l["id"]: l.get("session") for l in doc["loops"]}


class WorldsTest(unittest.TestCase):
    """C1 and C2 on each fixture world, checked against its expected.json, worked out by hand."""

    def derive(self, name, mode=True):
        return world(name, mode).derive(self)

    def test_each_world_gives_its_expected_verdict(self):
        for name in WORLDS:
            with self.subTest(world=name):
                doc = self.derive(name)
                want = expected(name)
                self.assertEqual({k: v for k, v in sessions(doc).items() if k in want}, want)

    # C1

    def test_nothing_open_or_contradicted_continues(self):
        doc = self.derive("none")
        self.assertEqual(concern(doc, "imports/parser")["state"], "ready")
        self.assertEqual(loop_of(doc, "imports")["session"], {"verdict": "continue", "reasons": [], "parked": []})

    def test_an_open_question_on_a_concern_not_done_stops_it(self):
        doc = self.derive("question")
        self.assertEqual(concern(doc, "imports/storage")["state"], "open")
        self.assertEqual(concern(doc, "imports/exports")["state"], "parked")
        session = loop_of(doc, "imports")["session"]
        self.assertEqual(session["verdict"], "stop")
        self.assertEqual(len(session["reasons"]), 2, "one reason per blocking question, not per concern")
        self.assertFalse(any("Q2" in r or "Q3" in r for r in session["reasons"]),
                         "a question that blocks nothing, or only a parked concern, stops nothing")

    def test_a_contradicted_shared_decision_stops_it(self):
        doc = self.derive("shared-decision")
        self.assertEqual(concern(doc, "imports/parser")["state"], "contradicted")
        session = loop_of(doc, "imports")["session"]
        self.assertEqual(session["verdict"], "stop")
        self.assertIn("imports/D2", session["reasons"][0])
        self.assertIn("imports/D1", session["reasons"][1], "a bare D1 the concern does not record is the loop's")
        self.assertFalse(any("C2" in r for r in session["reasons"]), "totals' C2 is local")

    def test_a_contradiction_local_to_one_concern_does_not_stop_it(self):
        doc = self.derive("local-contradiction")
        for ref in ("imports/parser", "imports/totals"):
            self.assertEqual(concern(doc, ref)["state"], "contradicted", ref)
        self.assertEqual(concern(doc, "imports/dedupe")["state"], "ready", "a later decision answered it")
        self.assertEqual(loop_of(doc, "imports")["session"]["verdict"], "continue")
        self.assertNotIn("session", loop_of(doc, "billing"), "billing has no mode")
        self.assertIn("imports/totals/C2", [i["id"] for i in doc["queue"] if i["kind"] == "contradiction"],
                      "the contradiction still goes to the owner as before")

    def test_a_loop_without_the_mode_gets_no_session(self):
        for name in WORLDS:
            with self.subTest(world=name):
                doc = self.derive(name, mode=False)
                self.assertEqual(set(sessions(doc).values()), {None})

    def test_a_review_item_never_affects_the_verdict(self):
        """D20: a concern PR based on the loop branch is a review item in the owner's queue, and the session neither
        stops nor parks for it."""
        m = world("none")
        branch = m.detached("parser-work", m.main, files=("src/parser/a.py",))
        m.branches["imports/parser"] = branch
        m.pr("imports/parser", 21, "OPEN", base="loop/imports", files=("src/parser/a.py",),
             body="Parses.\n\n## How it was proven before the merge\n\n- C1: HOLDS (rung 5, local, @%s): 3 sheets\n\n"
                  "Concern: imports/parser\n" % branch[:7])
        doc = m.derive(self)
        reviews = [i for i in doc["queue"] if i["kind"] == "review"]
        self.assertEqual([i["concerns"] for i in reviews], [["imports/parser"]])
        self.assertEqual(reviews[0]["gate"], "merge")
        self.assertEqual(loop_of(doc, "imports")["session"], {"verdict": "continue", "reasons": [], "parked": []})

    # C2

    def test_a_concern_whose_effect_crosses_spending_is_parked_beside_two_ready_ones(self):
        doc = self.derive("spending")
        self.assertEqual({c["id"]: c["state"] for c in loop_of(doc, "imports")["concerns"]},
                         {"parser": "ready", "storage": "ready", "workers": "ready"})
        session = loop_of(doc, "imports")["session"]
        self.assertEqual(session["verdict"], "continue", "parking never stops the session")
        self.assertEqual(session["parked"], [{"concern": "imports/workers", "gate": "spending", "holder": "bo"}])


class ParkedTest(unittest.TestCase):
    """C2 through the owner's queue: a concern whose next step is a gated queue item is parked at that item's gate,
    waiting on the item's holder."""

    def test_a_merged_concern_is_parked_at_each_gate_its_ship_crosses(self):
        m = world("spending")
        m.land("imports/workers", 30, files=("src/workers/a.py",))
        doc = m.derive(self)
        self.assertEqual(concern(doc, "imports/workers")["state"], "merged")
        ships = {i["gate"]: i["waits_on"] for i in doc["queue"] if i["kind"] == "ship"}
        self.assertEqual(ships, {"deploy": "ana", "spending": "bo", "release": "ana"})
        session = loop_of(doc, "imports")["session"]
        self.assertEqual(session["verdict"], "continue")
        self.assertEqual(session["parked"], [
            {"concern": "imports/workers", "gate": "deploy", "holder": "ana"},
            {"concern": "imports/workers", "gate": "release", "holder": "ana"},
            {"concern": "imports/workers", "gate": "spending", "holder": "bo"}], "in LOOP.md §2's order")

    def test_a_proof_waiting_on_a_gate_is_parked_there(self):
        m = world("none")
        path = "docs/loops/imports/parser.md"
        m.files[path] = m.files[path].replace("## Evidence\n", "## Evidence\n\n- 2026-12-12 · C1 · UNPROVEN · rung 3 · "
                                              "staging @%s · needs gate:secrets: the production key\n" % m.main[:7])
        doc = m.derive(self)
        proofs = [i for i in doc["queue"] if i["kind"] == "proof"]
        self.assertEqual([(i["id"], i["gate"]) for i in proofs], [("imports/parser/C1", "secrets")])
        self.assertEqual(loop_of(doc, "imports")["session"]["parked"],
                         [{"concern": "imports/parser", "gate": "secrets", "holder": "ana"}])

    def test_a_question_that_crosses_a_gate_stops_rather_than_parks(self):
        m = world("question")
        path = "docs/loops/imports/README.md"
        m.files[path] = m.files[path].replace("one per sheet? |", "one per sheet? (gates: secrets) |")
        doc = m.derive(self)
        session = loop_of(doc, "imports")["session"]
        self.assertEqual(session["verdict"], "stop")
        self.assertEqual(session["parked"], [])


class CommandLineTest(unittest.TestCase):
    """The verdict is in the --json document the status service also derives, and is one line of the board."""

    def run_script(self, facts, *args):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "facts.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(facts, f)
            out = subprocess.run([sys.executable, SCRIPT, "derive", "--facts", path] + list(args),
                                 capture_output=True, text=True, check=True)
        return out.stdout

    def test_json_and_board(self):
        facts = world("shared-decision").facts()
        doc = json.loads(self.run_script(facts, "--json"))
        check_document(self, doc)
        self.assertEqual(doc, ls.derive(facts))
        self.assertEqual(loop_of(doc, "imports")["session"]["verdict"], "stop")
        board = self.run_script(facts, "imports")
        lines = [l for l in board.splitlines() if l.startswith("Session: ")]
        self.assertEqual(len(lines), 1, board)
        self.assertTrue(lines[0].startswith("Session: stop · imports/parser/C1 CONTRADICTS imports/D2"), lines[0])

    def test_board_names_parked_concerns(self):
        board = self.run_script(world("spending").facts(), "imports")
        self.assertIn("Session: continue · parked: imports/workers at spending (bo)", board)


if __name__ == "__main__":
    unittest.main()
