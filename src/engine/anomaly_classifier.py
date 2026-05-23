"""Rule DSL engine for anomaly classification.

Supports four anomaly types: LOT_MISSING, QUANTITY_MISMATCH, SPEC_MISMATCH, TIME_GAP.
Rules are configurable via JSON and can be hot-reloaded.
"""
import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class DiffType(Enum):
    """Anomaly diff types."""
    LOT_MISSING = "LOT_MISSING"
    QUANTITY_MISMATCH = "QUANTITY_MISMATCH"
    SPEC_MISMATCH = "SPEC_MISMATCH"
    TIME_GAP = "TIME_GAP"


@dataclass
class AnomalyContext:
    """Context object passed to rule conditions."""
    lot_missing: bool = False
    lot_number: str = ""
    spc_qty: int = 0
    his_qty: int = 0
    spec_score: float = 1.0
    spec_threshold: float = 0.7
    days_diff: int = 0
    time_window_days: int = 7
    item_name: str = ""
    spd_spec: str = ""
    his_spec: str = ""
    spc_in_date: Optional[Any] = None
    his_charge_date: Optional[Any] = None
    inferred: bool = False
    confidence: float = 0.0
    # Additional fields for rule evaluation
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RuleResult:
    """Result of a rule evaluation."""
    matched: bool
    diff_type: Optional[DiffType] = None
    diff_note: str = ""
    confidence: float = 1.0


class RuleCondition(ABC):
    """Abstract base class for rule conditions."""

    @abstractmethod
    def evaluate(self, ctx: AnomalyContext) -> bool:
        """Evaluate if condition is met."""
        pass


class RuleAction(ABC):
    """Abstract base class for rule actions."""

    @abstractmethod
    def execute(self, ctx: AnomalyContext) -> str:
        """Execute action and return diff note."""
        pass


@dataclass
class AnomalyRule:
    """A complete anomaly rule with condition and action."""
    name: str
    diff_type: DiffType
    condition: RuleCondition
    action: RuleAction
    confidence: float = 1.0


class LotMissingCondition(RuleCondition):
    """Condition that checks if lot number is missing."""

    def evaluate(self, ctx: AnomalyContext) -> bool:
        return ctx.lot_missing


class QuantityMismatchCondition(RuleCondition):
    """Condition that checks if quantity difference exceeds threshold."""

    def __init__(self, threshold: float = 0.0):
        self.threshold = threshold

    def evaluate(self, ctx: AnomalyContext) -> bool:
        if ctx.spc_qty == 0 and ctx.his_qty == 0:
            return False
        if ctx.spc_qty == 0 or ctx.his_qty == 0:
            return True
        diff = abs(ctx.spc_qty - ctx.his_qty)
        max_qty = max(ctx.spc_qty, ctx.his_qty)
        ratio = diff / max_qty if max_qty > 0 else 0
        return ratio > self.threshold


class SpecMismatchCondition(RuleCondition):
    """Condition that checks if specification similarity is below threshold."""

    def __init__(self, threshold: float = 0.7):
        self.threshold = threshold

    def evaluate(self, ctx: AnomalyContext) -> bool:
        return ctx.spec_score < self.threshold


class TimeGapCondition(RuleCondition):
    """Condition that checks if time gap exceeds window."""

    def __init__(self, window_days: int = 7):
        self.window_days = window_days

    def evaluate(self, ctx: AnomalyContext) -> bool:
        return ctx.days_diff > self.window_days


class LotMissingAction(RuleAction):
    """Action for lot missing anomaly."""

    def execute(self, ctx: AnomalyContext) -> str:
        if ctx.inferred:
            return f"批号缺失，通过规格型号+时间窗口推断匹配（推断批号：{ctx.lot_number}，置信度：{ctx.confidence:.2f}）"
        return "批号缺失，无法匹配到HIS计费记录"


class QuantityMismatchAction(RuleAction):
    """Action for quantity mismatch anomaly."""

    def execute(self, ctx: AnomalyContext) -> str:
        diff = ctx.spc_qty - ctx.his_qty
        diff_pct = 0.0
        if ctx.spc_qty > 0 and ctx.his_qty > 0:
            max_qty = max(ctx.spc_qty, ctx.his_qty)
            diff_pct = abs(diff) / max_qty * 100
        direction = "SPD入库多于HIS计费" if diff > 0 else "SPD入库少于HIS计费"
        return f"数量差异：{direction}，差值：{abs(diff)}，差异率：{diff_pct:.1f}%"


class SpecMismatchAction(RuleAction):
    """Action for specification mismatch anomaly."""

    def execute(self, ctx: AnomalyContext) -> str:
        score_pct = ctx.spec_score * 100
        return f"规格型号不符：SPD规格「{ctx.spd_spec}」与HIS规格「{ctx.his_spec}」相似度仅{score_pct:.1f}%，低于阈值{ctx.spec_threshold:.1%}"


class TimeGapAction(RuleAction):
    """Action for time gap anomaly."""

    def execute(self, ctx: AnomalyContext) -> str:
        return f"时间断层：SPD入库与HIS计费时间差{ctx.days_diff}天，超过{ctx.time_window_days}天窗口"


