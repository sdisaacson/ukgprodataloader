"""Live run progress from artifacts the pipeline already writes (approach A).

`parse_run_log` reads run.log text: `=== stage: <name> -> <fmt>` markers and
the one-line-per-response trace `METHOD path?query -> status (msms)` become
per-stage request counts and employee-id sets. No pipeline changes; the log
grammar is the pipeline's own print format."""

import re
from urllib.parse import unquote

STAGE_MARKER = re.compile(r"^=== stage: ([a-z_]+) -> ")
REQUEST_LINE = re.compile(r"^(GET|POST) (\S+) -> \d+ \(\d+ms\)")
EMPLOYEE_ID = re.compile(r"[?&]employee[iI][dD]=([^&\s]+)")


def parse_run_log(text: str) -> dict:
    stages: list[str] = []
    requests: dict[str, int] = {}
    employee_ids: dict[str, set] = {}
    current = None
    for line in text.splitlines():
        marker = STAGE_MARKER.match(line)
        if marker:
            current = marker.group(1)
            if current not in requests:  # a stage marker appears once per run
                stages.append(current)
                requests[current] = 0
                employee_ids[current] = set()
            continue
        if not REQUEST_LINE.match(line) or current is None:
            continue
        requests[current] += 1
        for employee_id in EMPLOYEE_ID.findall(line):
            employee_ids[current].add(unquote(employee_id))
    return {"stages": stages, "current_stage": current,
            "requests": requests, "employee_ids": employee_ids}
