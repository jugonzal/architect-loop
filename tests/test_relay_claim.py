"""Tests for plugin/skills/loop-relay/scripts/claim.py, and for what references/answers.md and loop-design say about an
answer from the owner's phone (phone-relay/answer-orders).

- C2: an order runs at most once. Each change of an order's state is one write that names the version just read, or it
  is refused. Two overlapping runs, in every order their steps can interleave, never both take one order, against a
  small store that refuses a write whose ifVersion is not the document's version, as the real one does. An order whose
  run died becomes interrupted, and is not taken again.
- C1 and C3 are proven from main. Here: the words that loop-design recognises an order by are the ones orders.py prints.

Run from the repository root: python3 -m unittest discover -s tests -v
"""

import copy
import datetime
import importlib.util
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "plugin", "skills")
SCRIPT = os.path.join(SKILLS, "loop-relay", "scripts", "claim.py")
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "relay")

_spec = importlib.util.spec_from_file_location("relay_claim", SCRIPT)
claim = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(claim)
orders = claim.orders

# The status fixtures were derived at 15:00:00 on this day.
NOW = datetime.datetime(2026, 10, 20, 15, 0, 30, 123456)
SECOND, HOUR = datetime.timedelta(seconds=1), datetime.timedelta(hours=1)
STATES = orders.SCHEMA["$defs"]["order"]["properties"]["state"]["enum"]
RESULT = {"text": "Recorded as D2.", "links": ["https://github.com/example/reports/pull/21"]}


def load(*parts):
    with open(os.path.join(FIXTURES, *parts) + ".json", encoding="utf-8") as f:
        return json.load(f)


def order(name="answer", **changes):
    return dict(load("orders", name), **changes)


def status(name="current", **changes):
    return dict(load("status", name), **changes)


def cancel(of):
    return {"schema_version": 1, "cancels": of, "cancelled_at": "2026-10-20T14:40:00Z"}


def in_state(state):
    """A valid order in a state, as its last write would have left it."""
    out = order(state=state)
    if state in ("taken", "done", "interrupted"):
        out["taken_at"] = "2026-10-20T14:50:00.000001Z"
    if state not in ("queued", "taken"):
        out.update(finished_at="2026-10-20T14:55:00Z", result=RESULT)
    return out


class Conflict(Exception):
    pass


class Store:
    """The storage tool, as far as orders need it: an update of an existing document must name its version."""

    def __init__(self, **docs):
        self.docs = {i: (1, copy.deepcopy(d)) for i, d in docs.items()}
        self.states = {i: [d.get("state")] for i, d in docs.items()}

    def rows(self):
        return {i: {"id": i, "version": v, "data": copy.deepcopy(d)} for i, (v, d) in self.docs.items()}

    def write(self, write):
        """The new version. Refuses the whole call, changing nothing, when a version moved."""
        (op,) = write["ops"]
        assert set(op) == {"op", "path", "ifVersion", "data"} and op["op"] == "update", op
        collection, name = op["path"].split("/")
        assert collection == "orders"
        version, doc = self.docs[name]
        if op["ifVersion"] != version:
            raise Conflict(op["path"])
        doc = dict(doc, **copy.deepcopy(op["data"]))
        assert orders.errors(doc, "order") == [], doc
        self.docs[name] = (version + 1, doc)
        self.states[name].append(doc["state"])
        return version + 1

    def state(self, name):
        return self.docs[name][1]["state"]


def take(store, name="a", doc=None, now=NOW):
    return claim.take(store.rows(), name, doc or status(), now)


