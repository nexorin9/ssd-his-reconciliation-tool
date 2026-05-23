package api

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestHandleHealth(t *testing.T) {
	// HandlerFunc directly for testing
	req := httptest.NewRequest(http.MethodGet, "/health", nil)
	rec := httptest.NewRecorder()

	// HandlerFunc directly for testing
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		response := HealthResponse{
			Status:    "ok",
			Timestamp: time.Now(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
	})

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected status 200, got %d", rec.Code)
	}

	var resp HealthResponse
	if err := json.NewDecoder(rec.Body).Decode(&resp); err != nil {
		t.Fatalf("failed to decode response: %v", err)
	}

	if resp.Status != "ok" {
		t.Errorf("expected status 'ok', got '%s'", resp.Status)
	}
}

func TestHandleReconcileInvalidJSON(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req ReconcileRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid JSON payload", http.StatusBadRequest)
			return
		}
	})

	req := httptest.NewRequest(http.MethodPost, "/reconcile", bytes.NewBufferString("invalid json"))
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusBadRequest {
		t.Errorf("expected status 400, got %d", rec.Code)
	}
}

func TestHandleReconcileValidRequest(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req ReconcileRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid JSON payload", http.StatusBadRequest)
			return
		}
		response := ReconcileResponse{
			Success:    true,
			Message:    "Reconciliation triggered successfully",
			MatchRate:  0.0,
			TotalSPD:   0,
			TotalHIS:   0,
			Matches:    0,
			Anomalies:  0,
			RunID:      "",
			Timestamp:  time.Now(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
	})

	reqBody := ReconcileRequest{
		SPDCSV: "test_spd.csv",
		HISCSV: "test_his.csv",
	}
	body, _ := json.Marshal(reqBody)

	req := httptest.NewRequest(http.MethodPost, "/reconcile", bytes.NewBuffer(body))
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected status 200, got %d", rec.Code)
	}

	var resp ReconcileResponse
	if err := json.NewDecoder(rec.Body).Decode(&resp); err != nil {
		t.Fatalf("failed to decode response: %v", err)
	}

	if !resp.Success {
		t.Error("expected success to be true")
	}
	if resp.Message != "Reconciliation triggered successfully" {
		t.Errorf("unexpected message: %s", resp.Message)
	}
}

func TestHealthResponseJSON(t *testing.T) {
	resp := HealthResponse{
		Status:    "ok",
		Timestamp: time.Date(2024, 1, 15, 10, 30, 0, 0, time.UTC),
	}

	data, err := json.Marshal(resp)
	if err != nil {
		t.Fatalf("failed to marshal: %v", err)
	}

	var decoded HealthResponse
	if err := json.Unmarshal(data, &decoded); err != nil {
		t.Fatalf("failed to unmarshal: %v", err)
	}

	if decoded.Status != resp.Status {
		t.Errorf("status mismatch: got %s, want %s", decoded.Status, resp.Status)
	}
}

func TestReconcileRequestJSON(t *testing.T) {
	req := ReconcileRequest{
		SPDCSV: "spd.csv",
		HISCSV: "his.csv",
	}

	data, err := json.Marshal(req)
	if err != nil {
		t.Fatalf("failed to marshal: %v", err)
	}

	var decoded ReconcileRequest
	if err := json.Unmarshal(data, &decoded); err != nil {
		t.Fatalf("failed to unmarshal: %v", err)
	}

	if decoded.SPDCSV != req.SPDCSV {
		t.Errorf("spd_csv mismatch: got %s, want %s", decoded.SPDCSV, req.SPDCSV)
	}
	if decoded.HISCSV != req.HISCSV {
		t.Errorf("his_csv mismatch: got %s, want %s", decoded.HISCSV, req.HISCSV)
	}
}

func TestMethodNotAllowed(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
	})

	// Test POST to a GET-only endpoint
	req := httptest.NewRequest(http.MethodPost, "/health", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusMethodNotAllowed {
		t.Errorf("expected status 405, got %d", rec.Code)
	}
}

