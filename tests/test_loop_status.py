"""Tests for plugin/skills/loop-status/scripts/loop_status.py, the loop-status derivation as one script.

command-center/status-derivation:
- C1: given the same facts, the script derives the state the derivation table in loop-status's SKILL.md gives, for
  every concern and loop, including unknown. TableTest has one case per row of the table and per definition under
  it (serves, current HOLDS, `@?`, unknown, a pull request merged in another repository per command-center/D19,
  and a claim that holds by CI on main at rung 5). WorldTest derives a whole fixture world (tests/fixtures/
  loop_status/) holding every row at once, and checks it against expected.json, worked out by hand from the table.
  SkillTest checks that the script's states are exactly the table's, so the two cannot drift apart.
- C2: every document derived here, in every test, validates against status.schema.json (with the small validator
  of tests/test_status_schema.py), and every concern carries its reason and the facts it came from.
- C3: gathering is separate from deriving. WorldTest builds the world twice: as a real git repository with a bare
  origin and a fake gh, which loop_status.py gathers from, and as a facts document supplied directly, the way the
  status service supplies one, whose git questions an independent commit graph answers. Both give the same
  document, and so do the command line's default, `gather` then `derive --facts`, and stdin.

command-center/addressed-to-people (tests/test_addressing.py has the rest):
- C1 to C3 through the whole world: every queue item carries its gate, the one person it waits on and the loop's
  members (expected.json), a ship is split into one item per gate plus deploy, and LOOP.md §2 naming no keys is one
  drift line. Gathered and supplied facts agree on all of it.

command-center/status-people (tests/test_addressing.py has the rest):
- C1 through the whole world: each loop names its owner (its front matter's, else LOOP.md §1's) and members
  (expected.json), and the command line's --json and supplied facts, the way the status service derives, agree.

command-center/needs-proven:
- C1: a concern that nothing has been built for yet is blocked while one of its needs is not met, and a need is met
  once its work is on main and each of its claims holds on some LOOP.md §3 environment (command-center/D50).
  NeedsTest has a need proven only on a local row, only by CI on main, only on staging, one whose touches changed
  after its HOLDS, and one with a claim unproven. The world has a need met below its ships-to (search/alerts) and
  one whose HOLDS went stale (search/feeds), so gathered and supplied facts are compared on both.
- C2: a blocked concern's reason names each unmet need and its claims without a HOLDS anywhere, its next step is
  the /loop-prove that would prove one, and that command is among what agents can start now.
- C3: that /loop-prove names only one of the need's own rows (needs-proven/D1): main for ships-to: main, otherwise
  a row listed no higher than ships-to with the same part after the /. With one row per service, the runner's row
  serves a commit holding the status service's need, and the board never names it (NeedsTest). When none of its
  own rows serves the need, the blocked concern's next step is the need's own, and no agent is sent to prove it
  (D2). SkillTest checks that the table defines a concern's own rows.

long-session/status-reads-loop-branch (LongSessionTest, and the world's imports loop):
- C1: in a loop with `mode: long-session`, a concern whose PR merged into `loop/<loop>` with an independent HOLDS for
  every claim and no blocking finding, and none of whose work is on main, is integrated, and a need on it in the same
  loop is met (long-session/D4). One merged without the verdicts, one only on its own branch, and the same facts in a
  loop without the mode derive as before; the loop branch and its graduation merge are never a concern's work. The
  world gathers `loop/imports` from a real origin and #15's base from the fake gh, and supplies the same facts.
- C2: staging serving the head of `loop/<loop>` is that loop's integration run; another loop branch served, a loop
  branch beyond staging, and two on staging at once are findings (D9); a commit on no branch is neither.
- C3: once on main, a covered claim without a staging HOLDS at a commit on main and an uncovered claim are named gaps
  (D10), and a squash-merged loop branch is drift (D12, D16).

Nothing here touches a network or a real account: git runs on temporary repositories, gh is
tests/fixtures/loop_status/fake_gh.py placed first on PATH, and the served-commit commands read local files.

Run from the repository root: python3 -m unittest discover -s tests -v
"""

import copy
import datetime
import fnmatch
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_status_schema import Validator, derivation_table_states, loop_states_in_step_5, recommendation_problems  # noqa: E402

ROOT = os.path.dirname(HERE)
SKILL_DIR = os.path.join(ROOT, "plugin", "skills", "loop-status")
SCRIPT = os.path.join(SKILL_DIR, "scripts", "loop_status.py")
SCHEMA = os.path.join(SKILL_DIR, "scripts", "status.schema.json")
SKILL = os.path.join(SKILL_DIR, "SKILL.md")
FIXTURES = os.path.join(HERE, "fixtures", "loop_status")
FAKE_GH = os.path.join(FIXTURES, "fake_gh.py")

_spec = importlib.util.spec_from_file_location("loop_status", SCRIPT)
ls = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ls)

with open(SCHEMA, encoding="utf-8") as _f:
    VALIDATOR = Validator(json.load(_f))

PROJECT = "example/reports"
AS_OF = "2026-10-21T09:00:00Z"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_document(test, doc):
    """C2, for every document any test derives: it validates, and each concern says why and from what."""
    test.assertEqual(VALIDATOR.errors(doc), [], "the derived document does not validate")
    test.assertEqual(recommendation_problems(doc), [])
    for loop in doc["loops"]:
        test.assertTrue(loop["reason"], loop["id"])
        if loop["state"] == "unknown":
            test.assertIn("cannot be read", loop["reason"] + " " + str(loop["next"]), loop["id"])
        for concern in loop["concerns"]:
            inputs = concern["inputs"]
            test.assertTrue(concern["reason"], concern["id"])
            test.assertEqual(inputs["main"], doc["main"]["sha"], concern["id"])
            test.assertEqual(inputs["served"]["environment"], concern["contract"]["ships_to"], concern["id"])
            if concern["state"] == "unknown":
                test.assertTrue(inputs.get("missing"), "%s is unknown but names no missing fact" % concern["id"])


def states(doc):
    return {"%s/%s" % (loop["id"], c["id"]): c["state"] for loop in doc["loops"] for c in loop["concerns"]}


def concern(doc, ref):
    loop_id, concern_id = ref.split("/")
    loop = next(l for l in doc["loops"] if l["id"] == loop_id)
    return next(c for c in loop["concerns"] if c["id"] == concern_id)


def loop_of(doc, loop_id):
    return next(l for l in doc["loops"] if l["id"] == loop_id)


# --- An independent model of the commit graph, for supplied facts --------------------------------------------------

def pathspec_matches(spec, path):
    """git's default pathspec matching: a prefix at a directory boundary, or a wildcard pattern."""
    if any(c in spec for c in "*?["):
        return fnmatch.fnmatchcase(path, spec)
    spec = spec.rstrip("/")
    return path == spec or path.startswith(spec + "/")


class Graph:
    """Commits with their parents and the files each one changes, answering the git questions the derivation asks
    the way git would, without git. This is the stand-in for a caller such as the status service, which answers
    them from the forge's API instead."""

    def __init__(self):
        self.commits = {}  # sha -> {"index", "parents", "files", "message"}

    def add(self, sha, parents, files, message=""):
        self.commits[sha] = {"index": len(self.commits), "parents": list(parents), "files": list(files),
                             "message": message}

    def resolve(self, ref):
        if ref in self.commits:
            return ref
        found = [sha for sha in self.commits if sha.startswith(ref)] if len(ref) >= 4 else []
        return found[0] if len(found) == 1 else None

    def ancestors(self, sha):
        seen, todo = set(), [sha]
        while todo:
            c = todo.pop()
            if c not in seen:
                seen.add(c)
                todo.extend(self.commits[c]["parents"])
        return seen

    def answer(self, query):
        def unknown(ref):
            return {"query": query, "value": None, "error": "fatal: Not a valid commit name %s" % ref}

        kind = query["kind"]
        if kind == "ancestor":
            a, b = self.resolve(query["commit"]), self.resolve(query["of"])
            if a is None or b is None:
                return unknown(query["commit"] if a is None else query["of"])
            return {"query": query, "value": a in self.ancestors(b), "error": None}
        if kind == "changes":
            a, b = self.resolve(query["from"]), self.resolve(query["to"])
            if a is None or b is None:
                return unknown(query["from"] if a is None else query["to"])
            between = self.ancestors(b) - self.ancestors(a)
            hits = [sha for sha in between if len(self.commits[sha]["parents"]) == 1
                    and any(pathspec_matches(p, f) for p in query["paths"] for f in self.commits[sha]["files"])]
            hits.sort(key=lambda sha: -self.commits[sha]["index"])
            return {"query": query, "value": hits, "error": None}
        if kind == "merge_base":
            a, b = self.resolve(query["a"]), self.resolve(query["b"])
            if a is None or b is None:
                return unknown(query["a"] if a is None else query["b"])
            common = self.ancestors(a) & self.ancestors(b)
            best = max(common, key=lambda sha: self.commits[sha]["index"])
            return {"query": query, "value": best, "error": None}
        raise AssertionError("a query the graph does not know: %r" % query)


def answer_all(facts, graph, foreign):
    """Answer every question the derivation asks, round after round, as a supplying caller would."""
    facts.setdefault("answers", [])
    for _ in range(10):
        pending = ls.pending_queries(facts)
        if not pending:
            return facts
        for query in pending:
            repo = query["repository"]
            if repo == facts["project"]:
                facts["answers"].append(graph.answer(query))
            else:
                on_main = foreign.get(repo, {}).get("on_main", [])
                facts["answers"].append({"query": query, "value": any(s.startswith(query["commit"]) for s in on_main),
                                         "error": None})
    raise AssertionError("the derivation kept asking new questions")


def gh_pr(repository, spec, sha_of):
    """A pull request as gh pr list --json prints it."""
    merge = spec.get("merge_sha") or (sha_of(spec["merge"]) if spec.get("merge") else None)
    return {
        "number": spec["number"],
        "title": spec["title"],
        "headRefName": spec["head"],
        "baseRefName": spec["base"],
        "state": spec["state"],
        "isDraft": spec["draft"],
        "mergeCommit": {"oid": merge} if merge else None,
        "body": spec["body"],
        "mergedAt": spec.get("merged_at", "2026-10-02T00:00:00Z") if spec["state"] == "MERGED" else None,
        "url": "https://github.com/%s/pull/%d" % (repository, spec["number"]),
        "statusCheckRollup": [{"__typename": "CheckRun", "name": "check", "workflowName": "check",
                               "status": "COMPLETED", "conclusion": spec["checks"]}],
        "files": [{"path": p, "additions": 1, "deletions": 0} for p in spec["files"]],
    }


# --- The fixture world, as a real repository -----------------------------------------------------------------------

GIT_ENV = {
    "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
}
TEMPLATE = re.compile(r"\{sha:([A-Za-z0-9_-]+)\}")


def run_git(cwd, *args, env=None):
    full = dict(os.environ)
    full.update(GIT_ENV)
    full.update(env or {})
    r = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True, text=True, env=full)
    if r.returncode:
        raise AssertionError("git %s failed: %s" % (" ".join(args), r.stderr))
    return r.stdout.strip()


class World:
    """world.json built as a repository at <tmp>/work with a bare origin at <tmp>/origin.git, a fake gh on PATH,
    and the served files the fixture's served-commit commands read."""

    def __init__(self, tmp):
        self.tmp = tmp
        self.spec = load(os.path.join(FIXTURES, "world.json"))
        self.work = os.path.join(tmp, "work")
        self.origin = os.path.join(tmp, "origin.git")
        self.names = {}
        self.order = []  # full shas, in creation order
        self.graph = Graph()
        self.tick = 0
        self.files = {}  # what the project tree renders to on main: path -> text

    def sha(self, name):
        return self.names[name]

    def short(self, name):
        return self.names[name][:7]

    def git(self, *args, env=None):
        return run_git(self.work, *args, env=env)

    def dated(self):
        self.tick += 1
        stamp = "%d +0000" % (1791900000 + 60 * self.tick)  # 2026-10-13, days before the world's as_of
        return {"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}

    def ref(self, name):
        return self.names.get(name, name)

    def checkout(self, branch):
        if self.order:  # nothing to check out before the first commit
            self.git("checkout", "-q", branch)

    def render(self, tree):
        base = os.path.join(FIXTURES, tree)
        out = {}
        for folder, _, names in os.walk(base):
            for n in sorted(names):
                path = os.path.join(folder, n)
                rel = os.path.relpath(path, base).replace(os.sep, "/")
                with open(path, encoding="utf-8") as f:
                    out[rel] = TEMPLATE.sub(lambda m: self.short(m.group(1)), f.read())
        return out

    def write(self, files):
        for rel, text in files.items():
            path = os.path.join(self.work, rel)
            if text is None:
                os.remove(path)
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)

    def record(self, name):
        sha = self.git("rev-parse", "HEAD")
        parents = self.git("rev-list", "--parents", "-n", "1", sha).split()[1:]
        files = self.git("diff-tree", "--no-commit-id", "--name-only", "-r", sha).split() if len(parents) == 1 else []
        message = self.git("log", "-1", "--format=%B", sha)
        self.names[name] = sha
        self.order.append(sha)
        self.graph.add(sha, parents, files, message)

    def build(self):
        os.makedirs(self.work)
        self.git("init", "-q", "-b", "main")
        self.git("config", "commit.gpgsign", "false")
        for step in self.spec["steps"]:
            if "tree" in step:
                self.checkout("main")
                rendered = self.render(step["tree"])
                if step["tree"] == "project":
                    self.files = rendered
                self.write(rendered)
                self.git("add", "-A")
                self.git("commit", "-q", "-m", step["message"], env=self.dated())
                self.record(step["commit"])
            elif "commit" in step:
                self.checkout(step.get("on", "main"))
                self.write(step.get("files", {}))
                for rel, text in step.get("append", {}).items():
                    with open(os.path.join(self.work, rel), "a", encoding="utf-8") as f:
                        f.write(text)
                self.git("add", "-A")
                self.git("commit", "-q", "-m", step["message"], env=self.dated())
                self.record(step["commit"])
            elif "merge" in step:
                self.git("checkout", "-q", step.get("into", "main"))
                self.git("merge", "-q", "--no-ff", "-m", step["message"], step["from"], env=self.dated())
                self.record(step["merge"])
            elif "branch" in step:
                self.git("branch", step["branch"], self.ref(step["at"]))
            elif "label" in step:
                self.names[step["label"]] = self.git("rev-parse", step["at"])
            else:
                raise AssertionError("unknown step %r" % step)
        self.git("checkout", "-q", "main")
        self.main = self.git("rev-parse", "main")
        run_git(self.tmp, "init", "-q", "--bare", "-b", "main", self.origin)
        self.git("remote", "add", "origin", self.origin)
        self.git("push", "-q", "origin", "main", *self.spec["branches"])
        for number, name in self.spec["pull_refs"].items():
            self.git("push", "-q", "origin", "%s:refs/pull/%s/head" % (self.sha(name), number))
        self.git("fetch", "-q", "origin")
        os.makedirs(os.path.join(self.work, "served"))
        for env, name in self.spec["served"].items():
            with open(os.path.join(self.work, "served", env), "w") as f:
                f.write(self.sha(name) + "\n")
        self.setup_gh(authenticated=True)

    # The forge.

    def gh_prs(self, repository):
        if repository == PROJECT:
            specs = self.spec["pull_requests"]
        else:
            specs = self.spec["other_repositories"][repository]["pull_requests"]
        return [gh_pr(repository, s, self.sha) for s in specs]

    def setup_gh(self, authenticated, **state):
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin, exist_ok=True)
        shim = os.path.join(self.bin, "gh")
        with open(shim, "w") as f:
            f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, FAKE_GH))
        os.chmod(shim, 0o755)
        repositories = {PROJECT: {"pull_requests": self.gh_prs(PROJECT), "default_branch": "main",
                                  "runs": {self.main: [{"status": "completed", "conclusion": self.spec["checks_on_main"],
                                                        "workflowName": "check", "name": "check"}]}}}
        for name, other in self.spec["other_repositories"].items():
            repositories[name] = {"pull_requests": self.gh_prs(name), "default_branch": other["default_branch"],
                                  "on_main": other["on_main"]}
        self.gh_state = os.path.join(self.tmp, "gh-state.json")
        self.gh_log = os.path.join(self.tmp, "gh-calls.jsonl")
        with open(self.gh_state, "w") as f:
            json.dump(dict(state, authenticated=authenticated, repositories=repositories), f)
        open(self.gh_log, "w").close()

    def env(self):
        env = dict(os.environ)
        env.update(GIT_ENV)
        env["PATH"] = self.bin + os.pathsep + env.get("PATH", "")
        env["FAKE_GH_STATE"] = self.gh_state
        env["FAKE_GH_LOG"] = self.gh_log
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "GH_REPO", "GH_HOST"):
            env.pop(key, None)
        return env

    def gh_calls(self):
        with open(self.gh_log) as f:
            return [json.loads(line) for line in f if line.strip()]

    # The terminal's way: gather from the repository.

    def gather(self):
        return ls.gather(self.work, project=PROJECT, as_of=self.spec["as_of"], env=self.env())

    def cli(self, *args, stdin=None):
        return subprocess.run([sys.executable, SCRIPT] + list(args), cwd=self.work, env=self.env(),
                              capture_output=True, text=True, input=stdin)

    # The status service's way: supply the facts, and answer the git questions without git.

    def supplied(self):
        loop_md = self.files["LOOP.md"]
        served = {"main": self.main}
        served.update({env: self.sha(name) for env, name in self.spec["served"].items()})
        environments = []
        for row in ls.environment_rows(loop_md):
            if row["error"]:
                environments.append({"name": row["name"], "served": None, "error": row["error"]})
            else:
                environments.append({"name": row["name"], "served": served[row["name"]], "error": None})
        on_main = self.graph.ancestors(self.main)
        trailers, merges = [], []
        for sha in reversed(self.order):
            if sha not in on_main:
                continue
            refs = re.findall(r"(?m)^Concern: (\S+)$", self.graph.commits[sha]["message"])
            if refs:
                trailers.append({"sha": sha, "concerns": refs})
        first_parent, sha = [], self.main
        while sha:
            first_parent.append(sha)
            parents = self.graph.commits[sha]["parents"]
            sha = parents[0] if parents else None
        for sha in first_parent:
            subject = self.graph.commits[sha]["message"].splitlines()[0]
            if subject.startswith("Merge pull request #"):
                merges.append({"sha": sha, "subject": subject})
        heads = {"main": self.main}
        heads.update({b: self.git("rev-parse", b) for b in self.spec["branches"]})
        facts = {
            "facts_version": ls.FACTS_VERSION,
            "project": PROJECT,
            "as_of": self.spec["as_of"],
            "files": {p: t for p, t in self.files.items() if p == "LOOP.md" or p.startswith("docs/loops/")},
            "main": {"branch": "main", "sha": self.main, "error": None},
            "ci": {"commit": self.main, "state": self.spec["checks_on_main"], "error": None},
            "environments": environments,
            "pull_requests": [{"repository": r, "items": [ls.normalize_pr(p, r) for p in self.gh_prs(r)],
                               "error": None} for r in [PROJECT] + sorted(self.spec["other_repositories"])],
            "branches": {"heads": heads, "error": None},
            "trailers": {"commits": trailers, "error": None},
            "merges": {"commits": merges, "error": None},
            "repositories": [{"repository": r, "default_branch": o["default_branch"], "error": None}
                             for r, o in sorted(self.spec["other_repositories"].items())],
            "loop_document_checks": [{"repository": PROJECT, "number": 9, "head": self.sha("record-1"), "ok": False,
                                      "failures": ["FAIL: changes a file outside docs/loops/: LOOP.md"],
                                      "error": None}],
            "answers": [],
        }
        return answer_all(facts, self.graph, self.spec["other_repositories"])


@unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "needs git and sh")
class WorldTest(unittest.TestCase):
    """C1 for the whole fixture world at once, and C3: gathered and supplied facts give the same document."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="loop-status-world-")
        cls.world = World(cls.tmp)
        cls.world.build()
        cls.expected = load(os.path.join(FIXTURES, "expected.json"))
        cls.facts = cls.world.gather()
        cls.doc = ls.derive(cls.facts)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_document_validates(self):
        check_document(self, self.doc)

    def test_every_concern_gets_the_tables_state(self):
        self.assertEqual(states(self.doc), self.expected["concerns"])

    def test_every_loop_gets_step_5s_state(self):
        self.assertEqual({l["id"]: l["state"] for l in self.doc["loops"]}, self.expected["loops"])

    def test_every_loop_names_its_owner_and_members(self):
        # status-people C1: reports has owner: and members:, the rest fall back to LOOP.md §1's owner.
        got = {l["id"]: {"owner": l["owner"], "members": l["members"]} for l in self.doc["loops"]}
        self.assertEqual(got, self.expected["people"])

    def test_the_world_holds_every_state(self):
        found = set(states(self.doc).values())
        self.assertEqual(found, set(ls.CONCERN_STATES))
        self.assertEqual({l["state"] for l in self.doc["loops"]}, set(ls.LOOP_STATES))

    def test_the_queue_is_every_kind_most_unblocking_first(self):
        # And each item addressed (addressed-to-people C1 to C3): its gate, the one person it waits on, and the
        # loop's members, who see it.
        got = [{k: i[k] for k in ("id", "kind", "unblocks", "gate", "waits_on", "visible_to")}
               for i in self.doc["queue"]]
        self.assertEqual(got, self.expected["queue"])

    def test_agents_can_start(self):
        self.assertEqual(self.doc["agents_can_start"], self.expected["agents_can_start"])

    def test_drift(self):
        self.assertEqual(sorted(d["where"] for d in self.doc["drift"]), self.expected["drift"])

    def test_every_unfinished_concern_leads_to_someone(self):
        """owner-queue C3, over every row of the table at once."""
        self.assertEqual(leads_to_no_one(self.doc), [])

    def test_missing_facts(self):
        self.assertEqual([m["fact"] for m in self.doc["missing"]], self.expected["missing"])

    def test_inputs_name_the_facts(self):
        scheduler = concern(self.doc, "reports/scheduler")
        self.assertEqual(scheduler["inputs"]["served"], {
            "environment": "production", "commit": self.world.sha("worker-merge"), "error": None, "serves": False})
        self.assertEqual(scheduler["inputs"]["commits"], [self.world.sha("scheduler-1")])
        self.assertEqual([(p["number"], p["on_main"]) for p in scheduler["inputs"]["prs"]], [(4, True)])
        self.assertEqual(scheduler["inputs"]["branch"], {"name": "reports/scheduler", "exists": False})
        audit = concern(self.doc, "reports/audit-trail")
        self.assertEqual(audit["inputs"]["served"]["serves"], None)
        self.assertIn("TODO(owner)", audit["inputs"]["served"]["error"])
        self.assertTrue(any("sandbox" in m for m in audit["inputs"]["missing"]))

    def test_the_question_item_carries_what_questions_py_reads(self):
        item = next(i for i in self.doc["queue"] if i["id"] == "reports/dashboard/Q1")
        self.assertEqual(item["detail"]["options"][0]["text"], "The reports database")
        self.assertEqual(item["detail"]["recommendation"], "The reports database")
        self.assertEqual(item["detail"]["default"],
                         "The reports database, until the page needs more than one sample a minute")
        self.assertEqual(item["detail"]["blocks"], ["C1"])
        prose = next(i for i in self.doc["queue"] if i["id"] == "reports/Q2")
        self.assertEqual((prose["detail"]["options"], prose["detail"]["recommendation"]), ([], None))

    def test_the_read_only_items_carry_their_facts(self):
        items = {i["id"]: i for i in self.doc["queue"]}
        proof = items["reports/queue/C2"]["detail"]
        self.assertEqual((proof["environment"], proof["missing"], proof["supplied_by"], proof["command"]),
                         ("staging", "a 10,000-job load on staging", "the owner", "/loop-prove reports/queue staging"))
        worker = items["reports/worker/C2"]["detail"]
        self.assertEqual((worker["contradicts"], worker["escalates"]), ("reports/D1", True))
        self.assertEqual(worker["evidence"]["verdict"], "CONTRADICTS")
        importer = items["reports/importer/C1"]["detail"]
        self.assertFalse(importer["escalates"])
        self.assertIsNone(importer["evidence"]["commit"])
        refused = items["example/reports#9"]["detail"]
        self.assertEqual(refused["failures"], ["FAIL: changes a file outside docs/loops/: LOOP.md"])
        ship = items["ship/production"]["detail"]
        self.assertEqual(ship, {"environment": "production", "manual_steps": []})
        secrets = items["ship/production/secrets"]["detail"]
        self.assertEqual(secrets, {"environment": "production", "manual_steps": [
            "the SMTP password in production's secret store (the owner sets it; gates: secrets)"]})

    def test_a_need_is_met_once_proven_below_its_ships_to(self):
        # needs-proven C1 and C2, through gathered and supplied facts alike (command-center/D50).
        alerts = concern(self.doc, "search/alerts")
        self.assertIn("reports/scheduler, which it needs, is proven: C1 HOLDS rung 1 on staging @%s"
                      % self.world.short("staging-build"), alerts["reason"])
        feeds = concern(self.doc, "search/feeds")
        self.assertIn("reports/metrics, which it needs, is stale, and not yet proven on any environment: C1 held on "
                      "staging @%s, but src/metrics.py changed since" % self.world.short("metrics-merge"),
                      feeds["reason"])
        self.assertEqual(feeds["next"], "/loop-prove reports/metrics staging")

    def test_a_long_session_loop_reads_its_branch(self):
        # long-session/status-reads-loop-branch C1, through gathered and supplied facts alike: the branch loop/imports
        # comes from git for-each-ref, and #15's base from the forge.
        integration = loop_of(self.doc, "imports")["integration"]
        self.assertEqual(integration, {"branch": "loop/imports", "head": self.world.sha("parser-merge"),
                                       "on_main": False, "runs": [], "gaps": []})
        self.assertIn("#15 merged into loop/imports with an independent HOLDS for C1",
                      concern(self.doc, "imports/parser")["reason"])
        self.assertIn("imports/parser, which it needs, is integrated", concern(self.doc, "imports/storage")["reason"])

    # C3.

    def test_supplied_facts_give_the_same_document(self):
        supplied = self.world.supplied()
        self.assertEqual(ls.derive(supplied), self.doc)

    def test_a_facts_document_derives_the_same_after_a_round_trip(self):
        self.assertEqual(ls.derive(json.loads(json.dumps(self.facts))), self.doc)

    def test_the_command_line_gives_the_same_document_every_way(self):
        args = ["--project", PROJECT, "--as-of", self.world.spec["as_of"]]
        both = self.world.cli("--json", *args)
        self.assertEqual(both.returncode, 0, both.stderr)
        self.assertEqual(json.loads(both.stdout), self.doc)
        gathered = self.world.cli("gather", *args)
        self.assertEqual(gathered.returncode, 0, gathered.stderr)
        path = os.path.join(self.tmp, "facts.json")
        with open(path, "w") as f:
            f.write(gathered.stdout)
        derived = self.world.cli("derive", "--facts", path, "--json")
        self.assertEqual(derived.returncode, 0, derived.stderr)
        self.assertEqual(json.loads(derived.stdout), self.doc)
        piped = self.world.cli("derive", "--facts", "-", "--json", stdin=gathered.stdout)
        self.assertEqual(json.loads(piped.stdout), self.doc)
        board = self.world.cli("derive", "--facts", path)
        self.assertEqual(board.stdout, ls.board(self.doc))

    def test_gathering_twice_gives_the_same_document(self):
        self.assertEqual(ls.derive(self.world.gather()), self.doc)

    def test_gathering_reads_only_what_it_may(self):
        commands = [entry["command"] for entry in self.facts["log"]]
        self.assertFalse([c for c in commands if "served.sh vault" in c], "vault is not readable by agents")
        self.assertFalse([c for c in commands if "served.sh <URL>" in c], "a TODO row is not run")
        for call in self.world.gh_calls():
            self.assertIn(call[0], ("pr", "run", "api"), call)
            if call[:2] == ["api", "graphql"]:
                self.assertTrue(any(a.startswith("query=query(") for a in call), call)
            elif call[0] == "api":
                self.assertTrue(call[1].startswith("repos/example/tools"), call)
        vault = next(e for e in self.facts["environments"] if e["name"] == "vault")
        self.assertIn("may not read", vault["error"])

    def test_gathering_dates_what_a_loops_movement_is_read_from(self):
        # live-board/quiet-loops-offered C1, from git itself: two months later, each loop that is not done or parked
        # and has no open pull request has been quiet since the last commit on main that changed its documents, or its
        # work, whichever is later.
        dates = self.facts["dates"]
        self.assertIsNone(dates["error"])
        self.assertEqual(set(dates["loops"]), {l["id"] for l in self.doc["loops"]})
        self.assertEqual(set(dates["heads"]), set(self.facts["branches"]["heads"]))
        self.assertEqual(set(dates["commits"]), {t["sha"] for t in self.facts["trailers"]["commits"]})
        self.assertEqual(set(dates["commits"].values()), {"2026-10-13"})
        self.assertEqual(set(dates["loops"].values()), {"2026-10-13"})
        self.assertFalse([l["id"] for l in self.doc["loops"] if "quiet" in l])
        later = ls.derive(dict(self.facts, as_of="2026-12-21T09:00:00Z"))
        check_document(self, later)
        self.assertEqual({l["quiet"]["since"] for l in later["loops"] if "quiet" in l}, {"2026-10-13"})
        moving = {l["id"] for l in later["loops"] if "quiet" not in l}
        settled = {l["id"] for l in later["loops"] if l["state"] in ("done", "parked", "unknown")}
        opened = {f.split("/")[2] for e in self.facts["pull_requests"] for p in e["items"] if p["state"] == "open"
                  for f in p["files"] if f.startswith("docs/loops/")}
        opened |= {l["id"] for l in later["loops"] for c in l["concerns"] for p in c["inputs"]["prs"]
                   if p["state"] == "open"}
        self.assertEqual(moving, settled | opened)
        self.assertTrue(settled and opened and len(moving) < len(later["loops"]))

    def test_a_loops_date_is_when_its_change_reached_main(self):
        tmp = tempfile.mkdtemp(prefix="loop-status-dates-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)

        def git(*args, at="2026-01-01"):
            run_git(tmp, *args, env={"GIT_AUTHOR_DATE": at + "T12:00:00+0000", "GIT_COMMITTER_DATE": at + "T12:00:00+0000"})

        def write(loop, text):
            os.makedirs(os.path.join(tmp, "docs", "loops", loop), exist_ok=True)
            with open(os.path.join(tmp, "docs", "loops", loop, "README.md"), "w") as f:
                f.write("# %s\n" % text)
            git("add", "-A")

        git("init", "-q", "-b", "main")
        write("one", "a")
        write("two", "a")
        git("commit", "-q", "-m", "Start")
        git("checkout", "-q", "-b", "docs/one")
        write("one", "b")
        git("commit", "-q", "-m", "Design one", at="2026-02-01")
        git("checkout", "-q", "main")
        git("merge", "-q", "--no-ff", "-m", "Merge pull request #1 from x/docs/one", "docs/one", at="2026-03-01")
        facts = ls.gather(tmp, project=PROJECT, as_of=AS_OF, env=self.world.env())
        self.assertEqual(facts["dates"]["loops"], {"one": "2026-03-01", "two": "2026-01-01"})
        self.assertEqual(facts["dates"]["heads"], {"docs/one": "2026-02-01", "main": "2026-03-01"})

    def test_the_documents_are_read_from_main_not_the_working_tree(self):
        path = os.path.join(self.world.work, "docs", "loops", "reports", "exporter.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace("ships-to: production", "parked: D9"))
            self.assertEqual(states(ls.derive(self.world.gather()))["reports/exporter"], "ready")
        finally:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)

    def test_without_gh_work_is_linked_from_git_alone(self):
        self.world.setup_gh(authenticated=False)
        try:
            doc = ls.derive(self.world.gather())
        finally:
            self.world.setup_gh(authenticated=True)
        check_document(self, doc)
        got = states(doc)
        # Trailers and merge subjects still put work on main; whether anything is open cannot be read.
        self.assertEqual(got["reports/metrics"], "stale")
        self.assertEqual(got["reports/scheduler"], "merged")
        self.assertEqual(got["reports/exporter"], "unknown")
        self.assertEqual(got["reports/contract"], "unknown", "its claim holds by CI, which cannot be read")
        self.assertEqual(got["reports/dashboard"], "open", "a question needs only the loop's files")
        self.assertEqual(got["reports/worker"], "contradicted")
        self.assertEqual(loop_of(doc, "search")["state"], "unknown")
        self.assertIn("pull requests", [m["fact"] for m in doc["missing"]])
        self.assertTrue(any(m["fact"].startswith("checks on main") for m in doc["missing"]))

    def test_a_page_github_takes_too_long_over_is_read_in_smaller_ones(self):
        self.world.setup_gh(authenticated=True, graphql_max_first=6)
        try:
            with mock.patch.object(ls.time, "sleep"):
                doc = ls.derive(self.world.gather())
        finally:
            self.world.setup_gh(authenticated=True)
        self.assertEqual(doc, self.doc)

    def test_older_pull_requests_give_the_same_board_as_recent_ones(self):
        # live-board/older-prs-read C1: in both repositories, by branch and by body.
        pages = {}
        real = ls.Runner.run

        def run(runner, argv, *args, **kwargs):
            if argv[:3] != ["gh", "api", "graphql"]:
                return real(runner, argv, *args, **kwargs)
            given = dict(a.split("=", 1) for a in argv if a.startswith(("owner=", "name=")))
            repo = "%s/%s" % (given["owner"], given["name"])
            if repo not in pages:
                pages[repo] = FakePages(0, nodes=[dict(
                    pr, **dict(files={"nodes": pr["files"]}, commits={"nodes": [{"commit": {
                        "statusCheckRollup": {"contexts": {"nodes": pr["statusCheckRollup"]}}}}]}))
                    for pr in sorted(self.world.gh_prs(repo), key=lambda p: -p["number"])])
            return pages[repo].run(argv)

        with mock.patch.object(ls.Runner, "run", run), mock.patch.object(ls, "PR_LIMIT", 0):
            facts = self.world.gather()
        self.assertEqual(set(pages), {PROJECT, "example/tools"})
        self.assertTrue(all(p.light and not p.asked for p in pages.values()))
        self.assertTrue(pages[PROJECT].details)
        doc = ls.derive(facts)
        check_document(self, doc)
        known = json.loads(json.dumps(self.doc))
        for d in (doc, known):
            for c in (c for l in d["loops"] for c in l["concerns"]):
                for pr in c["inputs"]["prs"]:
                    if pr["state"] != "open":
                        pr["checks"] = "unknown"
        self.assertEqual(doc, known)

    def test_a_pull_request_names_work_by_its_branch_or_its_body_alone(self):
        project = ls.Project(self.facts)

        def names(head, body=""):
            return project.names_work({"head": head, "body": body})

        self.assertTrue(names("reports/queue"))
        self.assertTrue(names("fix/typo", "Why.\n\nConcern: reports/queue\n"))
        self.assertTrue(names("loop/imports"), "the branch of a loop in long-session mode, on its way to main")
        self.assertFalse(names("fix/typo"))
        self.assertFalse(names("reports/no-such-concern", "Concern: reports/none\n"))
        self.assertFalse(names("fix/typo", "It mentions Concern: reports/queue in passing."))

    def test_while_github_is_down_pull_requests_are_unknown_and_the_advice_is_to_wait(self):
        self.world.setup_gh(authenticated=True, graphql_max_first=0)
        try:
            with mock.patch.object(ls.time, "sleep"):
                facts = self.world.gather()
        finally:
            self.world.setup_gh(authenticated=True)
        self.assertEqual({(e["error"], len(e["items"])) for e in facts["pull_requests"]}, {("gh: HTTP 502", 0)})
        doc = ls.derive(facts)
        check_document(self, doc)
        self.assertEqual(states(doc)["reports/exporter"], "unknown")
        self.assertEqual(concern(doc, "reports/exporter")["next"], ls.OUTAGE_NEXT)
        self.assertEqual(loop_of(doc, "search")["next"], ls.OUTAGE_NEXT)

    def test_the_board(self):
        text = ls.board(self.doc)
        self.assertIn("reports · 16 concerns · main %s" % self.world.main[:7], text)
        self.assertIn("staging serves %s" % self.world.short("staging-build"), text)
        self.assertRegex(text, r"(?m)^scheduler +merged +.+ +/loop-ship production$")
        self.assertIn("Needs you (10), most unblocking first", text)
        self.assertIn("· waits on ben (gate: secrets)", text)
        self.assertIn("Agents can start now (7)", text)
        self.assertIn("Record (2), on your yes", text)
        self.assertIn("search · backlog", text)
        one = ls.board(self.doc, "reports/scheduler")
        self.assertIn("state     merged", one)
        self.assertIn(self.world.sha("scheduler-merge")[:7], one)
        self.assertNotIn("dashboard", one)
        with self.assertRaises(ValueError):
            ls.board(self.doc, "reports/nothing")


# --- One small world per row of the table and per definition -------------------------------------------------------

LOOP_MD = """# LOOP.md

