"""Tests for plugin/skills/loop-relay/scripts/pick.py, and for what references/work.md and loop-design say about an
order that is not an answer (phone-relay/work-orders).

- C3: a check runs every queued answer, record, proof, ship brief and design, then starts at most 3 builds. The other
  builds stay queued and say so. The checks here are whole ones: pick, take and finish in turn, against stored orders.
- C1 and C2 are proven from main. Here: work.md covers every kind, and loop-design recognises a design order by the
  line that orders.py prints.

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
SCRIPT = os.path.join(SKILLS, "loop-relay", "scripts", "pick.py")
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "relay")

_spec = importlib.util.spec_from_file_location("relay_pick", SCRIPT)
pick = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pick)
claim, orders = pick.claim, pick.orders

# The status fixtures were derived at 15:00:00 on this day.
NOW = datetime.datetime(2026, 10, 20, 15, 0, 30, 123456)
RESULT = {"text": "Finished.", "links": []}
FILES = {"answer": "answer", "design": "design", "build": "build", "prove": "prove", "record": "record",
         "ship_brief": "ship-brief", "quiet": "park"}


def load(*parts):
    with open(os.path.join(FIXTURES, *parts) + ".json", encoding="utf-8") as f:
        return json.load(f)


def order(kind, **changes):
    return dict(load("orders", FILES[kind]), **changes)


def status(touches=()):
    """The current status, with a ready concern named ready-<n> for each list of touches."""
    doc = load("status", "quiet")
    loop = next(l for l in doc["loops"] if l["id"] == "report-pipeline")
    ready = next(c for c in loop["concerns"] if c["id"] == "exporter")
    for n, paths in enumerate(touches):
        concern = copy.deepcopy(ready)
        concern["id"] = "ready-%d" % n
        concern["contract"]["touches"] = list(paths)
        loop["concerns"].append(concern)
    return doc


def build(n, **changes):
    return order("build", target="report-pipeline/ready-%d" % n, **changes)


def store(docs):
    return {i: {"id": i, "version": 1, "data": copy.deepcopy(d)} for i, d in docs.items()}


def write(rows, write):
    """What storage does with a write: only the document whose version it names changes."""
    (op,) = write["ops"]
    row = rows[op["path"].split("/")[1]]
    assert op["ifVersion"] == row["version"]
    row["data"].update(copy.deepcopy(op["data"]))
    row["version"] += 1


def check(rows, doc, now=NOW):
    """One whole check, as work.md says: every order but a build ends before the next is taken, and the builds are all
    taken before the first one ends. Returns the ids of the orders it ran, in order."""
    tried, ran, builds = [], [], []
    for _ in range(len(rows) + 1):
        got = pick.pick(rows, doc, tried, now)
        if got["next"] is None:
            break
        i, kind = got["next"]["id"], got["next"]["kind"]
        tried.append(i)
        now += datetime.timedelta(seconds=1)
        # A run derives the status again before each take.
        doc = dict(doc, as_of=claim.written(now))
        try:
            taken = claim.take(rows, i, doc, now)
        except claim.Refused:
            continue
        if taken["write"]:
            write(rows, taken["write"])
        if taken["change"] != "taken":
            continue
        ran.append(i)
        if kind == "build":
            builds.append((i, taken))
        else:
            write(rows, claim.finish(rows, taken, rows[i]["version"], "done", RESULT, now)["write"])
    else:
        raise AssertionError("the check never ended")
    for w in got["writes"]:
        write(rows, w)
    for i, taken in builds:
        write(rows, claim.finish(rows, taken, rows[i]["version"], "done", RESULT, now)["write"])
    return ran


class PickTest(unittest.TestCase):
    def test_the_kinds_go_in_order_whatever_order_they_were_queued_in(self):
        wanted = ["quiet", "answer", "record", "prove", "ship_brief", "design", "build"]
        self.assertEqual(sorted(pick.KINDS), sorted(orders.KINDS))
        for kinds in itertools.permutations(wanted):
            rows = store({k: order(k, queued_at="2026-10-20T14:3%d:00Z" % n) for n, k in enumerate(kinds)})
            tried = []
            for _ in wanted:
                tried.append(pick.pick(rows, status(), tried, NOW)["next"]["id"])
            self.assertEqual(tried, wanted)
            self.assertIsNone(pick.pick(rows, status(), tried, NOW)["next"])

    def test_the_oldest_of_a_kind_goes_first(self):
        rows = store({"b": order("record", queued_at="2026-10-20T14:31:00Z"),
                      "a": order("record", queued_at="2026-10-20T14:32:00Z")})
        self.assertEqual(pick.pick(rows, status(), [], NOW)["next"], {"id": "b", "kind": "record"})

    def test_only_a_queued_order_that_was_not_taken_back_is_picked(self):
        rows = store({
            "taken": order("record", state="taken", taken_at="2026-10-20T14:50:00Z"),
            "back": order("record"),
            "c": {"schema_version": 1, "cancels": "back", "cancelled_at": "2026-10-20T14:40:00Z"},
            "broken": dict(order("record"), kind="merge"),
        })
        self.assertIsNone(pick.pick(rows, status(), [], NOW)["next"])

    def test_nothing_queued(self):
        self.assertEqual(pick.pick({}, status(), [], NOW), {"next": None, "builds": 0, "writes": []})


class CheckTest(unittest.TestCase):
    def test_everything_else_runs_and_three_builds_start(self):
        """Mixed queues: any number of builds, with the other kinds queued after them."""
        doc = status([["src/%d/" % n] for n in range(6)])
        others = ["quiet", "answer", "record", "prove", "ship_brief", "design"]
        for builds in range(7):
            docs = {"build-%d" % n: build(n, queued_at="2026-10-20T14:0%d:00Z" % n) for n in range(builds)}
            docs.update({k: order(k, queued_at="2026-10-20T14:30:00Z") for k in others})
            rows = store(docs)
            ran = check(rows, doc)
            self.assertEqual(ran, others + ["build-%d" % n for n in range(min(builds, 3))])
            for n in range(3, builds):
                left = rows["build-%d" % n]["data"]
                self.assertEqual((left["state"], left["taken_at"]), ("queued", None))
                self.assertIn("at most 3 builds", left["result"]["text"])
                self.assertEqual(orders.errors(left, "order"), [])

    def test_the_builds_left_over_go_in_the_next_check(self):
        doc = status([["src/%d/" % n] for n in range(5)])
        rows = store({"build-%d" % n: build(n) for n in range(5)})
        self.assertEqual(len(check(rows, doc)), 3)
        later = NOW + datetime.timedelta(hours=2)
        self.assertEqual(check(rows, dict(doc, as_of=claim.written(later)), later), ["build-3", "build-4"])

    def test_a_build_that_was_never_started_uses_no_place(self):
        doc = status([["src/%d/" % n] for n in range(4)])
        docs = {"build-%d" % n: build(n) for n in range(4)}
        docs["a-built"] = order("build", target="report-pipeline/queue")
        docs["a-gone"] = order("build", target="report-pipeline/no-such-concern")
        rows = store(docs)
        self.assertEqual(check(rows, doc), ["build-0", "build-1", "build-2"])
        self.assertEqual(rows["a-built"]["data"]["state"], "out_of_date")
        self.assertEqual(rows["a-gone"]["data"]["state"], "stopped")

    def test_an_order_that_must_wait_is_tried_once(self):
        doc = status()
        next(c for l in doc["loops"] for c in l["concerns"] if c["id"] == "exporter")["state"] = "unknown"
        rows = store({"a": order("build"), "b": order("record")})
        self.assertEqual(check(rows, doc), ["b"])
        self.assertEqual(rows["a"]["data"]["state"], "queued")
        self.assertIn("unknown", rows["a"]["data"]["result"]["text"])

    def test_two_builds_that_share_a_path_never_start_together(self):
        doc = status([["src/a/"], ["src/a/b.py", "docs/x.md"], ["src/c/"]])
        rows = store({"build-%d" % n: build(n) for n in range(3)})
        self.assertEqual(check(rows, doc), ["build-0", "build-2"])
        left = rows["build-1"]["data"]
        self.assertEqual(left["state"], "queued")
        self.assertIn("src/a/b.py", left["result"]["text"])

    def test_a_concern_queued_twice_is_built_once(self):
        rows = store({"a": build(0), "b": build(0)})
        self.assertEqual(check(rows, status([["src/a/"]])), ["a"])

    def test_the_same_reason_is_not_written_twice(self):
        rows = store({"build-%d" % n: build(n) for n in range(4)})
        doc = status([["src/%d/" % n] for n in range(4)])
        check(rows, doc)
        tried = ["build-0", "build-1", "build-2"]
        self.assertEqual(pick.pick(rows, doc, tried, NOW)["writes"], [])


class CommandLineTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def save(self, name, text):
        path = os.path.join(self.folder, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def run_it(self, *args):
        return subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True)

    def test_two_pages_and_what_was_tried(self):
        rows = store({"a": order("answer"), "b": order("build")})
        pages = [self.save(i, json.dumps(row) + "\n") for i, row in rows.items()]
        doc = self.save("status.json", json.dumps(status()))
        done = self.run_it("--status", doc, *pages)
        self.assertEqual((done.returncode, json.loads(done.stdout)["next"]), (0, {"id": "a", "kind": "answer"}))
        done = self.run_it("--status", doc, "--tried", "a", *pages)
        self.assertEqual(json.loads(done.stdout)["next"], {"id": "b", "kind": "build"})
        done = self.run_it("--status", doc, "--tried", "a", "--tried", "b", *pages)
        self.assertIsNone(json.loads(done.stdout)["next"])

    def test_an_unreadable_input_picks_nothing(self):
        page = self.save("orders", json.dumps(store({"a": order("answer")})["a"]) + "\n")
        doc = self.save("status.json", json.dumps(status()))
        for args in (("--status", self.save("x", "{}"), page), ("--status", doc, self.save("y", "no")),
                     ("--status", doc, os.path.join(self.folder, "none"))):
            done = self.run_it(*args)
            self.assertEqual((done.returncode, done.stdout), (2, ""), args)
            self.assertIn("pick.py:", done.stderr)


def words(*parts):
    with open(os.path.join(SKILLS, *parts), encoding="utf-8") as f:
        return f.read()


class SkillTest(unittest.TestCase):
    def test_work_md_covers_each_kind_and_each_script(self):
        text = words("loop-relay", "references", "work.md")
        for kind in orders.KINDS:
            self.assertIn("`%s`" % kind, text)
        for command in ("pick.py --status", "--tried", "claim.py take", "claim.py finish"):
            self.assertIn(command, text)

    def test_loop_design_knows_a_design_order_by_what_orders_py_prints(self):
        section = words("loop-design", "SKILL.md").split("## A design order from the owner's phone\n")[1]
        section = section.split("\n## ")[0]
        (form,) = re.findall(r"^/loop-design .*$", section, re.M)
        pattern = re.escape(form).replace(re.escape("<loop>[/<concern>]"), "[^ ]+")
        for target in ("report-pipeline", "report-pipeline/dashboard"):
            got = orders.decide(order("design", target=target), status())
            self.assertRegex(got["command"], "^%s$" % pattern)
        answer = orders.decide(order("answer"), status())["command"]
        self.assertNotRegex(answer, "^%s$" % pattern)

    def test_loop_design_knows_a_park_and_a_keep_by_what_orders_py_prints(self):
        section = words("loop-design", "SKILL.md").split("## Parking or keeping a loop\n")[1].split("\n## ")[0]
        self.assertIn("/loop-relay", section)
        for name in ("park", "keep"):
            command = orders.decide(load("orders", name), status())["command"]
            target = load("orders", name)["target"]
            self.assertIn("`%s`" % command.replace(target, "<loop>"), section)

    def test_answers_md_takes_a_park_or_a_keep_first(self):
        text = words("loop-relay", "references", "answers.md")
        self.assertIn("`quiet`", text)
        self.assertLess(pick.KINDS.index("quiet"), pick.KINDS.index("answer"))


if __name__ == "__main__":
    unittest.main()