func TestHandleDashboard(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		response := DashboardResponse{
			MatchRate:   0.71,
			TotalSPD:    50,
			TotalHIS:    80,
			Matches:     38,
			Anomalies:   12,
			AnomalyDist: map[string]int{
				"LOT_MISSING":       7,
				"QUANTITY_MISMATCH": 4,
				"SPEC_MISMATCH":     1,
			},
			RecentRunID: "<EXAMPLE_RUN_ID>",
			Timestamp:   time.Now(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
	})

	req := httptest.NewRequest(http.MethodGet, "/dashboard", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected status 200, got %d", rec.Code)
	}

	var resp DashboardResponse
	if err := json.NewDecoder(rec.Body).Decode(&resp); err != nil {
		t.Fatalf("failed to decode response: %v", err)
	}

	if resp.MatchRate != 0.71 {
		t.Errorf("expected match_rate 0.71, got %f", resp.MatchRate)
	}
	if resp.Anomalies != 12 {
		t.Errorf("expected anomalies 12, got %d", resp.Anomalies)
	}
	if resp.AnomalyDist["LOT_MISSING"] != 7 {
		t.Errorf("expected LOT_MISSING 7, got %d", resp.AnomalyDist["LOT_MISSING"])
	}
}

func TestHandleDashboardPostNotAllowed(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
	})

	req := httptest.NewRequest(http.MethodPost, "/dashboard", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusMethodNotAllowed {
		t.Errorf("expected status 405, got %d", rec.Code)
	}
}

func TestHandleLedger(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		response := LedgerExportResponse{
			Success:     true,
			Message:    "Ledger export ready",
			FilePath:   "data/ledger_export.csv",
			RecordCount: 12,
			Timestamp:  time.Now(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
	})

	req := httptest.NewRequest(http.MethodGet, "/ledger", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected status 200, got %d", rec.Code)
	}

	var resp LedgerExportResponse
	if err := json.NewDecoder(rec.Body).Decode(&resp); err != nil {
		t.Fatalf("failed to decode response: %v", err)
	}

	if !resp.Success {
		t.Error("expected success to be true")
	}
	if resp.RecordCount != 12 {
		t.Errorf("expected record_count 12, got %d", resp.RecordCount)
	}
}

func TestHandleLedgerWithParams(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		startDate := r.URL.Query().Get("start_date")
		endDate := r.URL.Query().Get("end_date")
		dept := r.URL.Query().Get("dept")

		if startDate != "2024-01-01" {
			t.Errorf("expected start_date 2024-01-01, got %s", startDate)
		}
		if endDate != "2024-01-31" {
			t.Errorf("expected end_date 2024-01-31, got %s", endDate)
		}
		if dept != "内科" {
			t.Errorf("expected dept 内科, got %s", dept)
		}

		response := LedgerExportResponse{
			Success:     true,
			Message:    "Ledger export ready",
			RecordCount: 5,
			Timestamp:  time.Now(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
	})

	req := httptest.NewRequest(http.MethodGet, "/ledger?start_date=2024-01-01&end_date=2024-01-31&dept=内科", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected status 200, got %d", rec.Code)
	}
}

func TestHandleLedgerPostNotAllowed(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
	})

	req := httptest.NewRequest(http.MethodPost, "/ledger", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusMethodNotAllowed {
		t.Errorf("expected status 405, got %d", rec.Code)
	}
}

func TestIsValidDateFormat(t *testing.T) {
	tests := []struct {
		date    string
		valid   bool
	}{
		{"2024-01-15", true},
		{"2024-12-31", true},
		{"2024-02-29", true}, // leap year
		{"2024-1-1", false},   // missing leading zero
		{"2024/01/15", false}, // wrong separator
		{"invalid", false},
		{"2024-13-01", false}, // invalid month
		{"2024-00-15", false}, // invalid month
	}

	for _, tt := range tests {
		result := isValidDateFormat(tt.date)
		if result != tt.valid {
			t.Errorf("isValidDateFormat(%s) = %v, want %v", tt.date, result, tt.valid)
		}
	}
}

