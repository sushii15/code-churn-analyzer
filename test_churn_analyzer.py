#!/usr/bin/env python3
"""Tests for code-churn-analyzer."""
import unittest
import subprocess
import tempfile
import os
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from churn_analyzer import compute_churn, compute_coupling, render_html, analyze


class TestComputeChurn(unittest.TestCase):
    def test_basic_churn(self):
        commits = [
            ("abc1", ["foo.py", "bar.py"]),
            ("abc2", ["foo.py"]),
            ("abc3", ["baz.py", "foo.py"]),
        ]
        churn = compute_churn(commits)
        self.assertEqual(churn["foo.py"], 3)
        self.assertEqual(churn["bar.py"], 1)
        self.assertEqual(churn["baz.py"], 1)

    def test_empty_commits(self):
        churn = compute_churn([])
        self.assertEqual(len(churn), 0)

    def test_single_commit(self):
        churn = compute_churn([("hash1", ["only.py"])])
        self.assertEqual(churn["only.py"], 1)


class TestComputeCoupling(unittest.TestCase):
    def test_coupling_detected(self):
        commits = [
            ("a", ["foo.py", "bar.py"]),
            ("b", ["foo.py", "bar.py"]),
            ("c", ["foo.py", "bar.py"]),
        ]
        coupling = compute_coupling(commits, min_cochange=2)
        self.assertIn(("bar.py", "foo.py"), coupling)
        self.assertEqual(coupling[("bar.py", "foo.py")], 3)

    def test_min_cochange_filter(self):
        commits = [
            ("a", ["a.py", "b.py"]),
            ("b", ["a.py", "c.py"]),
        ]
        coupling = compute_coupling(commits, min_cochange=2)
        self.assertEqual(len(coupling), 0)

    def test_no_self_coupling(self):
        commits = [("a", ["same.py", "same.py"])]
        coupling = compute_coupling(commits, min_cochange=1)
        self.assertEqual(len(coupling), 0)


class TestRenderHtml(unittest.TestCase):
    def test_renders_html(self):
        from collections import Counter
        churn = Counter({"foo.py": 10, "bar.py": 5})
        coupling = {("bar.py", "foo.py"): 3}
        html = render_html("/fake/repo", churn, coupling)
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("foo.py", html)
        self.assertIn("bar.py", html)
        self.assertIn("Co-Change", html)

    def test_empty_coupling_handled(self):
        from collections import Counter
        churn = Counter({"x.py": 1})
        html = render_html("/fake/repo", churn, {})
        self.assertIn("No significant coupling", html)


class TestAnalyzeOnRealRepo(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        subprocess.run(["git", "init"], cwd=self.tmpdir, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=self.tmpdir, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.tmpdir, capture_output=True)
        # Create some files and commits
        for i in range(3):
            (Path(self.tmpdir) / f"file{i}.py").write_text(f"x={i}\n")
        subprocess.run(["git", "add", "."], cwd=self.tmpdir, capture_output=True)
        subprocess.run(["git", "commit", "-m", "initial"], cwd=self.tmpdir, capture_output=True)
        # Second commit touching file0 again
        (Path(self.tmpdir) / "file0.py").write_text("x=99\n")
        subprocess.run(["git", "add", "."], cwd=self.tmpdir, capture_output=True)
        subprocess.run(["git", "commit", "-m", "update"], cwd=self.tmpdir, capture_output=True)

    def test_analyze_json(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            result = analyze(self.tmpdir, json_out=True)
        self.assertIn("top_churn", result)
        self.assertEqual(result["commits_analyzed"], 2)
        # file0.py should have highest churn
        top_file = result["top_churn"][0][0]
        self.assertEqual(top_file, "file0.py")

    def test_analyze_html_output(self):
        out_path = os.path.join(self.tmpdir, "report.html")
        analyze(self.tmpdir, output_path=out_path)
        self.assertTrue(os.path.exists(out_path))
        content = Path(out_path).read_text()
        self.assertIn("file0.py", content)


if __name__ == "__main__":
    unittest.main()
