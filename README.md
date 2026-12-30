# restic-runner

**A print-first wrapper for [restic](https://restic.net):** name your backup sets once, see the exact command before it runs, and get a plain verdict afterwards, including which files were skipped. restic's own exit codes come straight through, so your scheduler and alerting see the truth.

Restic is excellent; the shell scripts around it usually aren't. They hide excludes in a heredoc, swallow exit code 3 ("snapshot made, but some files couldn't be read"), and never tell you *which* files. This fixes those three things and nothing else.

## 🏗️ Architecture

A named set from the TOML file is turned into an exact restic argv and printed. Only with `--apply` does it run; restic's JSON output is parsed into a verdict, an optional receipt line is written, and restic's exit code is passed through.

```mermaid
flowchart LR
    toml[/"restic-runner.toml<br/>named sets"/] --> load["config.py load()"]
    load --> cli["restic-runner list / plan / backup / forget"]
    cli --> plan["plan.py<br/>backup_argv() · forget_argv()"]
    plan -->|"show(): printed argv"| print["stdout"]
    plan --> apply{"--apply?"}
    apply -->|no| stop["print only, exit 0"]
    apply -->|yes| execute["run.py execute()"]
    execute -->|subprocess| restic["restic binary<br/>RESTIC_REPOSITORY, RESTIC_PASSWORD_FILE"]
    restic -->|"--json stream"| parse["parse_stream()<br/>OK · PARTIAL · FAILED + skipped paths"]
    parse --> receipt[("receipts JSONL<br/>write_receipt()")]
    parse -->|"exit 0 / 1 / 3"| scheduler["scheduler or systemd timer"]
```

- `src/restic_runner/config.py`: `BackupSet`, `Config`, `load()`
- `src/restic_runner/plan.py`: argv builders; `forget` refuses a set with no keep policy and is scoped to `set:<name>`
- `src/restic_runner/run.py`: `execute()`, `parse_stream()`, `write_receipt()`
- `src/restic_runner/cli.py`: `list`, `plan`, `backup`, `forget`

## What it does

- **Named sets** in one TOML file: paths, excludes, exclude-if-present markers, tags, retention.
- **Print first.** `plan`, `backup` and `forget` print the exact argv. Nothing runs without `--apply`.
- **Plain verdicts.** `OK`, `PARTIAL` (exit 3: a snapshot exists but some files are missing from it), or `FAILED`, with every skipped path named.
- **Receipts.** One JSON line per run: set, verdict, snapshot id, files new/changed, bytes added, skipped count.
- **Safe retention.** `forget` refuses a set with no keep policy, and always scopes to that set's tag, so one set's policy can never prune another's snapshots.
- **No secrets in config.** The repository and password stay in restic's own variables (`RESTIC_REPOSITORY`, `RESTIC_PASSWORD_FILE`).

## Quick start

```bash
pip install .
cp examples/restic-runner.toml restic-runner.toml
export RESTIC_REPOSITORY=/mnt/backup/restic RESTIC_PASSWORD_FILE=~/.config/restic/pass

restic-runner list
restic-runner plan home                # prints the backup and forget commands
restic-runner backup home --apply      # runs, prints the verdict, writes a receipt
restic-runner forget home --apply --prune
```

```text
$ restic backup --json --tag set:home --tag laptop --exclude '*.tmp' … /home/me
PARTIAL: snapshot 4f1c2a9b, 214 new, 37 changed, 1.2 GiB added
  skipped /home/me/.local/share/app/lock.db: permission denied
```

## Scheduling

`examples/restic-runner@.service` and `@.timer` give you one systemd timer per set (`systemctl enable --now restic-runner@home.timer`). Pair it with a dead-man's switch (for example heartbeat-watch) so a backup that silently stops running pages you.

## Development

Tests use a fake restic binary (`tests/fake_restic.py`), so they run anywhere with no repository:

```bash
pip install -e ".[dev]" && ruff check src tests && pytest -q
```

## License

Apache-2.0
