import os
import json
from pathlib import Path

source = Path("/var/lib/cloudstick-clock/status.json")
target = Path("/var/lib/cloudstick-guardian/clock.json")

data = json.loads(source.read_text())

fields = (
    "checked_at",
    "corrected",
    "ntp_synchronized",
    "offset_before_seconds",
    "sources",
    "status"
)

result = {key: data[key] for key in fields if key in data}
if "offset_after_seconds" in data:
    result["offset_after_seconds"] = data["offset_after_seconds"]

temp = target.with_suffix(".tmp")
temp.write_text(json.dumps(result))
os.chmod(temp, 0o644)
os.replace(temp, target)

print("Guardian clock status published")
