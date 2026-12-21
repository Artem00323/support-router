"""Summarize structured API events from uvicorn or docker logs."""
import json
import statistics
import sys
from pathlib import Path

events = []
for name in sys.argv[1:]:
    for line in Path(name).read_text().splitlines():
        if "request_id" in line:
            events.append(json.loads(line[line.index("{"):]))
if not events:
    raise SystemExit("No requests")
times = [e["latency_ms"] for e in events]
print(json.dumps({"requests": len(events), "errors_4xx": sum(400 <= e["status"] < 500 for e in events),
                  "errors_5xx": sum(e["status"] >= 500 for e in events),
                  "median_ms": statistics.median(times), "max_ms": max(times),
                  "versions": sorted(set(e["version"] for e in events))}, indent=2))
