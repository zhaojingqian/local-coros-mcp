#!/usr/bin/env python3
"""Export per-lap and per-interval rows from a Coros activity detail record."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor" / "coros-mcp"))

from coros_mcp import coros_api


_ACTIVITY_DROP_TOP = frozenset({
    "userInfo",
    "userProfile",
    "deviceList",
    "newMessageCount",
    "level",
})
_ACTIVITY_DROP_ITEM = frozenset({
    "sportType",
    "speedUnit",
    "exerciseNameKey",
    "exerciseType",
    "exerciseIndex",
    "routeIndex",
    "pitchIndex",
    "programExerciseIndex",
    "sectionIndex",
    "setIndex",
    "stageIndex",
    "sportStage",
    "sourceType",
    "lapTrainIndex",
    "lapType",
    "intensityType",
    "intensityValue",
    "indexInOriginLap",
    "locationType",
    "lapMapMarkIsStartGps",
    "waterTemperature",
    "tempc",
    "showRestMode",
    "startGpsLat",
    "startGpsLon",
    "startGpsTimestamp",
    "endGpsLat",
    "endGpsLon",
    "endGpsTimestamp",
})


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(result):
        return None
    return result


def _pick_number(*sources: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    for source in sources:
        for key in keys:
            value = _number(source.get(key))
            if value is not None:
                return value
    return None


def _pick_value(*sources: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for source in sources:
        for key in keys:
            value = source.get(key)
            if value not in (None, ""):
                return value
    return None


def _format_pace(seconds_per_km: float | None) -> str:
    if seconds_per_km is None:
        return ""
    total_seconds = int(round(seconds_per_km))
    minutes, seconds = divmod(total_seconds, 60)
    return f"{minutes}:{seconds:02d}/km"


def _is_empty_value(value: object) -> bool:
    return value is None or value is False or value == 0 or value == "" or value == []


def compact_activity(detail: dict[str, Any]) -> dict[str, Any]:
    """Compact large activity details without merging any lap rows."""
    out = {k: v for k, v in detail.items() if k not in _ACTIVITY_DROP_TOP}
    if "lapList" not in out:
        return out

    compacted_laps = []
    for lap in out["lapList"]:
        if not isinstance(lap, dict):
            compacted_laps.append(lap)
            continue

        new_lap = {k: v for k, v in lap.items() if k != "lapItemList"}
        new_lap["lapItemList"] = [
            {
                k: v
                for k, v in item.items()
                if k not in _ACTIVITY_DROP_ITEM and not _is_empty_value(v)
            }
            for item in lap.get("lapItemList", [])
            if isinstance(item, dict)
        ]
        compacted_laps.append(new_lap)

    out["lapList"] = compacted_laps
    return out


def flatten_laps(detail: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten Coros lapList/lapItemList while preserving every lap row."""
    rows: list[dict[str, Any]] = []
    laps = detail.get("lapList") or []

    for lap_index, lap in enumerate(laps, start=1):
        if not isinstance(lap, dict):
            continue
        lap_meta = {k: v for k, v in lap.items() if k != "lapItemList"}
        items = lap.get("lapItemList") or [{}]

        for item_index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                item = {"value": item}

            distance_m = _pick_number(
                item,
                lap_meta,
                keys=("distance", "distanceMeters", "distance_meters", "totalDistance"),
            )
            duration_s = _pick_number(
                item,
                lap_meta,
                keys=("duration", "durationSeconds", "duration_seconds", "totalDuration", "time"),
            )
            pace_s_per_km = None
            speed_kmh = None
            if distance_m and duration_s and distance_m > 0 and duration_s > 0:
                pace_s_per_km = duration_s / distance_m * 1000
                speed_kmh = distance_m / duration_s * 3.6

            row: dict[str, Any] = {
                "lap_index": lap_index,
                "item_index": item_index,
                "lap_type": _pick_value(lap_meta, keys=("type", "lapType")),
                "lap_name": _pick_value(lap_meta, item, keys=("name", "lapName", "exerciseName")),
                "segment_name": _pick_value(item, lap_meta, keys=("name", "exerciseName", "sectionName")),
                "distance_m": distance_m,
                "duration_s": duration_s,
                "pace": _format_pace(pace_s_per_km),
                "pace_s_per_km": pace_s_per_km,
                "speed_kmh": speed_kmh,
                "avg_hr": _pick_number(item, lap_meta, keys=("avgHr", "avgHR", "avg_hr", "averageHeartRate")),
                "max_hr": _pick_number(item, lap_meta, keys=("maxHr", "maxHR", "max_hr", "maxHeartRate")),
                "avg_power": _pick_number(item, lap_meta, keys=("avgPower", "avg_power", "averagePower")),
                "normalized_power": _pick_number(item, lap_meta, keys=("normalizedPower", "np", "NP")),
                "avg_cadence": _pick_number(item, lap_meta, keys=("cadence", "avgCadence", "avg_cadence")),
                "elevation_gain_m": _pick_number(item, lap_meta, keys=("elevationGain", "altitudeUp", "ascent")),
            }

            for key, value in lap_meta.items():
                row[f"lap.{key}"] = value
            for key, value in item.items():
                row[f"item.{key}"] = value

            rows.append(row)

    return rows