## 3. Environments

| Environment | Where | Agents may read | Agents may write | Deployed by | Served commit: a command that prints its SHA | Verify with |
| --- | --- | --- | --- | --- | --- | --- |
| main | main | yes | no | owner | `git rev-parse origin/main` | |
| staging | staging | yes | no | owner | `sh served.sh staging` | |
| production | production | yes | no | owner | `sh served.sh production` | |
"""


def sha_of(name):
    return hashlib.sha1(name.encode()).hexdigest()


def concern_md(needs="[]", touches="[src/x/]", ships_to="staging", effects="[]", extra="", claims=None,
               evidence=(), decisions=(), questions=(), shipped=""):
    front = ["needs: %s" % needs, "touches: %s" % touches, "effects: %s" % effects]
    if ships_to is not None:
        front.append("ships-to: %s" % ships_to)
    if extra:
        front.append(extra)
    claims = ["- **C1** It works. Prove: a run, on staging."] if claims is None else list(claims)
    lines = ["---"] + front + ["---", "# A concern that does one thing", "", "## Done when", ""] + claims
    lines += ["", "## Decisions", "", "| # | Decision | Decided by, date | Closes |", "| --- | --- | --- | --- |"]
    lines += list(decisions)
    lines += ["", "## Questions", "", "| # | Question | Blocks | Default if unanswered |", "| --- | --- | --- | --- |"]
    lines += list(questions)
    lines += ["", "## Evidence", ""] + list(evidence) + ["", "## Shipped", "", shipped]
    return "\n".join(lines) + "\n"


def readme_md(title="A loop", front="", goals=(), decisions=(), questions=(), shipped=""):
    lines = (["---", front, "---"] if front else []) + ["# %s" % title, "", "## Goals", ""] + list(goals)
    lines += ["", "## Shared decisions", "", "| # | Decision | Decided by, date | Notes |", "| --- | --- | --- | --- |"]
    lines += list(decisions)
    lines += ["", "## Questions", "", "| # | Question | Blocks | Default if unanswered |", "| --- | --- | --- | --- |"]
    lines += list(questions)
    lines += ["", "## Evidence", "", "## Shipped", "", shipped]
    return "\n".join(lines) + "\n"


class Mini:
    """A small project for one row of the table: a loop or two, a linear main with pull requests merged into it,
    and environments that serve named commits. Its git questions are answered by a Graph."""

    def __init__(self):
        self.graph = Graph()
        self.files = {"LOOP.md": LOOP_MD}
        self.prs = {PROJECT: []}
        self.pr_error = {}
        self.foreign = {}
        self.branches = {}
        self.trailers = []
        self.merges = []
        self.checks = []
        self.ci, self.ci_error = "success", None
        self.served = {}
        self.env_error = {}
        self.main = None
        self.dates = None  # when each loop's documents and each branch's head last changed; a test may give them
        self.root = self.commit("root")
        for env in ("staging", "production"):
            self.served[env] = self.root

    def add(self, name, parents, files, message=None):
        sha = sha_of(name)
        self.graph.add(sha, parents, files, message or name)
        return sha

    def commit(self, name, files=("README.md",)):
        """A commit on main; returns its sha."""
        self.main = self.add(name, [self.main] if self.main else [], files)
        return self.main

    def detached(self, name, parent, files=("README.md",)):
        """A commit that is not on main, such as one on a branch; returns its sha."""
        return self.add(name, [parent], files)

    def loop(self, loop_id, **readme):
        self.files["docs/loops/%s/README.md" % loop_id] = readme_md(**readme)

    def concern(self, ref, text):
        loop_id, concern_id = ref.split("/")
        if "docs/loops/%s/README.md" % loop_id not in self.files:
            self.loop(loop_id)
        self.files["docs/loops/%s/%s.md" % (loop_id, concern_id)] = text

    def land(self, ref, number, files=("src/x/a.py",), trailer=False):
        """A pull request for ref merged into main, as GitHub merges one: a branch commit and a merge commit.
        Returns the merge commit's sha."""
        base = self.main
        work = self.detached("%s-%d-work" % (ref, number), base, files=files)
        subject = "Merge pull request #%d from example/%s" % (number, ref)
        self.main = self.add("%s-%d-merge" % (ref, number), [base, work], [], subject)
        self.merges.insert(0, {"sha": self.main, "subject": subject})
        if trailer:
            self.trailers.insert(0, {"sha": work, "concerns": [ref]})
        self.pr(ref, number, "MERGED", merge_sha=self.main, files=files)
        return self.main

    def pr(self, head, number, state, merge_sha=None, base="main", draft=False, checks="SUCCESS", body=None,
           repository=PROJECT, files=("src/x/a.py",)):
        body = "Does the thing.\n\nConcern: %s\n" % head if body is None else body
        spec = {"number": number, "title": "Pull request %d" % number, "head": head, "base": base, "state": state,
                "draft": draft, "merge_sha": merge_sha, "checks": checks, "files": list(files), "body": body}
        self.prs.setdefault(repository, []).append(gh_pr(repository, spec, sha_of))

    def serve(self, env, sha=None):
        """env serves main as it is now, or the given commit."""
        self.served[env] = sha or self.main

    def facts(self):
        environments = []
        for row in ls.environment_rows(self.files["LOOP.md"]):
            name = row["name"]
            if row["error"]:
                environments.append({"name": name, "served": None, "error": row["error"]})
            elif name == "main":
                environments.append({"name": name, "served": self.main, "error": None})
            elif name in self.env_error:
                environments.append({"name": name, "served": None, "error": self.env_error[name]})
            else:
                environments.append({"name": name, "served": self.served[name], "error": None})
        facts = {
            "facts_version": ls.FACTS_VERSION,
            "project": PROJECT,
            "as_of": AS_OF,
            "files": dict(self.files),
            "main": {"branch": "main", "sha": self.main, "error": None},
            "ci": {"commit": self.main, "state": self.ci, "error": self.ci_error},
            "environments": environments,
            "pull_requests": [{"repository": r, "items": [] if r in self.pr_error else
                               [ls.normalize_pr(p, r) for p in items], "error": self.pr_error.get(r)}
                              for r, items in sorted(self.prs.items())],
            "branches": {"heads": dict(self.branches, main=self.main), "error": None},
            "trailers": {"commits": list(self.trailers), "error": None},
            "merges": {"commits": list(self.merges), "error": None},
            "repositories": [{"repository": r, "default_branch": "main", "error": None} for r in sorted(self.foreign)],
            "loop_document_checks": list(self.checks),
            "answers": [],
        }
        if self.dates is not None:
            facts["dates"] = self.dates
        return answer_all(facts, self.graph, self.foreign)

    def derive(self, test):
        doc = ls.derive(self.facts())
        check_document(test, doc)
        return doc


