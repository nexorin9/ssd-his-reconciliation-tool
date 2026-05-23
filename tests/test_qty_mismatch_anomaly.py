"""Tests for QUANTITY_MISMATCH anomaly classification rule."""
import pytest
from src.engine.anomaly_classifier import (
    AnomalyContext,
    DiffType,
    RuleDSL,
    QuantityMismatchCondition,
    QuantityMismatchAction,
)


class TestQuantityMismatchCondition:
    """Test QuantityMismatchCondition."""

    def test_both_zero(self):
        ctx = AnomalyContext(spc_qty=0, his_qty=0)
        cond = QuantityMismatchCondition(threshold=0.0)
        assert cond.evaluate(ctx) is False

    def test_one_zero_spc(self):
        ctx = AnomalyContext(spc_qty=0, his_qty=100)
        cond = QuantityMismatchCondition(threshold=0.0)
        assert cond.evaluate(ctx) is True

    def test_one_zero_his(self):
        ctx = AnomalyContext(spc_qty=100, his_qty=0)
        cond = QuantityMismatchCondition(threshold=0.0)
        assert cond.evaluate(ctx) is True

    def test_diff_below_threshold(self):
        ctx = AnomalyContext(spc_qty=100, his_qty=90)
        cond = QuantityMismatchCondition(threshold=0.2)
        diff = abs(100 - 90) / 100
        assert diff <= 0.2
        assert cond.evaluate(ctx) is False

    def test_diff_above_threshold(self):
        ctx = AnomalyContext(spc_qty=100, his_qty=70)
        cond = QuantityMismatchCondition(threshold=0.2)
        diff = abs(100 - 70) / 100
        assert diff > 0.2
        assert cond.evaluate(ctx) is True

    def test_exact_match(self):
        ctx = AnomalyContext(spc_qty=100, his_qty=100)
        cond = QuantityMismatchCondition(threshold=0.0)
        assert cond.evaluate(ctx) is False


class TestQuantityMismatchAction:
    """Test QuantityMismatchAction."""

    def test_spd_higher(self):
        ctx = AnomalyContext(spc_qty=100, his_qty=80)
        action = QuantityMismatchAction()
        result = action.execute(ctx)
        assert "SPD入库多于HIS计费" in result
        assert "20" in result
        assert "20.0%" in result

    def test_his_higher(self):
        ctx = AnomalyContext(spc_qty=80, his_qty=100)
        action = QuantityMismatchAction()
        result = action.execute(ctx)
        assert "SPD入库少于HIS计费" in result

    def test_both_zero(self):
        ctx = AnomalyContext(spc_qty=0, his_qty=0)
        action = QuantityMismatchAction()
        result = action.execute(ctx)
        assert "数量差异" in result


class TestQuantityMismatchRule:
    """Test QUANTITY_MISMATCH rule in RuleDSL."""

    def test_classify_quantity_mismatch(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(spc_qty=100, his_qty=70)
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.QUANTITY_MISMATCH
        assert "数量差异" in result.diff_note

    def test_classify_no_mismatch(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(spc_qty=100, his_qty=100)
        result = dsl.classify(ctx)
        assert result.matched is False

    def test_lot_missing_takes_priority_over_quantity(self):
        """When both lot_missing and quantity_mismatch are true, LOT_MISSING wins."""
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=True,
            spc_qty=100,
            his_qty=70
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.LOT_MISSING

    def test_quantity_mismatch_with_zero_spc(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(spc_qty=0, his_qty=50)
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.QUANTITY_MISMATCH

    def test_quantity_mismatch_with_zero_his(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(spc_qty=50, his_qty=0)
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.QUANTITY_MISMATCH