"""Loading and validating accumulator telemetry CSVs.

A telemetry CSV has one row per sample and these columns:
    time_s, current_a, pack_voltage_v, soc_pct   (required)
    seg<N>_t<M>                                   (one column per temperature sensor)

Example: seg3_t2 is the second temperature sensor in segment 3.

load_telemetry() reads the CSV and checks it. If anything is wrong it raises
TelemetryError with a list of readable problems (up to MAX_REPORTED_ERRORS) instead of
stopping at the first one, so a user can fix their file in one pass.
"""

import io
import re
from dataclasses import dataclass, field

import pandas as pd

REQUIRED_COLUMNS = ["time_s", "current_a", "pack_voltage_v", "soc_pct"]
SENSOR_PATTERN = re.compile(r"^seg(\d+)_t(\d+)$")
MAX_ROWS = 200_000
MAX_REPORTED_ERRORS = 10


class TelemetryError(ValueError):
    """Raised when a CSV can't be used. `problems` lists everything that's wrong."""

    def __init__(self, problems):
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass
class Sensor:
    name: str
    segment: int
    index: int


@dataclass
class TelemetryRun:
    data: pd.DataFrame          # every column as floats; missing sensor readings are NaN
    sensors: list[Sensor]
    warnings: list[str] = field(default_factory=list)

    @property
    def sample_count(self) -> int:
        return len(self.data)

    @property
    def duration_s(self) -> float:
        return float(self.data["time_s"].iloc[-1] - self.data["time_s"].iloc[0])

    @property
    def sample_interval_s(self) -> float:
        return float(self.data["time_s"].diff().median()) if self.sample_count > 1 else 0.0

    def segments(self) -> dict[int, list[str]]:
        """Sensor names grouped by segment, both in numeric order."""
        grouped: dict[int, list[str]] = {}
        for sensor in sorted(self.sensors, key=lambda s: (s.segment, s.index)):
            grouped.setdefault(sensor.segment, []).append(sensor.name)
        return grouped


def load_telemetry(source) -> TelemetryRun:
    """Load and validate telemetry from a file path, CSV text, or bytes."""
    df = _read_csv(source)
    problems: list[str] = []
    warnings: list[str] = []

    # Column checks
    df.columns = [str(c).strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        problems.append(f"Missing required column(s): {', '.join(missing)}.")

    sensors = []
    for column in df.columns:
        match = SENSOR_PATTERN.match(column)
        if match:
            sensors.append(Sensor(column, int(match.group(1)), int(match.group(2))))
    if not sensors:
        problems.append("No temperature sensor columns found. Name them like seg1_t1, seg1_t2, ...")

    known = set(REQUIRED_COLUMNS) | {s.name for s in sensors}
    unknown = [c for c in df.columns if c not in known]
    if unknown:
        warnings.append(f"Ignored unrecognized column(s): {', '.join(unknown)}.")
        df = df.drop(columns=unknown)

    if problems:
        raise TelemetryError(problems)

    # Row checks
    if df.empty:
        raise TelemetryError(["The file has a header but no data rows."])
    if len(df) > MAX_ROWS:
        raise TelemetryError([f"The file has {len(df):,} rows. The limit is {MAX_ROWS:,}."])

    numeric = df.apply(pd.to_numeric, errors="coerce")

    # Required columns can't have blanks or text. Sensor columns can have blanks
    # (a sensor that didn't report), but anything typed in them must be a number.
    for column in df.columns:
        raw_blank = df[column].isna() | (df[column].astype(str).str.strip() == "")
        bad = numeric[column].isna() & ~raw_blank
        if column in REQUIRED_COLUMNS:
            bad = bad | raw_blank
        for row in bad[bad].index[:MAX_REPORTED_ERRORS]:
            value = df.at[row, column]
            shown = "blank" if raw_blank[row] else f"'{value}'"
            # +2: one for the header row, one because spreadsheets count from 1
            problems.append(f"Row {row + 2}, column {column}: {shown} is not a number.")
            if len(problems) >= MAX_REPORTED_ERRORS:
                break
        if len(problems) >= MAX_REPORTED_ERRORS:
            problems.append(f"Stopped after {MAX_REPORTED_ERRORS} problems. Fix these and try again.")
            break

    if not problems:
        time_steps = numeric["time_s"].diff().iloc[1:]
        not_increasing = time_steps[time_steps <= 0]
        if not not_increasing.empty:
            row = not_increasing.index[0]
            problems.append(
                f"Row {row + 2}: time_s must keep increasing, but it goes from "
                f"{float(numeric.at[row - 1, 'time_s']):g} to {float(numeric.at[row, 'time_s']):g}."
            )

    if problems:
        raise TelemetryError(problems)

    empty_sensors = [s.name for s in sensors if numeric[s.name].isna().all()]
    if empty_sensors:
        warnings.append(f"These sensors have no readings at all: {', '.join(empty_sensors)}.")

    return TelemetryRun(data=numeric.astype(float), sensors=sensors, warnings=warnings)


def _read_csv(source) -> pd.DataFrame:
    """Read every cell as text first, so validation can report exactly what was in the file."""
    try:
        if isinstance(source, bytes):
            source = io.StringIO(source.decode("utf-8-sig"))
        elif isinstance(source, str) and "\n" in source:
            source = io.StringIO(source)
        return pd.read_csv(source, dtype=str, keep_default_na=False, na_values=[""])
    except UnicodeDecodeError:
        raise TelemetryError(["The file isn't UTF-8 text. Export it from your spreadsheet as CSV."])
    except pd.errors.EmptyDataError:
        raise TelemetryError(["The file is empty."])
    except pd.errors.ParserError as e:
        raise TelemetryError([f"Couldn't read the CSV: {e}"])