class TableTest(unittest.TestCase):
    """C1: one case per row of the derivation table, top to bottom, and per definition under it."""

    def derive(self, mini):
        return mini.derive(self)

    def state(self, mini, ref="loop/thing"):
        c = concern(self.derive(mini), ref)
        return c["state"], c

    # Rows.

    def test_parked_wins_over_everything_below_it(self):
        m = Mini()
        m.concern("loop/thing", concern_md(extra="parked: D1",
                                           decisions=["| D1 | Parked until the vendor ships an API. | Ana, 2026-10-01 | |"],
                                           evidence=["- 2026-10-02 · C1 · CONTRADICTS · rung 1 · staging @? · broke"]))
        state, c = self.state(m)
        self.assertEqual(state, "parked")
        self.assertIn("Parked until the vendor ships an API", c["next"])

    def test_contradicted_until_a_decision_is_dated_after_it(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        line = "- 2026-10-10 · C1 · CONTRADICTS · rung 1 · staging @%s · p95 41 s" % m.main[:7]
        m.concern("loop/thing", concern_md(evidence=[line],
                                           decisions=["| D1 | Use one worker. | Ana, 2026-10-09 | |"]))
        state, c = self.state(m)
        self.assertEqual(state, "contradicted")
        self.assertEqual(c["next"], "/loop-design loop/thing")
        m.concern("loop/thing", concern_md(evidence=[line], decisions=[
            "| D1 | Use one worker. | Ana, 2026-10-09 | |", "| D2 | Use a pool of four. | Ana, 2026-10-11 | |"]))
        self.assertEqual(self.state(m)[0], "shipped", "a later decision answers the contradiction")

    def test_a_shared_decision_naming_the_concern_after_it_answers_a_contradiction(self):
        m = Mini()
        line = "- 2026-10-10 · C1 · CONTRADICTS · rung 1 · staging @? · broke"
        m.concern("loop/thing", concern_md(evidence=[line]))
        m.concern("loop/other", concern_md())
        m.loop("loop", decisions=["| D1 | `other` uses a pool. | Ana, 2026-10-11 | |"])
        self.assertEqual(self.state(m)[0], "contradicted", "a later decision about another concern does not count")
        m.loop("loop", decisions=["| D1 | `thing` uses a pool. | Ana, 2026-10-11 | |"])
        self.assertEqual(self.state(m)[0], "ready")

    def test_open_by_an_unanswered_question_that_blocks_a_claim(self):
        m = Mini()
        m.concern("loop/thing", concern_md(questions=["| Q1 | Which store? | C1 | The database |"]))
        state, c = self.state(m)
        self.assertEqual(state, "open")
        self.assertIn("Q1", c["reason"])
        m.concern("loop/thing", concern_md(questions=["| Q1 | Which store? | | The database |"]))
        self.assertEqual(self.state(m)[0], "ready", "a question that blocks no claim does not open it")
        m.concern("loop/thing", concern_md(questions=["| ~~Q1~~ | ~~Which store?~~ → D1 | | |"]))
        self.assertEqual(self.state(m)[0], "ready")

    def test_open_by_a_loop_question_that_blocks_the_concern(self):
        m = Mini()
        m.concern("loop/thing", concern_md())
        m.loop("loop", questions=["| Q4 | Who runs it? | `thing`, G1 | Nobody |"])
        state, c = self.state(m)
        self.assertEqual(state, "open")
        self.assertIn("loop/Q4", c["reason"])

    def test_open_by_a_superseded_decision_in_needs(self):
        m = Mini()
        m.loop("loop", decisions=["| ~~D1~~ | ~~One worker.~~ | Ana, 2026-10-01 | Superseded by D2 |",
                                  "| D2 | A pool. | Ana, 2026-10-02 | |"])
        m.concern("loop/thing", concern_md(needs="[loop/D1]"))
        self.assertEqual(self.state(m)[0], "open")
        m.concern("loop/thing", concern_md(needs="[loop/D2]"))
        self.assertEqual(self.state(m)[0], "ready")
        m.concern("loop/thing", concern_md(needs="[D2]"))
        self.assertEqual(self.state(m)[0], "ready", "a bare D# in needs is the concern's own loop's")

    def test_open_by_an_incomplete_contract_only_while_nothing_is_built(self):
        for name, text in {"touches": concern_md(touches="[]"), "ships-to": concern_md(ships_to=None),
                           "Done when": concern_md(claims=[])}.items():
            m = Mini()
            m.concern("loop/thing", text)
            state, c = self.state(m)
            with self.subTest(lacks=name):
                self.assertEqual(state, "open")
                self.assertIn(name, c["reason"])
        m = Mini()
        m.concern("loop/thing", concern_md(touches="[]"))
        m.branches["loop/thing"] = m.main
        doc = self.derive(m)
        self.assertEqual(concern(doc, "loop/thing")["state"], "building",
                         "a built concern is never shown open because of a gap in its contract")
        self.assertTrue(any("lacks touches" in d["finding"] for d in doc["drift"]))

    def test_blocked_while_a_need_is_not_done(self):
        m = Mini()
        m.concern("loop/base", concern_md(questions=["| Q1 | Which? | C1 | This |"]))
        m.concern("loop/thing", concern_md(needs="[base]"))
        state, c = self.state(m)
        self.assertEqual(state, "blocked")
        self.assertEqual(c["next"], "/loop-design loop/base", "a blocked concern's next is its need's")
        m.concern("loop/thing", concern_md(needs="[missing]"))
        self.assertEqual(self.state(m)[0], "blocked", "a need that does not exist is not done")
        m.concern("other/thing", concern_md(needs="[loop/base]"))
        self.assertEqual(self.state(m, "other/thing")[0], "blocked", "needs reach across loops")

    def test_ready_when_nothing_is_built_and_every_need_is_done(self):
        m = Mini()
        m.land("loop/base", 1)
        m.concern("loop/base", concern_md(ships_to="main", claims=["- **C1** Holds. Prove: unit tests, in CI on main."]))
        m.concern("loop/thing", concern_md(needs="[base]"))
        state, c = self.state(m)
        self.assertEqual(state, "ready")
        self.assertEqual(c["next"], "/loop-build loop/thing")
        m.pr("loop/thing", 2, "CLOSED", checks="FAILURE")
        self.assertEqual(self.state(m)[0], "ready", "a pull request closed without merging is not work")

    def test_building_while_a_pr_is_open_or_the_branch_exists(self):
        m = Mini()
        m.concern("loop/thing", concern_md())
        m.pr("loop/thing", 2, "OPEN", draft=True)
        state, c = self.state(m)
        self.assertEqual(state, "building")
        self.assertIn("draft", c["next"])
        m = Mini()
        m.concern("loop/thing", concern_md())
        m.branches["loop/thing"] = m.main
        state, c = self.state(m)
        self.assertEqual(state, "building")
        self.assertIn("no pull request", c["next"])
        m = Mini()
        m.concern("loop/thing", concern_md())
        m.pr("loop/other-branch", 3, "OPEN", body="Work.\n\nConcern: loop/thing\n")
        self.assertEqual(self.state(m)[0], "building", "a Concern line in the body links a PR")

    def test_a_review_item_needs_green_checks_and_the_proof(self):
        proof = "## How it was proven before the merge\n\n- [x] C1: HOLDS (rung 5, local)\n\nConcern: loop/thing\n"
        for checks, draft, body, queued in (("SUCCESS", False, proof, True), ("FAILURE", False, proof, False),
                                            ("PENDING", False, proof, False), ("SUCCESS", True, proof, False),
                                            ("SUCCESS", False, "No proof.\n\nConcern: loop/thing\n", False)):
            m = Mini()
            m.concern("loop/thing", concern_md())
            m.pr("loop/thing", 2, "OPEN", draft=draft, checks=checks, body=body)
            doc = self.derive(m)
            reviews = [i for i in doc["queue"] if i["kind"] == "review"]
            with self.subTest(checks=checks, draft=draft, proof="How it" in body):
                self.assertEqual(bool(reviews), queued)
                if queued:
                    self.assertEqual(reviews[0]["detail"]["proof"], "- [x] C1: HOLDS (rung 5, local)")

    def test_merged_while_ships_to_does_not_serve_it(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.concern("loop/thing", concern_md(effects="[a migration on shared data]"))
        state, c = self.state(m)
        self.assertEqual(state, "merged")
        self.assertEqual(c["next"], "/loop-ship staging")
        self.assertIs(c["inputs"]["served"]["serves"], False)
        ship = [i for i in self.derive(m)["queue"] if i["kind"] == "ship"]
        self.assertEqual(ship[0]["detail"], {"environment": "staging", "manual_steps": ["a migration on shared data"]})
        self.assertEqual(len(ship), 1, "an effect that names no gate is a step of the deploy item")
        self.assertEqual(ship[0]["gate"], "deploy")

    def test_shipped_while_a_claim_has_no_current_holds(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        m.concern("loop/thing", concern_md())
        state, c = self.state(m)
        self.assertEqual(state, "shipped")
        self.assertEqual(c["next"], "/loop-prove loop/thing staging")
        self.assertIs(c["claims"][0]["current_holds"], False)

    def test_stale_when_touches_changed_since_the_proof(self):
        m = Mini()
        m.land("loop/thing", 1)
        proof = m.main
        m.commit("later", files=("src/x/b.py",))
        m.serve("staging")
        m.concern("loop/thing", concern_md(evidence=["- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % proof[:7]]))
        state, c = self.state(m)
        self.assertEqual(state, "stale")
        self.assertIn(sha_of("later")[:7], c["reason"])
        self.assertIs(c["claims"][0]["current_holds"], False)
        m.concern("loop/thing", concern_md(touches="[src/y/]", evidence=[
            "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % proof[:7]]))
        self.assertEqual(self.state(m)[0], "done", "a change outside touches leaves the HOLDS current")

    def test_stale_when_a_decision_in_needs_was_superseded(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        m.loop("loop", decisions=["| ~~D1~~ | ~~One worker.~~ | Ana, 2026-10-01 | Superseded by D2 |"])
        m.concern("loop/thing", concern_md(needs="[loop/D1]", evidence=[
            "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % m.main[:7]]))
        doc = self.derive(m)
        self.assertEqual(concern(doc, "loop/thing")["state"], "stale")
        self.assertTrue(any("superseded" in d["finding"] for d in doc["drift"]))

    def test_done_when_every_claim_has_a_current_holds(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        line = "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % m.main[:7]
        m.concern("loop/thing", concern_md(evidence=[line]))
        doc = self.derive(m)
        self.assertEqual(concern(doc, "loop/thing")["state"], "done")
        self.assertIs(concern(doc, "loop/thing")["claims"][0]["current_holds"], True)
        self.assertEqual([i["id"] for i in doc["queue"]], ["record/loop", "record/loop/thing"])
        m.concern("loop/thing", concern_md(evidence=[line], shipped="2026-10-11, to staging."))
        self.assertIsNone(self.state(m)[1]["next"], "a Shipped note is offered only once")

    def test_a_loop_document_pr_is_not_the_concerns_work(self):
        # Evidence lines merged in a PR that names the concern, by a commit that carries its trailer, are not
        # work: staging still serves everything the concern built, so it is done, and the PR is not drift.
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        line = "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % m.main[:7]
        m.concern("loop/thing", concern_md(evidence=[line]))
        m.land("docs/loop-proof-2026-10-10", 2, files=("docs/loops/loop/thing.md",), trailer=True)
        m.trailers[0].update(concerns=["loop/thing"], files=["docs/loops/loop/thing.md"])
        m.prs[PROJECT][-1]["body"] = "Evidence lines.\n\nConcern: loop/thing\n"
        doc = self.derive(m)
        self.assertEqual(concern(doc, "loop/thing")["state"], "done")
        self.assertFalse([d for d in doc["drift"] if "#2" in d["where"]], doc["drift"])
        # A commit with the trailer that also changes code is still work.
        m.trailers[0]["files"] = ["docs/loops/loop/thing.md", "src/x/b.py"]
        self.assertEqual(self.state(m)[0], "merged")

    def test_no_row_matches_a_pr_merged_outside_main_without_a_branch(self):
        m = Mini()
        side = m.detached("side", m.root)
        m.concern("loop/thing", concern_md())
        m.pr("loop/thing", 2, "MERGED", base="loop/base", merge_sha=side)
        state, c = self.state(m)
        self.assertEqual(state, "unknown")
        self.assertIn("no row", c["reason"].lower())
        m.branches["loop/thing"] = side
        self.assertEqual(self.state(m)[0], "building", "its branch still exists, and none of its work is on main")

    # Definitions.

    def test_serves_needs_every_merge_commit(self):
        m = Mini()
        first = m.land("loop/thing", 1)
        m.land("loop/thing", 2)
        m.serve("staging", first)
        m.concern("loop/thing", concern_md())
        state, c = self.state(m)
        self.assertEqual(state, "merged")
        m.serve("staging")
        self.assertEqual(self.state(m)[0], "shipped")

    def test_for_ships_to_main_the_head_of_main_serves_it(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.concern("loop/thing", concern_md(ships_to="main"))
        state, c = self.state(m)
        self.assertEqual(state, "shipped")
        self.assertEqual(c["inputs"]["served"]["commit"], m.main)

    def test_github_merged_is_not_enough(self):
        """A PR merged into another branch is not merged until its merge commit is on main."""
        m = Mini()
        side = m.detached("side", m.root)
        m.concern("loop/thing", concern_md())
        m.pr("loop/thing", 2, "MERGED", base="loop/base", merge_sha=side)
        m.branches["loop/thing"] = side
        state, c = self.state(m)
        self.assertEqual(state, "building")
        self.assertIs(c["inputs"]["prs"][0]["on_main"], False)

    def test_a_current_holds_is_on_ships_to(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        m.serve("production")
        m.concern("loop/thing", concern_md(ships_to="production", evidence=[
            "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok on staging" % m.main[:7]]))
        self.assertEqual(self.state(m)[0], "shipped", "a HOLDS on staging is not one on production")

    def test_a_current_holds_cites_an_ancestor_of_the_served_commit(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        elsewhere = m.detached("elsewhere", m.root, files=("src/x/c.py",))
        m.concern("loop/thing", concern_md(evidence=[
            "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % elsewhere[:7]]))
        self.assertEqual(self.state(m)[0], "shipped")

    def test_the_latest_line_is_the_verdict(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        sha = m.main[:7]
        m.concern("loop/thing", concern_md(evidence=[
            "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % sha,
            "- 2026-10-11 · C1 · UNPROVEN · rung 1 · staging @%s · the rerun could not reach staging" % sha]))
        state, c = self.state(m)
        self.assertEqual(state, "shipped", "a claim with an UNPROVEN after its HOLDS is not proven")
        m.concern("loop/thing", concern_md(evidence=[
            "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @%s · not yet" % sha]))
        self.assertEqual(self.state(m)[0], "shipped", "a claim with only UNPROVEN lines is not proven")

    def test_a_line_at_question_mark_never_holds_but_still_contradicts(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        m.concern("loop/thing", concern_md(evidence=["- 2026-10-10 · C1 · HOLDS · rung 1 · staging @? · migrated"]))
        state, c = self.state(m)
        self.assertEqual(state, "shipped")
        self.assertIsNone(c["claims"][0]["evidence"][0]["commit"])
        m.concern("loop/thing", concern_md(evidence=["- 2026-10-10 · C1 · CONTRADICTS · rung 6 · staging @? · migrated"]))
        self.assertEqual(self.state(m)[0], "contradicted")

    def test_a_struck_claim_counts_for_nothing(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        sha = m.main[:7]
        m.concern("loop/thing", concern_md(
            claims=["- **C1** It works. Prove: a run, on staging.", "- ~~**C2** It flies.~~ Superseded by C1."],
            evidence=["- 2026-10-09 · C2 · CONTRADICTS · rung 1 · staging @%s · it does not fly" % sha,
                      "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % sha]))
        state, c = self.state(m)
        self.assertEqual(state, "done")
        self.assertEqual([(x["id"], x["struck"], x["current_holds"]) for x in c["claims"]],
                         [("C1", False, True), ("C2", True, None)])

    def test_a_claim_proven_in_ci_on_main_holds_at_rung_5_when_ci_is_green(self):
        ci_claim = ["- **C1** Holds. Prove: unit tests, in CI on main."]
        for ci, error, expected in (("success", None, "done"), ("failure", None, "shipped"),
                                    ("pending", None, "shipped"), ("none", None, "shipped"),
                                    ("unknown", "gh is not authenticated", "unknown")):
            m = Mini()
            m.land("loop/thing", 1)
            m.ci, m.ci_error = ci, error
            m.concern("loop/thing", concern_md(ships_to="main", claims=ci_claim))
            with self.subTest(ci=ci):
                self.assertEqual(self.state(m)[0], expected)
        m = Mini()
        m.land("loop/thing", 1)
        m.concern("loop/thing", concern_md(ships_to="main", claims=[
            "- **C1** Holds. Prove: the API tests, in CI on main, then a dispatch, on staging."]))
        self.assertEqual(self.state(m)[0], "shipped", "a Prove that goes on past CI needs its line")

    def test_a_ci_prove_written_with_main_in_backticks_or_after_a_comma_still_names_ci(self):
        """Concern files write `main` as code, and "in CI, on main"; both are the same Prove (SL24, 2026-11-12)."""
        for prove in ("API tests; CI on `main`.", "API tests in CI, on main.", "API tests, in CI, on `main`.",
                      "unit tests, in CI on main."):
            with self.subTest(prove=prove):
                self.assertTrue(ls.is_ci_claim("- **C1** Holds. Prove: %s" % prove))
                m = Mini()
                m.land("loop/thing", 1)
                m.concern("loop/thing", concern_md(ships_to="main", claims=["- **C1** Holds. Prove: %s" % prove]))
                self.assertEqual(self.state(m)[0], "done")
        for prove in ("the owner on `main`.", "API tests; CI on `main`, then the owner on staging."):
            with self.subTest(prove=prove):
                self.assertFalse(ls.is_ci_claim("- **C1** Holds. Prove: %s" % prove))

    def test_a_pr_merged_in_another_repository_counts_on_that_repositorys_main(self):
        """command-center/D19, with its fixture row."""
        merge = "5a1f0e2d9c8b7a6f5e4d3c2b1a0f9e8d7c6b5a4f"
        for on_main, expected in ((True, "done"), (False, "unknown")):
            m = Mini()
            m.foreign["example/tools"] = {"on_main": [merge] if on_main else []}
            m.pr("sync-templates", 11, "MERGED", repository="example/tools", merge_sha=merge, body="Sync.\n")
            m.concern("loop/thing", concern_md(ships_to="main", touches="[example/tools:sync/]",
                                               extra="prs: [example/tools#11]",
                                               claims=["- **C1** Syncs. Prove: the sync tests, in CI on main."]))
            state, c = self.state(m)
            with self.subTest(on_main=on_main):
                self.assertEqual(state, expected)
                self.assertEqual(c["inputs"]["prs"][0]["repository"], "example/tools")
                self.assertIs(c["inputs"]["prs"][0]["on_main"], on_main)
                self.assertIs(c["inputs"]["served"]["serves"], True if on_main else False)

    def test_unknown_when_the_served_commit_cannot_be_read(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.env_error["staging"] = "`sh served.sh staging` exited 1: no build answers for staging"
        m.concern("loop/thing", concern_md())
        state, c = self.state(m)
        self.assertEqual(state, "unknown")
        self.assertTrue(any("staging" in x for x in c["inputs"]["missing"]))
        self.assertIsNone(c["claims"][0]["current_holds"])

    def test_unknown_when_ships_to_names_no_row(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.concern("loop/thing", concern_md(ships_to="production/app"))
        state, c = self.state(m)
        self.assertEqual(state, "unknown")
        self.assertIn("no row", c["inputs"]["served"]["error"])
        m = Mini()
        m.concern("loop/thing", concern_md(ships_to="production/app"))
        self.assertEqual(self.state(m)[0], "ready", "a row that does not exist yet matters only once merged")

    def test_unknown_when_pull_requests_cannot_be_read(self):
        m = Mini()
        m.pr_error[PROJECT] = "gh: not authenticated"
        m.concern("loop/thing", concern_md())
        m.concern("loop/asked", concern_md(questions=["| Q1 | Which? | C1 | This |"]))
        doc = self.derive(m)
        self.assertEqual(concern(doc, "loop/thing")["state"], "unknown", "ready and building cannot be told apart")
        self.assertEqual(concern(doc, "loop/asked")["state"], "open", "a question needs only the loop's files")
        m.branches["loop/thing"] = m.main
        self.assertEqual(self.state(m)[0], "building", "a branch is enough, whatever the pull requests say")

    def test_unknown_needs_leave_blocked_and_ready_apart(self):
        m = Mini()
        m.land("loop/base", 1)
        m.ci, m.ci_error = "unknown", "gh run list failed"
        m.concern("loop/base", concern_md(claims=["- **C1** Holds. Prove: unit tests, in CI on main."]))
        m.concern("loop/thing", concern_md(needs="[base]"))
        self.assertEqual(self.state(m)[0], "unknown", "whether its need's claim holds by CI cannot be read")
        m.concern("loop/third", concern_md(questions=["| Q1 | Which? | C1 | This |"]))
        m.concern("loop/thing", concern_md(needs="[base, third]"))
        self.assertEqual(self.state(m)[0], "blocked", "one need known not to be done is enough")

    def test_needs_that_form_a_cycle_are_unknown(self):
        m = Mini()
        m.concern("loop/a", concern_md(needs="[b]"))
        m.concern("loop/b", concern_md(needs="[a]"))
        state, c = self.state(m, "loop/a")
        self.assertEqual(state, "unknown")
        self.assertIn("cycle", c["reason"])

    # Step 5: each loop's state.

    def test_loop_states(self):
        m = Mini()
        m.loop("parked", front="parked: D1", decisions=["| D1 | Wait for the review. | Ana, 2026-10-01 | |"])
        m.concern("parked/thing", concern_md())
        m.loop("empty")
        m.loop("planned", decisions=["| D1 | Planned. | Ana, 2026-10-01 | |"])
        m.concern("planned/thing", concern_md())
        m.concern("designed/thing", concern_md(decisions=["| D1 | Designed. | Ana, 2026-10-01 | |"]))
        m.land("finished/thing", 1)
        m.serve("staging")
        line = "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % m.main[:7]
        m.concern("finished/thing", concern_md(evidence=[line], shipped="Shipped."))
        m.loop("finished", goals=["- **G1** It all works. Prove: CI on main."], shipped="Shipped.")
        m.land("goal/thing", 2, files=("src/goal/a.py",))
        m.serve("staging")
        m.concern("goal/thing", concern_md(touches="[src/goal/]", shipped="Shipped.", evidence=[
            "- 2026-10-10 · C1 · HOLDS · rung 1 · staging @%s · ok" % m.main[:7]]))
        m.loop("goal", goals=["- **G1** A user can do it. Prove: 20 users, on production."])
        m.land("dark/thing", 3, files=("src/dark/a.py",))
        m.env_error["production"] = "production did not answer"
        m.concern("dark/thing", concern_md(ships_to="production", touches="[src/dark/]"))
        doc = self.derive(m)
        got = {l["id"]: l["state"] for l in doc["loops"]}
        self.assertEqual(got, {"dark": "unknown", "designed": "active", "empty": "open", "finished": "done",
                               "goal": "active", "parked": "parked", "planned": "backlog"})
        self.assertEqual(loop_of(doc, "empty")["next"], "/loop-design empty")
        self.assertIs(loop_of(doc, "finished")["goals"][0]["current_holds"], True)
        self.assertIs(loop_of(doc, "goal")["goals"][0]["current_holds"], False)
        self.assertFalse([s for s in doc["agents_can_start"] if s["concern"].startswith("parked/")],
                         "nothing starts in a parked loop")

    def test_a_backlog_loop_is_unknown_while_pull_requests_cannot_be_read(self):
        m = Mini()
        m.pr_error[PROJECT] = "gh: not authenticated"
        m.concern("planned/thing", concern_md())
        self.assertEqual(loop_of(self.derive(m), "planned")["state"], "unknown")

    # Step 6 and 7: the queue and what agents can start.

    def test_the_queue_counts_what_it_unblocks_through_needs_across_loops(self):
        m = Mini()
        m.concern("loop/base", concern_md(questions=["| Q1 | Which? | C1 | This |"]))
        m.concern("loop/middle", concern_md(needs="[base]"))
        m.concern("other/top", concern_md(needs="[loop/middle]"))
        m.concern("other/alone", concern_md(questions=["| Q1 | Where? | C1 | Here |"]))
        doc = self.derive(m)
        self.assertEqual([(i["id"], i["unblocks"]) for i in doc["queue"]], [
            ("loop/base/Q1", ["loop/base", "loop/middle", "other/top"]),
            ("other/alone/Q1", ["other/alone"])])
        self.assertEqual([i["gate"] for i in doc["queue"]], [None, None])

    def test_a_proof_item_needs_something_only_a_person_has(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.serve("staging")
        sha = m.main[:7]
        m.concern("loop/thing", concern_md(evidence=[
            "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @%s · needs a real phone, which only Ana has" % sha]))
        doc = self.derive(m)
        proof = [i for i in doc["queue"] if i["kind"] == "proof"]
        self.assertEqual(proof[0]["detail"]["missing"], "a real phone")
        self.assertEqual(proof[0]["detail"]["supplied_by"], "Ana")
        m.concern("loop/thing", concern_md(evidence=[
            "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @%s · the load run timed out · needs agent: a rerun" % sha]))
        doc = self.derive(m)
        self.assertFalse([i for i in doc["queue"] if i["kind"] == "proof"], "an agent can close this gap (owner-queue D2)")
        self.assertEqual(doc["agents_can_start"], [
            {"concern": "loop/thing", "action": "prove", "command": "/loop-prove loop/thing staging"}])

    def test_a_refused_loop_document_pr_is_queued_with_the_checkers_lines(self):
        m = Mini()
        m.concern("loop/thing", concern_md())
        m.pr("docs/loop-record-2026-10-20", 7, "OPEN", body="Record.\n")
        m.checks.append({"repository": PROJECT, "number": 7, "head": m.main, "ok": False,
                         "failures": ["FAIL: changes a file outside docs/loops/: src/x/a.py"], "error": None})
        item = [i for i in self.derive(m)["queue"] if i["kind"] == "refused_pr"][0]
        self.assertEqual(item["loop"], "loop")
        self.assertEqual(item["detail"]["command"], "scripts/check_loop_pr.sh --pr 7")


LOCAL_LOOP_MD = LOOP_MD.replace("| staging | staging |",
                                "| local | this machine | yes | no | whoever runs it | `sh served.sh local` | |\n"
                                "| staging | staging |")

# One row per service, as in a repository that deploys several services from one main.
SERVICE_LOOP_MD = LOOP_MD.split("| staging |")[0] + "".join(
    "| %s | %s | yes | no | owner | `sh served.sh %s` | |\n" % (name, name, name)
    for name in ("local/status", "staging/status", "staging/runner", "production/status"))


class QuietLoopsTest(unittest.TestCase):
    """live-board/quiet-loops-offered C1 and C2, and the drift of a parked loop that comes back to life. AS_OF is day 0,
    and a loop is quiet from the 28th day without movement."""

    @staticmethod
    def day(days_ago):
        return (datetime.date.fromisoformat(AS_OF[:10]) - datetime.timedelta(days=days_ago)).isoformat()

    def still(self, days=40, **concern):
        """A loop named loop whose documents changed `days` ago, with one concern designed and not built."""
        m = Mini()
        m.concern("loop/thing", concern_md(**dict({"decisions": ["| D1 | Build it. | Ana, 2026-08-01 | |"]}, **concern)))
        m.dates = {"loops": {"loop": self.day(days)}, "heads": {}, "commits": {}, "error": None}
        return m

    def quiet(self, m, loop_id="loop"):
        self.doc = m.derive(self)
        return loop_of(self.doc, loop_id).get("quiet")

    # C1.

    def test_a_loop_is_offered_from_the_28th_day_without_movement(self):
        self.assertIsNone(self.quiet(self.still(27)))
        self.assertEqual(self.quiet(self.still(28))["since"], self.day(28))
        self.assertEqual(self.quiet(self.still(400))["since"], self.day(400))

    def test_the_latest_movement_of_any_kind_counts(self):
        m = self.still(60)
        m.land("loop/thing", 1)
        m.prs[PROJECT][-1]["mergedAt"] = self.day(45) + "T10:00:00Z"
        self.assertEqual(self.quiet(m)["since"], self.day(45), "a merged pull request")
        m.trailers.append({"sha": sha_of("direct"), "concerns": ["loop/thing"]})
        m.dates["commits"][sha_of("direct")] = self.day(40)
        m.commit("direct")
        self.assertEqual(self.quiet(m)["since"], self.day(40), "a commit on main with the trailer")
        m.branches["loop/thing"] = sha_of("loop/thing-1-work")
        m.dates["heads"]["loop/thing"] = self.day(33)
        self.assertEqual(self.quiet(m)["since"], self.day(33), "the head of a concern's branch")
        m.dates["heads"]["loop/thing"] = self.day(3)
        self.assertIsNone(self.quiet(m))

    def test_a_long_session_loops_branch_is_movement(self):
        m = self.still(60)
        m.loop("loop", front="mode: long-session")
        m.branches["loop/loop"] = m.detached("session", m.main)
        m.dates["heads"]["loop/loop"] = self.day(35)
        self.assertEqual(self.quiet(m)["since"], self.day(35))
        for head, base in (("fix/typo", "loop/loop"), ("loop/loop", "main")):
            with self.subTest(head=head, base=base):
                m.prs[PROJECT].clear()
                m.pr(head, 5, "OPEN", base=base, body="")
                self.assertIsNone(self.quiet(m), "its pull request is open")
        m.prs[PROJECT].clear()
        m.dates["heads"]["loop/loop"] = self.day(1)
        self.assertIsNone(self.quiet(m))

    def test_a_loop_with_an_open_pull_request_is_moving(self):
        for name, pr in {
            "a concern's": dict(head="loop/thing"),
            "a draft": dict(head="loop/thing", draft=True),
            "its documents'": dict(head="docs/anything", body="", files=("docs/loops/loop/thing.md",)),
        }.items():
            with self.subTest(name):
                m = self.still()
                m.pr(number=5, state="OPEN", **pr)
                self.assertIsNone(self.quiet(m))
        m = self.still()
        m.pr("docs/other", 5, "OPEN", body="", files=("docs/loops/loop-two/README.md",))
        m.pr("loop/thing", 6, "CLOSED")
        self.assertIsNotNone(self.quiet(m), "another loop's, or one that was closed, moves nothing")

    def test_a_loop_that_is_done_parked_or_unknown_is_never_offered(self):
        m = self.still()
        m.loop("loop", front="parked: D1", decisions=["| D1 | Parked. | Ana, 2026-08-01 | |"])
        self.assertIsNone(self.quiet(m))
        m = self.still(ships_to="main", claims=["- **C1** It works. Prove: tests, by CI on main."])
        m.land("loop/thing", 1)
        m.prs[PROJECT][-1]["mergedAt"] = self.day(50) + "T10:00:00Z"
        self.assertIsNone(self.quiet(m))
        self.assertEqual(loop_of(self.doc, "loop")["state"], "done")
        m = self.still(ships_to="production")
        m.land("loop/thing", 1)
        m.prs[PROJECT][-1]["mergedAt"] = self.day(50) + "T10:00:00Z"
        m.env_error["production"] = "unreachable"
        self.assertIsNone(self.quiet(m))
        self.assertEqual(loop_of(self.doc, "loop")["state"], "unknown")

    def test_a_loop_in_the_backlog_is_offered_too(self):
        m = self.still(decisions=[])
        self.assertIsNotNone(self.quiet(m))
        self.assertEqual(loop_of(self.doc, "loop")["state"], "backlog")

    def test_dates_that_cannot_be_read_offer_nothing(self):
        def built(m):
            m.land("loop/thing", 1)
            m.prs[PROJECT][-1]["mergedAt"] = self.day(50) + "T10:00:00Z"
        cases = {
            "no dates at all": lambda m: setattr(m, "dates", None),
            "an error": lambda m: m.dates.update(error="git log failed"),
            "no date for the documents": lambda m: m.dates["loops"].clear(),
            "no date for a branch": lambda m: m.branches.update({"loop/thing": m.main}),
            "no date for a merge": lambda m: m.prs[PROJECT][-1].update(mergedAt=None),
            "no date for a commit": lambda m: (m.commit("direct"), m.trailers.append(
                {"sha": sha_of("direct"), "concerns": ["loop/thing"]})),
            "pull requests unread": lambda m: m.pr_error.update({PROJECT: "gh: HTTP 502"}),
        }
        for name, change in cases.items():
            with self.subTest(name):
                m = self.still()
                built(m)
                self.assertIsNotNone(self.quiet(m))
                change(m)
                self.assertIsNone(self.quiet(m))
        facts = self.still().facts()
        self.assertIn("quiet", loop_of(ls.derive(facts), "loop"))
        for change in ({"fetch": {"error": "no network"}}, {"branches": {"heads": None, "error": "git failed"}},
                       {"trailers": {"commits": [], "error": "git failed"}}):
            self.assertNotIn("quiet", loop_of(ls.derive(dict(facts, **change)), "loop"), change)

    # C2.

    def crowded(self):
        """A quiet loop with an open question, a contradiction and a concern to build, which another loop needs."""
        m = self.still(questions=["| Q1 | Which store? | C1 | The database |"])
        m.concern("loop/broken", concern_md(touches="[src/b/]", evidence=[
            "- 2026-08-10 · C1 · CONTRADICTS · rung 1 · staging @? · it fails"]))
        m.concern("loop/free", concern_md(touches="[src/c/]"))
        m.concern("busy/next", concern_md(needs="[loop/free]", touches="[src/d/]"))
        m.concern("busy/after", concern_md(needs="[next]", touches="[src/e/]"))
        m.dates["loops"]["busy"] = self.day(2)
        return m

    def test_an_offer_says_what_parking_would_hide(self):
        m = self.crowded()
        quiet = self.quiet(m)
        self.assertEqual(quiet, {"since": self.day(40), "closing": False, "cards": 2, "steps": 1,
                                 "contradictions": ["loop/broken/C1"], "needed_by": ["busy/next"], "unproven": []})
        self.assertNotIn("quiet", loop_of(self.doc, "busy"))
        # And that is what parking does.
        m.loop("loop", front="parked: D1", decisions=["| D1 | Parked. | Ana, 2026-10-01 | |"])
        parked = m.derive(self)
        before, after = ({i["id"] for i in doc["queue"]} for doc in (self.doc, parked))
        self.assertEqual(len(before - after), quiet["cards"])
        self.assertEqual(after - before, {"stuck/busy/next", "stuck/busy/after"}, "what needed it now waits on a person")
        self.assertEqual(len(self.doc["agents_can_start"]) - len(parked["agents_can_start"]), quiet["steps"])

    def test_a_record_to_write_is_not_a_card(self):
        m = self.still()
        m.concern("loop/finished", concern_md(touches="[src/x/]", ships_to="main",
                                              claims=["- **C1** It works. Prove: tests, by CI on main."]))
        m.land("loop/finished", 1)
        m.prs[PROJECT][-1]["mergedAt"] = self.day(50) + "T10:00:00Z"
        self.assertEqual(self.quiet(m)["cards"], 0)
        self.assertEqual([i["kind"] for i in self.doc["queue"]], ["record"])

    def test_a_dependent_that_is_finished_or_parked_does_not_count(self):
        m = self.crowded()
        m.loop("busy", front="parked: D1", decisions=["| D1 | Parked. | Ana, 2026-10-01 | |"])
        self.assertEqual(self.quiet(m)["needed_by"], [])
        m = self.crowded()
        m.concern("busy/next", concern_md(needs="[loop/free]", extra="parked: D1",
                                          decisions=["| D1 | Parked. | Ana, 2026-10-01 | |"]))
        self.assertEqual(self.quiet(m)["needed_by"], [])

    def live(self):
        """A quiet loop whose one concern is live, with one of its two claims proven."""
        m = self.still(claims=["- **C1** It works. Prove: a run, on staging.",
                               "- **C2** It lasts. Prove: a week, on staging.", "- ~~**C3** It sings.~~"])
        merge = m.land("loop/thing", 1)
        m.prs[PROJECT][-1]["mergedAt"] = self.day(50) + "T10:00:00Z"
        m.serve("staging")
        path = "docs/loops/loop/thing.md"
        m.files[path] = m.files[path].replace("## Evidence\n", "## Evidence\n\n- 2026-08-20 · C1 · HOLDS · rung 1 · "
                                              "staging @%s · it ran\n" % merge[:7])
        return m

    def test_a_loop_whose_work_is_all_live_is_offered_to_be_closed_out(self):
        m = self.live()
        quiet = self.quiet(m)
        self.assertEqual((quiet["closing"], quiet["unproven"]), (True, ["loop/thing/C2"]))
        m.loop("loop", goals=["- **G1** People use it. Prove: a count, on production."])
        self.assertEqual(self.quiet(m)["unproven"], ["loop/thing/C2", "loop/G1"])
        m.concern("loop/later", concern_md(touches="[src/z/]"))
        quiet = self.quiet(m)
        self.assertEqual((quiet["closing"], quiet["unproven"]), (False, []), "one concern is still to build")

    def test_a_parked_concern_does_not_keep_a_loop_from_closing_out_but_nothing_live_does(self):
        parked = concern_md(touches="[src/z/]", extra="parked: D1",
                            decisions=["| D1 | Parked. | Ana, 2026-08-01 | |"])
        m = self.live()
        m.concern("loop/later", parked)
        self.assertTrue(self.quiet(m)["closing"])
        m = self.still()
        m.concern("loop/thing", parked)
        self.assertFalse(self.quiet(m)["closing"])
        m = Mini()
        m.loop("loop")
        m.dates = {"loops": {"loop": self.day(40)}, "heads": {}, "commits": {}, "error": None}
        self.assertFalse(self.quiet(m)["closing"], "a loop with no concerns has nothing live")

    def test_the_board_asks_about_the_loop_with_the_most_cards_first(self):
        m = self.crowded()
        m.concern("alpha/one", concern_md(touches="[src/f/]", decisions=["| D1 | Build it. | Ana, 2026-08-01 | |"]))
        m.dates["loops"]["alpha"] = self.day(90)
        doc = m.derive(self)
        text = ls.board(doc)
        asked = text[text.index("Quiet loops (2)"):text.index("Needs you (")]
        self.assertLess(asked.index("1. loop"), asked.index("2. alpha"))
        for words in ("last moved %s" % self.day(40), "2 cards and 1 agent's step", "loop/broken/C1", "busy/next",
                      "/loop-design loop park", "/loop-design loop keep"):
            self.assertIn(words, asked)
        self.assertIn("Quiet loops (1)", ls.board(doc, "alpha"))
        self.assertNotIn("Quiet loops", ls.board(doc, "busy"))
        closing = ls.board(self.live().derive(self))
        self.assertIn("all its work is live", closing)
        self.assertIn("no current proof: loop/thing/C2", closing)

    # A parked loop that comes back to life.

    def test_work_that_reaches_main_after_a_loop_was_parked_is_drift(self):
        def drift(m):
            return [d for d in m.derive(self)["drift"] if d["where"].endswith(", parked")]
        m = self.still()
        m.loop("loop", front="parked: D1", decisions=["| D1 | Parked. | Ana, %s | |" % self.day(20)])
        m.land("loop/thing", 1)
        m.prs[PROJECT][-1]["mergedAt"] = self.day(20) + "T10:00:00Z"
        self.assertEqual(drift(m), [], "what was merged by the day of the decision is what it parked")
        m.land("loop/thing", 2)
        m.prs[PROJECT][-1]["mergedAt"] = self.day(19) + "T10:00:00Z"
        m.commit("direct")
        m.trailers.append({"sha": sha_of("direct"), "concerns": ["loop/thing"]})
        m.dates["commits"][sha_of("direct")] = self.day(5)
        found = drift(m)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["where"], "docs/loops/loop/README.md, parked")
        for words in ("D1", self.day(20), "#2", sha_of("direct")[:7]):
            self.assertIn(words, found[0]["finding"])
        self.assertNotIn("#1", found[0]["finding"])


class NeedsTest(unittest.TestCase):
    """needs-proven: a need is met once its work is on main and every claim holds on some environment (D50)."""

    def setup(self, claims, evidence=(), ships_to="production", loop_md=LOOP_MD):
        """loop/base merged, shipping to an environment that does not serve it yet, and loop/thing needing it.
        Each evidence line's {main} is replaced by base's merge commit."""
        m = Mini()
        m.files["LOOP.md"] = loop_md
        m.served["local"] = m.root
        merge = m.land("loop/base", 1, files=("src/base/a.py",))
        self.merge = merge
        m.concern("loop/base", concern_md(touches="[src/base/]", ships_to=ships_to, claims=claims,
                                          evidence=[e.format(main=merge[:7]) for e in evidence]))
        m.concern("loop/thing", concern_md(needs="[base]"))
        return m

    def derive(self, m):
        return m.derive(self)

    def thing(self, m):
        doc = self.derive(m)
        return concern(doc, "loop/thing"), concern(doc, "loop/base"), doc

    def test_a_need_proven_only_on_a_local_row_is_met(self):
        m = self.setup(["- **C1** Runs. Prove: the smoke script, on local, then production."],
                       ["- 2026-10-21 · C1 · HOLDS · rung 3 · local @{main} · the smoke script passed"],
                       loop_md=LOCAL_LOOP_MD)
        thing, base, _ = self.thing(m)
        self.assertEqual(base["state"], "merged", "production does not serve it, so it is not done")
        self.assertEqual(thing["state"], "ready")
        self.assertIn("loop/base, which it needs, is proven", thing["reason"])
        m.files["LOOP.md"] = LOOP_MD
        thing, _, _ = self.thing(m)
        self.assertEqual(thing["state"], "blocked", "a line on an environment LOOP.md §3 does not list counts for nothing")
        self.assertIn("local is not a row of LOOP.md §3", thing["reason"])

    def test_a_need_proven_only_by_ci_on_main_is_met_while_ci_is_green(self):
        m = self.setup(["- **C1** Holds. Prove: unit tests, in CI on main, then a run on production."])
        thing, base, _ = self.thing(m)
        self.assertEqual(base["state"], "merged")
        self.assertEqual(thing["state"], "ready")
        m.ci = "failure"
        thing, _, _ = self.thing(m)
        self.assertEqual(thing["state"], "blocked")
        self.assertIn("C1 holds by CI, which is failure on main", thing["reason"])
        m.ci, m.ci_error = "unknown", "gh run list failed"
        thing, _, _ = self.thing(m)
        self.assertEqual(thing["state"], "unknown")
        self.assertTrue(any("gh run list failed" in x for x in thing["inputs"]["missing"]), thing["inputs"]["missing"])

    def test_a_need_proven_on_a_lower_environment_is_met(self):
        m = self.setup(["- **C1** Runs. Prove: a run, on staging, then production."],
                       ["- 2026-10-21 · C1 · HOLDS · rung 1 · staging @{main} · ran"])
        thing, base, _ = self.thing(m)
        self.assertEqual(base["state"], "merged")
        self.assertEqual(thing["state"], "ready")
        self.assertEqual(thing["next"], "/loop-build loop/thing")

    def test_a_need_whose_touches_changed_after_its_holds_is_not_met(self):
        m = self.setup(["- **C1** Runs. Prove: a run, on staging, then production."],
                       ["- 2026-10-21 · C1 · HOLDS · rung 1 · staging @{main} · ran"])
        m.commit("base-change", files=("src/base/b.py",))
        thing, _, _ = self.thing(m)
        self.assertEqual(thing["state"], "blocked")
        self.assertIn("src/base/ changed since", thing["reason"])
        m.commit("unrelated", files=("src/x/z.py",))
        self.assertEqual(self.thing(m)[0]["state"], "blocked", "the change under its touches still stands")

    def test_a_need_with_a_claim_unproven_is_not_met_and_says_how_to_prove_it(self):
        m = self.setup(["- **C1** Runs. Prove: a run, on staging, then production.",
                        "- **C2** Scales. Prove: a load run, on staging, then production."],
                       ["- 2026-10-21 · C1 · HOLDS · rung 1 · staging @{main} · ran"])
        thing, _, doc = self.thing(m)
        self.assertEqual(thing["state"], "blocked")
        self.assertIn("loop/base, which it needs, is merged, and not yet proven on any environment", thing["reason"])
        self.assertIn("C2 has no evidence", thing["reason"])
        self.assertNotIn("C1", thing["reason"].split("not yet proven")[1], "only the claims without a HOLDS")
        self.assertEqual(thing["next"], "/loop-ship production",
                         "with none of its own rows serving it, the need's own next step (needs-proven/D2)")
        self.assertFalse([a for a in doc["agents_can_start"] if a["concern"] == "loop/base"],
                         "no agent can prove what none of its rows serves")
        m.serve("staging")
        thing, _, doc = self.thing(m)
        self.assertEqual(thing["next"], "/loop-prove loop/base staging", "the lowest environment that serves it")
        self.assertIn({"concern": "loop/base", "action": "prove", "command": "/loop-prove loop/base staging"},
                      doc["agents_can_start"])
        self.assertRegex(ls.board(doc), r"(?m)^thing +blocked .+/loop-prove loop/base staging$")

    def test_a_contradicted_or_unmerged_need_is_not_met(self):
        m = self.setup(["- **C1** Runs. Prove: a run, on staging, then production."],
                       ["- 2026-10-21 · C1 · HOLDS · rung 1 · local @{main} · ran",
                        "- 2026-10-22 · C1 · CONTRADICTS · rung 1 · staging @{main} · it did not"],
                       loop_md=LOCAL_LOOP_MD)
        thing, base, _ = self.thing(m)
        self.assertEqual(base["state"], "contradicted")
        self.assertEqual(thing["state"], "blocked", "a contradiction stops what needs it, wherever it was seen")
        self.assertEqual(thing["next"], "/loop-design loop/base")
        m = Mini()
        m.concern("loop/base", concern_md())
        m.pr("loop/base", 1, "OPEN")
        m.concern("loop/thing", concern_md(needs="[base]"))
        thing = concern(self.derive(m), "loop/thing")
        self.assertEqual(thing["state"], "blocked")
        self.assertIn("its work is not on main", thing["reason"])

    def test_a_done_need_is_met(self):
        m = self.setup(["- **C1** Runs. Prove: a run, on production."],
                       ["- 2026-10-21 · C1 · HOLDS · rung 1 · production @{main} · ran"])
        m.serve("production")
        thing, base, _ = self.thing(m)
        self.assertEqual(base["state"], "done")
        self.assertEqual(thing["state"], "ready")

    def test_a_need_is_proven_only_on_its_own_services_rows(self):
        """needs-proven/C3: every row built from one repository serves every concern on main by ancestry, so the
        runner's row serves the status service's need without running its code. The board never names it."""
        m = self.setup(["- **C1** Answers. Prove: a request, on staging/status."], ships_to="staging/status",
                       loop_md=SERVICE_LOOP_MD)
        for env in ("local/status", "staging/status", "staging/runner", "production/status"):
            m.served[env] = m.root
        m.serve("staging/runner")
        m.env_error["staging/status"] = "GET https://status.example/version failed: 404"
        thing, base, doc = self.thing(m)
        self.assertEqual(base["state"], "unknown")
        self.assertEqual(thing["state"], "blocked")
        self.assertEqual(thing["next"], "Check that staging/status answers, then /loop-status again",
                         "none of its own rows serves it, so the need's own next step (D2), never staging/runner")
        self.assertFalse([a for a in doc["agents_can_start"] if a["concern"] == "loop/base"])
        self.assertFalse([line for line in ls.board(doc).splitlines() if "/loop-prove loop/base" in line])
        del m.env_error["staging/status"]
        thing, base, doc = self.thing(m)
        self.assertEqual(base["state"], "merged")
        self.assertEqual(thing["next"], "/loop-ship staging/status")
        m.serve("production/status")
        self.assertEqual(self.thing(m)[0]["next"], "/loop-ship staging/status", "a row above its ships-to is not its own")
        m.serve("local/status")
        thing, _, doc = self.thing(m)
        self.assertEqual(thing["next"], "/loop-prove loop/base local/status", "the lowest of its own rows that serves it")
        self.assertIn({"concern": "loop/base", "action": "prove", "command": "/loop-prove loop/base local/status"},
                      doc["agents_can_start"])
        self.assertRegex(ls.board(doc), r"(?m)^thing +blocked .+/loop-prove loop/base local/status$")
        m.served["local/status"] = m.root
        m.serve("staging/status")
        thing, base, _ = self.thing(m)
        self.assertEqual(base["state"], "shipped")
        self.assertEqual(thing["next"], "/loop-prove loop/base staging/status")
        m.concern("loop/base", m.files["docs/loops/loop/base.md"].replace("ships-to: staging/status",
                                                                          "ships-to: staging/runner"))
        self.assertEqual(self.thing(m)[0]["next"], "/loop-prove loop/base staging/runner",
                         "the runner's row is the place to prove the runner's own concern")


class ChangesAnswerTest(unittest.TestCase):
    """The changes question, answered by real git, for an environment that CD serves from its own branch: each
    deploy is a merge of main into that branch, so the served commit is never on main (SL24, 2026-11-12)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.git("init", "-q", "-b", "main")
        self.write("src/x/a.py", "1")
        self.commit("first")
        self.git("checkout", "-q", "-b", "production")
        self.git("checkout", "-q", "main")
        for n in range(2, 5):
            self.write("src/x/a.py", str(n))
            self.commit("main %d" % n)
            self.write("src/y/b.py", str(n))
            self.commit("elsewhere %d" % n)
            self.deploy()
        self.write("src/y/b.py", "last")
        self.commit("elsewhere last")
        self.deploy()
        self.proof = self.git("rev-parse", "main")
        self.run = ls.Runner(self.tmp, dict(os.environ, **GIT_ENV))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *args):
        return run_git(self.tmp, *args)

    def write(self, path, text):
        os.makedirs(os.path.dirname(os.path.join(self.tmp, path)), exist_ok=True)
        with open(os.path.join(self.tmp, path), "w") as f:
            f.write(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def deploy(self):
        self.git("checkout", "-q", "production")
        self.git("merge", "-q", "--no-ff", "-m", "Merge main into production", "main")
        self.git("checkout", "-q", "main")

    def changes(self, paths=("src/x/",)):
        served = self.git("rev-parse", "production")
        query = {"kind": "changes", "repository": "o/r", "from": self.proof[:7], "to": served, "paths": list(paths)}
        return ls.answer(self.run, query, "o/r")

    def test_earlier_deploy_merges_are_not_changes_since_a_proof_on_main(self):
        self.assertNotEqual(self.git("log", "--format=%H", "%s..production" % self.proof, "--", "src/x/"), "",
                            "the case: git log alone lists the earlier deploy merges")
        result = self.changes()
        self.assertIsNone(result["error"])
        self.assertEqual(result["value"], [])

    def test_a_commit_made_on_the_environments_branch_is_still_a_change(self):
        self.git("checkout", "-q", "production")
        self.write("src/x/a.py", "hotfix")
        self.commit("hotfix on production")
        hotfix = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "main")
        self.assertEqual(self.changes()["value"], [hotfix])
        self.assertEqual(self.changes(paths=("src/y/",))["value"], [], "outside the paths it is no change")

    def test_a_later_main_commit_served_by_the_next_deploy_is_a_change(self):
        self.write("src/x/a.py", "5")
        self.commit("main 5")
        later = self.git("rev-parse", "HEAD")
        self.deploy()
        self.assertEqual(self.changes()["value"], [later])


class FakePages:
    """A Runner whose gh serves `total` pull requests, newest first, or the `nodes` it is given. It answers with only the
    fields a query asks for, as GitHub does. `fail(first, after)` may return an error for a page, and
    `fail_details(numbers)` for a request that names pull requests one by one."""

    def __init__(self, total, fail=lambda first, after: None, nodes=None, fail_details=lambda numbers: None):
        self.nodes = nodes or [full_node(total - i) for i in range(total)]
        self.fail, self.fail_details = fail, fail_details
        self.asked, self.light, self.details = [], [], []

    def run(self, argv, timeout=None, **_):
        given = dict(a.split("=", 1) for flag, a in zip(argv, argv[1:]) if flag in ("-f", "-F"))
        query = given["query"]
        if "pullRequests(" not in query:
            return self.answer_details(query)
        first, after = int(given["first"]), int(given.get("after", 0))
        light = "files(" not in query
        (self.light if light else self.asked).append((first, after))
        error = self.fail(first, after)
        if error:
            return 1, "", error
        end = min(after + first, len(self.nodes))
        nodes = [self.only(n, query) for n in self.nodes[after:end]]
        return 0, json.dumps({"data": {"repository": {"pullRequests": {
            "nodes": nodes, "pageInfo": {"hasNextPage": end < len(self.nodes), "endCursor": str(end)}}}}}), ""

    def answer_details(self, query):
        asked = re.findall(r"(\w+): pullRequest\(number: (\d+)\) \{(.*?)(?=\w+: pullRequest\(|$)", query)
        numbers = [int(n) for _, n, _ in asked]
        self.details.append(numbers)
        error = self.fail_details(numbers)
        if error:
            return 1, "", error
        by_number = {n["number"]: n for n in self.nodes}
        return 0, json.dumps({"data": {"repository": {
            alias: self.only(by_number[int(n)], fields) for alias, n, fields in asked}}}), ""

    @staticmethod
    def only(node, query):
        return {k: v for k, v in node.items() if re.search(r"\b%s\b" % k, query)}


def full_node(number, **fields):
    """A pull request as GitHub's GraphQL API holds it: closed, naming no concern, with checks that passed."""
    return dict({
        "number": number, "title": "Change %d" % number, "headRefName": "fix/%d" % number, "baseRefName": "main",
        "state": "CLOSED", "isDraft": False, "body": "", "url": "https://github.com/%s/pull/%d" % (PROJECT, number),
        "mergeCommit": None, "files": {"nodes": [{"path": "src/%d.py" % number}]},
        "commits": {"nodes": [{"commit": {"statusCheckRollup": {"contexts": {"nodes": [
            {"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "SUCCESS"}]}}}}]}}, **fields)


def names_a_concern(pr):
    return pr["head"].startswith("reports/") or "Concern: reports/" in pr["body"]


class PullRequestPagesTest(unittest.TestCase):
    """Pull requests are read in pages GitHub can answer in time, and either all of them are read or none."""

    def read(self, run):
        with mock.patch.object(ls.time, "sleep") as sleep:
            self.items, error = ls.list_pull_requests(run, PROJECT, names_a_concern)
        self.waits = [call.args[0] for call in sleep.call_args_list]
        return [p["number"] for p in self.items], error

    def test_the_newest_300_are_read_in_full_in_small_pages(self):
        run = FakePages(1000)
        self.assertEqual(self.read(run), (list(range(1000, 700, -1)), None))
        self.assertEqual(run.asked, [(50, n) for n in range(0, 300, 50)])
        self.assertEqual({p["checks"] for p in self.items}, {"success"})
        run = FakePages(60)
        self.assertEqual(self.read(run), (list(range(60, 0, -1)), None))
        self.assertEqual((len(run.asked), run.light, run.details), (2, [], []))
        self.assertEqual(self.read(FakePages(0)), ([], None))
        run = FakePages(300)
        self.assertEqual(len(self.read(run)[0]), 300)
        self.assertEqual((run.light, run.details), ([], []), "nothing is older than the newest 300")

    # live-board/older-prs-read C1.

    def old(self, *special, total=700, **fakes):
        """`total` pull requests, of which the `special` ones are as given."""
        nodes = {n: full_node(n) for n in range(1, total + 1)}
        nodes.update({n["number"]: n for n in special})
        return FakePages(0, nodes=[nodes[n] for n in sorted(nodes, reverse=True)], **fakes)

    def test_an_older_one_that_names_a_concern_is_read_to_the_end_of_the_list(self):
        run = self.old(
            full_node(350, headRefName="reports/queue", state="MERGED", mergeCommit={"oid": "A" * 40}),
            full_node(1, body="Done.\n\nConcern: reports/worker\n", state="MERGED", mergeCommit={"oid": "b" * 40}))
        numbers, error = self.read(run)
        self.assertEqual((numbers, error), (list(range(700, 400, -1)) + [350, 1], None))
        self.assertEqual(run.light, [(100, n) for n in range(300, 700, 100)])
        self.assertEqual(run.details, [[350, 1]], "one request reads what is left of both")
        queue, worker = self.items[-2:]
        self.assertEqual((queue["head"], queue["state"], queue["merge_commit"], queue["files"]),
                         ("reports/queue", "merged", "a" * 40, ["src/350.py"]))
        self.assertIn("Concern: reports/worker", worker["body"])
        self.assertEqual(worker["files"], ["src/1.py"])

    def test_checks_of_an_older_one_are_read_while_it_is_open_and_unknown_after(self):
        run = self.old(full_node(9, headRefName="reports/a", state="MERGED"), full_node(8, state="OPEN"),
                       full_node(7, headRefName="reports/b"))
        self.assertEqual(self.read(run)[0][-3:], [9, 8, 7])
        self.assertEqual([(p["checks"], p["files"]) for p in self.items[-3:]], [
            ("unknown", ["src/9.py"]), ("success", ["src/8.py"]), ("unknown", ["src/7.py"])])

    def test_many_older_ones_are_asked_for_in_bounded_requests(self):
        run = self.old(*[full_node(n, headRefName="reports/x%d" % n) for n in range(1, 121)])
        self.assertEqual(self.read(run), (list(range(700, 400, -1)) + list(range(120, 0, -1)), None))
        self.assertEqual([len(numbers) for numbers in run.details], [50, 50, 20])

    def test_an_older_page_too_heavy_is_split_without_losing_or_repeating_any(self):
        special = [full_node(n, headRefName="reports/x%d" % n) for n in range(1, 401)]
        run = self.old(*special, fail=lambda first, after: "gh: HTTP 502" if after >= 400 and first > 30 else None,
                       fail_details=lambda numbers: "gh: HTTP 502" if len(numbers) > 20 else None)
        self.assertEqual(self.read(run), (list(range(700, 0, -1)), None))
        self.assertEqual(run.light[:4], [(100, 300), (100, 400), (50, 400), (25, 400)])
        self.assertEqual([len(n) for n in run.details[:4]], [50, 25, 12, 12])

    def test_an_older_part_that_cannot_be_read_leaves_the_whole_list_unread(self):
        special = full_node(5, headRefName="reports/a")
        run = self.old(special, fail=lambda first, after: "gh: HTTP 502" if after >= 600 else None)
        self.assertEqual(self.read(run), ([], "gh: HTTP 502"))
        self.assertEqual(len(run.light), 4 + len(ls.PR_RETRY_WAITS))
        run = self.old(special, fail_details=lambda numbers: "gh: HTTP 502")
        self.assertEqual(self.read(run), ([], "gh: HTTP 502"))
        self.assertEqual(len(run.details), 1 + len(ls.PR_RETRY_WAITS))
        run = self.old(special, fail_details=lambda numbers: "gh: Bad credentials (HTTP 401)")
        self.assertEqual(self.read(run), ([], "gh: Bad credentials (HTTP 401)"))
        self.assertEqual(len(run.details), 1)

    def test_an_older_one_that_github_answers_without_is_an_error(self):
        for answer in ("", "[]", '{"data": {"repository": null}}', '{"data": {"repository": {}}}',
                       '{"data": {"repository": {"p5": null}}}'):
            run = self.old(full_node(5, headRefName="reports/a"))
            run.answer_details = lambda query: (0, answer, "")
            numbers, error = self.read(run)
            self.assertEqual(numbers, [], answer)
            self.assertIn("no list", error)

    def test_a_page_too_heavy_is_split_without_losing_or_repeating_any(self):
        run = FakePages(1000, lambda first, after: "gh: HTTP 502" if 300 > after >= 100 and first > 12 else None)
        self.assertEqual(self.read(run), (list(range(1000, 700, -1)), None))
        self.assertEqual(run.asked[:5], [(50, 0), (50, 50), (50, 100), (25, 100), (12, 100)])
        self.assertEqual(self.waits, [1, 3])

    def test_an_outage_ends_after_a_bounded_number_of_tries_with_nothing_read(self):
        run = FakePages(1000, lambda first, after: "gh: HTTP 502" if after >= 50 else None)
        self.assertEqual(self.read(run), ([], "gh: HTTP 502"))
        self.assertEqual(len(run.asked), 2 + len(ls.PR_RETRY_WAITS))

    def test_an_error_that_is_not_an_outage_is_not_retried(self):
        for error in ("gh: Bad credentials (HTTP 401)", "To get started with GitHub CLI, please run:  gh auth login",
                      "gh: Could not resolve to a Repository with the name 'example/x502'."):
            run = FakePages(10, lambda first, after: error)
            self.assertEqual(self.read(run), ([], error))
            self.assertEqual(len(run.asked), 1)

    def test_an_answer_that_is_not_a_list_is_an_error(self):
        run = mock.Mock()
        for out in ("", "[]", '{"data": {"repository": null}}'):
            run.run.return_value = (0, out, "")
            numbers, error = self.read(run)
            self.assertEqual(numbers, [])
            self.assertIn("no list", error)

    def test_checks_keep_the_difference_between_none_and_unknown(self):
        def checks(commits):
            return ls.normalize_pr(ls.gh_shape({"number": 1, "commits": {"nodes": commits}}), PROJECT)["checks"]
        self.assertEqual(checks([]), "unknown")
        self.assertEqual(checks([{"commit": {"statusCheckRollup": None}}]), "none")
        self.assertEqual(checks([{"commit": {"statusCheckRollup": {"contexts": {"nodes": [
            {"__typename": "StatusContext", "state": "SUCCESS"}]}}}}]), "success")

    def test_the_advice_follows_the_error(self):
        for error in ("HTTP 502: 502 Bad Gateway (https://api.github.com/graphql)", "timed out after 60 s",
                      "GitHub answered 502 for /graphql", "GitHub cannot be reached: refused",
                      "check your internet connection or https://githubstatus.com"):
            self.assertEqual(ls.unread_prs_next([error]), ls.OUTAGE_NEXT, error)
        for errors in ([], ["gh: not authenticated"], ["gh: Bad credentials (HTTP 401)"],
                       ["gh: HTTP 502", "gh: Bad credentials (HTTP 401)"]):
            self.assertEqual(ls.unread_prs_next(errors), ls.SIGN_IN_NEXT, errors)


class SkillTest(unittest.TestCase):
    """The script's states are the table's, and the skill runs the script while keeping the table as the
    specification."""

    @classmethod
    def setUpClass(cls):
        with open(SKILL, encoding="utf-8") as f:
            cls.skill = f.read()

    def test_the_script_has_exactly_the_tables_states(self):
        self.assertEqual(list(ls.CONCERN_STATES), derivation_table_states(self.skill) + ["unknown"])
        self.assertEqual(sorted(ls.LOOP_STATES), sorted(loop_states_in_step_5(self.skill) + ["unknown"]))

    def test_the_skill_runs_the_script(self):
        self.assertIn("[scripts/loop_status.py](scripts/loop_status.py)", self.skill)
        for words in ("gather", "derive --facts", "--json"):
            self.assertIn(words, self.skill)

    def test_step_1_reads_pull_requests_of_any_age(self):
        """live-board/older-prs-read C1."""
        step_1 = re.search(r"^1\. \*\*Gather facts once, read-only\.\*\*(.*?)^\d+\. \*\*", self.skill, re.M | re.S).group(1)
        self.assertNotIn("the newest 300 in every state", step_1)
        self.assertRegex(step_1, r"older\s+ones")
        self.assertNotIn("--limit 300 --json <fields>` three times", step_1)

    def test_the_table_has_the_rule_for_another_repository_and_a_loop_unknown(self):
        """command-center/D19 and D37."""
        self.assertRegex(self.skill, r"merged in another\s+repository")
        step_5 = re.search(r"^5\. \*\*Derive each loop's state\.\*\*(.*?)^\d+\. \*\*", self.skill, re.M | re.S).group(1)
        self.assertIn("unknown", step_5)
        self.assertIn("never guessed as active", step_5)

    def test_the_table_proves_a_concern_only_on_its_own_rows(self):
        """command-center/needs-proven D1 and D2."""
        step_4 = re.search(r"^4\. \*\*Derive each concern's state\.\*\*(.*?)^\d+\. \*\*", self.skill, re.M | re.S).group(1)
        self.assertIn("- **Its own rows:**", step_4)
        rows = {r.split("|")[1].strip(): r for r in step_4.splitlines() if r.strip().startswith("| ")}
        self.assertIn("the lowest of its own rows that serves it; when none does", rows["blocked"])
        self.assertIn("any of its own rows below `ships-to`", rows["merged"])


class CommandLineTest(unittest.TestCase):
    def run_script(self, *args, stdin=None):
        return subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, input=stdin)

    def facts(self):
        m = Mini()
        m.land("loop/thing", 1)
        m.concern("loop/thing", concern_md())
        return m.facts()

    def test_derive_reads_a_facts_document(self):
        facts = self.facts()
        result = self.run_script("derive", "--facts", "-", "--json", stdin=json.dumps(facts))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ls.derive(facts))

    def test_a_facts_document_of_another_version_is_refused(self):
        facts = self.facts()
        facts["facts_version"] = ls.FACTS_VERSION + 1
        result = self.run_script("derive", "--facts", "-", stdin=json.dumps(facts))
        self.assertEqual(result.returncode, 2)
        self.assertIn("facts_version", result.stderr)

    def test_an_unknown_scope_is_refused(self):
        result = self.run_script("derive", "--facts", "-", "nowhere", stdin=json.dumps(self.facts()))
        self.assertEqual(result.returncode, 2)
        self.assertIn("nowhere", result.stderr)

    def test_gather_outside_a_repository_fails_cleanly(self):
        tmp = tempfile.mkdtemp(prefix="loop-status-empty-")
        try:
            result = subprocess.run([sys.executable, SCRIPT, "gather", "--repo", tmp], capture_output=True,
                                    text=True, env=dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(tmp)))
            self.assertEqual(result.returncode, 2)
            self.assertIn("not a git repository", result.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()


# --- command-center/owner-queue: Needs you is never empty while unfinished work waits on a person ----------------

OWNER_LOOP_MD = LOOP_MD.replace("## 3. Environments", """## 2. Gates

- **Secrets** (key: secrets; holder: bea): creating, rotating, reading production values
- **Deploy** (key: deploy; holder: ana): deploying to a shared environment

## 3. Environments""").replace(
    "| production | production |",
    "| app | the app's builds | no | no | owner | `sh served.sh app` | |\n"
    "| later | nowhere yet | yes | no | owner | TODO(owner) | |\n"
    "| production | production |")


def owner_only(missing):
    """Whether a concern's missing fact is one only a person can supply (command-center/D76)."""
    return any("may not read" in m or "TODO(owner)" in m for m in missing)


def leads_to_no_one(doc):
    """owner-queue C3: the unfinished concerns that lead to no queue item and to no step an agent can take alone. A
    building concern's open PR holds it, an unknown one whose missing fact the next read may find is the next read's,
    and a blocked one leads wherever its needs do."""
    covered = {r for i in doc["queue"] for r in i["concerns"] + i["unblocks"]}
    covered |= {a["concern"] for a in doc["agents_can_start"]}
    found = {"%s/%s" % (l["id"], c["id"]): c for l in doc["loops"] if l["state"] != "parked" for c in l["concerns"]}
    for ref, c in found.items():
        if c["state"] in ("done", "parked", "building", "integrated") or (
                c["state"] == "unknown" and not owner_only(c["inputs"].get("missing", []))):
            covered.add(ref)
    changed = True
    while changed:
        changed = False
        for ref, c in found.items():
            if ref not in covered and c["state"] == "blocked" and any(
                    ("%s/%s" % (ref.split("/")[0], n) if "/" not in n else n) in covered for n in c["contract"]["needs"]):
                covered.add(ref)
                changed = True
    return sorted(ref for ref in found if ref not in covered)


class OwnerQueueTest(unittest.TestCase):
    """command-center/owner-queue:
    - C1: an UNPROVEN line ending `· needs <who>: <what>` queues a proof item waiting on that person (a login, the
      loop's owner for `owner`, a gate's holder for `gate:<key>`), and `agent` queues nothing (owner-queue D2). A
      line without the segment waits on the loop's owner, with a drift line (D74, D75).
    - C2: a row agents may not read, or whose command is TODO(owner), gives a `fact` item while an unfinished
      concern's state rests on it, and none otherwise (D76).
    - C3: every concern that is neither done nor parked leads to a queue item or to an agent's step; a proof whose
      unproven claims all wait on a person leaves Agents can start; anything else gives a `stuck` item (D77)."""

    def mini(self):
        m = Mini()
        m.files["LOOP.md"] = OWNER_LOOP_MD
        m.loop("loop", front="owner: ana")
        return m

    def shipped(self, m, *lines, ref="loop/thing", claims=None, ships_to="staging"):
        m.land(ref, len(m.merges) + 1)
        m.serve("staging")
        sha = m.main[:7]
        m.concern(ref, concern_md(ships_to=ships_to, claims=claims,
                                  evidence=[line.replace("@SHA", "@" + sha) for line in lines]))

    def proofs(self, doc):
        return {i["id"]: i for i in doc["queue"] if i["kind"] == "proof"}

    # C1

    def test_a_needs_segment_names_whom_the_proof_waits_on(self):
        for who, waits_on, gate in (("cara", "cara", None), ("owner", "ana", None), ("gate:secrets", "bea", "secrets")):
            with self.subTest(who=who):
                m = self.mini()
                self.shipped(m, "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @SHA · no phone here · needs %s: "
                                "a real phone" % who)
                doc = m.derive(self)
                item = self.proofs(doc)["loop/thing/C1"]
                self.assertEqual((item["waits_on"], item["gate"]), (waits_on, gate))
                self.assertEqual((item["detail"]["missing"], item["detail"]["supplied_by"]), ("a real phone", who))
                self.assertNotIn("loop/thing", [a["concern"] for a in doc["agents_can_start"]],
                                 "a proof waiting on a person is not an agent's to start")
                self.assertFalse([d for d in doc["drift"] if "needs" in d["finding"]])

    def test_needs_agent_queues_nothing(self):
        m = self.mini()
        self.shipped(m, "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @SHA · it timed out · needs agent: a rerun")
        doc = m.derive(self)
        self.assertEqual(doc["queue"], [])
        self.assertEqual([a["concern"] for a in doc["agents_can_start"]], ["loop/thing"])

    def test_a_line_without_the_segment_waits_on_the_loops_owner_and_is_drift(self):
        m = self.mini()
        self.shipped(m, "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @SHA · Not run: it is a write to staging, "
                        "which agents may not do. The owner can run it")
        doc = m.derive(self)
        item = self.proofs(doc)["loop/thing/C1"]
        self.assertEqual(item["waits_on"], "ana")
        self.assertIn("The owner can run it", item["detail"]["missing"])
        self.assertEqual(item["detail"]["supplied_by"], "owner")
        drift = [d for d in doc["drift"] if "needs <who>" in d["finding"]]
        self.assertEqual(len(drift), 1, doc["drift"])
        self.assertIn("C1", drift[0]["where"])

    def test_a_line_the_old_phrase_matched_keeps_its_person(self):
        m = self.mini()
        self.shipped(m, "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @SHA · needs a real phone, which only Ana has")
        item = self.proofs(m.derive(self))["loop/thing/C1"]
        self.assertEqual((item["detail"]["missing"], item["detail"]["supplied_by"]), ("a real phone", "Ana"))
        self.assertEqual(item["waits_on"], "ana", "Ana is a name, not a login, so the loop's owner is asked")

    def test_a_proof_with_one_claim_an_agent_can_prove_stays_an_agents(self):
        m = self.mini()
        self.shipped(m, "- 2026-10-10 · C1 · UNPROVEN · rung 1 · staging @SHA · no phone · needs owner: a phone",
                     claims=["- **C1** It works. Prove: a run, on staging.",
                             "- **C2** It is fast. Prove: a run, on staging."])
        doc = m.derive(self)
        self.assertIn("loop/thing/C1", self.proofs(doc))
        self.assertEqual([a["concern"] for a in doc["agents_can_start"]], ["loop/thing"], "C2 is an agent's to prove")

    # C2

    def test_an_unreadable_row_with_concerns_resting_on_it_is_a_fact_item(self):
        m = self.mini()
        m.land("loop/screen", 1)
        m.concern("loop/screen", concern_md(ships_to="app"))
        m.land("loop/menu", 2)
        m.concern("loop/menu", concern_md(ships_to="app"))
        doc = m.derive(self)
        facts = [i for i in doc["queue"] if i["kind"] == "fact"]
        self.assertEqual([i["id"] for i in facts], ["fact/app"])
        fact = facts[0]
        self.assertEqual(fact["concerns"], ["loop/menu", "loop/screen"])
        self.assertEqual(fact["waits_on"], "ana")
        self.assertEqual(fact["detail"]["environment"], "app")
        self.assertIn("may not read app", fact["detail"]["error"])
        self.assertEqual(fact["detail"]["command"], "/loop-status loop")
        self.assertFalse([i for i in doc["queue"] if i["kind"] == "stuck"], "the fact item leads them to someone")

    def test_a_todo_row_gives_a_fact_item_only_while_a_concern_rests_on_it(self):
        m = self.mini()
        m.concern("loop/thing", concern_md())
        doc = m.derive(self)
        self.assertFalse([i for i in doc["queue"] if i["kind"] == "fact"], "no concern rests on app or later")
        m.land("loop/later", 1)
        m.concern("loop/later", concern_md(ships_to="later"))
        facts = [i for i in m.derive(self)["queue"] if i["kind"] == "fact"]
        self.assertEqual([(i["id"], i["concerns"]) for i in facts], [("fact/later", ["loop/later"])])
        self.assertIn("TODO(owner)", facts[0]["detail"]["error"])

    # C3

    def test_a_concern_that_leads_to_no_one_is_a_stuck_item(self):
        """Merged work whose ships-to names no LOOP.md §3 row: no agent can read or add the row, and no row means no
        fact item, so before D77 nothing on the board led anywhere from it."""
        m = self.mini()
        m.land("loop/thing", 1)
        m.concern("loop/thing", concern_md(ships_to="nowhere"))
        doc = m.derive(self)
        thing = concern(doc, "loop/thing")
        self.assertEqual(thing["state"], "unknown")
        stuck = [i for i in doc["queue"] if i["kind"] == "stuck"]
        self.assertEqual([(i["id"], i["concerns"], i["waits_on"]) for i in stuck],
                         [("stuck/loop/thing", ["loop/thing"], "ana")])
        self.assertEqual(stuck[0]["detail"]["state"], "unknown")
        self.assertEqual(stuck[0]["detail"]["reason"], thing["reason"])
        self.assertEqual(stuck[0]["detail"]["next"], thing["next"])
        self.assertEqual(stuck[0]["detail"]["command"], "/loop-status loop/thing")
        self.assertEqual(leads_to_no_one(doc), [])

    def test_a_concern_with_an_agents_step_is_not_stuck(self):
        m = self.mini()
        m.loop("loop", front="owner: ana", decisions=[
            "| D1 | Use the queue. | Ana, 2026-10-02 | Supersedes D2 |",
            "| ~~D2~~ | ~~Use a table.~~ superseded by D1, 2026-10-02 | Ana, 2026-10-01 | |"])
        m.concern("loop/thing", concern_md(needs="[D2]"))
        doc = m.derive(self)
        self.assertEqual(doc["agents_can_start"], [
            {"concern": "loop/thing", "action": "design", "command": "/loop-design loop/thing"}])
        self.assertEqual(doc["queue"], [])

    def test_todays_case_puts_every_owner_gap_in_needs_you(self):
        """The 2026-10-28 board: prose UNPROVEN lines naming the owner, an unreadable row with concerns resting on
        it, and TODO(owner) rows nothing ships to. Needs you was empty; now each gap is an item for a person."""
        m = self.mini()
        self.shipped(m, "- 2026-10-25 · C1 · UNPROVEN · rung 1 · staging @SHA · Not run: wiping the cache is a write "
                        "to staging, which agents may not do. The owner can run it", ref="loop/service")
        self.shipped(m, "- 2026-10-25 · C1 · UNPROVEN · rung 1 · staging @SHA · Not run: it needs a registered device",
                     ref="loop/notify")
        m.land("loop/screen", 9)
        m.concern("loop/screen", concern_md(ships_to="app"))
        doc = m.derive(self)
        self.assertEqual(sorted(i["id"] for i in doc["queue"]),
                         ["fact/app", "loop/notify/C1", "loop/service/C1"])
        self.assertTrue(all(i["waits_on"] == "ana" for i in doc["queue"]))
        self.assertEqual(doc["agents_can_start"], [])
        self.assertEqual(leads_to_no_one(doc), [])


# --- long-session/status-reads-loop-branch: a long-session loop's state, from its loop branch ---------------------

def independent_body(ref, claims=("C1",), review="no blocking finding", verdict="HOLDS"):
    """A concern PR's body as long-session mode writes it (docs/method.md, Long-session mode): the build's proof, then
    one independent verdict line per claim and one for the review."""
    lines = ["## What this changes", "", "It parses.", "", "## How it was proven before the merge", ""]
    lines += ["- [x] %s: HOLDS (rung 5, local, @abc1234): the unit tests" % c for c in claims]
    lines += [""] + ["Independent %s: %s (rung 3, local, @abc1234) · reran the smoke script" % (c, verdict)
                     for c in claims]
    lines += ["Independent review: %s" % review, "", "Concern: %s" % ref, ""]
    return "\n".join(lines)


def drift_of(doc):
    """The drift beyond what a Mini's LOOP.md always gives (§2 names no keys, §1 names no login)."""
    return [d for d in doc["drift"] if not d["where"].startswith("LOOP.md")]


INTEGRATION_SECTION = """
## Integration

| Check | Covers | Prove | Approved by |
| --- | --- | --- | --- |
| A file imported on staging is stored unchanged | `parser/C1`, `parser/C2` | `sh scripts/roundtrip.sh`, on staging | D7 |
"""


class LongSessionTest(unittest.TestCase):
    """long-session/status-reads-loop-branch:
    - C1: in a loop with `mode: long-session`, a concern whose PR merged into `loop/<loop>` with an independent HOLDS
      for every claim and no blocking finding, and none of whose work is on main, is integrated; a need on it in the
      same loop is met (long-session/D4), and one from another loop is not. One merged without the independent
      verdicts, one only on its own branch, and the same facts in a loop without the mode derive as before. The
      branch `loop/<loop>` and its graduation merge are never a concern's work.
    - C2: staging serving the head of `loop/<loop>` is that loop's integration run, not drift; a loop branch no
      long-session loop owns, or a loop branch on another environment than staging, is a finding (D9).
    - C3: once `loop/<loop>` is on main, each claim the Integration section covers without a staging HOLDS, and each
      claim no check covers, is a named gap (D10); a loop whose concerns' work is on main but whose branch head is not
      an ancestor of main is drift (D12, D16)."""

    def setUp(self):
        self.work = {}

    def mini(self, mode=True, loop="imports"):
        m = Mini()
        m.loop(loop, front="mode: long-session" if mode else "")
        m.branches["loop/%s" % loop] = m.main
        m.concern("%s/parser" % loop, concern_md(touches="[src/parser/]", claims=[
            "- **C1** A sheet parses. Prove: 3 sheets, on staging.",
            "- **C2** A bad sheet is refused. Prove: 1 bad sheet, on staging."]))
        m.concern("%s/storage" % loop, concern_md(needs="[parser]", touches="[src/storage/]"))
        return m

    def integrate(self, m, ref, number, body=None, files=("src/parser/a.py",)):
        """A concern PR merged into its loop's branch, as GitHub merges one: a work commit with the Concern trailer and
        a merge commit, which becomes the loop branch's head."""
        branch = "loop/%s" % ref.split("/")[0]
        base = m.branches[branch]
        work = m.add("%s-%d-work" % (ref, number), [base], list(files), "Parse a sheet\n\nConcern: %s" % ref)
        merge = m.add("%s-%d-merge" % (ref, number), [base, work], [],
                      "Merge pull request #%d from example/%s" % (number, ref))
        m.branches[branch] = merge
        m.pr(ref, number, "MERGED", merge_sha=merge, base=branch,
             body=independent_body(ref, ("C1", "C2")) if body is None else body, files=files)
        self.work[ref] = work
        return merge

    def graduate(self, m, loop="imports", number=40, squash=False):
        """The owner merges loop/<loop> into main: with a merge commit, or (against D12) squashed."""
        branch = "loop/%s" % loop
        head = m.branches[branch]
        subject = "Merge pull request #%d from example/%s" % (number, branch)
        if squash:
            m.main = m.add("%s-squash" % branch, [m.main], ["src/parser/a.py"], "Import sheets (#%d)" % number)
            m.merges.insert(0, {"sha": m.main, "subject": "Import sheets (#%d)" % number})
            m.trailers.insert(0, {"sha": m.main, "concerns": ["%s/parser" % loop]})
        else:
            m.main = m.add("%s-merge" % branch, [m.main, head], [], subject)
            m.merges.insert(0, {"sha": m.main, "subject": subject})
            for ref, work in sorted(self.work.items()):
                m.trailers.insert(0, {"sha": work, "concerns": [ref]})
        m.pr(branch, number, "MERGED", merge_sha=m.main, body="The imports loop.\n")
        return m.main

    def doc(self, m):
        return m.derive(self)

    # C1

    def test_a_concern_merged_into_the_loop_branch_with_an_independent_holds_is_integrated(self):
        m = self.mini()
        self.integrate(m, "imports/parser", 15)
        doc = self.doc(m)
        parser, storage = concern(doc, "imports/parser"), concern(doc, "imports/storage")
        self.assertEqual(parser["state"], "integrated")
        self.assertIn("#15 merged into loop/imports with an independent HOLDS for C1, C2", parser["reason"])
        self.assertIn("loop/imports", parser["next"])
        self.assertEqual(storage["state"], "ready", "a need in the same long-session loop is met once integrated")
        self.assertIn("imports/parser, which it needs, is integrated", storage["reason"])
        self.assertEqual(doc["agents_can_start"], [
            {"concern": "imports/storage", "action": "build", "command": "/loop-build imports/storage"}])
        self.assertEqual(leads_to_no_one(doc), [])
        self.assertEqual(drift_of(doc), [])
        self.assertRegex(ls.board(doc, "imports"), r"(?m)^parser +integrated ")

    def test_its_own_branch_still_existing_does_not_hide_it(self):
        m = self.mini()
        self.integrate(m, "imports/parser", 15)
        m.branches["imports/parser"] = self.work["imports/parser"]
        self.assertEqual(concern(self.doc(m), "imports/parser")["state"], "integrated")

    def test_without_every_independent_verdict_it_is_not_integrated(self):
        ref = "imports/parser"
        cases = {
            "no independent lines": "Parses.\n\n## How it was proven before the merge\n\n- [x] C1: HOLDS\n\n"
                                    "Concern: %s\n" % ref,
            "one claim without": independent_body(ref, ("C1",)),
            "a blocking finding": independent_body(ref, ("C1", "C2"), review="blocking: it drops the last row"),
            "no review line": independent_body(ref, ("C1", "C2")).replace(
                "Independent review: no blocking finding\n", ""),
            "a CONTRADICTS": independent_body(ref, ("C1", "C2"), verdict="CONTRADICTS"),
        }
        for case, body in cases.items():
            with self.subTest(case=case):
                m = self.mini()
                self.integrate(m, ref, 15, body=body)
                doc = self.doc(m)
                parser = concern(doc, ref)
                self.assertEqual(parser["state"], "building")
                self.assertIn("independent", parser["next"].lower())
                self.assertEqual(concern(doc, "imports/storage")["state"], "blocked")
                self.assertTrue(any("loop/imports without" in d["finding"] for d in doc["drift"]), doc["drift"])

    def test_a_concern_only_on_its_own_branch_is_building_and_blocks_what_needs_it(self):
        m = self.mini()
        m.pr("imports/parser", 15, "OPEN", base="loop/imports", body=independent_body("imports/parser", ("C1", "C2")))
        doc = self.doc(m)
        self.assertEqual(concern(doc, "imports/parser")["state"], "building")
        self.assertEqual(concern(doc, "imports/storage")["state"], "blocked")

    def test_a_need_from_another_loop_is_not_met_by_integrated(self):
        m = self.mini()
        self.integrate(m, "imports/parser", 15)
        m.concern("exports/writer", concern_md(needs="[imports/parser]", touches="[src/writer/]"))
        writer = concern(self.doc(m), "exports/writer")
        self.assertEqual(writer["state"], "blocked")
        self.assertIn("imports/parser, which it needs, is integrated, and its work is not on main", writer["reason"])

    def test_a_loop_without_the_mode_derives_as_before(self):
        m = self.mini(mode=False)
        self.integrate(m, "imports/parser", 15)
        doc = self.doc(m)
        parser = concern(doc, "imports/parser")
        self.assertEqual(parser["state"], "unknown")
        self.assertIn("No row of the table matches", parser["reason"])
        self.assertEqual(concern(doc, "imports/storage")["state"], "blocked")
        self.assertNotIn("integration", loop_of(doc, "imports"))
        self.assertEqual(drift_of(doc), [])

    def test_without_pull_requests_integrated_and_building_cannot_be_told_apart(self):
        m = self.mini()
        self.integrate(m, "imports/parser", 15)
        m.branches["imports/parser"] = self.work["imports/parser"]
        m.pr_error[PROJECT] = "gh: not authenticated"
        parser = concern(self.doc(m), "imports/parser")
        self.assertEqual(parser["state"], "unknown")
        self.assertTrue(any("pull requests" in f for f in parser["inputs"]["missing"]), parser["inputs"])

    def test_the_loop_branch_and_its_graduation_merge_are_never_a_concerns_work(self):
        # A loop named loop with a concern named imports has the ref loop/imports, which is also the long-session
        # loop imports' branch. The branch, its pull request into main and its merge commit belong to the loop.
        m = self.mini()
        m.concern("loop/imports", concern_md(touches="[src/other/]"))
        self.integrate(m, "imports/parser", 15)
        self.graduate(m)
        other = concern(self.doc(m), "loop/imports")
        self.assertEqual(other["state"], "ready")
        self.assertEqual(other["inputs"]["prs"], [])
        self.assertIs(other["inputs"]["branch"]["exists"], False)
        # From git alone, the graduation merge's subject does not link it either.
        m.pr_error[PROJECT] = "gh: not authenticated"
        other = concern(self.doc(m), "loop/imports")
        self.assertNotIn("merges", other["inputs"])
        self.assertEqual(other["state"], "unknown", "without pull requests, ready and building cannot be told apart")
        # Without the long-session loop, the same branch is concern loop/imports' work, as before.
        m = self.mini(mode=False)
        m.concern("loop/imports", concern_md(touches="[src/other/]"))
        self.assertEqual(concern(self.doc(m), "loop/imports")["state"], "building")

    # C2

    def test_staging_serving_the_loop_branch_head_is_its_integration_run(self):
        m = self.mini()
        head = self.integrate(m, "imports/parser", 15)
        m.serve("staging", head)
        doc = self.doc(m)
        integration = loop_of(doc, "imports")["integration"]
        self.assertEqual(integration["branch"], "loop/imports")
        self.assertEqual(integration["head"], head)
        self.assertEqual(integration["runs"], ["staging"])
        self.assertIs(integration["on_main"], False)
        self.assertEqual(drift_of(doc), [])
        text = ls.board(doc, "imports")
        self.assertIn("staging serves %s (loop/imports)" % head[:7], text)
        self.assertIn("loop/imports @%s: not on main; staging serves it, the loop's integration run" % head[:7], text)

    def test_another_loop_branch_on_staging_is_a_finding(self):
        m = self.mini()
        self.integrate(m, "imports/parser", 15)
        stray = m.detached("stray", m.main, files=("src/z.py",))
        m.branches["loop/exports"] = stray
        m.serve("staging", stray)
        doc = self.doc(m)
        self.assertEqual(loop_of(doc, "imports")["integration"]["runs"], [])
        findings = [d for d in doc["drift"] if "loop/exports" in d["finding"]]
        self.assertEqual(len(findings), 1, doc["drift"])
        self.assertIn("staging", findings[0]["where"])
        self.assertIn("long-session/D9", findings[0]["finding"])

    def test_two_long_session_loops_each_read_their_own_run(self):
        m = self.mini()
        m.loop("exports", front="mode: long-session")
        m.branches["loop/exports"] = m.main
        m.concern("exports/writer", concern_md(touches="[src/writer/]"))
        self.integrate(m, "imports/parser", 15)
        head = self.integrate(m, "exports/writer", 16, body=independent_body("exports/writer"),
                              files=("src/writer/a.py",))
        m.serve("staging", head)
        doc = self.doc(m)
        self.assertEqual(loop_of(doc, "imports")["integration"]["runs"], [])
        self.assertEqual(loop_of(doc, "exports")["integration"]["runs"], ["staging"])
        self.assertEqual(concern(doc, "exports/writer")["state"], "integrated")
        self.assertEqual(drift_of(doc), [])

    def test_two_loop_branches_on_staging_at_once_are_a_finding(self):
        m = self.mini()
        m.files["LOOP.md"] = LOOP_MD.replace(
            "| staging | staging | yes | no | owner | `sh served.sh staging` | |",
            "| staging/a | staging | yes | no | owner | `sh served.sh staging-a` | |\n"
            "| staging/b | staging | yes | no | owner | `sh served.sh staging-b` | |")
        m.loop("exports", front="mode: long-session")
        m.branches["loop/exports"] = m.main
        m.concern("exports/writer", concern_md(touches="[src/writer/]"))
        imports = self.integrate(m, "imports/parser", 15)
        exports = self.integrate(m, "exports/writer", 16, body=independent_body("exports/writer"),
                                 files=("src/writer/a.py",))
        m.served.update({"staging/a": imports, "staging/b": exports})
        doc = self.doc(m)
        self.assertEqual(loop_of(doc, "imports")["integration"]["runs"], ["staging/a"])
        self.assertEqual(loop_of(doc, "exports")["integration"]["runs"], ["staging/b"])
        findings = [d for d in drift_of(doc) if "more than one loop branch" in d["finding"]]
        self.assertEqual(len(findings), 1, doc["drift"])

    def test_a_loop_branch_beyond_staging_is_a_finding(self):
        m = self.mini()
        head = self.integrate(m, "imports/parser", 15)
        m.serve("production", head)
        doc = self.doc(m)
        self.assertEqual(loop_of(doc, "imports")["integration"]["runs"], [])
        self.assertTrue(any("production" in d["where"] and "loop/imports" in d["finding"] for d in doc["drift"]),
                        doc["drift"])

    def test_a_commit_on_no_branch_is_neither_a_run_nor_a_finding(self):
        m = self.mini()
        self.integrate(m, "imports/parser", 15)
        m.serve("staging", m.detached("hotfix", m.main, files=("src/z.py",)))
        doc = self.doc(m)
        self.assertEqual(loop_of(doc, "imports")["integration"]["runs"], [])
        self.assertEqual(drift_of(doc), [])

    # C3

    def graduated(self, evidence=()):
        m = self.mini()
        m.files["docs/loops/imports/README.md"] = readme_md(front="mode: long-session") + INTEGRATION_SECTION
        self.integrate(m, "imports/parser", 15)
        self.integrate(m, "imports/storage", 16, body=independent_body("imports/storage"),
                       files=("src/storage/a.py",))
        merge = self.graduate(m)
        m.concern("imports/parser", concern_md(touches="[src/parser/]", claims=[
            "- **C1** A sheet parses. Prove: 3 sheets, on staging.",
            "- **C2** A bad sheet is refused. Prove: 1 bad sheet, on staging."],
            evidence=[e.replace("@SHA", "@" + self.work["imports/parser"][:7]) for e in evidence]))
        return m, merge

    def test_once_on_main_each_unproven_covered_claim_and_each_uncovered_claim_is_a_gap(self):
        m, merge = self.graduated(["- 2026-12-16 · C1 · HOLDS · rung 1 · staging @SHA · 3 sheets round-tripped"])
        doc = self.doc(m)
        integration = loop_of(doc, "imports")["integration"]
        self.assertIs(integration["on_main"], True)
        gaps = {g["claim"]: g for g in integration["gaps"]}
        self.assertEqual(sorted(gaps), ["imports/parser/C2", "imports/storage/C1"])
        self.assertEqual(gaps["imports/parser/C2"]["covered_by"], "A file imported on staging is stored unchanged")
        self.assertIn("no staging HOLDS", gaps["imports/parser/C2"]["why"])
        self.assertIsNone(gaps["imports/storage/C1"]["covered_by"])
        self.assertIn("no check", gaps["imports/storage/C1"]["why"])
        self.assertNotEqual(concern(doc, "imports/parser")["state"], "integrated", "its work is on main now")
        self.assertEqual(drift_of(doc), [])
        text = ls.board(doc, "imports")
        self.assertIn("Gaps (2)", text)
        self.assertIn("imports/storage/C1: no check of the Integration section covers it", text)

    def test_a_covered_claim_whose_staging_holds_cites_a_commit_off_main_is_a_gap(self):
        m, _ = self.graduated(["- 2026-12-16 · C1 · HOLDS · rung 1 · staging @%s · 3 sheets" % sha_of("elsewhere")[:7]])
        m.detached("elsewhere", m.root)
        gaps = {g["claim"] for g in loop_of(self.doc(m), "imports")["integration"]["gaps"]}
        self.assertIn("imports/parser/C1", gaps)

    def test_before_graduation_there_are_no_gaps(self):
        m = self.mini()
        m.files["docs/loops/imports/README.md"] = readme_md(front="mode: long-session") + INTEGRATION_SECTION
        self.integrate(m, "imports/parser", 15)
        self.assertEqual(loop_of(self.doc(m), "imports")["integration"]["gaps"], [])

    def test_a_loop_branch_just_cut_from_main_is_not_on_main(self):
        m = self.mini()
        integration = loop_of(self.doc(m), "imports")["integration"]
        self.assertEqual((integration["head"], integration["on_main"], integration["gaps"]), (m.main, False, []))

    def test_a_squash_merged_loop_branch_is_drift(self):
        m = self.mini()
        self.integrate(m, "imports/parser", 15)
        self.graduate(m, squash=True)
        doc = self.doc(m)
        self.assertIs(loop_of(doc, "imports")["integration"]["on_main"], False)
        self.assertEqual(loop_of(doc, "imports")["integration"]["gaps"], [])
        squash = [d for d in doc["drift"] if "not an ancestor of main" in d["finding"]]
        self.assertEqual(len(squash), 1, doc["drift"])
        self.assertIn("long-session/D12", squash[0]["finding"])
        self.assertIn("docs/loops/imports/README.md", squash[0]["where"])


class LongSessionSkillTest(unittest.TestCase):
    """long-session/D19: the table names integrated just above building, as the schema does."""

    def test_the_table_has_integrated_just_above_building(self):
        with open(SKILL, encoding="utf-8") as f:
            states = derivation_table_states(f.read())
        self.assertEqual(states[states.index("integrated") + 1], "building")
