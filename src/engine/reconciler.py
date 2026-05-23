"""Main reconciliation engine orchestrating the full workflow."""
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from src.data.models import SPDRecord, HISRecord, AnomalyRecord
from src.data.spd_parser import SPDCSVParser
from src.data.his_parser import HISCSVParser
from src.engine.anomaly_classifier import RuleDSL, AnomalyContext, create_default_dsl, DiffType
from src.engine.go_invoker import create_go_invoker, MatchInput, GoInvokerResult


class ReconcileEngine:
    """Main reconciliation engine orchestrating data loading, matching, and anomaly classification."""

    def __init__(self, spd_csv_path: Optional[str] = None, his_csv_path: Optional[str] = None,
                 go_exe_path: Optional[str] = None, spec_threshold: float = 0.7,
                 time_window_days: int = 7):
        """Initialize reconciliation engine.

        Args:
            spd_csv_path: Path to SPD inventory CSV file.
            his_csv_path: Path to HIS billing CSV file.
            go_exe_path: Path to Go matching engine executable.
            spec_threshold: Minimum specification similarity (0.0-1.0).
            time_window_days: Time window for matching in days.
        """
        self.spd_csv_path = spd_csv_path
        self.his_csv_path = his_csv_path
        self.spec_threshold = spec_threshold
        self.time_window_days = time_window_days

        # Initialize parsers
        self.spd_parser = SPDCSVParser()
        self.his_parser = HISCSVParser()

        # Initialize Go invoker
        self.go_invoker = create_go_invoker(go_exe_path)

        # Initialize anomaly classifier
        self.anomaly_classifier = create_default_dsl()

        # Data containers
        self.spd_records: List[SPDRecord] = []
        self.his_records: List[HISRecord] = []
        self.anomalies: List[AnomalyRecord] = []

    def load_data(self) -> Tuple[List[str], List[str]]:
        """Load SPD and HIS data from CSV files.

        Returns:
            Tuple of (spd_errors, his_errors) - lists of error messages.
        """
        spd_errors = []
        his_errors = []

        # Load SPD data
        if self.spd_csv_path and os.path.exists(self.spd_csv_path):
            spd_result = self.spd_parser.parse_file(self.spd_csv_path)
            self.spd_records = spd_result.records
            spd_errors = spd_result.errors

        # Load HIS data
        if self.his_csv_path and os.path.exists(self.his_csv_path):
            his_result = self.his_parser.parse_file(self.his_csv_path)
            self.his_records = his_result.records
            his_errors = his_result.errors

        return spd_errors, his_errors

    def load_data_from_strings(self, spd_content: str, his_content: str) -> Tuple[List[str], List[str]]:
        """Load SPD and HIS data from CSV strings.

        Args:
            spd_content: SPD CSV content as string.
            his_content: HIS CSV content as string.

        Returns:
            Tuple of (spd_errors, his_errors) - lists of error messages.
        """
        spd_result = self.spd_parser.parse_string(spd_content)
        self.spd_records = spd_result.records
        spd_errors = spd_result.errors

        his_result = self.his_parser.parse_string(his_content)
        self.his_records = his_result.records
        his_errors = his_result.errors

        return spd_errors, his_errors

    def _spd_to_dict(self, record: SPDRecord) -> Dict[str, Any]:
        """Convert SPDRecord to dictionary for Go input."""
        return {
            "lot_number": record.lot_number,
            "item_name": record.item_name,
            "specification": record.specification,
            "quantity": record.quantity,
            "in_date": record.in_date.isoformat() if record.in_date else "",
            "supplier": record.supplier
        }

    def _his_to_dict(self, record: HISRecord) -> Dict[str, Any]:
        """Convert HISRecord to dictionary for Go input."""
        return {
            "lot_number": record.lot_number,
            "item_name": record.item_name,
            "specification": record.specification,
            "quantity": record.quantity,
            "charge_date": record.charge_date.isoformat() if record.charge_date else "",
            "dept": record.dept,
            "patient_id": record.patient_id
        }

    def run_matching(self) -> GoInvokerResult:
        """Run Go-based lot matching engine.

        Returns:
            GoInvokerResult with match results or error.
        """
        # Convert records to dict format for Go
        spd_dicts = [self._spd_to_dict(r) for r in self.spd_records]
        his_dicts = [self._his_to_dict(r) for r in self.his_records]

        # Call Go matching engine
        return self.go_invoker.invoke_simple(
            spd_records=spd_dicts,
            his_records=his_dicts,
            time_window_days=self.time_window_days
        )

    def classify_anomaly(self, spd_record: SPDRecord, his_record: Optional[HISRecord],
                         matched: bool, inferred: bool = False,
                         spec_score: float = 1.0, confidence: float = 0.0,
                         matched_lot: str = "") -> AnomalyContext:
        """Create AnomalyContext for classification.

        Args:
            spd_record: SPD record.
            his_record: HIS record (if matched).
            matched: Whether records matched.
            inferred: Whether lot was inferred.
            spec_score: Specification similarity score.
            confidence: Inference confidence.
            matched_lot: The lot number that was matched/inferred.

        Returns:
            AnomalyContext for classification.
        """
        ctx = AnomalyContext()

        # Determine effective lot number and whether it's missing/invalid
        effective_lot = matched_lot if matched_lot else spd_record.lot_number
        lot_placeholder = effective_lot.strip() in ("<EXAMPLE_LOT>", "N/A", "NA", "NONE", "")
        lot_missing = not matched or lot_placeholder
        ctx.lot_missing = lot_missing
        ctx.lot_number = effective_lot
        ctx.inferred = inferred
        ctx.confidence = confidence

        # Quantity comparison
        if his_record:
            ctx.spc_qty = spd_record.quantity
            ctx.his_qty = his_record.quantity
            ctx.spd_spec = spd_record.specification
            ctx.his_spec = his_record.specification

            # Calculate days difference
            if spd_record.in_date and his_record.charge_date:
                delta = his_record.charge_date - spd_record.in_date
                ctx.days_diff = abs(delta.days)
        else:
            ctx.spc_qty = spd_record.quantity
            ctx.his_qty = 0
            ctx.spd_spec = spd_record.specification

        # Specification score
        ctx.spec_score = spec_score
        ctx.spec_threshold = self.spec_threshold
        ctx.time_window_days = self.time_window_days

        return ctx

    def reconcile(self) -> List[AnomalyRecord]:
        """Run full reconciliation workflow.

        Returns:
            List of AnomalyRecord objects.
        """
        anomalies = []

        # First try Go-based matching
        match_result = self.run_matching()

        if match_result.success and match_result.match_result:
            # Process matched records
            for matched in match_result.match_result.matched:
                spd_lot = matched.get("spd_lot_number", "")
                his_lot = matched.get("his_lot_number", "")

                # Find corresponding SPD and HIS records
                spd_rec = self._find_spd_record(spd_lot)
                his_rec = self._find_his_record(his_lot)

                if spd_rec:
                    ctx = self.classify_anomaly(
                        spd_rec, his_rec,
                        matched=True,
                        spec_score=matched.get("spec_score", 1.0)
                    )
                    result = self.anomaly_classifier.classify(ctx)
                    if result.matched:
                        anomaly = self._create_anomaly_record(
                            spd_rec, his_rec, result.diff_type,
                            result.diff_note
                        )
                        anomalies.append(anomaly)

            # Process unmatched SPD records
            for unmatched in match_result.match_result.unmatched_spd:
                spd_lot = unmatched.get("lot_number", "")
                spd_rec = self._find_spd_record(spd_lot)

                if spd_rec:
                    ctx = self.classify_anomaly(
                        spd_rec, None,
                        matched=False,
                        spec_score=unmatched.get("spec_score", 0.0)
                    )
                    result = self.anomaly_classifier.classify(ctx)
                    if result.matched:
                        anomaly = self._create_anomaly_record(
                            spd_rec, None, result.diff_type,
                            result.diff_note
                        )
                        anomalies.append(anomaly)

            # Process inferred lots
            for inferred in match_result.match_result.inferred_lots:
                spd_lot = inferred.get("spd_lot_number", "")
                inferred_lot = inferred.get("inferred_lot", "")
                spd_rec = self._find_spd_record(spd_lot)
                his_rec = self._find_his_record(inferred_lot)

                if spd_rec:
                    ctx = self.classify_anomaly(
                        spd_rec, his_rec,
                        matched=True,
                        inferred=True,
                        confidence=inferred.get("confidence", 0.0),
                        matched_lot=inferred_lot
                    )
                    result = self.anomaly_classifier.classify(ctx)
                    if result.matched:
                        anomaly = self._create_anomaly_record(
                            spd_rec, his_rec, result.diff_type,
                            result.diff_note
                        )
                        anomalies.append(anomaly)
        else:
            # Fallback to simple rule-based matching
            anomalies = self._reconcile_fallback()

        self.anomalies = anomalies
        return anomalies

    def _reconcile_fallback(self) -> List[AnomalyRecord]:
        """Fallback reconciliation when Go matching is unavailable.

        Returns:
            List of AnomalyRecord objects.
        """
        anomalies = []

        # Build lookup maps
        his_by_lot = {}
        for rec in self.his_records:
            lot = rec.lot_number.strip()
            if lot:
                if lot not in his_by_lot:
                    his_by_lot[lot] = []
                his_by_lot[lot].append(rec)

        for spd_rec in self.spd_records:
            spd_lot = spd_rec.lot_number.strip()

            # Check lot missing first
            if not spd_lot or spd_lot in ("<EXAMPLE_LOT>", "N/A", "NA", "NONE", ""):
                ctx = self.classify_anomaly(
                    spd_rec, None, matched=False
                )
                result = self.anomaly_classifier.classify(ctx)
                if result.matched:
                    anomaly = self._create_anomaly_record(
                        spd_rec, None, result.diff_type, result.diff_note
                    )
                    anomalies.append(anomaly)
                continue

            # Try exact lot match
            if spd_lot in his_by_lot:
                matched_his = his_by_lot[spd_lot]
                for his_rec in matched_his:
                    # Check quantity mismatch
                    if spd_rec.quantity != his_rec.quantity:
                        ctx = self.classify_anomaly(
                            spd_rec, his_rec, matched=True,
                            spec_score=1.0
                        )
                        result = self.anomaly_classifier.classify(ctx)
                        if result.matched:
                            anomaly = self._create_anomaly_record(
                                spd_rec, his_rec, result.diff_type, result.diff_note
                            )
                            anomalies.append(anomaly)
            else:
                # No match found - record anomaly
                ctx = self.classify_anomaly(
                    spd_rec, None, matched=False,
                    spec_score=0.0
                )
                result = self.anomaly_classifier.classify(ctx)
                if result.matched:
                    anomaly = self._create_anomaly_record(
                        spd_rec, None, result.diff_type, result.diff_note
                    )
                    anomalies.append(anomaly)

        return anomalies

    def _find_spd_record(self, lot_number: str) -> Optional[SPDRecord]:
        """Find SPD record by lot number."""
        for rec in self.spd_records:
            if rec.lot_number.strip() == lot_number.strip():
                return rec
        return None

    def _find_his_record(self, lot_number: str) -> Optional[HISRecord]:
        """Find HIS record by lot number."""
        for rec in self.his_records:
            if rec.lot_number.strip() == lot_number.strip():
                return rec
        return None

    def _create_anomaly_record(self, spd_rec: Optional[SPDRecord],
                               his_rec: Optional[HISRecord],
                               diff_type: Optional[DiffType],
                               diff_note: str) -> AnomalyRecord:
        """Create AnomalyRecord from SPD/HIS records and classification result.

        Args:
            spd_rec: SPD record.
            his_rec: HIS record (may be None).
            diff_type: Detected anomaly type.
            diff_note: Human-readable explanation.

        Returns:
            AnomalyRecord instance.
        """
        return AnomalyRecord(
            anomaly_id=self._generate_anomaly_id(),
            lot_number=spd_rec.lot_number if spd_rec else "",
            item_name=spd_rec.item_name if spd_rec else (his_rec.item_name if his_rec else ""),
            spc_qty=spd_rec.quantity if spd_rec else 0,
            his_qty=his_rec.quantity if his_rec else 0,
            diff_type=diff_type.value if diff_type else "UNKNOWN",
            diff_note=diff_note,
            spc_in_date=spd_rec.in_date if spd_rec else None,
            his_charge_date=his_rec.charge_date if his_rec else None
        )

    def _generate_anomaly_id(self) -> str:
        """Generate unique anomaly ID."""
        return f"ANOM-{len(self.anomalies) + 1:04d}"

    def get_anomalies(self) -> List[AnomalyRecord]:
        """Get detected anomalies."""
        return self.anomalies

    def get_stats(self) -> Dict[str, Any]:
        """Get reconciliation statistics.

        Returns:
            Dictionary with statistics.
        """
        total_spd = len(self.spd_records)
        total_his = len(self.his_records)
        total_anomalies = len(self.anomalies)

        # Count by diff type
        diff_type_counts = {}
        for anomaly in self.anomalies:
            dt = anomaly.diff_type
            diff_type_counts[dt] = diff_type_counts.get(dt, 0) + 1

        match_rate = 0.0
        if total_spd > 0:
            matched = total_spd - diff_type_counts.get("LOT_MISSING", 0)
            match_rate = (matched / total_spd) * 100

        return {
            "total_spd_records": total_spd,
            "total_his_records": total_his,
            "total_anomalies": total_anomalies,
            "anomalies_by_type": diff_type_counts,
            "match_rate": match_rate
        }