class TakeTest(unittest.TestCase):
    def test_a_queued_order_is_taken_at_the_version_just_read(self):
        store = Store(a=order())
        store.docs["a"] = (7, order())
        got = take(store)
        self.assertEqual(got["change"], "taken")
        self.assertEqual(got["write"], {"ops": [{"op": "update", "path": "orders/a", "ifVersion": 7, "data": {
            "state": "taken", "taken_at": "2026-10-20T15:00:30.123456Z", "result": None}}]})
        self.assertEqual(got["prompt"], orders.decide(order(), status())["prompt"])
        self.assertEqual(store.write(got["write"]), 8)

    def test_what_orders_py_decides_is_what_is_stored(self):
        for name, doc, state in [("answer", "answered", "out_of_date"), ("build", "built", "out_of_date"),
                                 ("refused-unknown-loop", "current", "stopped"), ("build", "unknown", "queued")]:
            with self.subTest(order=name, status=doc):
                store = Store(a=order(name))
                got = take(store, doc=status(doc))
                store.write(got["write"])
                after = store.docs["a"][1]
                self.assertEqual((got["change"], after["state"], got["prompt"]), (state, state, None))
                self.assertEqual(after["result"], {"text": orders.decide(order(name), status(doc))["reason"], "links": []})
                self.assertIsNone(after["taken_at"])
                self.assertEqual(after["finished_at"] is None, state == "queued")

    def test_an_order_that_still_waits_is_not_written_twice(self):
        store = Store(a=order("build"))
        store.write(take(store, doc=status("unknown"))["write"])
        got = take(store, doc=status("unknown"))
        self.assertEqual((got["change"], got["write"], got["prompt"]), ("queued", None, None))
        got = take(store)
        store.write(got["write"])
        self.assertIsNone(store.docs["a"][1]["result"], "the reason it waited does not outlive the wait")

    def test_a_cancel_counts_by_its_field_whatever_its_own_id(self):
        for own_id in ("cancel-a", "zz9", "a.cancel"):
            with self.subTest(own_id):
                store = Store(**{"a": order(), "b": order(), own_id: cancel("a")})
                got = take(store)
                self.assertEqual((got["change"], got["prompt"]), ("cancelled", None))
                store.write(got["write"])
                self.assertEqual(store.state("a"), "cancelled")
                self.assertEqual(take(store, "b")["change"], "taken")

    def test_a_cancel_wins_even_when_the_status_is_old(self):
        store = Store(a=order(), c=cancel("a"))
        self.assertEqual(take(store, now=NOW + HOUR)["change"], "cancelled")

    def test_only_a_queued_order_can_be_taken(self):
        for state in STATES:
            if state != "queued":
                with self.subTest(state), self.assertRaises(claim.Refused):
                    take(Store(a=in_state(state), c=cancel("a")))
        for name, store in [("c", Store(c=cancel("a"))), ("missing", Store(a=order()))]:
            with self.subTest(name), self.assertRaises(claim.Refused):
                take(store, name)

    def test_the_status_must_be_fresh(self):
        store = Store(a=order())
        self.assertEqual(take(store, now=NOW + datetime.timedelta(minutes=14))["change"], "taken")
        with self.assertRaises(claim.Stale):
            take(store, now=NOW + datetime.timedelta(minutes=15))

    def test_the_status_must_be_derived_after_the_last_order_that_ran(self):
        for state, taken_at, finished_at, stale in [
                ("done", "2026-10-20T14:50:00Z", "2026-10-20T15:00:00.5Z", True),
                ("stopped", "2026-10-20T14:50:00Z", "2026-10-20T15:00:10Z", True),
                ("done", "2026-10-20T14:50:00Z", "2026-10-20T14:59:59Z", False),
                ("stopped", None, "2026-10-20T15:00:10Z", False)]:  # refused, so it ran nothing
            other = order(state=state, taken_at=taken_at, finished_at=finished_at, result=RESULT)
            with self.subTest(state=state, finished_at=finished_at):
                store = Store(a=order(), b=other)
                if stale:
                    self.assertRaises(claim.Stale, take, store)
                else:
                    self.assertEqual(take(store)["change"], "taken")

    def test_a_document_that_cannot_be_a_valid_order_is_never_written(self):
        for bad in (order("refused-merge"), order("refused-stored-command"), order(note=None), {}, None, "x",
                    dict(order(), extra=1)):
            with self.subTest(str(bad)[:60]), self.assertRaises(claim.Refused):
                claim.take({"a": {"id": "a", "version": 1, "data": bad}}, "a", status(), NOW)

    def test_an_id_that_is_not_a_plain_name_is_never_put_in_a_path(self):
        for bad in ("a/b", "../a", "-a", "a b", "a\n", "", "$(id)"):
            row = {"id": bad, "version": 1, "data": order()}
            with self.subTest(bad), self.assertRaises(claim.Refused):
                claim.take({bad: row}, bad, status(), NOW)


class FinishTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(a=order())
        self.taken = take(self.store)
        self.version = self.store.write(self.taken["write"])

    def finish(self, state="done", version=None, taken=None, result=RESULT):
        return claim.finish(self.store.rows(), taken or self.taken, version or self.version, state, result, NOW + HOUR)

    def test_done_or_stopped_with_its_result(self):
        for state in ("done", "stopped"):
            with self.subTest(state):
                self.setUp()
                self.store.write(self.finish(state)["write"])
                after = self.store.docs["a"][1]
                self.assertEqual((after["state"], after["result"]), (state, RESULT))
                self.assertEqual((after["taken_at"], after["finished_at"]),
                                 ("2026-10-20T15:00:30.123456Z", "2026-10-20T16:00:30.123456Z"))
                self.assertRaises(claim.Refused, self.finish)

    def test_another_runs_order_is_refused(self):
        other = take(Store(a=order()), now=NOW + SECOND)
        with self.assertRaises(claim.Refused):
            self.finish(taken=other)  # it read the winner's version, but wrote another taken_at
        for version in (1, 3):
            with self.subTest(version), self.assertRaises(claim.Refused):
                self.finish(version=version)

    def test_a_write_that_was_not_a_take_proves_nothing(self):
        waited = take(Store(a=order("build")), doc=status("unknown"))
        self.assertRaises(claim.Refused, self.finish, taken=waited)

    def test_a_document_changed_since_is_refused(self):
        self.store.docs["a"] = (3, self.store.docs["a"][1])
        self.assertRaises(claim.Refused, self.finish)

    def test_an_order_marked_interrupted_meanwhile_stays_so(self):
        (write,) = claim.sweep(self.store.rows(), NOW + 7 * HOUR)["writes"]
        self.store.write(write["write"])
        self.assertRaises(claim.Refused, self.finish)

    def test_a_result_that_is_not_valid_is_not_written(self):
        # None is valid in the format, but an order that has ended must say something.
        for bad in (None, {}, "done", {"text": "", "links": []}, {"text": "x" * 20001, "links": []},
                    {"text": "x", "links": ["http://example.com"]}, {"text": "x", "links": ["javascript:alert(1)"]},
                    {"text": "x", "links": [], "command": "/loop-ship"}):
            with self.subTest(str(bad)[:60]):
                self.assertRaises(claim.Refused, self.finish, result=bad)


class SweepTest(unittest.TestCase):
    def test_taken_more_than_six_hours_ago_is_interrupted_and_never_taken_again(self):
        store = Store(a=order())
        store.write(take(store)["write"])
        self.assertEqual(claim.sweep(store.rows(), NOW + 6 * HOUR), {"writes": [], "queued": [], "unwritable": []})
        (got,) = claim.sweep(store.rows(), NOW + 6 * HOUR + SECOND)["writes"]
        store.write(got["write"])
        after = store.docs["a"][1]
        self.assertEqual((got["change"], after["state"]), ("interrupted", "interrupted"))
        self.assertTrue(after["finished_at"] and after["result"]["text"])
        self.assertEqual(claim.sweep(store.rows(), NOW + 24 * HOUR), {"writes": [], "queued": [], "unwritable": []})
        self.assertRaises(claim.Refused, take, store)

    def test_lists_what_is_queued_oldest_first_and_cancels_what_was_taken_back(self):
        store = Store(new=order(queued_at="2026-10-20T14:30:00.5Z"), old=order("build", queued_at="2026-10-20T14:30:00Z"),
                      gone=order(), x=cancel("gone"), y=cancel("finished"), finished=in_state("done"))
        got = claim.sweep(store.rows(), NOW)
        self.assertEqual(got["queued"], [{"id": "old", "kind": "build"}, {"id": "new", "kind": "answer"}])
        self.assertEqual([(w["id"], w["change"]) for w in got["writes"]], [("gone", "cancelled")])

    def test_names_what_it_cannot_write_and_nothing_that_has_ended(self):
        store = Store(bad=order("refused-merge"), old={"state": "done", "question": "Q2"}, untimed=order(state="taken"))
        rows = dict(store.rows(), **{"a;id": {"id": "a;id", "version": 1, "data": order()}})
        got = claim.sweep(rows, NOW)
        self.assertEqual((got["writes"], got["queued"]), ([], []))
        self.assertEqual({u["id"] for u in got["unwritable"]}, {'"bad"', '"untimed"', '"a;id"'})
        self.assertTrue(all(u["reason"] for u in got["unwritable"]))


