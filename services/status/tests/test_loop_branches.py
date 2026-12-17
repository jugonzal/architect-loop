"""The service sees what is on a long-session loop's branch (long-session/status-service-loop-branches C1, D18).

A concern of a loop in long-session mode is `integrated` once its pull request merged into `loop/<loop>` with the
independent verdict lines in its body, while none of its work is on main (long-session/D3). The service gathers no
new fact for it: it already reads each pull request's base and body from GitHub, and the branches and the git
questions from its clone, and it derives with the terminal's loop_status.py. This test builds that world, with the
loop and the concern from tests/fixtures/loop_status/ and its pull request's body from the same fixture, and checks
that the service and the terminal derive the same document, `integrated` included, and that without the base the
service could not.

The terminal's facts come from loop_status.py gather on a clone of the same origin, with
tests/fixtures/loop_status/fake_gh.py as gh, answering the pull requests the fake GitHub holds.
"""

import json
import os
import shutil
import sys
from unittest import mock

from status import derivation, github as github_module
from status.facts import Gatherer
from status.github import GitHubApp

from support import APP_ID, APP_PEM, AS_OF, NOW, PROJECT, ROOT, ServiceTestCase, concern, git

LS = derivation.load()
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "loop_status")
FAKE_GH = os.path.join(FIXTURES, "fake_gh.py")
LOOP = "imports"
CONCERN = "imports/parser"
LOOP_BRANCH = "loop/imports"
NUMBER = 15


def fixture(path):
    with open(os.path.join(FIXTURES, path), encoding="utf-8") as f:
        return f.read()


def fixture_pr(number):
    """A pull request of the fixture world, whose body carries the independent verdict lines (docs/method.md)."""
    world = json.loads(fixture("world.json"))
    return next(p for p in world["pull_requests"] if p["number"] == number)


class LoopBranchTest(ServiceTestCase):
    def setUp(self):
        super().setUp()
        pr = fixture_pr(NUMBER)
        self.assertEqual((pr["head"], pr["base"]), (CONCERN, LOOP_BRANCH))
        self.assertIn("Independent C1: HOLDS", pr["body"])
        self.assertIn("Independent review: no blocking finding", pr["body"])
        work = self.world.work
        # The loop, in long-session mode, and its concern, as the fixture project writes them.
        self.world.commit({"docs/loops/imports/README.md": fixture("project/docs/loops/imports/README.md"),
                           "docs/loops/imports/parser.md": fixture("project/docs/loops/imports/parser.md")},
                          "Write the imports loop")
        # loop/imports, cut from main; the concern's branch, cut from it; its pull request merged into it with a
        # merge commit, and its branch deleted, as GitHub leaves it.
        git("branch", LOOP_BRANCH, "main", cwd=work)
        git("push", "--quiet", "origin", LOOP_BRANCH, cwd=work)
        git("branch", CONCERN, LOOP_BRANCH, cwd=work)
        self.world.commit({"src/imports/parser.py": "SHEETS = 3\n"},
                          "Parse a spreadsheet into one row per report\n\nConcern: %s" % CONCERN, branch=CONCERN)
        git("checkout", "--quiet", LOOP_BRANCH, cwd=work)
        git("merge", "--quiet", "--no-ff", "-m", "Merge pull request #%d from example/%s" % (NUMBER, CONCERN),
            CONCERN, cwd=work)
        git("push", "--quiet", "origin", LOOP_BRANCH, cwd=work)
        self.merge = git("rev-parse", LOOP_BRANCH, cwd=work)
        git("checkout", "--quiet", "main", cwd=work)
        self.world.delete_branch(CONCERN)
        # Main moves on without it.
        self.world.commit({"src/c.py": "z = 1\n"}, "Fix a typo")
        self.github.pr(NUMBER, CONCERN, state="MERGED", base=LOOP_BRANCH, body=pr["body"], merge=self.merge,
                       files=tuple(pr["files"]))

    def service_facts(self):
        app = GitHubApp(APP_ID, APP_PEM, api_url=self.github.url)
        return Gatherer(PROJECT, settings=self.settings, github=app, ls=LS, now=lambda: NOW).facts()

    def terminal_facts(self):
        clone = os.path.join(self.tmp, "terminal")
        git("clone", "--quiet", self.world.origin, clone)
        bin_dir = os.path.join(self.tmp, "bin")
        os.makedirs(bin_dir)
        os.symlink(shutil.which("git"), os.path.join(bin_dir, "git"))
        os.symlink(shutil.which("sh"), os.path.join(bin_dir, "sh"))
        gh = os.path.join(bin_dir, "gh")
        with open(gh, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, FAKE_GH))
        os.chmod(gh, 0o755)
        state = os.path.join(self.tmp, "gh-state.json")
        with open(state, "w", encoding="utf-8") as f:
            json.dump({"authenticated": True, "repositories": {PROJECT: {
                "pull_requests": self.github.gh_prs(), "runs": {}, "default_branch": "main"}}}, f)
        env = {"PATH": bin_dir, "HOME": self.tmp, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               "FAKE_GH_STATE": state, "FAKE_GH_LOG": os.path.join(self.tmp, "gh-log.jsonl")}
        return LS.gather(root=clone, project=PROJECT, as_of=AS_OF, env=env)

    def test_the_service_carries_the_base_and_the_body_of_a_pull_request_into_a_loop_branch(self):
        facts = self.service_facts()
        items = next(e for e in facts["pull_requests"] if e["repository"] == PROJECT)["items"]
        pr = next(p for p in items if p["number"] == NUMBER)
        self.assertEqual(pr["base"], LOOP_BRANCH)
        self.assertEqual(pr["state"], "merged")
        self.assertEqual(pr["merge_commit"], self.merge)
        self.assertIn("Independent C1: HOLDS", pr["body"])
        self.assertEqual(facts["branches"]["heads"][LOOP_BRANCH], self.merge)

    def test_the_service_and_the_terminal_derive_integrated_and_the_same_document(self):
        service = self.service_facts()
        terminal = self.terminal_facts()
        # Every fact both read from git and GitHub is the same.
        for key in ("files", "main", "branches", "trailers", "merges", "pull_requests"):
            with self.subTest(fact=key):
                self.assertEqual(service[key], terminal[key])
        # What each environment serves is read differently by design (a GET against the row's URL, or its command;
        # test_served.py covers it), so the terminal's document is derived with the service's reading of it.
        terminal["environments"] = service["environments"]
        expected = LS.derive(terminal)
        self.assertEqual(concern(expected, CONCERN)["state"], "integrated")
        self.assertEqual(LS.derive(service), expected)
        served = self.status()
        self.assertEqual(concern(served, CONCERN)["state"], "integrated", concern(served, CONCERN))
        self.assertEqual(served, expected)

    def test_without_the_base_the_service_would_not_derive_integrated(self):
        """The test above really rests on the base: drop it from what the service reads, and integrated is gone."""
        shape = github_module.gh_shape

        def without_base(node):
            raw = shape(node)
            raw.pop("baseRefName")
            return raw

        with mock.patch.object(github_module, "gh_shape", without_base):
            facts = self.service_facts()
        items = next(e for e in facts["pull_requests"] if e["repository"] == PROJECT)["items"]
        self.assertEqual(next(p for p in items if p["number"] == NUMBER)["base"], "unknown")
        self.assertNotEqual(concern(LS.derive(facts), CONCERN)["state"], "integrated")
