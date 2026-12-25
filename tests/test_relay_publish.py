"""Tests for plugin/skills/loop-relay/scripts/publish.py and references/publish.md: what a relay check stores
(phone-relay/published-status).

- C1: the status is split into documents that each stay under 256 KiB, and joining them gives back what
  `loop_status.py --json` printed. Checked on this repository's own loop documents, derived in a scratch repository
  with no GitHub access, so it runs the same in CI, and on documents ten times the size. A part that cannot be split
  and is too large stops the publish.
- C2 (the part before the merge): the calls name files, ids and versions, never the status; a loop that is gone is
  deleted; and compare finds any difference between storage and what was derived. Storage is a small stand-in that
  applies the rules the artifact tools describe.
- C3 (the part before the merge): the check-in needs no status, and the end says why one could not be derived.
- phone-relay/quiet-checks C1, and C2 before the merge: a check ends early only when the page already holds the status
  derived now and no order waits, and then it stores its check-in alone.

Run from the repository root: python3 -m unittest discover -s tests -v
"""

import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "plugin", "skills")
SKILL_DIR = os.path.join(SKILLS, "loop-relay")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "relay", "status", "current.json")
STORE_LIMIT = 262144

_spec = importlib.util.spec_from_file_location("relay_publish", os.path.join(SKILL_DIR, "scripts", "publish.py"))
publish = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(publish)


def fixture():
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def printed(value):
    """The status document as loop_status.py prints it."""
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def git(cwd, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com"] + list(args), cwd=cwd, env=env,
                   check=True, capture_output=True)


def own_status(tmp):
    """What loop_status.py prints for this repository's loop documents, in a scratch repository without a remote and
    with a gh that always fails."""
    repo, tools = os.path.join(tmp, "own"), os.path.join(tmp, "tools")
    os.makedirs(os.path.join(repo, "docs"))
    os.makedirs(tools)
    shutil.copy(os.path.join(ROOT, "LOOP.md"), repo)
    shutil.copytree(os.path.join(ROOT, "docs", "loops"), os.path.join(repo, "docs", "loops"))
    with open(os.path.join(tools, "gh"), "w") as f:
        f.write("#!/bin/sh\nexit 1\n")
    os.chmod(os.path.join(tools, "gh"), 0o755)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "The loops")
    done = subprocess.run([sys.executable, publish.LOOP_STATUS, "--json", "--no-fetch", "--repo", repo, "--project",
                           "example/own", "--main", "main"], capture_output=True,
                          env=dict(os.environ, PATH=tools + os.pathsep + os.environ["PATH"]))
    if done.returncode:
        raise AssertionError(done.stderr)
    return done.stdout.decode("utf-8")


def more_loops(doc, times):
    """The document with every loop repeated under other names."""
    doc = copy.deepcopy(doc)
    doc["loops"] = [dict(l, id="%s-%d" % (l["id"], i)) for i in range(times) for l in doc["loops"]]
    return doc


def larger_loops(doc, times):
    """The document with every loop's concerns repeated under other names."""
    doc = copy.deepcopy(doc)
    for l in doc["loops"]:
        l["concerns"] = [dict(c, id="%s-%d" % (c["id"], i)) for i in range(times) for c in l["concerns"]]
    return doc


def bulky():
    """A document of more than two calls' size, with little to parse."""
    doc = more_loops(fixture(), 6)
    for l in doc["loops"]:
        l["concerns"] = [dict(c, title="x" * 60000) for c in l["concerns"]]
    return doc


