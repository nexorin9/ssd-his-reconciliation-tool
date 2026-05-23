package api

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"time"
)

// HealthResponse represents the health check response
type HealthResponse struct {
	Status    string    `json:"status"`
	Timestamp time.Time `json:"timestamp"`
}

// ReconcileRequest represents the reconciliation request payload
type ReconcileRequest struct {
	SPDCSV string `json:"spd_csv"`
	HISCSV string `json:"his_csv"`
}

// ReconcileResponse represents the reconciliation response
type ReconcileResponse struct {
	Success     bool     `json:"success"`
	Message     string   `json:"message"`
	MatchRate   float64  `json:"match_rate"`
	TotalSPD    int      `json:"total_spd"`
	TotalHIS    int      `json:"total_his"`
	Matches     int      `json:"matches"`
	Anomalies   int      `json:"anomalies"`
	RunID       string   `json:"run_id"`
	Timestamp  time.Time `json:"timestamp"`
}

// DashboardResponse represents the dashboard query response
type DashboardResponse struct {
	MatchRate    float64            `json:"match_rate"`
	TotalSPD     int                `json:"total_spd"`
	TotalHIS     int                `json:"total_his"`
	Matches      int                `json:"matches"`
	Anomalies    int                `json:"anomalies"`
	AnomalyDist  map[string]int     `json:"anomaly_distribution"`
	RecentRunID  string             `json:"recent_run_id"`
	Timestamp    time.Time          `json:"timestamp"`
}

// LedgerQuery represents query parameters for ledger export
type LedgerQuery struct {
	StartDate string `json:"start_date"`
	EndDate   string `json:"end_date"`
	Dept      string `json:"dept"`
	AnomalyType string `json:"anomaly_type"`
}

// HistoryQuery represents query parameters for history ledger
type HistoryQuery struct {
	StartDate string `json:"start_date"`
	EndDate   string `json:"end_date"`
	Dept      string `json:"dept"`
	Page      int    `json:"page"`
	PageSize  int    `json:"page_size"`
}

// HistoryRecord represents a single historical ledger record
type HistoryRecord struct {
	AnomalyID   string `json:"anomaly_id"`
	LotNumber   string `json:"lot_number"`
	ItemName    string `json:"item_name"`
	DiffType    string `json:"diff_type"`
	SpdQty      int    `json:"spd_qty"`
	HisQty      int    `json:"his_qty"`
	SpcInDate   string `json:"spc_in_date"`
	HisChargeDate string `json:"his_charge_date"`
	Dept        string `json:"dept"`
	RunID       string `json:"run_id"`
	CreatedAt   string `json:"created_at"`
}

// HistoryResponse represents the history ledger query response
type HistoryResponse struct {
	Success    bool            `json:"success"`
	Message    string          `json:"message"`
	Records    []HistoryRecord `json:"records"`
	TotalCount int             `json:"total_count"`
	Page       int             `json:"page"`
	PageSize   int             `json:"page_size"`
	Timestamp  time.Time       `json:"timestamp"`
}

// LedgerExportResponse represents the ledger export response
type LedgerExportResponse struct {
	Success    bool     `json:"success"`
	Message    string   `json:"message"`
	FilePath   string   `json:"file_path,omitempty"`
	RecordCount int     `json:"record_count"`
	Timestamp  time.Time `json:"timestamp"`
}

// Server represents the Go API server
type Server struct {
	httpServer *http.Server
}

// NewServer creates a new API server
func NewServer(port string) *Server {
	mux := http.NewServeMux()

	server := &Server{
		httpServer: &http.Server{
			Addr:         port,
			Handler:      loggingMiddleware(mux),
			ReadTimeout:  30 * time.Second,
			WriteTimeout: 30 * time.Second,
		},
	}

	// Register routes
	mux.HandleFunc("/health", server.handleHealth)
	mux.HandleFunc("/reconcile", server.handleReconcile)
	mux.HandleFunc("/dashboard", server.handleDashboard)
	mux.HandleFunc("/ledger", server.handleLedger)
	mux.HandleFunc("/ledger/history", server.handleLedgerHistory)

	return server
}

// loggingMiddleware wraps handlers with logging
func loggingMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		log.Printf("[%s] %s %s", r.Method, r.URL.Path, r.RemoteAddr)
		next.ServeHTTP(w, r)
		log.Printf("Request completed in %v", time.Since(start))
	})
}

// handleHealth handles GET /health
func (s *Server) handleHealth(w http.ResponseWriter, r *http.Request) {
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
}

// handleReconcile handles POST /reconcile
func (s *Server) handleReconcile(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req ReconcileRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "Invalid JSON payload", http.StatusBadRequest)
		return
	}

	// Placeholder response - actual implementation would call the matching engine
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
}

