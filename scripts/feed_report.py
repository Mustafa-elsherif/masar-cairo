"""Read the GTFS validator's report: print what it noticed, and fail if anything is an error."""

import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
errors = 0
for notice in report["notices"]:
    print(f"{notice['severity']:8} {notice['totalNotices']:5}  {notice['code']}")
    errors += notice["totalNotices"] if notice["severity"] == "ERROR" else 0
print(f"{errors} errors")
sys.exit(errors > 0)
