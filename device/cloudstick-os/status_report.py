"""Load the same projection in the source lab and isolated station install."""
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
source = here if (here / "cloudstick_status.py").is_file() else here.parents[1] / "installer/manager"
sys.path.insert(0, str(source))
try:
    from cloudstick_status import boot_id, last_event, project, snapshot
finally:
    sys.path.pop(0)

__all__ = ["boot_id", "last_event", "project", "snapshot"]
