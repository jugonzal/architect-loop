"""Tests for deploying a loop branch to staging (long-session/deploy-loop-branch).

deploy.sh deploys to staging a commit on origin/main or the head of an origin/loop/* branch, and to production only
a commit on origin/main (C1; long-session/D9, D13, command-center/D86). Before it deploys a loop branch to staging it
reads the commit the service serves, and refuses while that commit is on another loop branch and not on main, naming
that branch (C2; long-session/D9). Only one loop branch is on staging at a time.

They reuse tests/test_layout.py's harness: a copy of scripts/gcp/ in a scratch repository with its own origin, and
fake gcloud, docker and curl first on PATH. A fake served commit is what the fake curl answers for a /version URL.

Run from the repository root: python3 -m unittest discover -s tests -v
"""

import shutil
import unittest

from test_layout import PRODUCTION, STAGING, GcpHarness, positional


@unittest.skipUnless(shutil.which("git"), "needs git")
class LoopBranchHarness(GcpHarness):
    """A bootstrapped staging and production, a repository whose origin has main, and helpers for loop branches."""

    bootstrapped = None

    def setUp(self):
        if LoopBranchHarness.bootstrapped is None:
            root = self.make_root()
            self.assertEqual(self.bootstrap(root, "staging").returncode, 0)
            self.assertEqual(self.bootstrap(root, "production").returncode, 0)
            LoopBranchHarness.bootstrapped = self.state()
        self.root = self.make_root()
        self.set_state(LoopBranchHarness.bootstrapped)
        self.main = self.init_repo()
        self.number = self.state()["projects"][STAGING]["number"]
        self.url = "https://probe-%s.us-east1.run.app/version" % self.number

    def loop_branch(self, loop, *messages, base="main"):
        """Push a branch loop/<loop> from base with a commit per message; return its head."""
        self.git("switch", "-q", "-c", "loop/" + loop, base)
        for message in messages:
            head = self.commit("%s %s" % (loop, message))
        self.git("push", "-q", "origin", "loop/" + loop)
        self.git("switch", "-q", "main")
        return head

    def serve(self, commit):
        """Make the probe's staging /version answer this commit, as if it had been deployed earlier.

        The fake curl answers a deployed service's COMMIT_SHA, so a deploy then changes what it answers.
        """
        state = self.state()
        state["projects"][STAGING]["run"]["probe"] = {"region": "us-east1", "env": {"COMMIT_SHA": commit},
                                                      "secrets": {}, "cloudsql": [], "identity": ""}
        self.set_state(state)

    def deployed(self, env="staging"):
        project = STAGING if env == "staging" else PRODUCTION
        return [" ".join(positional(c["argv"])[:3]) for c in self.calls("gcloud")
                if positional(c["argv"])[:2] == ["run", "deploy"] and ("--project=" + project) in c["argv"]]

    def built(self):
        return [c for c in self.calls("docker") if positional(c["argv"])[:1] == ["build"]]


