"""Tests for plugin/skills/loop-build/scripts/merge_main.sh, the merge of `main` into a loop branch
(long-session/build-long-session C2, per long-session/D6).

Each case builds a scratch repository with its own origin (a bare repository), moves `main` and `loop/<loop>` apart
on the origin, and runs the script in a clone. The script must:

- merge origin/main into loop/<loop> with a merge commit and exit 0 when nothing conflicts;
- exit 1 and leave the merge in progress when every conflicting path is inside the `touches` of the loop's concerns,
  so the agent resolves them;
- exit 3 and abort the merge when any conflicting path is outside them, so the session stops for the owner;
- never push.

Run from the repository root: python3 -m unittest discover -s tests -v
"""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "plugin", "skills", "loop-build", "scripts", "merge_main.sh")

README = """---
owner: someone
mode: long-session
---
# A loop in long-session mode
"""

# Two concerns: a directory prefix, a glob, and a single file, as loop-status's path_matches reads them.
CONCERN_A = """---
needs: []
touches: [src/a/, "lib/*.py"]
---
# Concern a
"""

CONCERN_B = """---
touches: [docs/guide.md]
---
# Concern b
"""


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "needs git and sh")
class MergeMainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="merge-main-")
        self.origin = os.path.join(self.tmp, "origin.git")
        self.repo = os.path.join(self.tmp, "work")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.origin], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.repo], check=True)
        for key, value in [("user.email", "test@example.com"), ("user.name", "Test"), ("commit.gpgsign", "false")]:
            git(self.repo, "config", key, value)
        git(self.repo, "remote", "add", "origin", self.origin)
        self.write("docs/loops/lp/README.md", README)
        self.write("docs/loops/lp/a.md", CONCERN_A)
        self.write("docs/loops/lp/b.md", CONCERN_B)
        self.write("src/a/x.txt", "x\n")
        self.write("lib/m.py", "m = 1\n")
        self.write("docs/guide.md", "guide\n")
        self.write("other/y.txt", "y\n")
        self.commit("base")
        git(self.repo, "push", "-q", "origin", "main")
        git(self.repo, "branch", "loop/lp", "main")
        git(self.repo, "push", "-q", "origin", "loop/lp")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, path, text):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", message)

    def change_on(self, branch, files):
        """Commit the given {path: text} on branch and push it, then go back to main."""
        git(self.repo, "checkout", "-q", branch)
        for path, text in files.items():
            self.write(path, text)
        self.commit("change on " + branch)
        git(self.repo, "push", "-q", "origin", branch)
        git(self.repo, "checkout", "-q", "main")

    def run_script(self, *args):
        return subprocess.run(["sh", SCRIPT, *args], cwd=self.repo, capture_output=True, text=True)

    def merge_in_progress(self):
        return subprocess.run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=self.repo,
                              capture_output=True).returncode == 0

    def test_a_clean_merge_makes_a_merge_commit_and_exits_0(self):
        self.change_on("loop/lp", {"src/a/x.txt": "x from the loop\n"})
        self.change_on("main", {"other/y.txt": "y from main\n"})
        origin_loop = git(self.repo, "rev-parse", "origin/loop/lp")
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(git(self.repo, "symbolic-ref", "--short", "HEAD"), "loop/lp")
        parents = git(self.repo, "rev-list", "--parents", "-n", "1", "HEAD").split()
        self.assertEqual(len(parents), 3, "HEAD is not a merge commit")
        self.assertEqual(parents[1], origin_loop)
        self.assertEqual(parents[2], git(self.repo, "rev-parse", "origin/main"))
        self.assertEqual(git(self.repo, "show", "HEAD:other/y.txt"), "y from main")
        self.assertEqual(git(self.repo, "show", "HEAD:src/a/x.txt"), "x from the loop")
        # It never pushes.
        self.assertEqual(git(self.repo, "ls-remote", "origin", "refs/heads/loop/lp").split()[0], origin_loop)

    def test_a_loop_branch_already_up_to_date_exits_0(self):
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), git(self.repo, "rev-parse", "origin/main"))

    def test_conflicts_inside_touches_exit_1_and_leave_the_merge_to_resolve(self):
        self.change_on("loop/lp", {"src/a/x.txt": "x from the loop\n", "lib/m.py": "m = 2\n",
                                   "docs/guide.md": "loop guide\n"})
        self.change_on("main", {"src/a/x.txt": "x from main\n", "lib/m.py": "m = 3\n",
                                "docs/guide.md": "main guide\n"})
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for path in ["src/a/x.txt", "lib/m.py", "docs/guide.md"]:
            self.assertIn("inside touches: " + path, result.stdout)
        self.assertNotIn("outside touches", result.stdout)
        self.assertTrue(self.merge_in_progress(), "the merge was not left in progress")
        self.assertEqual(git(self.repo, "symbolic-ref", "--short", "HEAD"), "loop/lp")

    def test_a_conflict_outside_touches_exits_3_and_aborts_the_merge(self):
        self.change_on("loop/lp", {"src/a/x.txt": "x from the loop\n", "other/y.txt": "y from the loop\n"})
        self.change_on("main", {"src/a/x.txt": "x from main\n", "other/y.txt": "y from main\n"})
        before = git(self.repo, "rev-parse", "origin/loop/lp")
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("outside touches: other/y.txt", result.stdout)
        self.assertIn("inside touches: src/a/x.txt", result.stdout)
        self.assertFalse(self.merge_in_progress(), "the merge was left in progress")
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), before)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_a_path_that_only_shares_a_prefix_is_outside(self):
        # src/a/ covers src/a/x.txt, not src/ab.txt: a prefix counts only at a directory boundary.
        self.change_on("loop/lp", {"src/ab.txt": "loop\n"})
        self.change_on("main", {"src/ab.txt": "main\n"})
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("outside touches: src/ab.txt", result.stdout)

    def test_it_takes_a_loop_branch_that_exists_only_on_the_origin(self):
        git(self.repo, "branch", "-D", "loop/lp")
        self.change_on("main", {"other/y.txt": "y from main\n"})
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(git(self.repo, "symbolic-ref", "--short", "HEAD"), "loop/lp")

    def test_it_refuses_a_loop_branch_that_does_not_exist(self):
        # Cutting the loop branch, and pushing it, is the coordinating session's step, not the script's.
        git(self.repo, "branch", "-D", "loop/lp")
        git(self.repo, "push", "-q", "origin", "--delete", "loop/lp")
        git(self.repo, "fetch", "-q", "--prune", "origin")
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("loop/lp", result.stderr)
        self.assertEqual(git(self.repo, "ls-remote", "origin", "refs/heads/loop/lp"), "")

    def test_it_refuses_a_loop_not_in_long_session_mode(self):
        self.write("docs/loops/lp/README.md", README.replace("mode: long-session\n", ""))
        self.commit("leave the mode")
        git(self.repo, "push", "-q", "origin", "main")
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("long-session", result.stderr)

    def test_it_refuses_a_dirty_working_tree(self):
        self.write("other/y.txt", "uncommitted\n")
        result = self.run_script("lp")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(git(self.repo, "symbolic-ref", "--short", "HEAD"), "main")


if __name__ == "__main__":
    unittest.main()