// handleDashboard handles GET /dashboard
func (s *Server) handleDashboard(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	// Placeholder response - actual implementation would query the ledger database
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
			"TIME_GAP":          0,
		},
		RecentRunID: "<EXAMPLE_RUN_ID>",
		Timestamp:   time.Now(),
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// handleLedger handles GET /ledger
func (s *Server) handleLedger(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	// Parse query parameters
	startDate := r.URL.Query().Get("start_date")
	endDate := r.URL.Query().Get("end_date")
	dept := r.URL.Query().Get("dept")
	anomalyType := r.URL.Query().Get("anomaly_type")

	// Validate date formats if provided
	if startDate != "" && !isValidDateFormat(startDate) {
		http.Error(w, "Invalid start_date format (use YYYY-MM-DD)", http.StatusBadRequest)
		return
	}
	if endDate != "" && !isValidDateFormat(endDate) {
		http.Error(w, "Invalid end_date format (use YYYY-MM-DD)", http.StatusBadRequest)
		return
	}

	// Placeholder response - actual implementation would query the ledger database
	response := LedgerExportResponse{
		Success:     true,
		Message:    "Ledger export ready",
		FilePath:   "data/ledger_export.csv",
		RecordCount: 12,
		Timestamp:  time.Now(),
	}

	// Log the query parameters for debugging
	log.Printf("Ledger query: start_date=%s, end_date=%s, dept=%s, anomaly_type=%s",
		startDate, endDate, dept, anomalyType)

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// isValidDateFormat validates YYYY-MM-DD date format
func isValidDateFormat(date string) bool {
	_, err := time.Parse("2006-01-02", date)
	return err == nil
}

// handleLedgerHistory handles GET /ledger/history
func (s *Server) handleLedgerHistory(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	// Parse query parameters
	startDate := r.URL.Query().Get("start_date")
	endDate := r.URL.Query().Get("end_date")
	dept := r.URL.Query().Get("dept")
	pageStr := r.URL.Query().Get("page")
	pageSizeStr := r.URL.Query().Get("page_size")

	// Validate date formats if provided
	if startDate != "" && !isValidDateFormat(startDate) {
		http.Error(w, "Invalid start_date format (use YYYY-MM-DD)", http.StatusBadRequest)
		return
	}
	if endDate != "" && !isValidDateFormat(endDate) {
		http.Error(w, "Invalid end_date format (use YYYY-MM-DD)", http.StatusBadRequest)
		return
	}

	// Parse pagination parameters with defaults
	page := 1
	pageSize := 20
	if pageStr != "" {
		if p, err := parsePositiveInt(pageStr); err == nil && p > 0 {
			page = p
		}
	}
	if pageSizeStr != "" {
		if ps, err := parsePositiveInt(pageSizeStr); err == nil && ps > 0 && ps <= 100 {
			pageSize = ps
		}
	}

	// Log the query parameters for debugging
	log.Printf("Ledger history query: start_date=%s, end_date=%s, dept=%s, page=%d, page_size=%d",
		startDate, endDate, dept, page, pageSize)

	// Placeholder response - actual implementation would query the ledger database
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
		{
			AnomalyID:     "<EXAMPLE_ANOMALY_ID_002>",
			LotNumber:     "<EXAMPLE_LOT_002>",
			ItemName:      "某耗材",
			DiffType:      "QUANTITY_MISMATCH",
			SpdQty:        50,
			HisQty:        45,
			SpcInDate:     "2024-01-10",
			HisChargeDate: "2024-01-10",
			Dept:          "外科",
			RunID:         "<EXAMPLE_RUN_ID>",
			CreatedAt:     "2024-01-15T10:30:00Z",
		},
	}

	response := HistoryResponse{
		Success:    true,
		Message:    "History ledger query successful",
		Records:    records,
		TotalCount: len(records),
		Page:       page,
		PageSize:   pageSize,
		Timestamp:  time.Now(),
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// parsePositiveInt parses a string to a positive integer
func parsePositiveInt(s string) (int, error) {
	var n int
	_, err := fmt.Sscanf(s, "%d", &n)
	if err != nil || n <= 0 {
		return 0, fmt.Errorf("invalid positive int: %s", s)
	}
	return n, nil
}

// Start starts the API server
func (s *Server) Start() error {
	log.Printf("Starting API server on %s", s.httpServer.Addr)
	return s.httpServer.ListenAndServe()
}

// Stop stops the API server
func (s *Server) Stop() error {
	log.Println("Stopping API server")
	return s.httpServer.Close()
}