class SplitTest(unittest.TestCase):
    """C1."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="relay-own-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.own = own_status(cls.tmp)

    def round_trip(self, text):
        docs = publish.split(json.loads(text))
        for name, kind, doc in docs:
            self.assertLess(len(compact(doc)), STORE_LIMIT, name)
            self.assertEqual(publish.orders.errors(doc, kind), [], name)
        self.assertEqual({doc["as_of"] for _, _, doc in docs}, {json.loads(text)["as_of"]})
        # Through text, as storage does, and to the byte.
        back = publish.join({name: json.loads(compact(doc)) for name, _, doc in docs})
        self.assertEqual(printed(back), text)
        return docs

    def test_this_repositorys_own_status(self):
        doc = json.loads(self.own)
        self.assertIn("phone-relay", [l["id"] for l in doc["loops"]])
        self.assertGreater(len(compact(doc)), 100000)
        self.round_trip(self.own)

    def test_ten_times_as_many_loops(self):
        text = printed(more_loops(json.loads(self.own), 10))
        docs = self.round_trip(text)
        self.assertGreater(len(text), 8 * len(self.own))
        self.assertGreater(len(docs), 20)

    def test_loops_ten_times_as_large_are_split_between_their_concerns(self):
        text = printed(larger_loops(json.loads(self.own), 10))
        docs = self.round_trip(text)
        self.assertGreater(len(text), 7 * len(self.own))
        index = docs[-1][2]
        self.assertTrue([e for e in index["loops"] if len(e["concerns"]) > 1])
        self.assertTrue([e for e in index["loops"] if not e["concerns"]])

    def test_the_size_is_in_bytes_not_characters(self):
        doc = fixture()
        for c in doc["loops"][0]["concerns"][:2]:
            c["title"] = "\u20ac" * 60000  # 120,000 characters, 360,000 bytes
        docs = self.round_trip(printed(doc))
        self.assertGreater(len(docs[-1][2]["loops"][0]["concerns"]), 1)

    def test_a_loop_is_whole_at_the_limit_and_split_one_byte_over(self):
        doc = fixture()
        loop = doc["loops"][0]
        size = len(compact({"schema_version": 1, "as_of": doc["as_of"], "loop": loop}))
        loop["concerns"][0]["title"] += "x" * (publish.LIMIT - size)
        self.assertEqual(self.round_trip(printed(doc))[-1][2]["loops"][0]["concerns"], [])
        loop["concerns"][0]["title"] += "x"
        self.assertNotEqual(self.round_trip(printed(doc))[-1][2]["loops"][0]["concerns"], [])

    def test_what_cannot_be_split_and_is_too_large_is_refused(self):
        big = "x" * publish.LIMIT
        concern, shell, queue, drift = (fixture() for _ in range(4))
        concern["loops"][0]["concerns"][0]["title"] = big
        shell["loops"][0]["title"] = big
        queue["queue"][0]["title"] = big
        drift["drift"] = [{"text": big}]
        name = fixture()["loops"][0]["id"]
        first = fixture()["loops"][0]["concerns"][0]["id"]
        for doc, word in [(concern, "%s/%s" % (name, first)), (shell, name), (queue, "queue"), (drift, "drift")]:
            with self.subTest(word), self.assertRaises(publish.Problem) as caught:
                publish.split(doc)
            self.assertIn(word, str(caught.exception))
            self.assertLess(len(str(caught.exception)), 300)

    def test_a_status_the_format_cannot_hold_is_refused(self):
        two = more_loops(fixture(), 1)
        two["loops"][1]["id"] = two["loops"][0]["id"]
        with self.assertRaisesRegex(publish.Problem, "one name: loop."):
            publish.split(two)
        for doc in (dict(fixture(), extra=1), dict(fixture(), schema_version=2), [],
                    {k: v for k, v in fixture().items() if k != "drift"}, dict(fixture(), as_of="yesterday")):
            with self.assertRaises(publish.Problem):
                publish.split(doc)

    def test_parts_of_two_publishes_do_not_join(self):
        docs = {name: doc for name, _, doc in publish.split(fixture())}
        name = docs["index"]["loops"][0]["document"]
        with self.assertRaisesRegex(publish.Problem, "another publish"):
            publish.join(dict(docs, **{name: dict(docs[name], as_of="2020-01-01T00:00:00Z")}))
        with self.assertRaisesRegex(publish.Problem, "missing"):
            publish.join({k: v for k, v in docs.items() if k != name})


class Store:
    """Storage as the artifact tools describe it: versions, limits, and calls that commit whole or not at all."""

    def __init__(self, folder):
        self.docs, self.folder, self.lists = {}, folder, 0

    def call(self, call):
        after = copy.deepcopy(self.docs)
        entries = call["files"] if call["tool"] == "db_write_files" else call["ops"]
        assert 1 <= len(entries) <= 50, len(entries)
        total = 0
        for e in entries:
            held = after.get(e["path"])
            if (held["version"] if held else None) != e.get("ifVersion"):
                raise AssertionError("%s: the version is not the stored one" % e["path"])
            if e["op"] == "delete":
                assert call["tool"] == "db_write" and held
                del after[e["path"]]
                continue
            assert call["tool"] == "db_write_files" and os.path.isabs(e["file_path"])
            with open(e["file_path"], "rb") as f:
                data = json.loads(f.read().decode("utf-8"))
            assert len(compact(data)) < STORE_LIMIT
            total += len(compact(data))
            # Storage does not keep the order of an object's fields.
            data = json.loads(json.dumps(data, sort_keys=True))
            after[e["path"]] = {"version": (held["version"] if held else 0) + 1, "data": data}
        assert total <= 960 * 1024, total
        self.docs = after

    def ids(self, collection):
        return sorted(p.split("/")[1] for p in self.docs if p.startswith(collection + "/"))

    def rows(self, collection):
        return [dict(self.docs[collection + "/" + i], id=i, updatedAt="2026-01-01T00:00:00Z")
                for i in self.ids(collection)]

    def text(self, collection):
        rows = self.rows(collection)
        return "\n".join([json.dumps({"count": len(rows), "nextCursor": None, "notice": "data"}),
                          "<untrusted-document-1>"] + [json.dumps(r) for r in rows] + ["</untrusted-document-1>"])

    def list(self, collection):
        self.lists += 1
        path = os.path.join(self.folder, "list-%d" % self.lists)
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.text(collection))
        return path


# Stands in for loop_status.py beside an installed loop-relay: prints the file it is told to, or fails.
FAKE_STATUS = """import os, sys
assert sys.argv[1] == "--json" and sys.argv[2] == "--repo"
if os.environ.get("FAKE_FAILS"):
    sys.exit("loop_status.py: GitHub did not answer")
