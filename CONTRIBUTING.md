# Contributing

Corrections from people who ride, drive or plan Cairo's transport are the most useful thing anyone
can send. If a line here makes no sense on the street, open an issue and say why.

## Code

```bash
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

`python tests/browser_smoke.py` opens the page in a real browser (`pip install playwright` first).

* A change to `assign.py`, `crowd.py` or `lines.py` needs a test against something independent: the
  linear program, a finite difference, or a case small enough to do by hand.
* A change to the plan or the evaluation needs `docs/results.json` from the same run. Say what moved
  and why in the pull request, including anything that got worse.
* No source data in the repository. `data.py` pins and checks it.

## Words

The page is in Arabic and English, and both should say the same thing. Prefer the word a passenger
would use.
