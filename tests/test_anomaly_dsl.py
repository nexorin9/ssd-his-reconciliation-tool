"""Tests for anomaly classifier DSL."""
import pytest
from src.engine.anomaly_classifier import (
    AnomalyContext,
    DiffType,
    LotMissingCondition,
    LotMissingAction,
    QuantityMismatchCondition,
    QuantityMismatchAction,
    SpecMismatchCondition,
    SpecMismatchAction,
    TimeGapCondition,
    TimeGapAction,
    RuleDSL,
    RuleResult,
)


class TestLotMissingCondition:
    def test_lot_missing_true(self):
        ctx = AnomalyContext(lot_missing=True)
        cond = LotMissingCondition()
        assert cond.evaluate(ctx) is True

    def test_lot_missing_false(self):
        ctx = AnomalyContext(lot_missing=False)
        cond = LotMissingCondition()
        assert cond.evaluate(ctx) is False


class TestLotMissingAction:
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
        )
        action = LotMissingAction()
        result = action.execute(ctx)
        assert "批号缺失" in result
        assert "推断" in result
        assert "LOT456" in result


class TestQuantityMismatchCondition:
    def test_both_zero(self):
        ctx = AnomalyContext(spc_qty=0, his_qty=0)
        cond = QuantityMismatchCondition(threshold=0.0)
        assert cond.evaluate(ctx) is False

    def test_one_zero(self):
        ctx = AnomalyContext(spc_qty=10, his_qty=0)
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


class TestQuantityMismatchAction:
    def test_spd_higher(self):
        ctx = AnomalyContext(spc_qty=100, his_qty=80)
        action = QuantityMismatchAction()
        result = action.execute(ctx)
        assert "SPD入库多于HIS计费" in result
        assert "20" in result

    def test_his_higher(self):
        ctx = AnomalyContext(spc_qty=80, his_qty=100)
        action = QuantityMismatchAction()
        result = action.execute(ctx)
        assert "SPD入库少于HIS计费" in result


class TestSpecMismatchCondition:
    def test_below_threshold(self):
        ctx = AnomalyContext(spec_score=0.5, spec_threshold=0.7)
        cond = SpecMismatchCondition(threshold=0.7)
        assert cond.evaluate(ctx) is True

    def test_above_threshold(self):
        ctx = AnomalyContext(spec_score=0.8, spec_threshold=0.7)
        cond = SpecMismatchCondition(threshold=0.7)
        assert cond.evaluate(ctx) is False


class TestSpecMismatchAction:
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


class TestTimeGapCondition:
    def test_within_window(self):
        ctx = AnomalyContext(days_diff=5, time_window_days=7)
        cond = TimeGapCondition(window_days=7)
        assert cond.evaluate(ctx) is False

    def test_exceeds_window(self):
        ctx = AnomalyContext(days_diff=10, time_window_days=7)
        cond = TimeGapCondition(window_days=7)
        assert cond.evaluate(ctx) is True


class TestTimeGapAction:
    def test_execute(self):
        ctx = AnomalyContext(days_diff=15, time_window_days=7)
        action = TimeGapAction()
        result = action.execute(ctx)
        assert "时间断层" in result
        assert "15天" in result
        assert "7天" in result


class TestRuleDSL:
    def test_create_default_dsl(self):
        dsl = RuleDSL()
        rules = dsl.get_rules()
        assert len(rules) == 4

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

    def test_classify_quantity_mismatch(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(spc_qty=100, his_qty=70)
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.QUANTITY_MISMATCH
        assert "数量差异" in result.diff_note

    def test_classify_spec_mismatch(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(
            spec_score=0.5,
            spec_threshold=0.7,
            spd_spec="规格A",
            his_spec="规格B"
        )
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.SPEC_MISMATCH

    def test_classify_time_gap(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(days_diff=10, time_window_days=7)
        result = dsl.classify(ctx)
        assert result.matched is True
        assert result.diff_type == DiffType.TIME_GAP

    def test_classify_no_match(self):
        dsl = RuleDSL()
        ctx = AnomalyContext(
            lot_missing=False,
            spc_qty=100,
            his_qty=100,
            spec_score=0.9,
            days_diff=3
        )
        result = dsl.classify(ctx)
        assert result.matched is False

    def test_classify_batch(self):
        dsl = RuleDSL()
        contexts = [
            AnomalyContext(lot_missing=True),
            AnomalyContext(spc_qty=100, his_qty=70),
        ]
        results = dsl.classify_batch(contexts)
        assert len(results) == 2
        assert results[0].diff_type == DiffType.LOT_MISSING
        assert results[1].diff_type == DiffType.QUANTITY_MISMATCH

    def test_priority_lot_missing(self):
        """LOT_MISSING has highest priority in default rules."""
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