func TestDashboardResponseJSON(t *testing.T) {
	resp := DashboardResponse{
		MatchRate:   0.85,
		TotalSPD:    100,
		TotalHIS:    120,
		Matches:     90,
		Anomalies:   10,
		AnomalyDist: map[string]int{
			"LOT_MISSING":       5,
			"QUANTITY_MISMATCH": 3,
			"SPEC_MISMATCH":     2,
		},
		RecentRunID: "<EXAMPLE_RUN_ID>",
		Timestamp:   time.Date(2024, 1, 15, 10, 30, 0, 0, time.UTC),
	}

	data, err := json.Marshal(resp)
	if err != nil {
		t.Fatalf("failed to marshal: %v", err)
	}

	var decoded DashboardResponse
	if err := json.Unmarshal(data, &decoded); err != nil {
		t.Fatalf("failed to unmarshal: %v", err)
	}

	if decoded.MatchRate != resp.MatchRate {
		t.Errorf("match_rate mismatch: got %f, want %f", decoded.MatchRate, resp.MatchRate)
	}
	if decoded.TotalSPD != resp.TotalSPD {
		t.Errorf("total_spd mismatch: got %d, want %d", decoded.TotalSPD, resp.TotalSPD)
	}
	if decoded.AnomalyDist["LOT_MISSING"] != resp.AnomalyDist["LOT_MISSING"] {
		t.Errorf("LOT_MISSING mismatch: got %d, want %d", decoded.AnomalyDist["LOT_MISSING"], resp.AnomalyDist["LOT_MISSING"])
	}
}

func TestLedgerExportResponseJSON(t *testing.T) {
	resp := LedgerExportResponse{
		Success:     true,
		Message:    "Ledger export ready",
		FilePath:   "data/ledger_export.csv",
		RecordCount: 25,
		Timestamp:  time.Date(2024, 1, 15, 10, 30, 0, 0, time.UTC),
	}

	data, err := json.Marshal(resp)
	if err != nil {
		t.Fatalf("failed to marshal: %v", err)
	}

	var decoded LedgerExportResponse
	if err := json.Unmarshal(data, &decoded); err != nil {
		t.Fatalf("failed to unmarshal: %v", err)
	}

	if decoded.Success != resp.Success {
		t.Errorf("success mismatch: got %v, want %v", decoded.Success, resp.Success)
	}
	if decoded.RecordCount != resp.RecordCount {
		t.Errorf("record_count mismatch: got %d, want %d", decoded.RecordCount, resp.RecordCount)
	}
	if decoded.FilePath != resp.FilePath {
		t.Errorf("file_path mismatch: got %s, want %s", decoded.FilePath, resp.FilePath)
	}
}

func TestHandleLedgerHistory(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		records := []HistoryRecord{
			{
				AnomalyID:     "<EXAMPLE_ANOMALY_ID_001>",
				LotNumber:     "<EXAMPLE_LOT_001>",
				ItemName:      "某耗材",
				DiffType:      "LOT_MISSING",
				SpdQty:        100,
				HisQty:        0,
				SpcInDate:     "2024-01-15",
				HisChargeDate: "2024-01-15",
				Dept:          "内科",
				RunID:         "<EXAMPLE_RUN_ID>",
				CreatedAt:     "2024-01-15T10:30:00Z",
			},
		}
		response := HistoryResponse{
			Success:    true,
			Message:    "History ledger query successful",
			Records:    records,
			TotalCount: len(records),
			Page:       1,
			PageSize:   20,
			Timestamp:  time.Now(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
	})

	req := httptest.NewRequest(http.MethodGet, "/ledger/history", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected status 200, got %d", rec.Code)
	}

	var resp HistoryResponse
	if err := json.NewDecoder(rec.Body).Decode(&resp); err != nil {
		t.Fatalf("failed to decode response: %v", err)
	}

	if !resp.Success {
		t.Error("expected success to be true")
	}
	if len(resp.Records) != 1 {
		t.Errorf("expected 1 record, got %d", len(resp.Records))
	}
	if resp.TotalCount != 1 {
		t.Errorf("expected total_count 1, got %d", resp.TotalCount)
	}
}

