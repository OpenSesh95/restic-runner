# restic-runner

**A print-first wrapper for [restic](https://restic.net):** name your backup sets once, see the exact command before it runs, and get a plain verdict afterwards, including which files were skipped. restic's own exit codes come straight through, so your scheduler and alerting see the truth.

Restic is excellent; the shell scripts around it usually aren't. They hide excludes in a heredoc, swallow exit code 3 ("snapshot made, but some files couldn't be read"), and never tell you *which* files. This fixes those three things and nothing else.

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
