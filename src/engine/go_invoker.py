"""Go invoker module for calling the Go lot matching engine via subprocess."""
import json
import subprocess
import tempfile
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass


@dataclass
class MatchInput:
    """Input for Go lot matching engine."""
    spd_records: List[Dict[str, Any]]
    his_records: List[Dict[str, Any]]
    time_window_days: int = 7
    spec_threshold: float = 0.7
    item_threshold: float = 0.6


@dataclass
class MatchResult:
    """Result from Go lot matching engine."""
    matched: List[Dict[str, Any]]
    unmatched_spd: List[Dict[str, Any]]
    inferred_lots: List[Dict[str, Any]]
    match_rate: float
    error: Optional[str] = None


@dataclass
class GoInvokerResult:
    """Full result from Go invoker including match results and stats."""
    success: bool
    match_result: Optional[MatchResult] = None
    error: Optional[str] = None
    execution_time_ms: int = 0


class GoInvoker:
    """Invokes the Go lot matching engine as a subprocess."""

    def __init__(self, go_exe_path: str = "ssd-reconciler"):
        self.go_exe_path = go_exe_path
        self.timeout_seconds = 30

    def invoke(self, input_data: MatchInput) -> GoInvokerResult:
        """Invoke Go lot matching engine with given input.

        Returns GoInvokerResult with success status and match results.
        """
        start_time = time.time()

        try:
            # Prepare input JSON
            input_json = {
                "spd_records": input_data.spd_records,
                "his_records": input_data.his_records,
                "time_window_days": input_data.time_window_days,
                "spec_threshold": input_data.spec_threshold,
                "item_threshold": input_data.item_threshold
            }

            # Create temporary input file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json',
                                            delete=False, encoding='utf-8') as f:
                json.dump(input_json, f)
                input_file = f.name

            try:
                # Run Go executable
                result = subprocess.run(
                    [self.go_exe_path, "match", input_file],
                    capture_output=True,
                    timeout=self.timeout_seconds,
                    encoding='utf-8'
                )

                execution_time_ms = int((time.time() - start_time) * 1000)

                if result.returncode != 0:
                    return GoInvokerResult(
                        success=False,
                        error=f"Go process failed with code {result.returncode}: {result.stderr}",
                        execution_time_ms=execution_time_ms
                    )

                # Parse output JSON
                output = json.loads(result.stdout)
                match_result = MatchResult(
                    matched=output.get("matched", []),
                    unmatched_spd=output.get("unmatched_spd", []),
                    inferred_lots=output.get("inferred_lots", []),
                    match_rate=output.get("match_rate", 0.0)
                )

                return GoInvokerResult(
                    success=True,
                    match_result=match_result,
                    execution_time_ms=execution_time_ms
                )

            finally:
                # Clean up temp file
                if os.path.exists(input_file):
                    os.remove(input_file)

        except subprocess.TimeoutExpired:
            execution_time_ms = int((time.time() - start_time) * 1000)
            return GoInvokerResult(
                success=False,
                error=f"Go process timed out after {self.timeout_seconds}s",
                execution_time_ms=execution_time_ms
            )
        except FileNotFoundError:
            execution_time_ms = int((time.time() - start_time) * 1000)
            return GoInvokerResult(
                success=False,
                error=f"Go executable not found: {self.go_exe_path}",
                execution_time_ms=execution_time_ms
            )
        except json.JSONDecodeError as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            return GoInvokerResult(
                success=False,
                error=f"Failed to parse Go output: {e}",
                execution_time_ms=execution_time_ms
            )
        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            return GoInvokerResult(
                success=False,
                error=f"Unexpected error: {str(e)}",
                execution_time_ms=execution_time_ms
            )

    def invoke_simple(self, spd_records: List[Dict], his_records: List[Dict],
                      time_window_days: int = 7) -> GoInvokerResult:
        """Simple interface that constructs MatchInput internally."""
        input_data = MatchInput(
            spd_records=spd_records,
            his_records=his_records,
            time_window_days=time_window_days
        )
        return self.invoke(input_data)


def create_go_invoker(go_exe_path: Optional[str] = None) -> GoInvoker:
    """Factory function to create a GoInvoker instance.

    Args:
        go_exe_path: Path to Go executable. If None, uses 'ssd-reconciler' in PATH.

    Returns:
        GoInvoker instance.
    """
    if go_exe_path is None:
        # Try to find executable in common locations
        possible_paths = [
            "ssd-reconciler",
            "ssd-reconciler.exe",
            "./ssd-reconciler",
            "./ssd-reconciler.exe",
            Path(__file__).parent.parent / "ssd-reconciler.exe",
            Path(__file__).parent.parent / "ssd-reconciler",
        ]
        for path in possible_paths:
            if Path(path).exists():
                go_exe_path = str(Path(path).resolve())
                break

    return GoInvoker(go_exe_path or "ssd-reconciler")