class StagingTakesALoopBranchHeadTest(LoopBranchHarness):
    """C1: staging takes a commit on main or a loop branch's head; production takes only a commit on main."""

    def test_staging_deploys_the_head_of_a_loop_branch(self):
        head = self.loop_branch("alpha", "one", "two")
        result = self.deploy("probe", head)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.state()["projects"][STAGING]["run"]["probe"]["env"]["COMMIT_SHA"], head)
        self.assertIn("origin/loop/alpha", result.stdout)
        self.assertIn("deployed probe to staging: %s answers %s" % (self.url, head), result.stdout)

    def test_staging_takes_an_abbreviated_loop_head(self):
        head = self.loop_branch("alpha", "one")
        result = self.deploy("probe", head[:9])
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.state()["projects"][STAGING]["run"]["probe"]["env"]["COMMIT_SHA"], head)

    def test_staging_still_deploys_a_commit_on_main(self):
        result = self.deploy("probe", self.main)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.deployed(), ["run deploy probe"])

    def test_staging_refuses_a_loop_commit_that_is_not_its_head(self):
        self.git("switch", "-q", "-c", "loop/alpha")
        older = self.commit("alpha one")
        self.commit("alpha two")
        self.git("push", "-q", "origin", "loop/alpha")
        result = self.deploy("probe", older)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("not on origin/main", result.stderr)
        self.assertIn("origin/loop/*", result.stderr)
        self.assertIn("command-center/D86", result.stderr)
        self.assertEqual(self.calls(), [], "nothing is read, built or deployed")

    def test_staging_refuses_the_head_of_a_branch_outside_loop(self):
        self.git("switch", "-q", "-c", "feature/alpha")
        head = self.commit("feature")
        self.git("push", "-q", "origin", "feature/alpha")
        result = self.deploy("probe", head)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("not on origin/main", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_staging_refuses_a_local_loop_branch_never_pushed(self):
        self.git("switch", "-q", "-c", "loop/alpha")
        head = self.commit("alpha local")
        result = self.deploy("probe", head)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("not on origin/main", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_staging_refuses_a_loop_branch_deleted_on_origin(self):
        head = self.loop_branch("alpha", "one")
        self.assertEqual(self.deploy("probe", self.main).returncode, 0)  # fetches origin/loop/alpha
        self.git("push", "-q", "origin", "--delete", "loop/alpha")
        self.reset_calls()
        result = self.deploy("probe", head)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("not on origin/main", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_production_refuses_the_head_of_a_loop_branch(self):
        head = self.loop_branch("alpha", "one")
        result = self.deploy("probe", head, env="production")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("not on origin/main", result.stderr)
        self.assertIn("Production deploys only a commit on main (command-center/D86)", result.stderr)
        self.assertIn("origin/loop/alpha", result.stderr)
        self.assertEqual(self.calls(), [], "nothing is read, built or deployed")

    def test_production_still_deploys_a_commit_on_main(self):
        result = self.deploy("probe", self.main, env="production")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.deployed("production"), ["run deploy probe"])

    def test_no_refusal_cites_the_superseded_d32(self):
        self.git("switch", "-q", "-c", "feature")
        head = self.commit("feature")
        self.git("push", "-q", "origin", "feature")
        for env in ("staging", "production"):
            result = self.deploy("probe", head, env=env)
            self.assertNotIn("D32", result.stderr)


class OneLoopBranchOnStagingTest(LoopBranchHarness):
    """C2: a loop branch is not deployed over another loop branch that is not on main, and the refusal names it."""

    def test_it_refuses_while_staging_serves_another_loop_branch(self):
        alpha = self.loop_branch("alpha", "one")
        beta = self.loop_branch("beta", "one")
        self.serve(alpha)
        self.reset_calls()
        result = self.deploy("probe", beta)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("origin/loop/alpha", result.stderr)
        self.assertIn("long-session/D9", result.stderr)
        self.assertIn(alpha, result.stderr)
        self.assertEqual(self.built(), [], "nothing is built")
        self.assertEqual(self.deployed(), [], "nothing is deployed")
        self.assertEqual(self.calls("curl")[-1]["argv"][-1], self.url, "it read what the service serves")

    def test_it_refuses_after_a_real_deploy_of_another_loop_branch(self):
        alpha = self.loop_branch("alpha", "one")
        beta = self.loop_branch("beta", "one")
        self.assertEqual(self.deploy("probe", alpha).returncode, 0)
        self.reset_calls()
        result = self.deploy("probe", beta)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("origin/loop/alpha", result.stderr)
        self.assertEqual(self.state()["projects"][STAGING]["run"]["probe"]["env"]["COMMIT_SHA"], alpha)

    def test_it_names_the_branch_when_the_served_commit_is_older_than_its_head(self):
        self.git("switch", "-q", "-c", "loop/alpha")
        older = self.commit("alpha one")
        self.commit("alpha two")
        self.git("push", "-q", "origin", "loop/alpha")
        self.git("switch", "-q", "main")
        beta = self.loop_branch("beta", "one")
        self.serve(older[:7])
        result = self.deploy("probe", beta)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("origin/loop/alpha", result.stderr)
        self.assertEqual(self.deployed(), [])

    def test_it_deploys_a_newer_head_of_the_same_loop_branch(self):
        self.git("switch", "-q", "-c", "loop/alpha")
        older = self.commit("alpha one")
        head = self.commit("alpha two")
        self.git("push", "-q", "origin", "loop/alpha")
        self.serve(older)
        result = self.deploy("probe", head)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.deployed(), ["run deploy probe"])

    def test_it_deploys_a_loop_branch_over_main(self):
        self.serve(self.main)
        alpha = self.loop_branch("alpha", "one")
        result = self.deploy("probe", alpha)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("origin/main", result.stdout)

    def test_it_deploys_over_a_loop_branch_already_merged_into_main(self):
        alpha = self.loop_branch("alpha", "one")
        self.git("merge", "-q", "--no-ff", "-m", "Graduate loop/alpha", "loop/alpha")
        self.git("push", "-q", "origin", "main")
        beta = self.loop_branch("beta", "one")
        self.serve(alpha)
        result = self.deploy("probe", beta)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_main_may_replace_any_loop_branch(self):
        alpha = self.loop_branch("alpha", "one")
        self.serve(alpha)
        result = self.deploy("probe", self.main)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.deployed(), ["run deploy probe"])

    def test_it_deploys_and_says_so_when_the_service_is_not_deployed_yet(self):
        alpha = self.loop_branch("alpha", "one")
        result = self.deploy("probe", alpha)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("could not read the commit probe serves", result.stdout)
        self.assertEqual(self.deployed(), ["run deploy probe"])

    def test_it_deploys_and_says_so_when_version_answers_404(self):
        alpha = self.loop_branch("alpha", "one")
        self.serve(alpha)
        state = self.state()
        state["http"][self.url] = [404, ""]
        self.set_state(state)
        beta = self.loop_branch("beta", "one")
        result = self.deploy("probe", beta)
        self.assertIn("could not read the commit probe serves", result.stdout, result.stderr)
        self.assertIn("404", result.stdout)
        self.assertEqual(self.deployed(), ["run deploy probe"], "it deploys")
        # The fake keeps answering 404 afterwards, so the check after the deploy fails, as it would on Cloud Run.
        self.assertIn("served: GET %s failed" % self.url, result.stderr)

    def test_it_deploys_and_says_so_when_the_served_commit_is_unknown_here(self):
        alpha = self.loop_branch("alpha", "one")
        self.serve("0123456789abcdef0123456789abcdef01234567")
        result = self.deploy("probe", alpha)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("not a commit in this repository", result.stdout)


if __name__ == "__main__":
    unittest.main()