class ChangeTest(unittest.TestCase):
    def test_every_other_change_is_refused(self):
        allowed = {("queued", "taken"), ("queued", "stopped"), ("queued", "out_of_date"), ("queued", "queued"),
                   ("queued", "cancelled"), ("taken", "done"), ("taken", "stopped"), ("taken", "interrupted")}
        for old, new in itertools.product(STATES, STATES):
            row = {"id": "a", "version": 4, "data": in_state(old)}
            with self.subTest(old=old, new=new):
                if (old, new) in allowed:
                    op = claim.change(row, new, NOW, RESULT)["ops"][0]
                    self.assertEqual(op["ifVersion"], 4)
                    self.assertEqual(orders.errors(dict(row["data"], **op["data"]), "order"), [])
                else:
                    self.assertRaises(claim.Refused, claim.change, row, new, NOW, RESULT)


class Run:
    """One check, as answers.md describes it, cut into the steps between which another run can act."""

    def __init__(self, store, now):
        self.store, self.now, self.version, self.ran, self.taken = store, now, None, 0, None
        self.steps = [self.list, self.take, self.write, self.run, self.finish]

    def list(self):
        self.rows = self.store.rows()

    def take(self):
        try:
            self.taken = claim.take(self.rows, "a", status(), self.now)
        except claim.Refused:
            pass

    def write(self):
        if self.taken:
            try:
                self.version = self.store.write(self.taken["write"])
            except Conflict:
                pass

    def run(self):
        if self.version and self.taken["change"] == "taken":
            self.ran += 1

    def finish(self):
        """A run that lost tries too, with the version it can read, to show that it cannot."""
        if not self.taken:
            return
        rows = self.store.rows()
        try:
            got = claim.finish(rows, self.taken, self.version or rows["a"]["version"], "done", RESULT, self.now + HOUR)
        except claim.Refused:
            return
        assert self.ran, "a run finished an order it never ran"
        self.store.write(got["write"])


class OverlapTest(unittest.TestCase):
    def test_two_overlapping_runs_never_both_run_an_order(self):
        both_took = 0
        for first in itertools.combinations(range(10), 5):
            store = Store(a=order())
            runs = [Run(store, NOW), Run(store, NOW + datetime.timedelta(microseconds=1))]
            steps = [iter(run.steps) for run in runs]
            for i in range(10):
                next(steps[0 if i in first else 1])()
            both_took += all(run.taken for run in runs)
            self.assertEqual(sum(run.ran for run in runs), 1, first)
            self.assertEqual(store.states["a"], ["queued", "taken", "done"], first)
        self.assertGreater(both_took, 0, "the runs never overlapped")

    def test_a_cancel_and_a_take_never_both_land(self):
        store = Store(a=order())
        before = take(store)
        store.docs["c"] = (1, cancel("a"))
        after = take(store)
        store.write(after["write"])
        self.assertRaises(Conflict, store.write, before["write"])
        self.assertEqual(store.state("a"), "cancelled")

    def test_two_sweeps_mark_an_order_interrupted_once(self):
        store = Store(a=in_state("taken"))
        one, two = (claim.sweep(store.rows(), NOW + 7 * HOUR)["writes"][0]["write"] for _ in range(2))
        store.write(one)
        self.assertRaises(Conflict, store.write, two)


