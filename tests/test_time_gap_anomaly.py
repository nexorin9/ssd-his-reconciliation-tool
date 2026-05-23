"""Tests for TIME_GAP anomaly classification rule."""
import pytest
from src.engine.anomaly_classifier import (
    AnomalyContext,
    DiffType,
    RuleDSL,
    TimeGapCondition,
    TimeGapAction,
)


class TestTimeGapCondition:
    """Test TimeGapCondition."""

    def test_within_window(self):
        ctx = AnomalyContext(days_diff=5, time_window_days=7)
        cond = TimeGapCondition(window_days=7)
        assert cond.evaluate(ctx) is False

    def test_exceeds_window(self):
        ctx = AnomalyContext(days_diff=10, time_window_days=7)
        cond = TimeGapCondition(window_days=7)
        assert cond.evaluate(ctx) is True

    def test_exactly_at_window(self):
        ctx = AnomalyContext(days_diff=7, time_window_days=7)
        cond = TimeGapCondition(window_days=7)
        assert cond.evaluate(ctx) is False

    def test_zero_diff(self):
        ctx = AnomalyContext(days_diff=0, time_window_days=7)
        cond = TimeGapCondition(window_days=7)
        assert cond.evaluate(ctx) is False

    def test_large_gap(self):
        ctx = AnomalyContext(days_diff=30, time_window_days=7)
        cond = TimeGapCondition(window_days=7)
        assert cond.evaluate(ctx) is True


class TestTimeGapAction:
    """Test TimeGapAction."""

    def test_execute(self):
        ctx = AnomalyContext(days_diff=15, time_window_days=7)
        action = TimeGapAction()
        result = action.execute(ctx)
        assert "时间断层" in result
        assert "15天" in result
        assert "7天" in result

    def test_execute_at_boundary(self):
        ctx = AnomalyContext(days_diff=8, time_window_days=7)
        action = TimeGapAction()
        result = action.execute(ctx)
        assert "时间断层" in result
        assert "8天" in result


class TestTimeGapRule:
    """Test TIME_GAP rule in RuleDSL."""

    def test_classify_time_gap(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(days_diff=15, time_window_days=7)
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.TIME_GAP
        assert "时间断层" in result.diff_note

    def test_classify_no_time_gap(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(days_diff=3, time_window_days=7)
        result = dsl.classify(ctx)
        assert result.matched is False

    def test_lot_missing_takes_priority_over_time_gap(self):
        """When both lot_missing and time_gap are true, LOT_MISSING wins."""
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=True,
            days_diff=15,
            time_window_days=7
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.LOT_MISSING

    def test_quantity_takes_priority_over_time_gap(self):
        """When quantity_mismatch and time_gap are both true, quantity wins."""
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=False,
            spc_qty=100,
            his_qty=70,
            days_diff=15,
            time_window_days=7
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.QUANTITY_MISMATCH

    def test_time_gap_lowest_priority(self):
        """TIME_GAP only triggers when no other anomalies are present."""
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=False,
            spc_qty=100,
            his_qty=100,
            spec_score=0.9,
            days_diff=15,
            time_window_days=7
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.TIME_GAP