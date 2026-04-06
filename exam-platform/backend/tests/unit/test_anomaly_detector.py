"""
tests/unit/test_anomaly_detector.py — TDD tests for structural anomaly detector.

Tests cover:
  - Detects significant deviation (>20%) in resource counts between crawl cycles
  - Detects missing expected resources
  - Flags affected resource URLs with anomaly status
  - Records anomalies in CrawlLog-compatible dict structure

Run: pytest tests/unit/test_anomaly_detector.py
"""

from __future__ import annotations

import pytest

from app.services.crawler.anomaly_detector import AnomalyDetector, AnomalyReport


# ---------------------------------------------------------------------------
# AnomalyDetector tests
# ---------------------------------------------------------------------------

class TestAnomalyDetectorResourceCountDeviation:
    def test_no_anomaly_when_counts_match(self):
        """No anomaly when current count equals previous count."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"aqa": 100, "ocr": 80}
        current = {"aqa": 100, "ocr": 80}
        reports = detector.check_count_deviation(previous, current)
        assert len(reports) == 0

    def test_no_anomaly_within_threshold(self):
        """No anomaly when deviation is within 20% threshold."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"aqa": 100}
        current = {"aqa": 85}  # 15% drop, within threshold
        reports = detector.check_count_deviation(previous, current)
        assert len(reports) == 0

    def test_anomaly_detected_at_threshold_breach(self):
        """Anomaly detected when deviation exceeds 20% threshold."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"aqa": 100}
        current = {"aqa": 70}  # 30% drop — anomaly
        reports = detector.check_count_deviation(previous, current)
        assert len(reports) == 1
        assert reports[0].board == "aqa"

    def test_anomaly_reports_deviation_percentage(self):
        """Anomaly report includes actual deviation percentage."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"aqa": 100}
        current = {"aqa": 60}
        reports = detector.check_count_deviation(previous, current)
        assert abs(reports[0].deviation - 0.40) < 0.01

    def test_anomaly_detected_for_increase_too(self):
        """Anomaly detected for large increases as well as drops."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"aqa": 100}
        current = {"aqa": 200}  # 100% increase — anomaly
        reports = detector.check_count_deviation(previous, current)
        assert len(reports) == 1

    def test_multiple_boards_checked_independently(self):
        """Anomaly detection is per-board; one board can be fine while another anomalies."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"aqa": 100, "ocr": 80}
        current = {"aqa": 98, "ocr": 40}  # OCR dropped 50%
        reports = detector.check_count_deviation(previous, current)
        boards_with_anomaly = [r.board for r in reports]
        assert "ocr" in boards_with_anomaly
        assert "aqa" not in boards_with_anomaly

    def test_zero_previous_count_no_division_error(self):
        """No division-by-zero error when previous count is zero."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"aqa": 0}
        current = {"aqa": 50}
        # Should handle gracefully
        reports = detector.check_count_deviation(previous, current)
        assert isinstance(reports, list)


# ---------------------------------------------------------------------------
# Missing resource detection tests
# ---------------------------------------------------------------------------

class TestAnomalyDetectorMissingResources:
    def test_detects_missing_expected_url(self):
        """Anomaly reported when an expected URL is no longer discovered."""
        detector = AnomalyDetector()
        previous_urls = {
            "https://filestore.aqa.org.uk/AQA-74081-QP-JUN23.PDF",
            "https://filestore.aqa.org.uk/AQA-74081-MS-JUN23.PDF",
        }
        current_urls = {
            "https://filestore.aqa.org.uk/AQA-74081-QP-JUN23.PDF",
            # MS is missing
        }
        missing = detector.find_missing_urls(previous_urls, current_urls)
        assert "https://filestore.aqa.org.uk/AQA-74081-MS-JUN23.PDF" in missing

    def test_no_missing_when_all_urls_present(self):
        """No missing URLs when current set is a superset of previous."""
        detector = AnomalyDetector()
        previous_urls = {"https://aqa.org.uk/paper1.pdf"}
        current_urls = {"https://aqa.org.uk/paper1.pdf", "https://aqa.org.uk/paper2.pdf"}
        missing = detector.find_missing_urls(previous_urls, current_urls)
        assert len(missing) == 0

    def test_empty_previous_set_no_missing(self):
        """No missing URLs when there is no previous baseline."""
        detector = AnomalyDetector()
        missing = detector.find_missing_urls(set(), {"https://aqa.org.uk/paper1.pdf"})
        assert len(missing) == 0


# ---------------------------------------------------------------------------
# AnomalyReport structure tests
# ---------------------------------------------------------------------------

class TestAnomalyReport:
    def test_anomaly_report_has_required_fields(self):
        """AnomalyReport object has board, deviation, description, and affected_urls."""
        report = AnomalyReport(
            board="aqa",
            anomaly_type="count_deviation",
            deviation=0.35,
            description="Resource count dropped by 35%",
            affected_urls=["https://aqa.org.uk/paper.pdf"],
        )
        assert report.board == "aqa"
        assert report.anomaly_type == "count_deviation"
        assert report.deviation == 0.35
        assert len(report.affected_urls) == 1

    def test_anomaly_report_to_dict(self):
        """AnomalyReport can be serialised to a dict for CrawlLog storage."""
        report = AnomalyReport(
            board="ocr",
            anomaly_type="missing_urls",
            deviation=0.0,
            description="5 expected URLs not found",
            affected_urls=["https://ocr.org.uk/paper.pdf"],
        )
        d = report.to_dict()
        assert isinstance(d, dict)
        assert d["board"] == "ocr"
        assert "description" in d
        assert "affected_urls" in d


# ---------------------------------------------------------------------------
# Full anomaly check tests
# ---------------------------------------------------------------------------

class TestAnomalyDetectorFullCheck:
    def test_full_check_returns_list(self):
        """check_all returns a list of AnomalyReport objects."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"counts": {"aqa": 100}, "urls": {"https://aqa.org.uk/p1.pdf"}}
        current = {"counts": {"aqa": 50}, "urls": set()}
        reports = detector.check_all(previous, current)
        assert isinstance(reports, list)

    def test_full_check_detects_both_count_and_missing(self):
        """check_all detects both count deviation and missing URLs."""
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {
            "counts": {"aqa": 100},
            "urls": {"https://aqa.org.uk/p1.pdf", "https://aqa.org.uk/p2.pdf"},
        }
        current = {
            "counts": {"aqa": 50},
            "urls": {"https://aqa.org.uk/p1.pdf"},
        }
        reports = detector.check_all(previous, current)
        anomaly_types = [r.anomaly_type for r in reports]
        assert "count_deviation" in anomaly_types
        assert "missing_urls" in anomaly_types