class CommandLineTest(unittest.TestCase):
    """The commands as answers.md gives them, on files shaped as the storage tool saves them."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.status = self.save("status.json", json.dumps(status(as_of=self.now)))

    def save(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def list(self, store, name="orders.txt"):
        return self.save(name, "".join(json.dumps(dict(row, notice="data", updatedAt=self.now), ensure_ascii=False) + "\n"
                                       for row in store.rows().values()))

    def claim(self, *args):
        done = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")
        self.assertNotIn("Traceback", done.stderr)
        return done.returncode, json.loads(done.stdout) if done.stdout else None

    def test_an_order_from_queued_to_done(self):
        store = Store(a=order(note="One\u2028two"), b=order("build"))
        code, got = self.claim("sweep", self.list(store))
        self.assertEqual((code, [q["id"] for q in got["queued"]]), (0, ["a", "b"]))
        code, taken = self.claim("take", "--status", self.status, "a", self.list(store))
        self.assertEqual((code, taken["change"]), (0, "taken"))
        self.assertIn("--- End of the owner's note. ---", taken["prompt"])
        version = store.write(taken["write"])
        saved, result = self.save("a.take.json", json.dumps(taken)), self.save("a.result.json", json.dumps(RESULT))
        finish = ("finish", "--take", saved, "--version", str(version), "--result", result, "done")
        code, got = self.claim(*finish, self.list(store))
        self.assertEqual(code, 0, got)
        store.write(got["write"])
        self.assertEqual(store.state("a"), "done")
        code, got = self.claim(*finish, self.list(store))
        self.assertEqual((code, got["write"]), (1, None))
        self.assertTrue(got["reason"])

    def test_a_status_that_is_not_fresh_exits_3(self):
        old = self.save("old.json", json.dumps(status()))
        code, got = self.claim("take", "--status", old, "a", self.list(Store(a=order())))
        self.assertEqual((code, got["write"], got["prompt"]), (3, None, None))

    def test_a_second_page_is_read_too(self):
        first, second = self.list(Store(a=order()), "1.txt"), self.list(Store(c=cancel("a")), "2.txt")
        code, got = self.claim("take", "--status", self.status, "a", first, second)
        self.assertEqual((code, got["change"]), (0, "cancelled"))
        self.assertEqual(self.claim("sweep", first, first), (2, None))

    def test_an_unreadable_input_changes_nothing(self):
        rows = self.list(Store(a=order()))
        for text in ("{", "[]", "7", '{"id": "a"}', '{"id": "a", "version": true, "data": {}}'):
            with self.subTest(text):
                self.assertEqual(self.claim("sweep", self.save("bad.txt", text)), (2, None))
                self.assertEqual(self.claim("take", "--status", self.save("bad.json", text), "a", rows), (2, None))
        result = self.save("result.json", json.dumps(RESULT))
        for text in ("{", "[]", "{}", '{"write": null}'):
            with self.subTest(take=text):
                bad = self.save("take.json", text)
                self.assertEqual(self.claim("finish", "--take", bad, "--version", "2", "--result", result, "done", rows),
                                 (2, None))


def words(*parts):
    with open(os.path.join(SKILLS, *parts), encoding="utf-8") as f:
        return f.read()


class SkillTest(unittest.TestCase):
    def test_loop_design_knows_an_order_by_what_orders_py_prints(self):
        text = words("loop-design", "SKILL.md")
        for mark in (orders.NOTE_START, orders.NOTE_END):
            self.assertIn("\n%s\n" % mark, text)
        forms = re.findall(r"^/loop-design <loop>\[/<concern>\] record .*$", text, re.M)
        self.assertEqual(len(forms), 2, forms)
        for name, form in zip(("answer", "answer-in-words"), forms):
            command = orders.decide(order(name), status())["command"]
            pattern = re.escape(form)
            for slot, value in ((r"<loop>[/<concern>]", r"[^ ]+"), ("<n>", r"\d+"), ("<the chosen option>", ".+")):
                pattern = pattern.replace(re.escape(slot), value)
            self.assertRegex(command, "^%s$" % pattern)

    def test_answers_md_gives_each_command_and_each_state(self):
        text = words("loop-relay", "references", "answers.md")
        for command in ("claim.py sweep", "claim.py take --status", "claim.py finish --take"):
            self.assertIn(command, text)
        for state in ("done", "stopped", "interrupted", "cancelled"):
            self.assertIn("`%s`" % state, text)


if __name__ == "__main__":
    unittest.main()
