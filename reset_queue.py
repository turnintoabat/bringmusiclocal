"""Reset all non-done queue entries back to pending, for re-processing."""
import json
from pathlib import Path

queue_path = Path.home() / ".nicotine_slsk_queue" / "queue.json"

with open(queue_path, "r", encoding="utf-8") as f:
    queue = json.load(f)

for entry in queue:
    if entry.get("status") != "done":
        entry["status"] = "pending"
        entry.pop("_search_term_used", None)
        entry.pop("token", None)

with open(queue_path, "w", encoding="utf-8") as f:
    json.dump(queue, f, indent=2, ensure_ascii=False)

print(f"Reset {len(queue)} entries to pending.")
