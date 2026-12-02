"""Generate realistic, fake accumulator telemetry for a Formula SAE Electric endurance run.

Nothing here comes from a real car. The numbers are modeled to behave like a real log:
- 22 laps of current draw (acceleration bursts, regen braking, coasting)
- a 3-minute driver change halfway through where the pack cools off
- cell temperatures that rise with current squared (I^2 R heating) and cool toward ambient,
  with the middle segments running hotter because they get less airflow
- three faulty sensors, so there's bad data to filter out

Run from the backend folder:  python scripts/generate_telemetry.py
Output:                       data/endurance-run.csv
"""

import csv
import random
from pathlib import Path

# ---------- Settings ----------
DURATION_S = 1500
SEGMENTS = 6
SENSORS_PER_SEGMENT = 4
AMBIENT_C = 24.0
SERIES_CELLS = 96
PACK_CAPACITY_AH = 24.0
PACK_RESISTANCE_OHM = 0.14
LAP_S = 55
DRIVER_CHANGE = (640, 820)  # seconds when the car is parked for the driver swap

# Injected sensor faults, documented so the filter's tests can check it catches them
FAULTS = {
    "dropout": {"sensor": "seg4_t2", "from": 980},         # loose wire: reads -40 C on and off
    "spikes": {"sensor": "seg2_t3", "probability": 0.015},  # electrical noise: random 120+ C readings
    "stuck": {"sensor": "seg6_t1", "from": 520},           # sensor freezes at its last value
}

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "endurance-run.csv"

rng = random.Random(2027)  # seeded, so the file is the same every run


def noise(scale):
    return (rng.random() - 0.5) * 2 * scale


def lap_current(seconds_into_lap):
    """Rough current draw over one lap: straights, braking zones (regen), and corners."""
    phase = seconds_into_lap / LAP_S
    if phase < 0.18:
        return 120   # launch out of the hairpin and down the straight
    if phase < 0.24:
        return -30   # braking with regen
    if phase < 0.45:
        return 35    # slalom section
    if phase < 0.55:
        return 95    # short straight
    if phase < 0.60:
        return -25   # braking
    if phase < 0.85:
        return 45    # sweepers
    return 12        # tight corners, mostly coasting


def current_at(t):
    start, end = DRIVER_CHANGE
    if start <= t < end:
        return 0.5 + noise(0.3)  # car parked, only the BMS draws power
    lap_time = t if t < start else t - (end - start)
    return lap_current(lap_time % LAP_S) + noise(8)


def build_sensors():
    sensors = []
    for seg in range(1, SEGMENTS + 1):
        # Middle segments (3 and 4) sit deepest in the accumulator and get the least airflow
        airflow = 0.7 if seg in (3, 4) else 0.85 if seg in (2, 5) else 1.0
        for i in range(1, SENSORS_PER_SEGMENT + 1):
            sensors.append({
                "name": f"seg{seg}_t{i}",
                "heat": 2.15e-5 * (1 + noise(0.08)),
                "cooling": 0.0042 * airflow * (1 + noise(0.1)),
                "offset": noise(0.6),
                "temp": AMBIENT_C + 2 + noise(0.8),
            })
    return sensors


def generate():
    sensors = build_sensors()
    header = ["time_s", "current_a", "pack_voltage_v", "soc_pct"] + [s["name"] for s in sensors]
    rows = []
    amp_hours_used = 0.0
    stuck_value = None

    for t in range(DURATION_S + 1):
        current = current_at(t)
        amp_hours_used += current / 3600
        soc = max(0.0, 100 - amp_hours_used / PACK_CAPACITY_AH * 100)

        # Open-circuit voltage drops as the pack discharges, then sags under load
        cell_ocv = 3.45 + 0.75 * (soc / 100)
        pack_voltage = SERIES_CELLS * cell_ocv - current * PACK_RESISTANCE_OHM + noise(0.4)

        readings = []
        for s in sensors:
            s["temp"] += s["heat"] * current ** 2 - s["cooling"] * (s["temp"] - AMBIENT_C)
            reading = s["temp"] + s["offset"] + noise(0.15)

            if s["name"] == FAULTS["dropout"]["sensor"] and t >= FAULTS["dropout"]["from"] and rng.random() < 0.35:
                reading = -40.0
            if s["name"] == FAULTS["spikes"]["sensor"] and rng.random() < FAULTS["spikes"]["probability"]:
                reading = 120 + rng.random() * 40
            if s["name"] == FAULTS["stuck"]["sensor"]:
                if t == FAULTS["stuck"]["from"]:
                    stuck_value = reading
                if t >= FAULTS["stuck"]["from"]:
                    reading = stuck_value
            readings.append(f"{reading:.1f}")

        rows.append([t, f"{current:.1f}", f"{pack_voltage:.1f}", f"{soc:.2f}"] + readings)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"Wrote {len(rows)} samples x {len(sensors)} sensors to {OUTPUT}")


if __name__ == "__main__":
    generate()
