#!/usr/bin/env python3

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path


START_DATE = "2020-01-01T00:00:00.000Z"
END_DATE = "2025-12-31T00:00:00.000Z"


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO timestamp, including timestamps ending in Z."""
    value = value.strip()

    if value.endswith(("Z", "z")):
        value = value[:-1] + "+00:00"

    parsed = datetime.fromisoformat(value)

    # Treat timestamps without a timezone as UTC.
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed


def normalize_column_name(name: str) -> str:
    return name.strip().replace("_", "").lower()


def find_column(fieldnames, possible_names) -> str:
    columns = {
        normalize_column_name(name): name
        for name in (fieldnames or [])
    }

    for possible_name in possible_names:
        normalized = normalize_column_name(possible_name)
        if normalized in columns:
            return columns[normalized]

    raise ValueError(
        f"Could not find any of these columns: {', '.join(possible_names)}. "
        f"Available columns: {', '.join(fieldnames or [])}"
    )


def write_lines(output_path: Path, values) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(f"{value}\n" for value in values),
        encoding="utf-8",
    )


def filter_payperiods(
    csv_path: Path,
    start_date: str,
    end_date: str,
    dates_output: Path,
    groups_output: Path,
) -> None:
    start = parse_timestamp(start_date)
    end = parse_timestamp(end_date)

    if start > end:
        raise ValueError("The start date must not be later than the end date.")

    matching_dates = []
    matching_groups = set()

    with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)

        date_column = find_column(
            reader.fieldnames,
            ("payDate", "pay_date"),
        )
        group_column = find_column(
            reader.fieldnames,
            ("payGroup", "pay_group"),
        )

        for row_number, row in enumerate(reader, start=2):
            raw_pay_date = (row.get(date_column) or "").strip()

            # Ignore rows without a pay date.
            if not raw_pay_date:
                continue

            try:
                pay_date = parse_timestamp(raw_pay_date)
            except ValueError as error:
                raise ValueError(
                    f"Invalid {date_column} value on CSV row {row_number}: "
                    f"{raw_pay_date!r}"
                ) from error

            # Both boundaries are inclusive.
            if start <= pay_date <= end:
                # Preserve the original value and include duplicate dates.
                matching_dates.append(raw_pay_date)

                pay_group = (row.get(group_column) or "").strip()
                if pay_group:
                    matching_groups.add(pay_group)

    write_lines(dates_output, matching_dates)
    write_lines(groups_output, sorted(matching_groups))

    print(f"Matching pay dates: {len(matching_dates)}")
    print(f"Dates written to: {dates_output}")
    print(f"Unique pay groups: {len(matching_groups)}")
    print(f"Pay groups written to: {groups_output}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Extract pay dates and unique pay groups within a date range."
        )
    )
    parser.add_argument("csv_file", type=Path, help="Input CSV file")
    parser.add_argument("--start-date", default=START_DATE)
    parser.add_argument("--end-date", default=END_DATE)
    parser.add_argument(
        "--dates-output",
        type=Path,
        default=Path("matching_pay_dates.txt"),
    )
    parser.add_argument(
        "--groups-output",
        type=Path,
        default=Path("matching_pay_groups.txt"),
    )

    args = parser.parse_args()

    try:
        filter_payperiods(
            csv_path=args.csv_file,
            start_date=args.start_date,
            end_date=args.end_date,
            dates_output=args.dates_output,
            groups_output=args.groups_output,
        )
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