sys.stdout.write(open(os.environ["FAKE_STATUS"], encoding="utf-8").read())
"""


class CheckCase(unittest.TestCase):
    """A check through the command line, with a stand-in for loop_status.py and for storage."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="relay-publish-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = os.path.join(self.tmp, "project")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        self.script = os.path.join(self.tmp, "skills", "loop-relay", "scripts", "publish.py")
        shutil.copytree(SKILL_DIR, os.path.join(self.tmp, "skills", "loop-relay"))
        beside = os.path.join(self.tmp, "skills", "loop-status", "scripts")
        os.makedirs(beside)
        with open(os.path.join(beside, "loop_status.py"), "w") as f:
            f.write(FAKE_STATUS)
        self.store = Store(self.tmp)

    def script_run(self, *args, cwd=None, **env):
        return subprocess.run([sys.executable, self.script] + list(args), cwd=cwd or self.repo, capture_output=True,
                              text=True, env=dict(os.environ, **env))

    def ok(self, *args, **env):
        done = self.script_run(*args, **env)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)

    def make(self, got):
        for call in got["calls"]:
            self.store.call(call)

    def held(self, collection):
        return ["--stored", self.store.list(collection)] if self.store.ids(collection) else ["--none-stored"]

    def start(self):
        got = self.ok("start", *self.held("runs"))
        self.make(got)
        return got["run"]

    def prepare(self, run, doc):
        path = os.path.join(self.tmp, "next.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(printed(doc))
        return self.ok("status", "--run", run, *self.held("status"), FAKE_STATUS=path)

    def publish(self, run, doc):
        got = self.prepare(run, doc)
        self.make(got)
        self.make(self.ok("published", "--run", run))
        return got

    def end(self, run, *args):
        got = self.ok("end", "--run", run, *(self.held("runs") + list(args)))
        self.make(got)
        return self.store.docs["runs/latest"]["data"]


class CheckTest(CheckCase):
    """C2 and C3, before the merge: a check from its start to its end."""

    def test_a_check_stores_the_status_and_its_own_times(self):
        run = self.start()
        latest = self.store.docs["runs/latest"]["data"]
        self.assertEqual((latest["outcome"], latest["finished_at"], latest["status_as_of"]), ("running", None, None))
        self.assertEqual(self.store.ids("runs"), sorted([run, "latest"]))
        got = self.publish(run, fixture())
        with open(got["status"], encoding="utf-8") as f:
            self.assertEqual(f.read(), printed(fixture()))
        self.assertTrue(self.ok("compare", "--run", run, *self.held("status"))["same"])
        latest = self.end(run)
        self.assertEqual((latest["outcome"], latest["status_as_of"]), ("done", fixture()["as_of"]))
        self.assertIsNotNone(latest["finished_at"])
        self.assertEqual(self.store.docs["runs/" + run]["data"], latest)
        self.assertEqual(publish.orders.errors(latest, "run"), [])

    def test_a_gone_loop_and_gone_parts_are_deleted_after_the_new_index(self):
        large = larger_loops(fixture(), 200)
        run = self.start()
        self.publish(run, large)
        index = self.store.docs["status/index"]["data"]
        self.assertGreater(len(index["loops"][0]["concerns"]), 1)
        less = fixture()
        gone = less["loops"].pop()
        got = self.prepare(run, less)
        self.assertEqual({f["op"] for c in got["calls"] for f in c["files"]}, {"set"})
        self.make(got)
        self.assertIn("loop." + gone["id"], self.store.ids("status"))
        self.assertEqual(self.script_run("compare", "--run", run, *self.held("status")).returncode, 1)
        self.make(self.ok("published", "--run", run))
        self.assertEqual(self.store.ids("status"), sorted(["index"] + ["loop." + l["id"] for l in less["loops"]]))
        self.assertTrue(self.ok("compare", "--run", run, *self.held("status"))["same"])

    def test_a_status_too_large_for_one_call_takes_several_and_the_index_is_last(self):
        doc = bulky()
        self.assertGreater(len(compact(doc)), 2 * 960 * 1024)
        run = self.start()
        got = self.prepare(run, doc)
        self.assertGreater(len(got["calls"]), 1)
        self.assertEqual(got["calls"][-1]["files"][-1]["path"], "status/index")
        self.make(got)
        self.assertTrue(self.ok("compare", "--run", run, *self.held("status"))["same"])

    def test_a_reader_can_tell_a_half_finished_publish(self):
        doc = bulky()
        run = self.start()
        self.publish(run, doc)
        got = self.prepare(run, dict(doc, as_of="2027-01-01T00:00:00Z"))
        self.store.call(got["calls"][0])
        done = self.script_run("compare", "--run", run, *self.held("status"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("another publish", done.stdout)
        latest = self.end(run)
        self.assertEqual((latest["outcome"], latest["status_as_of"]), ("failed", doc["as_of"]))

    def test_nothing_printed_holds_the_status(self):
        doc = fixture()
        run = self.start()
        with open(os.path.join(self.tmp, "s.json"), "w", encoding="utf-8") as f:
            f.write(printed(doc))
        out = self.script_run("status", "--run", run, "--none-stored", FAKE_STATUS=os.path.join(self.tmp, "s.json"))
        self.make(json.loads(out.stdout))
        done = self.script_run("published", "--run", run)
        same = self.script_run("compare", "--run", run, *self.held("status"))
        text = "".join(d.stdout + d.stderr for d in (out, done, same))
        for item in doc["queue"] + doc["loops"] + [c for l in doc["loops"] for c in l["concerns"]]:
            self.assertNotIn(item["title"], text)
        self.assertEqual(set(json.loads(out.stdout)), {"run", "as_of", "status", "calls"})
        self.assertEqual({k for c in json.loads(out.stdout)["calls"] for f in c["files"] for k in f},
                         {"op", "path", "file_path"})

    def test_when_the_status_cannot_be_derived_the_last_one_stays_and_the_check_in_says_why(self):
        run = self.start()
        self.publish(run, fixture())
        self.end(run)
        before = {k: v for k, v in self.store.docs.items() if k.startswith("status/")}
        run = self.start()
        done = self.script_run("status", "--run", run, *self.held("status"), FAKE_FAILS="1")
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assertIn("GitHub did not answer", done.stderr)
        self.assertEqual(self.script_run("published", "--run", run).returncode, 2)
        latest = self.end(run)
        self.assertEqual((latest["outcome"], latest["status_as_of"]), ("failed", None))
        self.assertIn("GitHub did not answer", latest["message"])
        self.assertEqual({k: v for k, v in self.store.docs.items() if k.startswith("status/")}, before)

    def test_a_status_too_large_to_store_writes_nothing_and_the_check_in_says_why(self):
        doc = fixture()
        doc["queue"][0]["title"] = "x" * STORE_LIMIT
        path = os.path.join(self.tmp, "s.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(printed(doc))
        run = self.start()
        done = self.script_run("status", "--run", run, "--none-stored", FAKE_STATUS=path)
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assertIn("queue", self.end(run)["message"])

    def test_other_output_than_a_status_is_a_clear_failure(self):
        run = self.start()
        path = os.path.join(self.tmp, "s.json")
        broken = fixture()
        del broken["loops"][0]["id"]
        for text in ("", "not json", "[]", "{}", printed(broken)):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            done = self.script_run("status", "--run", run, "--none-stored", FAKE_STATUS=path)
            with self.subTest(text[:20]):
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertNotIn("Traceback", done.stderr)

    def test_without_loop_status_beside_it_the_check_in_still_works(self):
        shutil.rmtree(os.path.join(self.tmp, "skills", "loop-status"))
        run = self.start()
        done = self.script_run("status", "--run", run, "--none-stored")
        self.assertEqual(done.returncode, 2)
        self.assertIn("loop-status is not installed", self.end(run)["message"])

    def test_a_check_that_stopped_shows_as_failed(self):
        run = self.start()
        self.assertEqual(self.end(run)["outcome"], "failed")
        run = self.start()
        self.publish(run, fixture())
        latest = self.end(run, "--failed", "The order's skill was refused.", "--message", "Ran 1 build.")
        self.assertEqual((latest["outcome"], latest["message"]),
                         ("failed", "The order's skill was refused. Ran 1 build."))

    def test_an_older_check_does_not_overwrite_a_newer_ones_check_in(self):
        old = self.start()
        latest = self.store.docs["runs/latest"]
        latest["data"] = dict(latest["data"], started_at="2099-01-01T00:00:00Z")
        self.assertEqual(self.end(old)["started_at"], "2099-01-01T00:00:00Z")
        self.assertIsNotNone(self.store.docs["runs/" + old]["data"]["finished_at"])

    def test_the_history_and_the_folders_stay_short(self):
        for i in range(30):
            self.store.docs["runs/20200101T0000%02dZ" % i] = {"version": 1, "data": {}}
        for _ in range(7):
            run = self.start()
        self.end(run)
        ids = self.store.ids("runs")
        self.assertEqual(len(ids), publish.KEEP_RUNS + 1)
        self.assertIn(run, ids)
        self.assertNotIn("20200101T000000Z", ids)
        self.assertEqual(len(os.listdir(os.path.join(self.repo, ".git", "loop-relay"))), publish.KEEP_FOLDERS)

    def test_the_checkout_stays_clean_from_a_subfolder_and_in_a_worktree(self):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "One")
        git(self.repo, "worktree", "add", "-q", os.path.join(self.tmp, "tree"))
        os.makedirs(os.path.join(self.repo, "sub"))
        for cwd in (os.path.join(self.repo, "sub"), os.path.join(self.tmp, "tree")):
            done = self.script_run("start", "--none-stored", cwd=cwd)
            self.assertEqual(done.returncode, 0, done.stderr)
            path = json.loads(done.stdout)["calls"][0]["files"][0]["file_path"]
            self.assertTrue(path.startswith(os.path.join(self.repo, ".git") + os.sep), path)
            left = subprocess.run(["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True)
            self.assertEqual(left.stdout, "")

    def test_versions_given_by_hand(self):
        got = self.ok("start", "--version", "runs/latest=7")
        writes = {f["path"]: f.get("ifVersion") for f in got["calls"][0]["files"]}
        self.assertEqual(writes, {"runs/latest": 7, "runs/" + got["run"]: None})
        self.assertEqual(self.script_run("start", "--version", "status/index=7").returncode, 2)

    def test_misuse_exits_2(self):
        for args in (["start"], ["start", "--none-stored", "--stored", "x"], ["end", "--run", "../x", "--none-stored"],
                     ["status", "--run", "20200101T000000Z", "--none-stored"], ["start", "--stored", "no-such-file"],
                     ["start", "--none-stored", "--repo", self.tmp], ["merge"]):
            done = self.script_run(*args, GIT_CEILING_DIRECTORIES=os.path.dirname(self.tmp))
            with self.subTest(args):
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertNotIn("Traceback", done.stderr)


class QuietTest(CheckCase):
    """phone-relay/quiet-checks."""

    def setUp(self):
        super().setUp()
        run = self.start()
        self.publish(run, fixture())
        self.end(run)
        self.before = copy.deepcopy(self.store.docs)

    def order(self, name="o1", **changes):
        data = dict({"schema_version": 1, "kind": "build", "target": "report-pipeline/exporter", "choice": None, "note": "",
                     "queued_at": "2026-10-20T15:10:00Z", "state": "queued", "taken_at": None, "finished_at": None,
                     "result": None}, **changes)
        self.store.docs["orders/" + name] = {"version": 1, "data": data}

    def quiet_run(self, doc=None, *more, **env):
        path = os.path.join(self.tmp, "next.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(printed(doc or dict(fixture(), as_of="2026-10-23T10:00:00Z")))
        args = ["--orders", self.store.list("orders")] if self.store.ids("orders") else ["--no-orders"]
        return self.script_run("quiet", "--runs", self.store.list("runs"), "--status", self.store.list("status"),
                               *args, *more, **dict({"FAKE_STATUS": path}, **env))

    def quiet(self, *args, **env):
        done = self.quiet_run(*args, **env)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)

    def refused(self, word, *args, **env):
        got = self.quiet(*args, **env)
        self.assertEqual((got["quiet"], set(got)), (False, {"quiet", "because"}))
        self.assertRegex(got["because"], word)

    def test_nothing_new_stores_the_check_in_alone(self):
        got = self.quiet()
        self.assertTrue(got["quiet"])
        self.assertEqual(len(got["calls"]), 1)
        self.make(got)
        changed = {p for p in self.store.docs if self.store.docs[p] != self.before.get(p)}
        self.assertEqual(changed, {"runs/latest", "runs/" + got["run"]})
        latest = self.store.docs["runs/latest"]["data"]
        self.assertEqual((latest["outcome"], latest["status_as_of"]), ("done", "2026-10-23T10:00:00Z"))
        self.assertIsNotNone(latest["finished_at"])
        self.assertEqual(publish.orders.errors(latest, "run"), [])
        self.assertTrue(self.quiet()["quiet"], "one quiet check may follow another")

    def test_orders_that_have_ended_and_their_cancels_do_not_count(self):
        ended = {"taken_at": "2026-10-20T15:11:00Z", "finished_at": "2026-10-20T15:12:00Z", "result": {"text": "x", "links": []}}
        for i, state in enumerate(("done", "stopped", "interrupted", "out_of_date", "cancelled")):
            self.order("o%d" % i, state=state, **ended)
        self.store.docs["orders/c1"] = {"version": 1, "data": {"schema_version": 1, "cancels": "o4", "cancelled_at": "2026-10-20T15:11:00Z"}}
        self.assertTrue(self.quiet()["quiet"])

    def test_an_order_that_waits_or_is_being_worked_on_is_not_quiet(self):
        cancel = {"version": 1, "data": {"schema_version": 1, "cancels": "o1", "cancelled_at": "2026-10-20T15:11:00Z"}}
        recent = publish.now()
        for name, change, more in [("queued", {}, {}), ("taken back", {}, {"orders/c1": cancel}),
                                   ("taken long ago", {"state": "taken", "taken_at": "2026-10-20T15:11:00Z"}, {}),
                                   ("taken just now", {"state": "taken", "taken_at": recent}, {}), ("unreadable", {"state": "new"}, {})]:
            with self.subTest(name):
                self.store.docs = copy.deepcopy(self.before)
                self.order(**change)
                self.store.docs.update(copy.deepcopy(more))
                self.refused("order")

    def test_any_change_of_the_status_is_not_quiet(self):
        def main(d): d["main"]["sha"] = "f" * 40
        def ci(d): d["main"]["ci"] = "failure"
        def gone(d): d["loops"].pop()
        def item(d): d["queue"].pop()
        def step(d): d["agents_can_start"].reverse()
        def concern(d): d["loops"][0]["concerns"][0]["state"] = "stale"
        def unread(d): d["missing"] = d["missing"] + [{"fact": "pull requests", "error": "502"}]
        for change in (main, ci, gone, item, step, concern, unread):
            with self.subTest(change.__name__):
                doc = dict(fixture(), as_of="2026-10-23T10:00:00Z")
                change(doc)
                self.refused("status", doc)

    def test_a_page_that_does_not_hold_one_whole_status_is_not_quiet(self):
        part = next(p for p in self.before if p.startswith("status/loop."))
        for name, change in [("a part is gone", lambda d: d.pop(part)), ("a part is of another publish", lambda d: d[part]["data"].update(as_of="2026-01-01T00:00:00Z")),
                             ("a part too many", lambda d: d.update({"status/loop.old": copy.deepcopy(d[part])})),
                             ("a part without its text", lambda d: d[part].update(data=None))]:
            with self.subTest(name):
                self.store.docs = copy.deepcopy(self.before)
                change(self.store.docs)
                self.refused("status")

    def test_another_check_under_way_or_a_failed_one_is_not_quiet(self):
        for outcome in ("running", "failed"):
            with self.subTest(outcome):
                self.store.docs = copy.deepcopy(self.before)
                self.store.docs["runs/latest"]["data"]["outcome"] = outcome
                self.refused("check")
        self.store.docs = copy.deepcopy(self.before)
        del self.store.docs["runs/latest"]
        self.refused("check")

    def test_what_cannot_be_told_is_an_error_and_leaves_nothing_behind(self):
        folders = os.listdir(os.path.join(self.repo, ".git", "loop-relay"))
        done = self.quiet_run(FAKE_FAILS="1")
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assertIn("GitHub did not answer", done.stderr)
        lists = [self.store.list("runs"), self.store.list("status")]
        for args in ([], ["--orders", os.path.join(self.tmp, "none")], ["--no-orders", "--orders", lists[0]]):
            with self.subTest(args):
                done = self.script_run("quiet", "--runs", lists[0], "--status", lists[1], *args)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.quiet(dict(fixture(), queue=[]))
        self.assertEqual(os.listdir(os.path.join(self.repo, ".git", "loop-relay")), folders)

    def test_nothing_printed_holds_the_status_or_an_order(self):
        self.order(note="private words")
        got = self.quiet_run(dict(fixture(), queue=[])).stdout
        self.assertNotIn("private words", got)
        self.assertNotIn(fixture()["queue"][0]["title"], got)

    def test_a_write_loses_to_a_check_that_started_meanwhile(self):
        got = self.quiet()
        self.start()
        with self.assertRaises(AssertionError):
            self.make(got)

    def test_a_full_check_after_quiet_ones_works_and_shortens_the_history(self):
        for i in range(publish.KEEP_RUNS + 2):
            self.store.docs["runs/202501%02dT000000Z" % (i + 1)] = copy.deepcopy(self.before["runs/latest"])
        self.make(self.quiet())
        run = self.start()
        self.publish(run, dict(fixture(), queue=[]))
        self.assertEqual(self.end(run)["outcome"], "done")
        self.assertLessEqual(len(self.store.ids("runs")), publish.KEEP_RUNS + 1)


class ListingTest(unittest.TestCase):
    """What db_list saves: its description gives the fields, not the file's layout."""

    ROWS = [{"id": "index", "version": 3, "data": {"id": "x", "version": 9}}, {"id": "loop.a", "version": 1,
                                                                             "tooLarge": True}]
    WANT = {"index": 3, "loop.a": 1}

    def versions(self, text):
        docs, more = publish.listing(text)
        return {k: v["version"] for k, v in docs.items()}, more

    def test_every_likely_layout_is_read(self):
        lines = "\n".join(json.dumps(r) for r in self.ROWS)
        for text in (lines, json.dumps(self.ROWS), json.dumps({"documents": self.ROWS, "count": 2}, indent=2),
                     '{"count": 2, "nextCursor": ""}\n<untrusted-document-x>\n%s\n</untrusted-document-x>\nNote' % lines):
            with self.subTest(text[:30]):
                self.assertEqual(self.versions(text), (self.WANT, False))
        self.assertEqual(self.versions('{"count": 0, "nextCursor": null}'), ({}, False))

    def test_another_page_is_noticed(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for i, (row, cursor) in enumerate(zip(self.ROWS, ("next", None))):
                paths.append(os.path.join(tmp, str(i)))
                with open(paths[-1], "w", encoding="utf-8") as f:
                    f.write(json.dumps({"count": 1, "nextCursor": cursor, "documents": [row]}))

            class Args:
                stored = paths
            self.assertEqual({k: v["version"] for k, v in publish.stored(Args, "status").items()}, self.WANT)
            Args.stored = paths[:1]
            with self.assertRaisesRegex(publish.Problem, "another page"):
                publish.stored(Args, "status")

    def test_what_is_not_a_list_is_refused(self):
        for text in ("", "hello", "{}", '{"id": "a b", "version": 1}', '{"id": "a", "version": 0}',
                     '{"id": "a", "version": true}', '{"count": 2}\n{"id": "a", "version": 1}',
                     '{"id": "a", "version": 1}\n{"id": "b", "ver', '[{"id": "a"}]'):
            with self.subTest(text), self.assertRaises(publish.Problem):
                publish.listing(text)


class ReferenceTest(unittest.TestCase):
    def test_the_steps_use_the_commands_there_are(self):
        with open(os.path.join(SKILL_DIR, "references", "publish.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(set(re.findall(r"publish\.py ([a-z]+)", text)), set(publish.COMMANDS) - {"quiet"})
        used = [re.search(r"publish\.py %s" % c, text).start() for c in ("start", "status", "published", "end")]
        self.assertEqual(used, sorted(used))
        for word in ("as_file: true", "--none-stored", "as_of", "version"):
            self.assertIn(word, text)

    def test_the_skill_looks_for_a_quiet_check_before_anything_else(self):
        with open(os.path.join(SKILL_DIR, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(re.findall(r"publish\.py ([a-z]+)", text), ["quiet"])
        steps = text[text.index("## Before a check"):]
        self.assertLess(steps.index("publish.py quiet"), steps.index("## A check"))
        self.assertNotIn("references/", steps[:steps.index("## A check")])
        for word in ("--runs", "--status", "--orders", "--no-orders", "as_file: true"):
            self.assertIn(word, steps)


if __name__ == "__main__":
    unittest.main()
