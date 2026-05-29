# code-churn-analyzer

[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![No API Keys](https://img.shields.io/badge/API%20Keys-None%20Required-green.svg)]()

> Analyze your git history to surface high-churn files and hidden coupling patterns — then generate a beautiful HTML heatmap report. No external APIs needed.

---

## What It Does

`code-churn-analyzer` mines your repository's git history to answer two questions developers wish they had answered before a bug:

1. **Which files change the most?** High-churn files are your biggest maintenance burden and regression risk.
2. **Which files always change together?** Co-changing files reveal hidden architectural coupling that your module boundaries don't show.

The output is a self-contained dark-mode HTML report you can share with your team or commit to your repo wiki.

---

## Installation

```bash
git clone https://github.com/sushii15/code-churn-analyzer
cd code-churn-analyzer
# No pip dependencies — pure Python stdlib
```

---

## Usage

```bash
# Analyze the current directory (must be a git repo)
python churn_analyzer.py .

# Analyze a specific repo, save report to custom path
python churn_analyzer.py /path/to/your/repo -o report.html

# Limit to last 200 commits
python churn_analyzer.py . --max-commits 200

# Output raw JSON (for piping into other tools)
python churn_analyzer.py . --json
```

### Example Output (JSON mode)

```json
{
  "repo": "/home/user/myproject",
  "commits_analyzed": 312,
  "top_churn": [
    ["src/api/router.py", 47],
    ["src/models/user.py", 31],
    ["tests/test_api.py", 28]
  ],
  "top_coupling": [
    {"files": ["src/models/user.py", "src/api/auth.py"], "count": 19},
    {"files": ["src/db/schema.py", "src/models/user.py"], "count": 14}
  ]
}
```

### HTML Report

Running without `--json` generates `churn_report.html` — a dark-mode interactive table with color-coded heatmap bars:

```
✅ Report written to: churn_report.html
   Commits analyzed : 312
   Unique files      : 87
   Coupling pairs    : 23
```

---

## How It Works

1. Runs `git log --name-only` to extract per-commit file lists (no API calls, no parsing diffs).
2. Counts how many commits touched each file → **churn score**.
3. For every commit that changed multiple files, increments a counter for each file pair → **co-change score**.
4. Filters coupling pairs below `--min-cochange` (default: 2) to eliminate noise.
5. Renders everything into a single self-contained HTML file.

---

## Contributing

PRs welcome! Ideas: interactive filtering by directory, timeline view of churn over time, blame-level analysis.

1. Fork the repo
2. Create a feature branch (`git checkout -b feat/my-idea`)
3. Run tests: `python -m pytest test_churn_analyzer.py -v`
4. Submit a PR

---

## License

MIT © 2026 sushii15
