# Evals

One case each: the lead keeps the gates, the developer leaves out an unrequested cache, the reviewer blocks missing authorisation, and a role report has a valid report block.

They need Claude Code 2.1.269 or later ([docs](https://code.claude.com/docs/en/plugin-evals)) and **cost money**: every run and every `llm` grader is a model call. CI doesn't run them; `tests/test_lint_evals.py` only checks the files.

From the repository root:

```bash
claude plugin eval . --scaffold --allow-tools Write Edit Bash --max-cost-usd 10
```

`--scaffold` runs `developer-no-unrequested-cache/fixture.sh` as you. `Bash` in a run is sandboxed. Add `--case report-block --runs 1 --ablation none` to try one case cheaply.
