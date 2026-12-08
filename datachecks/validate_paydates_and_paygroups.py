#!/usr/bin/env python3

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO timestamp and normalize timestamps without zones to UTC."""
    value = value.strip()

    if value.endswith(("Z", "z")):
        value = value[:-1] + "+00:00"

    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed


def normalize_field_name(name: str) -> str:
    """Treat paydate, payDate, and pay_date as equivalent."""
    return name.strip().replace("_", "").lower()


def load_allowed_dates(file_path: Path) -> set[datetime]:
    allowed_dates = set()

    with file_path.open("r", encoding="utf-8-sig") as date_file:
        for line_number, line in enumerate(date_file, start=1):
            value = line.strip()

            if not value:
                continue

            try:
                allowed_dates.add(parse_timestamp(value))
            except ValueError as error:
                raise ValueError(
                    f"Invalid date in {file_path} on line {line_number}: "
                    f"{value!r}"
                ) from error

    return allowed_dates


def load_allowed_groups(file_path: Path) -> set[str]:
    with file_path.open("r", encoding="utf-8-sig") as group_file:
        return {
            line.strip()
            for line in group_file
            if line.strip()
        }


def find_field_values(value, wanted_name):
    """
    Find every occurrence of a field, including fields inside nested
    JSON objects and arrays.
    """
    if isinstance(value, dict):
        for key, child_value in value.items():
            if normalize_field_name(str(key)) == wanted_name:
                yield child_value

            yield from find_field_values(child_value, wanted_name)

    elif isinstance(value, list):
        for item in value:
            yield from find_field_values(item, wanted_name)


def validate_jsonl(
    jsonl_path: Path,
    dates_path: Path,
    groups_path: Path,
    output_path: Path,
) -> None:
    allowed_dates = load_allowed_dates(dates_path)
    allowed_groups = load_allowed_groups(groups_path)

    discrepancies = []
    records_read = 0

    with jsonl_path.open("r", encoding="utf-8-sig") as jsonl_file:
        for line_number, line in enumerate(jsonl_file, start=1):
            if not line.strip():
                continue

            records_read += 1

            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                discrepancies.append(
                    f"Line {line_number}: Invalid JSON — {error.msg}."
                )
                continue

            # Check every paydate found in the record.
            pay_dates = list(find_field_values(record, "paydate"))

            if not pay_dates:
                discrepancies.append(
                    f"Line {line_number}: Missing payDate field."
                )
            else:
                for value in pay_dates:
                    if value is None or not str(value).strip():
                        discrepancies.append(
                            f"Line {line_number}: payDate is blank or null."
                        )
                        continue

                    try:
                        pay_date = parse_timestamp(str(value))
                    except ValueError:
                        discrepancies.append(
                            f"Line {line_number}: payDate {value!r} "
                            f"is not a valid ISO date or timestamp."
                        )
                        continue

                    if pay_date not in allowed_dates:
                        discrepancies.append(
                            f"Line {line_number}: payDate {value!r} "
                            f"is not in {dates_path}."
                        )

            # Check every paygroup found in the record.
            pay_groups = list(find_field_values(record, "paygroup"))

            if not pay_groups:
                discrepancies.append(
                    f"Line {line_number}: Missing payGroup field."
                )
            else:
                for value in pay_groups:
                    if value is None or not str(value).strip():
                        discrepancies.append(
                            f"Line {line_number}: payGroup is blank or null."
                        )
                        continue

                    pay_group = str(value).strip()

                    if pay_group not in allowed_groups:
                        discrepancies.append(
                            f"Line {line_number}: payGroup {pay_group!r} "
                            f"is not in {groups_path}."
                        )

    if discrepancies:
        report_lines = [
            f"FAILED: Found {len(discrepancies)} discrepancy(s) "
            f"in {records_read} JSONL record(s).",
            "",
            *discrepancies,
        ]
    else:
        report_lines = [
            f"OK: All {records_read} JSONL record(s) have payDate and "
            f"payGroup values that match the supplied lists."
        ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "\n".join(report_lines) + "\n",
        encoding="utf-8",
    )

    print(report_lines[0])
    print(f"Results written to: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Validate JSONL payDate and payGroup values against "
            "the supplied text files."
        )
    )
    parser.add_argument("jsonl_file", type=Path, help="JSONL file to validate")
    parser.add_argument(
        "--dates-file",
        type=Path,
        default=Path("dates.txt"),
        help="Allowed pay dates; default: dates.txt",
    )
    parser.add_argument(
        "--groups-file",
        type=Path,
        default=Path("groups.txt"),
        help="Allowed pay groups; default: groups.txt",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("validation_results.txt"),
        help="Output report; default: validation_results.txt",
    )

    args = parser.parse_args()

    try:
        validate_jsonl(
            jsonl_path=args.jsonl_file,
            dates_path=args.dates_file,
            groups_path=args.groups_file,
            output_path=args.output,
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
