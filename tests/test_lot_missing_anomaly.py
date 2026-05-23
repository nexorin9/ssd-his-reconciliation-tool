"""Tests for LOT_MISSING anomaly classification rule."""
import pytest
from src.engine.anomaly_classifier import (
    AnomalyContext,
    DiffType,
    RuleDSL,
    LotMissingCondition,
    LotMissingAction,
)


class TestLotMissingCondition:
    """Test LotMissingCondition."""

    def test_lot_missing_true(self):
        ctx = AnomalyContext(lot_missing=True)
        cond = LotMissingCondition()
        assert cond.evaluate(ctx) is True

    def test_lot_missing_false(self):
        ctx = AnomalyContext(lot_missing=False)
        cond = LotMissingCondition()
        assert cond.evaluate(ctx) is False


class TestLotMissingAction:
    """Test LotMissingAction."""

    def test_execute_without_inference(self):
        ctx = AnomalyContext(
            lot_missing=True,
            lot_number="LOT123",
            inferred=False
        )
        action = LotMissingAction()
        result = action.execute(ctx)
        assert "批号缺失" in result
        assert "无法匹配" in result

    def test_execute_with_inference(self):
        ctx = AnomalyContext(
            lot_missing=True,
            lot_number="LOT456",
            inferred=True,
            confidence=0.85
        )
        action = LotMissingAction()
        result = action.execute(ctx)
        assert "批号缺失" in result
        assert "推断" in result
        assert "LOT456" in result
        assert "0.85" in result


class TestLotMissingRule:
    """Test LOT_MISSING rule in RuleDSL."""

    def test_classify_lot_missing(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=True,
            lot_number="LOT001",
            inferred=False
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.LOT_MISSING
        assert "批号缺失" in result.diff_note

    def test_classify_lot_missing_with_inference(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=True,
            lot_number="LOT999",
            inferred=True,
            confidence=0.92
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.LOT_MISSING
        assert "推断" in result.diff_note
        assert "LOT999" in result.diff_note

    def test_lot_missing_has_highest_priority(self):
        """LOT_MISSING should be evaluated first and match multiple conditions."""
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=True,
            spc_qty=100,
            his_qty=70,
            spec_score=0.5,
            days_diff=10
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.LOT_MISSING

    def test_no_match_when_lot_not_missing(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(lot_missing=False)
        result = dsl.classify(ctx)
        assert result.matched is False