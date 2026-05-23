"""Tests for SPEC_MISMATCH anomaly classification rule."""
import pytest
from src.engine.anomaly_classifier import (
    AnomalyContext,
    DiffType,
    RuleDSL,
    SpecMismatchCondition,
    SpecMismatchAction,
)


class TestSpecMismatchCondition:
    """Test SpecMismatchCondition."""

    def test_below_threshold(self):
        ctx = AnomalyContext(spec_score=0.5, spec_threshold=0.7)
        cond = SpecMismatchCondition(threshold=0.7)
        assert cond.evaluate(ctx) is True

    def test_above_threshold(self):
        ctx = AnomalyContext(spec_score=0.8, spec_threshold=0.7)
        cond = SpecMismatchCondition(threshold=0.7)
        assert cond.evaluate(ctx) is False

    def test_exactly_at_threshold(self):
        ctx = AnomalyContext(spec_score=0.7, spec_threshold=0.7)
        cond = SpecMismatchCondition(threshold=0.7)
        assert cond.evaluate(ctx) is False

    def test_zero_score(self):
        ctx = AnomalyContext(spec_score=0.0, spec_threshold=0.7)
        cond = SpecMismatchCondition(threshold=0.7)
        assert cond.evaluate(ctx) is True


class TestSpecMismatchAction:
    """Test SpecMismatchAction."""

    def test_execute(self):
        ctx = AnomalyContext(
            spec_score=0.6,
            spec_threshold=0.7,
            spd_spec="10cm×5cm",
            his_spec="8cm×4cm"
        )
        action = SpecMismatchAction()
        result = action.execute(ctx)
        assert "规格型号不符" in result
        assert "10cm×5cm" in result
        assert "8cm×4cm" in result
        assert "60.0%" in result

    def test_execute_high_similarity(self):
        ctx = AnomalyContext(
            spec_score=0.65,
            spec_threshold=0.7,
            spd_spec="规格A",
            his_spec="规格B"
        )
        action = SpecMismatchAction()
        result = action.execute(ctx)
        assert "规格型号不符" in result


class TestSpecMismatchRule:
    """Test SPEC_MISMATCH rule in RuleDSL."""

    def test_classify_spec_mismatch(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(
            spec_score=0.5,
            spec_threshold=0.7,
            spd_spec="10cm×5cm",
            his_spec="8cm×4cm"
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.SPEC_MISMATCH
        assert "规格型号不符" in result.diff_note

    def test_classify_no_mismatch(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(
            spec_score=0.8,
            spec_threshold=0.7,
            spd_spec="相同规格",
            his_spec="相同规格"
        )
        result = dsl.classify(ctx)
        assert result.matched is False

    def test_lot_missing_takes_priority_over_spec(self):
        """When both lot_missing and spec_mismatch are true, LOT_MISSING wins."""
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=True,
            spec_score=0.5,
            spec_threshold=0.7
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.LOT_MISSING

    def test_quantity_takes_priority_over_spec(self):
        """When quantity_mismatch and spec_mismatch are both true, quantity wins (after lot_missing)."""
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=False,
            spc_qty=100,
            his_qty=70,
            spec_score=0.5,
            spec_threshold=0.7
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.QUANTITY_MISMATCH