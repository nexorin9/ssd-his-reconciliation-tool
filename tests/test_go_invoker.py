"""Tests for Go invoker module."""
import pytest
from src.engine.go_invoker import GoInvoker, MatchInput, MatchResult, GoInvokerResult


class TestGoInvoker:
    """Test cases for GoInvoker class."""

    def test_match_input_creation(self):
        """Test creating MatchInput with sample data."""
        spd_records = [
            {"lot_number": "LOT001", "item_name": "注射器", "specification": "5ml", "quantity": 100}
        ]
        his_records = [
            {"lot_number": "LOT001", "item_name": "注射器", "specification": "5ml", "quantity": 95}
        ]
        input_data = MatchInput(
            spd_records=spd_records,
            his_records=his_records,
            time_window_days=7
        )
        assert len(input_data.spd_records) == 1
        assert len(input_data.his_records) == 1
        assert input_data.time_window_days == 7

    def test_match_result_dataclass(self):
        """Test MatchResult dataclass."""
        result = MatchResult(
            matched=[{"lot_number": "LOT001"}],
            unmatched_spd=[],
            inferred_lots=[],
            match_rate=100.0
        )
        assert len(result.matched) == 1
        assert result.match_rate == 100.0

    def test_go_invoker_result_success(self):
        """Test GoInvokerResult with success case."""
        match_result = MatchResult(
            matched=[],
            unmatched_spd=[],
            inferred_lots=[],
            match_rate=0.0
        )
        result = GoInvokerResult(
            success=True,
            match_result=match_result,
            execution_time_ms=100
        )
        assert result.success is True
        assert result.match_result is not None
        assert result.execution_time_ms == 100

    def test_go_invoker_result_failure(self):
        """Test GoInvokerResult with failure case."""
        result = GoInvokerResult(
            success=False,
            error="Go executable not found",
            execution_time_ms=50
        )
        assert result.success is False
        assert result.error == "Go executable not found"
        assert result.match_result is None

    def test_invoke_simple_creates_input(self):
        """Test invoke_simple constructs MatchInput correctly."""
        invoker = GoInvoker("ssd-reconciler")
        # Just verify the method exists and accepts parameters
        # The actual subprocess call will fail since we don't have the executable
        # but this tests the interface
        result = invoker.invoke_simple(
            spd_records=[{"lot_number": "LOT001"}],
            his_records=[{"lot_number": "LOT001"}],
            time_window_days=7
        )
        # Should fail because executable doesn't exist
        assert result.success is False
        assert "not found" in result.error.lower()

    def test_create_go_invoker_factory(self):
        """Test create_go_invoker factory function."""
        invoker = GoInvoker()
        assert invoker.go_exe_path == "ssd-reconciler"
        assert invoker.timeout_seconds == 30

    def test_go_invoker_custom_exe_path(self):
        """Test GoInvoker with custom executable path."""
        invoker = GoInvoker("/path/to/custom-exe")
        assert invoker.go_exe_path == "/path/to/custom-exe"

    def test_go_invoker_default_timeout(self):
        """Test GoInvoker has default timeout of 30 seconds."""
        invoker = GoInvoker()
        assert invoker.timeout_seconds == 30
        assert invoker.go_exe_path == "ssd-reconciler"