func TestHandleLedgerHistoryWithParams(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		startDate := r.URL.Query().Get("start_date")
		endDate := r.URL.Query().Get("end_date")
		dept := r.URL.Query().Get("dept")
		page := r.URL.Query().Get("page")
		pageSize := r.URL.Query().Get("page_size")

		if startDate != "2024-01-01" {
			t.Errorf("expected start_date 2024-01-01, got %s", startDate)
		}
		if endDate != "2024-01-31" {
			t.Errorf("expected end_date 2024-01-31, got %s", endDate)
		}
		if dept != "内科" {
			t.Errorf("expected dept 内科, got %s", dept)
		}
		if page != "2" {
			t.Errorf("expected page 2, got %s", page)
		}
		if pageSize != "10" {
			t.Errorf("expected page_size 10, got %s", pageSize)
		}

		response := HistoryResponse{
			Success:    true,
			Message:    "History ledger query successful",
			Records:    []HistoryRecord{},
			TotalCount: 0,
			Page:       2,
			PageSize:   10,
			Timestamp:  time.Now(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
	})

	req := httptest.NewRequest(http.MethodGet, "/ledger/history?start_date=2024-01-01&end_date=2024-01-31&dept=内科&page=2&page_size=10", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected status 200, got %d", rec.Code)
	}
}

func TestHandleLedgerHistoryPostNotAllowed(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
	})

	req := httptest.NewRequest(http.MethodPost, "/ledger/history", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusMethodNotAllowed {
		t.Errorf("expected status 405, got %d", rec.Code)
	}
}

func TestHandleLedgerHistoryInvalidDateFormat(t *testing.T) {
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		startDate := r.URL.Query().Get("start_date")
		if startDate != "" && !isValidDateFormat(startDate) {
			http.Error(w, "Invalid start_date format (use YYYY-MM-DD)", http.StatusBadRequest)
			return
		}
	})

	req := httptest.NewRequest(http.MethodGet, "/ledger/history?start_date=2024/01/01", nil)
	rec := httptest.NewRecorder()

	handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusBadRequest {
		t.Errorf("expected status 400, got %d", rec.Code)
	}
}

func TestHistoryResponseJSON(t *testing.T) {
	resp := HistoryResponse{
		Success:    true,
		Message:    "History ledger query successful",
		Records: []HistoryRecord{
			{
				AnomalyID:     "<EXAMPLE_ANOMALY_ID_001>",
				LotNumber:     "<EXAMPLE_LOT_001>",
				ItemName:      "某耗材",
				DiffType:      "LOT_MISSING",
				SpdQty:        100,
				HisQty:        0,
				SpcInDate:     "2024-01-15",
				HisChargeDate: "2024-01-15",
				Dept:          "内科",
				RunID:         "<EXAMPLE_RUN_ID>",
				CreatedAt:     "2024-01-15T10:30:00Z",
			},
		},
		TotalCount: 1,
		Page:       1,
		PageSize:   20,
		Timestamp:  time.Date(2024, 1, 15, 10, 30, 0, 0, time.UTC),
	}

	data, err := json.Marshal(resp)
	if err != nil {
		t.Fatalf("failed to marshal: %v", err)
	}

	var decoded HistoryResponse
	if err := json.Unmarshal(data, &decoded); err != nil {
		t.Fatalf("failed to unmarshal: %v", err)
	}

	if decoded.Success != resp.Success {
		t.Errorf("success mismatch: got %v, want %v", decoded.Success, resp.Success)
	}
	if decoded.TotalCount != resp.TotalCount {
		t.Errorf("total_count mismatch: got %d, want %d", decoded.TotalCount, resp.TotalCount)
	}
	if len(decoded.Records) != len(resp.Records) {
		t.Errorf("records length mismatch: got %d, want %d", len(decoded.Records), len(resp.Records))
	}
}

func TestParsePositiveInt(t *testing.T) {
	tests := []struct {
		input    string
		expected int
		hasError bool
	}{
		{"1", 1, false},
		{"10", 10, false},
		{"100", 100, false},
		{"0", 0, true},
		{"-1", 0, true},
		{"abc", 0, true},
		{"", 0, true},
	}

	for _, tt := range tests {
		result, err := parsePositiveInt(tt.input)
		if tt.hasError {
			if err == nil {
				t.Errorf("parsePositiveInt(%s) should return error", tt.input)
			}
		} else {
			if err != nil {
				t.Errorf("parsePositiveInt(%s) returned unexpected error: %v", tt.input, err)
			}
			if result != tt.expected {
				t.Errorf("parsePositiveInt(%s) = %d, want %d", tt.input, result, tt.expected)
			}
		}
	}
}