class RuleDSL:
    """Rule DSL engine for anomaly classification.

    Supports four anomaly types: LOT_MISSING, QUANTITY_MISMATCH, SPEC_MISMATCH, TIME_GAP.
    Rules can be loaded from JSON configuration files.
    """

    def __init__(self, config_path: Optional[str] = None):
        self._rules: List[AnomalyRule] = []
        self._config_path = config_path
        self._callbacks: List[Callable[[], None]] = []
        if config_path and os.path.exists(config_path):
            self.load_rules_from_file(config_path)
        else:
            self._init_default_rules()

    def _init_default_rules(self):
        """Initialize default rules for all diff types."""
        self._rules = [
            AnomalyRule(
                name="LOT_MISSING",
                diff_type=DiffType.LOT_MISSING,
                condition=LotMissingCondition(),
                action=LotMissingAction(),
                confidence=1.0
            ),
            AnomalyRule(
                name="QUANTITY_MISMATCH",
                diff_type=DiffType.QUANTITY_MISMATCH,
                condition=QuantityMismatchCondition(threshold=0.0),
                action=QuantityMismatchAction(),
                confidence=1.0
            ),
            AnomalyRule(
                name="SPEC_MISMATCH",
                diff_type=DiffType.SPEC_MISMATCH,
                condition=SpecMismatchCondition(threshold=0.7),
                action=SpecMismatchAction(),
                confidence=1.0
            ),
            AnomalyRule(
                name="TIME_GAP",
                diff_type=DiffType.TIME_GAP,
                condition=TimeGapCondition(window_days=7),
                action=TimeGapAction(),
                confidence=1.0
            ),
        ]

    def load_rules_from_file(self, config_path: str) -> None:
        """Load rules from JSON configuration file."""
        if not os.path.exists(config_path):
            self._init_default_rules()
            return

        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        self._rules = []
        for rule_config in config.get('rules', []):
            rule = self._parse_rule_config(rule_config)
            if rule:
                self._rules.append(rule)

    def _parse_rule_config(self, config: Dict[str, Any]) -> Optional[AnomalyRule]:
        """Parse a single rule from configuration."""
        try:
            diff_type = DiffType[config['diff_type']]
            condition = self._parse_condition(config.get('condition', {}))
            action = self._parse_action(diff_type)
            return AnomalyRule(
                name=config['name'],
                diff_type=diff_type,
                condition=condition,
                action=action,
                confidence=config.get('confidence', 1.0)
            )
        except (KeyError, ValueError) as e:
            return None

    def _parse_condition(self, config: Dict[str, Any]) -> RuleCondition:
        """Parse condition from configuration."""
        cond_type = config.get('type', '')
        params = config.get('params', {})

        if cond_type == 'lot_missing':
            return LotMissingCondition()
        elif cond_type == 'quantity_mismatch':
            return QuantityMismatchCondition(threshold=params.get('threshold', 0.0))
        elif cond_type == 'spec_mismatch':
            return SpecMismatchCondition(threshold=params.get('threshold', 0.7))
        elif cond_type == 'time_gap':
            return TimeGapCondition(window_days=params.get('window_days', 7))
        else:
            return LotMissingCondition()

    def _parse_action(self, diff_type: DiffType) -> RuleAction:
        """Parse action for diff type."""
        if diff_type == DiffType.LOT_MISSING:
            return LotMissingAction()
        elif diff_type == DiffType.QUANTITY_MISMATCH:
            return QuantityMismatchAction()
        elif diff_type == DiffType.SPEC_MISMATCH:
            return SpecMismatchAction()
        elif diff_type == DiffType.TIME_GAP:
            return TimeGapAction()
        return LotMissingAction()

    def add_rule(self, rule: AnomalyRule) -> None:
        """Add a rule to the DSL."""
        self._rules.append(rule)

    def remove_rule(self, name: str) -> bool:
        """Remove a rule by name."""
        for i, rule in enumerate(self._rules):
            if rule.name == name:
                self._rules.pop(i)
                return True
        return False

    def classify(self, ctx: AnomalyContext) -> RuleResult:
        """Classify an anomaly given the context.

        Evaluates rules in order and returns the first match.
        """
        for rule in self._rules:
            if rule.condition.evaluate(ctx):
                diff_note = rule.action.execute(ctx)
                return RuleResult(
                    matched=True,
                    diff_type=rule.diff_type,
                    diff_note=diff_note,
                    confidence=rule.confidence
                )

        return RuleResult(matched=False)

    def classify_batch(self, contexts: List[AnomalyContext]) -> List[RuleResult]:
        """Classify multiple anomalies."""
        return [self.classify(ctx) for ctx in contexts]

    def get_rules(self) -> List[AnomalyRule]:
        """Get all registered rules."""
        return self._rules.copy()

    def reload(self) -> None:
        """Reload rules from configuration file."""
        if self._config_path:
            self.load_rules_from_file(self._config_path)
        for callback in self._callbacks:
            callback()

    def on_reload(self, callback: Callable[[], None]) -> None:
        """Register a callback to be called on rule reload."""
        self._callbacks.append(callback)


def create_default_dsl() -> RuleDSL:
    """Create a RuleDSL with default configuration."""
    return RuleDSL()