def write_json(path: Path, detail: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    path.write_text(
        json.dumps({"summary": detail.get("summary", {}), "lap_rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    base_columns = [
        "lap_index",
        "item_index",
        "lap_type",
        "lap_name",
        "segment_name",
        "distance_m",
        "duration_s",
        "pace",
        "speed_kmh",
        "avg_hr",
        "max_hr",
        "avg_power",
        "normalized_power",
        "avg_cadence",
        "elevation_gain_m",
    ]
    extra_columns = sorted({key for row in rows for key in row} - set(base_columns))
    columns = base_columns + extra_columns
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _display(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value)


def write_markdown(path: Path, detail: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    summary = detail.get("summary", {})
    lines = ["# Coros Activity Lap Analysis", ""]
    if summary:
        lines += ["## Summary", ""]
        for key, value in summary.items():
            lines.append(f"- `{key}`: {_display(value)}")
        lines.append("")

    lines += [
        "## Laps",
        "",
        "| lap | item | segment | distance_m | duration_s | pace | avg_hr | max_hr | avg_power | normalized_power | cadence |",
        "| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                _display(row.get(key))
                for key in (
                    "lap_index",
                    "item_index",
                    "segment_name",
                    "distance_m",
                    "duration_s",
                    "pace",
                    "avg_hr",
                    "max_hr",
                    "avg_power",
                    "normalized_power",
                    "avg_cadence",
                )
            )
            + " |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


async def fetch_detail(activity_id: str, sport_type: int) -> dict[str, Any]:
    auth = coros_api.get_stored_auth()
    if auth is None:
        auth = await coros_api.try_auto_login()
    if auth is None:
        raise RuntimeError("Not authenticated. Run scripts/coros-auth-web first, or set COROS_EMAIL/COROS_PASSWORD.")

    detail = await coros_api.fetch_activity_detail(auth, activity_id, sport_type)
    return compact_activity(detail)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activity-id", required=True, help="Coros labelId/activity_id from list_activities.")
    parser.add_argument("--sport-type", required=True, type=int, help="sport_type from list_activities.")
    parser.add_argument("--format", choices=("md", "csv", "json"), default="md")
    parser.add_argument("--out", type=Path, help="Output path. Defaults to data/exports/activity_<id>_laps.<format>.")
    return parser.parse_args()


def main() -> int:
    load_dotenv(ROOT / ".env")
    args = parse_args()
    out = args.out or ROOT / "data" / "exports" / f"activity_{args.activity_id}_laps.{args.format}"
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        detail = asyncio.run(fetch_detail(args.activity_id, args.sport_type))
    except Exception as exc:
        print(f"Failed to fetch activity detail: {exc}", file=sys.stderr)
        return 1

    rows = flatten_laps(detail)
    if args.format == "json":
        write_json(out, detail, rows)
    elif args.format == "csv":
        write_csv(out, rows)
    else:
        write_markdown(out, detail, rows)

    print(f"Wrote {len(rows)} lap rows to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
