"""Export only aggregate and synthetic project data from the local run."""
from pathlib import Path
import sqlite3
import sys
import json

root = Path(".local")
output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("artifacts")
output.mkdir(exist_ok=True)


def save(name, value):
    (output / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


with sqlite3.connect(root / "airflow/airflow.db") as db:
    db.row_factory = sqlite3.Row
    tasks = db.execute("""SELECT run_id, task_id, state, try_number
        FROM task_instance WHERE dag_id='support_release' ORDER BY run_id, start_date""")
    save("airflow.json", [dict(row) for row in tasks])

runs = []
for path in sorted((root / "work").glob("*/*/metadata.json")):
    meta = json.loads(path.read_text())
    report = json.loads(path.with_name("report.json").read_text())
    if report["run_id"] != meta["run_id"]:
        raise ValueError(path)
    runs.append({**meta, **report})
save("experiments.json", runs)
for version in ("v1", "v2"):
    save(version + ".json", json.loads((root / (version + ".json")).read_text()))

events = []
logs = sorted((root / "proof").glob("api-*.log"))
if not logs:
    logs = list((root / "proof").glob("docker.log"))
for log in logs:
    for line in log.read_text().splitlines():
        if "request_id" in line:
            events.append(json.loads(line[line.index("{"):]))
if events:
    (output / "requests.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
