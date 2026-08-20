from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from datetime import date, datetime
from pathlib import Path
from statistics import median
from typing import Any, Iterable


LATE_THRESHOLD_MINUTES = 10
EXPECTED_OFFSET = "+05:30"


@dataclass(frozen=True)
class Trip:
    trip_id: str
    service_date: date
    route_id: str
    route_label: str
    vehicle_plate: str
    device_id: str
    scheduled_departure: datetime
    actual_departure: datetime
    scheduled_arrival: datetime
    actual_arrival: datetime

    @property
    def arrival_delay_minutes(self) -> float:
        return round((self.actual_arrival - self.scheduled_arrival).total_seconds() / 60, 1)


class TripStore:
    """Loads a CSV defensively and keeps every exclusion explainable."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.trips: list[Trip] = []
        self.quarantined: list[dict[str, str]] = []
        self.duplicate_rows: list[dict[str, str]] = []
        self._load()

    @staticmethod
    def _parse_timestamp(value: str, field: str) -> datetime:
        if not value:
            raise ValueError(f"missing_{field}")
        if not value.endswith(EXPECTED_OFFSET):
            raise ValueError(f"unexpected_timezone_{field}")
        return datetime.fromisoformat(value)

    def _load(self) -> None:
        seen: dict[str, dict[str, str]] = {}
        seen_payloads: set[tuple[tuple[str, str], ...]] = set()
        with self.path.open(newline="", encoding="utf-8") as source:
            for row in csv.DictReader(source):
                trip_id = row["trip_id"]
                if trip_id in seen:
                    if row == seen[trip_id]:
                        self.duplicate_rows.append({"trip_id": trip_id, "reason": "exact_duplicate"})
                    else:
                        self.quarantined.append({"trip_id": trip_id, "reason": "conflicting_duplicate"})
                    continue
                payload_fingerprint = tuple(sorted((key, value) for key, value in row.items() if key != "trip_id"))
                if payload_fingerprint in seen_payloads:
                    self.duplicate_rows.append({"trip_id": trip_id, "reason": "exact_duplicate_payload"})
                    continue
                seen[trip_id] = row
                seen_payloads.add(payload_fingerprint)
                try:
                    scheduled_departure = self._parse_timestamp(row["scheduled_departure"], "scheduled_departure")
                    actual_departure = self._parse_timestamp(row["actual_departure"], "actual_departure")
                    scheduled_arrival = self._parse_timestamp(row["scheduled_arrival"], "scheduled_arrival")
                    actual_arrival = self._parse_timestamp(row["actual_arrival"], "actual_arrival")
                    if actual_arrival < actual_departure:
                        raise ValueError("actual_arrival_before_actual_departure")
                    if scheduled_arrival < scheduled_departure:
                        raise ValueError("scheduled_arrival_before_scheduled_departure")
                    self.trips.append(Trip(
                        trip_id=trip_id,
                        service_date=date.fromisoformat(row["service_date"]),
                        route_id=row["route_id"], route_label=row["route_label"],
                        vehicle_plate=row["vehicle_plate"], device_id=row["device_id"],
                        scheduled_departure=scheduled_departure, actual_departure=actual_departure,
                        scheduled_arrival=scheduled_arrival, actual_arrival=actual_arrival,
                    ))
                except (ValueError, TypeError) as error:
                    self.quarantined.append({"trip_id": trip_id, "route_id": row.get("route_id", ""), "reason": str(error)})

    @staticmethod
    def _date(value: str | None) -> date | None:
        return date.fromisoformat(value) if value else None

    def _select(self, route_id: str | None = None, start_date: str | None = None, end_date: str | None = None) -> list[Trip]:
        start, end = self._date(start_date), self._date(end_date)
        if start and end and start > end:
            raise ValueError("start_date must be on or before end_date")
        return [trip for trip in self.trips if (route_id is None or trip.route_id == route_id)
                and (start is None or trip.service_date >= start) and (end is None or trip.service_date <= end)]

    @staticmethod
    def _summary(trips: Iterable[Trip], late_threshold_minutes: int) -> dict[str, Any]:
        rows = list(trips)
        if not rows:
            return {"trip_count": 0, "late_trip_count": 0, "late_share_pct": None,
                    "median_arrival_delay_minutes": None, "mean_arrival_delay_minutes": None,
                    "late_threshold_minutes": late_threshold_minutes, "service_dates": []}
        delays = [trip.arrival_delay_minutes for trip in rows]
        late = [trip for trip in rows if trip.arrival_delay_minutes > late_threshold_minutes]
        return {
            "trip_count": len(rows), "late_trip_count": len(late),
            "late_share_pct": round(100 * len(late) / len(rows), 1),
            "median_arrival_delay_minutes": median(delays),
            "mean_arrival_delay_minutes": round(sum(delays) / len(delays), 1),
            "late_threshold_minutes": late_threshold_minutes,
            "service_dates": sorted({trip.service_date.isoformat() for trip in rows}),
        }

    def route_lateness(self, route_id: str, start_date: str | None = None, end_date: str | None = None,
                       late_threshold_minutes: int = LATE_THRESHOLD_MINUTES) -> dict[str, Any]:
        if late_threshold_minutes < 0:
            raise ValueError("late_threshold_minutes must be non-negative")
        trips = self._select(route_id, start_date, end_date)
        result = self._summary(trips, late_threshold_minutes)
        result.update({"route_id": route_id, "route_label": trips[0].route_label if trips else None,
                       "data_quality": self.quality_report(route_id, start_date, end_date)})
        return result

    def late_trips(self, route_id: str, start_date: str | None = None, end_date: str | None = None,
                   late_threshold_minutes: int = LATE_THRESHOLD_MINUTES) -> dict[str, Any]:
        rows = [trip for trip in self._select(route_id, start_date, end_date)
                if trip.arrival_delay_minutes > late_threshold_minutes]
        return {"route_id": route_id, "late_threshold_minutes": late_threshold_minutes,
                "trips": [{"trip_id": trip.trip_id, "service_date": trip.service_date.isoformat(),
                           "vehicle_plate": trip.vehicle_plate, "device_id": trip.device_id,
                           "scheduled_arrival": trip.scheduled_arrival.isoformat(),
                           "actual_arrival": trip.actual_arrival.isoformat(),
                           "arrival_delay_minutes": trip.arrival_delay_minutes} for trip in rows]}

    def quality_report(self, route_id: str | None = None, start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        # Quarantined rows retain enough raw metadata for audit, but are never metrics input.
        selected = self._select(route_id, start_date, end_date)
        route_quarantine = [row for row in self.quarantined if route_id is None or row["route_id"] == route_id]
        return {"included_trip_count": len(selected), "quarantined_rows": route_quarantine,
                "duplicate_rows_deduplicated": self.duplicate_rows}
