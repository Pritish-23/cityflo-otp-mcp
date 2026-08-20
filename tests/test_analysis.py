from pathlib import Path
import unittest

from cityflo_otp.analysis import TripStore


STORE = TripStore(Path("data/trips.csv"))


class TripStoreTests(unittest.TestCase):
    def test_route_12_answer_is_robust_and_auditable(self):
        result = STORE.route_lateness("R-12", "2026-06-15", "2026-06-19")
        self.assertEqual(result["trip_count"], 8)
        self.assertEqual(result["late_trip_count"], 6)
        self.assertEqual(result["late_share_pct"], 75.0)
        self.assertEqual(result["median_arrival_delay_minutes"], 13.5)

    def test_late_trip_drilldown_matches_route_summary(self):
        result = STORE.late_trips("R-12", "2026-06-15", "2026-06-19")
        self.assertEqual([trip["trip_id"] for trip in result["trips"]], ["TRIP_071", "TRIP_072", "TRIP_073", "TRIP_074", "TRIP_075", "TRIP_076"])

    def test_bad_rows_are_quarantined_and_duplicate_is_not_counted_twice(self):
        report = STORE.quality_report()
        self.assertEqual(report["included_trip_count"], 135)
        self.assertEqual({row["trip_id"] for row in report["quarantined_rows"]}, {"TRIP_017", "TRIP_031", "TRIP_044", "TRIP_101"})
        self.assertEqual(report["duplicate_rows_deduplicated"], [{"trip_id": "TRIP_053", "reason": "exact_duplicate_payload"}])
