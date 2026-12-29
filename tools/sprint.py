#!/usr/bin/env python3
"""Run from a project checkout with Python 3 and Codex CLI.

  python3 tools/sprint.py prompt review instructions.txt
  python3 tools/sprint.py add week-1 review "Check the settings migration"
  python3 tools/sprint.py list week-1
  python3 tools/sprint.py run 1 --model MODEL_ID
  python3 tools/sprint.py logs 1
  python3 tools/sprint.py done 1

Tasks snapshot the prompt when added. Each run stores Codex JSON events,
diagnostics, model, and exit status under this worktree's Git directory.
Use a model ID available to your Codex account. Omit it for your CLI default.
"""
import argparse
from pathlib import Path
import sqlite3
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    prompt = sub.add_parser("prompt", help="save or replace a named prompt")
    prompt.add_argument("name")
    prompt.add_argument("file", type=Path)
    add = sub.add_parser("add", help="add a task using a saved prompt")
    add.add_argument("sprint")
    add.add_argument("prompt")
    add.add_argument("task")
    sub.add_parser("list").add_argument("sprint")
    run = sub.add_parser("run")
    run.add_argument("id", type=int)
    run.add_argument("--model")
    for action in ("logs", "done"):
        sub.add_parser(action).add_argument("id", type=int)
    args = parser.parse_args()
    root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
    git_dir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], text=True).strip()
    state = Path(git_dir) / "emdash-sprints"
    state.mkdir(mode=0o700, exist_ok=True)
    db = sqlite3.connect(state / "tasks.sqlite3", timeout=15)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS prompts(name TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, sprint TEXT, title TEXT,
                                          prompt TEXT, done INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, task INTEGER, model TEXT,
                                         started TEXT DEFAULT CURRENT_TIMESTAMP, code INTEGER);
    """)
    if args.action == "prompt":
        body = args.file.read_text(encoding="utf-8-sig").strip()
        if not body:
            parser.error("empty prompt")
        with db:
            db.execute("INSERT OR REPLACE INTO prompts VALUES (?,?)", (args.name, body))
    elif args.action == "add":
        with db:
            row = db.execute("INSERT INTO tasks(sprint,title,prompt) SELECT ?,?,body FROM prompts WHERE name=?",
                             (args.sprint, args.task, args.prompt))
            if not row.rowcount:
                parser.error("unknown prompt")
            print(row.lastrowid)
    elif args.action == "list":
        for task, title, done in db.execute("SELECT id,title,done FROM tasks WHERE sprint=? ORDER BY id", (args.sprint,)):
            print(task, "[x]" if done else "[ ]", title)
    else:
        task = db.execute("SELECT title,prompt FROM tasks WHERE id=?", (args.id,)).fetchone()
        if task is None:
            parser.error("unknown task")
        if args.action == "done":
            with db:
                db.execute("UPDATE tasks SET done=1 WHERE id=?", (args.id,))
        elif args.action == "logs":
            for run_id, model, started, code in db.execute(
                    "SELECT id,model,started,code FROM runs WHERE task=? ORDER BY id", (args.id,)):
                print(started, model or "CLI default", "exit", code, flush=True)
                path = state / f"run-{run_id}.log"
                if path.exists():
                    with path.open("rb") as stream:
                        for line in stream:
                            sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
        else:
            with db:
                run_id = db.execute("INSERT INTO runs(task,model) VALUES (?,?)",
                                    (args.id, args.model)).lastrowid
            command = ["codex", "exec", "--json"]
            if args.model:
                command.extend(["--model", args.model])
            command.append("-")
            path = state / f"run-{run_id}.log"
            print(f"Run {run_id}: {path}", flush=True)
            with path.open("xb") as log:
                try:
                    code = subprocess.run(command, cwd=root, input=(task[1] + "\n\n" + task[0]).encode(),
                                          stdout=log, stderr=subprocess.STDOUT).returncode
                except OSError as exc:
                    log.write(str(exc).encode())
                    print(exc, file=sys.stderr)
                    code = 127
                except KeyboardInterrupt:
                    code = 130
            with db:
                db.execute("UPDATE runs SET code=? WHERE id=?", (code, run_id))
            return code
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, sqlite3.Error, subprocess.CalledProcessError) as error:
        sys.exit(str(error))