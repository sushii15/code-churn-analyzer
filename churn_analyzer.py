#!/usr/bin/env python3
"""
code-churn-analyzer: Analyze git history to surface high-churn files and
co-change coupling patterns, then generate an HTML heatmap report.
"""
import subprocess
import sys
import json
import argparse
import os
from collections import defaultdict, Counter
from pathlib import Path
from datetime import datetime
import html


def run_git(args, cwd):
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def get_commit_file_changes(repo_path, max_commits=500):
    """Return list of (commit_hash, [files_changed]) for recent commits."""
    log = run_git(
        ["log", f"--max-count={max_commits}", "--name-only", "--pretty=format:COMMIT:%H"],
        cwd=repo_path
    )
    commits = []
    current_commit = None
    current_files = []
    for line in log.splitlines():
        if line.startswith("COMMIT:"):
            if current_commit and current_files:
                commits.append((current_commit, current_files))
            current_commit = line[7:]
            current_files = []
        elif line.strip():
            current_files.append(line.strip())
    if current_commit and current_files:
        commits.append((current_commit, current_files))
    return commits


def compute_churn(commits):
    """Count how many commits touched each file."""
    churn = Counter()
    for _, files in commits:
        for f in files:
            churn[f] += 1
    return churn


def compute_coupling(commits, min_cochange=2):
    """Files that frequently change together — hidden coupling."""
    cochange = Counter()
    for _, files in commits:
        files = sorted(set(files))
        for i in range(len(files)):
            for j in range(i + 1, len(files)):
                cochange[(files[i], files[j])] += 1
    return {k: v for k, v in cochange.items() if v >= min_cochange}


def render_html(repo_path, churn, coupling, top_n=30):
    top_files = churn.most_common(top_n)
    max_churn = top_files[0][1] if top_files else 1

    # Build coupling table sorted by count
    coupling_rows = sorted(coupling.items(), key=lambda x: -x[1])[:50]

    def heat_color(count, max_val):
        ratio = count / max_val
        r = int(255 * ratio)
        g = int(255 * (1 - ratio * 0.7))
        b = 60
        return f"rgb({r},{g},{b})"

    churn_bars = ""
    for fname, count in top_files:
        color = heat_color(count, max_churn)
        pct = count / max_churn * 100
        churn_bars += f"""
        <tr>
          <td class="fname">{html.escape(fname)}</td>
          <td class="bar-cell">
            <div class="bar" style="width:{pct:.1f}%;background:{color}"></div>
          </td>
          <td class="count">{count}</td>
        </tr>"""

    coupling_rows_html = ""
    for (f1, f2), count in coupling_rows:
        coupling_rows_html += f"""
        <tr>
          <td>{html.escape(f1)}</td>
          <td>{html.escape(f2)}</td>
          <td class="count">{count}</td>
        </tr>"""

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Code Churn Report — {html.escape(str(repo_path))}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background:#0d1117; color:#c9d1d9; margin:0; padding:2rem; }}
  h1 {{ color:#58a6ff; }}
  h2 {{ color:#8b949e; border-bottom:1px solid #21262d; padding-bottom:.4rem; }}
  .meta {{ color:#8b949e; font-size:.85rem; margin-bottom:2rem; }}
  table {{ width:100%; border-collapse:collapse; margin-bottom:2rem; }}
  th {{ text-align:left; padding:.5rem; background:#161b22; color:#8b949e;
        font-size:.8rem; text-transform:uppercase; letter-spacing:.05em; }}
  td {{ padding:.4rem .5rem; border-bottom:1px solid #21262d; font-size:.85rem; }}
  .fname {{ font-family:monospace; color:#79c0ff; max-width:400px;
             overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
  .bar-cell {{ width:40%; }}
  .bar {{ height:14px; border-radius:3px; min-width:2px; }}
  .count {{ text-align:right; font-weight:600; color:#f0a44a; width:60px; }}
  .badge {{ display:inline-block; padding:.15rem .5rem; border-radius:12px;
            font-size:.75rem; background:#1f6feb; color:#fff; margin-left:.5rem; }}
</style>
</head>
<body>
<h1>🔥 Code Churn Report <span class="badge">{len(churn)} files</span></h1>
<p class="meta">Repo: <code>{html.escape(str(repo_path))}</code> &nbsp;·&nbsp; Generated: {now}</p>

<h2>Top {top_n} High-Churn Files</h2>
<table>
  <thead><tr><th>File</th><th>Churn (commits)</th><th>#</th></tr></thead>
  <tbody>{churn_bars}</tbody>
</table>

<h2>Top Co-Change Pairs (Hidden Coupling)</h2>
<table>
  <thead><tr><th>File A</th><th>File B</th><th>Co-changes</th></tr></thead>
  <tbody>{coupling_rows_html if coupling_rows_html else '<tr><td colspan="3" style="color:#8b949e">No significant coupling detected.</td></tr>'}</tbody>
</table>
</body>
</html>"""


def analyze(repo_path, output_path=None, max_commits=500, min_cochange=2, json_out=False):
    repo_path = Path(repo_path).resolve()
    # verify it's a git repo
    run_git(["rev-parse", "--git-dir"], cwd=repo_path)

    commits = get_commit_file_changes(repo_path, max_commits)
    if not commits:
        raise RuntimeError("No commits found in repository.")

    churn = compute_churn(commits)
    coupling = compute_coupling(commits, min_cochange)

    if json_out:
        result = {
            "repo": str(repo_path),
            "commits_analyzed": len(commits),
            "top_churn": churn.most_common(30),
            "top_coupling": [
                {"files": list(k), "count": v}
                for k, v in sorted(coupling.items(), key=lambda x: -x[1])[:20]
            ]
        }
        print(json.dumps(result, indent=2))
        return result

    html_content = render_html(repo_path, churn, coupling)
    if output_path is None:
        output_path = Path.cwd() / "churn_report.html"
    else:
        output_path = Path(output_path)
    output_path.write_text(html_content, encoding="utf-8")
    print(f"✅ Report written to: {output_path}")
    print(f"   Commits analyzed : {len(commits)}")
    print(f"   Unique files      : {len(churn)}")
    print(f"   Coupling pairs    : {len(coupling)}")
    return {"output": str(output_path), "commits": len(commits), "files": len(churn)}


def main():
    parser = argparse.ArgumentParser(
        description="Analyze git churn and co-change coupling in a repository."
    )
    parser.add_argument("repo", nargs="?", default=".", help="Path to git repository (default: .)")
    parser.add_argument("-o", "--output", help="Output HTML file path")
    parser.add_argument("-n", "--max-commits", type=int, default=500, help="Max commits to analyze")
    parser.add_argument("--min-cochange", type=int, default=2, help="Minimum co-changes to show coupling")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of HTML")
    args = parser.parse_args()
    analyze(args.repo, args.output, args.max_commits, args.min_cochange, args.json)


if __name__ == "__main__":
    main()
