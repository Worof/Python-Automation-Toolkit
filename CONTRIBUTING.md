# Contributing

Bug reports, ideas and pull requests are welcome.

## Set up

```bash
git clone https://github.com/Worof/Python-Automation-Toolkit.git
cd Python-Automation-Toolkit
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev,all]"
pytest
```

## Add a command

1. Create `src/autotoolkit/commands/your_command.py` with `build_parser(prog=None)`
   and `main(argv=None, prog=None)`. Keep the logic in plain functions so it
   can be imported and tested.
2. Register it in `SUBCOMMANDS` in `src/autotoolkit/cli.py`.
3. Add a page for it in `src/autotoolkit/app/pages/` and list it in `GROUPS`, its wording in both
   languages in `texts.py`, and an icon in `icons.py`.
4. Add `tests/test_your_command.py`.
5. Add a row to the command table in `README.md` and a line to `CHANGELOG.md`.

Commands that change files should support `--dry-run` and never overwrite
anything without asking.
