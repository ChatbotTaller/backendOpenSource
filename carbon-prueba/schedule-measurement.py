"""Run the local energy benchmark in a lower-carbon forecast window."""

import argparse
import json
import math
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("Cada fecha debe incluir su zona horaria.")
    return parsed.astimezone(timezone.utc)


def select_window(windows, now, deadline, duration):
    candidates = []
    for window in windows:
        start = max(now, timestamp(window["start"]))
        end = min(deadline, timestamp(window["end"]))
        intensity = float(window["g_co2e_per_kwh"])
        if math.isfinite(intensity) and intensity >= 0 and end - start >= duration:
            candidates.append((intensity, start, end))
    if not candidates:
        raise ValueError("El pronóstico no contiene una ventana válida antes del plazo.")
    return min(candidates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecast", type=Path)
    parser.add_argument("--deadline", required=True, type=timestamp)
    parser.add_argument("--minutes", required=True, type=int, help="Duración reservada, incluidos descansos.")
    parser.add_argument("--dry-run", action="store_true")
    scheduler_args = sys.argv[1:]
    measurement_args = []
    if "--" in scheduler_args:
        separator = scheduler_args.index("--")
        measurement_args = scheduler_args[separator + 1:]
        scheduler_args = scheduler_args[:separator]
    args = parser.parse_args(scheduler_args)
    if args.minutes <= 0:
        parser.error("--minutes debe ser positivo.")

    now = datetime.now(timezone.utc)
    duration = timedelta(minutes=args.minutes)
    forecast = json.loads(args.forecast.read_text(encoding="utf-8-sig"))
    intensity, start, end = select_window(forecast, now, args.deadline, duration)
    print(json.dumps({"start_utc": start.isoformat(), "end_utc": end.isoformat(),
                      "g_co2e_per_kwh": intensity}), flush=True)
    if args.dry_run:
        return 0

    delay = (start - datetime.now(timezone.utc)).total_seconds()
    if delay > 0:
        time.sleep(delay)
    remaining = (end - datetime.now(timezone.utc)).total_seconds()
    if remaining < duration.total_seconds() - 1:
        raise RuntimeError("La ventana seleccionada ya no dispone del tiempo reservado.")
    measurement = Path(__file__).with_name("measure-carbon.py")
    return subprocess.run([sys.executable, str(measurement), *measurement_args],
                          timeout=remaining, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
