package engine

import (
	"math"
	"testing"
	"time"
)

func TestNewLotMatcher(t *testing.T) {
	m := NewLotMatcher()
	if m == nil {
		t.Fatal("NewLotMatcher returned nil")
	}
	threshold := m.GetThreshold()
	if threshold.SpecSimilarity != 0.7 {
		t.Errorf("expected SpecSimilarity 0.7, got %v", threshold.SpecSimilarity)
	}
}

func TestLevenshteinDistance(t *testing.T) {
	tests := []struct {
		s1, s2 string
		want   int
	}{
		{"", "", 0},
		{"abc", "", 3},
		{"", "abc", 3},
		{"abc", "abc", 0},
		{"abc", "abd", 1},
		{"kitten", "sitting", 3},
	}

	for _, tt := range tests {
		got := LevenshteinDistance(tt.s1, tt.s2)
		if got != tt.want {
			t.Errorf("LevenshteinDistance(%q, %q) = %d, want %d", tt.s1, tt.s2, got, tt.want)
		}
	}
}

func TestSimilarityScore(t *testing.T) {
	tests := []struct {
		s1, s2  string
		minScore float64
		maxScore float64
	}{
		{"", "", 0.99, 1.01},
		{"abc", "", 0.0, 0.01},
		{"abc", "abc", 0.99, 1.01},
		{"abc", "abd", 0.6, 0.8},
	}

	for _, tt := range tests {
		got := SimilarityScore(tt.s1, tt.s2)
		if got < tt.minScore || got > tt.maxScore {
			t.Errorf("SimilarityScore(%q, %q) = %f, want between %f and %f", tt.s1, tt.s2, got, tt.minScore, tt.maxScore)
		}
	}
}

func TestSpecSimilarity(t *testing.T) {
	m := NewLotMatcher()

	tests := []struct {
		spd, his string
		minScore float64
	}{
		{"5ml", "5ml", 0.99},
		{"5ml", "10ml", 0.4},
		{"0.6mm", "0.6mm", 0.99},
	}

	for _, tt := range tests {
		got := m.SpecSimilarity(tt.spd, tt.his)
		if got < tt.minScore {
			t.Errorf("SpecSimilarity(%q, %q) = %f, want >= %f", tt.spd, tt.his, got, tt.minScore)
		}
	}
}

func TestIsSpecMatch(t *testing.T) {
	m := NewLotMatcher()

	if !m.IsSpecMatch("5ml", "5ml") {
		t.Error("expected exact match to return true")
	}

	if m.IsSpecMatch("5ml", "10ml") {
		t.Error("expected non-match to return false")
	}
}

func TestMatchByLotNumber(t *testing.T) {
	m := NewLotMatcher()

	if !m.MatchByLotNumber("LOT001", "LOT001") {
		t.Error("expected exact lot match")
	}

	if m.MatchByLotNumber("LOT001", "LOT002") {
		t.Error("expected different lots to not match")
	}

	if m.MatchByLotNumber("", "LOT001") {
		t.Error("expected empty lot to not match")
	}
}

func TestFindBestSpecMatchString(t *testing.T) {
	m := NewLotMatcher()
	candidates := []string{"5ml", "10ml", "20ml"}

	best, score := m.FindBestSpecMatchString("5ml", candidates)
	if best != "5ml" {
		t.Errorf("expected 5ml, got %s", best)
	}
	if score < 0.99 {
		t.Errorf("expected high score for exact match, got %f", score)
	}

	best2, score2 := m.FindBestSpecMatchString("15ml", candidates)
	if score2 < 0.3 {
		t.Errorf("expected reasonable score for close match, got %f", score2)
	}
	_ = best2 // suppress unused warning
}

func TestThresholdConfiguration(t *testing.T) {
	m := NewLotMatcher()

	// Change threshold
	m.SetThreshold(MatchThreshold{
		SpecSimilarity: 0.9,
		ItemSimilarity: 0.8,
		TimeWindowDays: 14,
	})

	threshold := m.GetThreshold()
	if threshold.SpecSimilarity != 0.9 {
		t.Errorf("expected SpecSimilarity 0.9, got %v", threshold.SpecSimilarity)
	}
	if threshold.TimeWindowDays != 14 {
		t.Errorf("expected TimeWindowDays 14, got %v", threshold.TimeWindowDays)
	}
}

func TestPinyinSimilarity(t *testing.T) {
	score := PinyinSimilarity("shi", "si")
	if score < 0.5 {
		t.Errorf("expected similarity > 0.5 for similar pinyin, got %f", score)
	}
}

func TestFloatComparison(t *testing.T) {
	// Helper to compare floats with tolerance
	approxEq := func(a, b, tol float64) bool {
		return math.Abs(a-b) <= tol
	}

	if !approxEq(SimilarityScore("abc", "abc"), 1.0, 0.01) {
		t.Error("expected similarity 1.0 for identical strings")
	}
}

func TestTimeWindowMatch(t *testing.T) {
	m := NewLotMatcher()

	tests := []struct {
		name     string
		spdDate  time.Time
		hisDate  time.Time
		expected bool
	}{
		{"exact same day", time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC), time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC), true},
		{"within window - 3 days", time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC), time.Date(2024, 1, 18, 0, 0, 0, 0, time.UTC), true},
		{"at window boundary - 7 days", time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC), time.Date(2024, 1, 22, 0, 0, 0, 0, time.UTC), true},
		{"outside window - 8 days", time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC), time.Date(2024, 1, 23, 0, 0, 0, 0, time.UTC), false},
		{"HIS before SPD - invalid", time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC), time.Date(2024, 1, 10, 0, 0, 0, 0, time.UTC), false},
		{"1 day difference", time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC), time.Date(2024, 1, 16, 0, 0, 0, 0, time.UTC), true},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			result := m.TimeWindowMatch(tt.spdDate, tt.hisDate)
			if result != tt.expected {
				t.Errorf("TimeWindowMatch() = %v, want %v", result, tt.expected)
			}
		})
	}
}

func TestFindCandidatesInTimeWindow(t *testing.T) {
	m := NewLotMatcher()

	spdRecord := RecordWithDate{
		LotNumber: "LOT001",
		ItemName:  "注射器",
		Spec:      "5ml",
		Quantity:  100,
		Date:      time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC),
	}

	hisRecords := []RecordWithDate{
		{LotNumber: "LOT001", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 14, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT002", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 16, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT003", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 18, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT004", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 22, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT005", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 23, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT006", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 25, 0, 0, 0, 0, time.UTC)},
	}

	candidates := m.FindCandidatesInTimeWindow(spdRecord, hisRecords)

	if len(candidates) != 3 {
		t.Errorf("expected 3 candidates, got %d", len(candidates))
	}

	expectedLots := []string{"LOT002", "LOT003", "LOT004"}
	for i, cand := range candidates {
		if cand.LotNumber != expectedLots[i] {
			t.Errorf("candidate %d: got %s, want %s", i, cand.LotNumber, expectedLots[i])
		}
	}
}

func TestTimeWindowDays(t *testing.T) {
	m := NewLotMatcher()

	if days := m.TimeWindowDays(); days != 7 {
		t.Errorf("default TimeWindowDays() = %d, want 7", days)
	}

	m.SetThreshold(MatchThreshold{
		SpecSimilarity: 0.7,
		ItemSimilarity: 0.6,
		TimeWindowDays: 14,
	})

	if days := m.TimeWindowDays(); days != 14 {
		t.Errorf("custom TimeWindowDays() = %d, want 14", days)
	}
}

func TestBestMatchBySpec(t *testing.T) {
	m := NewLotMatcher()

	candidates := []RecordWithDate{
		{LotNumber: "LOT001", ItemName: "注射器", Spec: "5ml规格", Quantity: 80, Date: time.Date(2024, 1, 16, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT002", ItemName: "注射器", Spec: "5mL", Quantity: 80, Date: time.Date(2024, 1, 17, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT003", ItemName: "注射器", Spec: "10ml", Quantity: 80, Date: time.Date(2024, 1, 18, 0, 0, 0, 0, time.UTC)},
	}

	bestSpec, score := m.BestMatchBySpec("5ml", candidates)

	if bestSpec == "" {
		t.Error("BestMatchBySpec returned empty spec")
	}

	if score < 0.5 {
		t.Errorf("BestMatchBySpec score too low: %f", score)
	}

	if bestSpec == "10ml" {
		t.Error("BestMatchBySpec matched wrong spec (10ml)")
	}
}

func TestMatchResults(t *testing.T) {
	results := NewMatchResults()

	if results.MatchRate(10) != 0.0 {
		t.Error("new MatchResults should have 0 match rate")
	}

	results.AddMatch(MatchResult{SPDLotNumber: "LOT001", HISLotNumber: "LOT001"})
	results.AddMatch(MatchResult{SPDLotNumber: "LOT002", HISLotNumber: "LOT002"})

	if len(results.Matches) != 2 {
		t.Errorf("expected 2 matches, got %d", len(results.Matches))
	}

	results.AddUnmatched(RecordWithDate{LotNumber: "LOT003"})
	results.AddUnmatched(RecordWithDate{LotNumber: "LOT004"})

	if len(results.Unmatched) != 2 {
		t.Errorf("expected 2 unmatched, got %d", len(results.Unmatched))
	}

	rate := results.MatchRate(4)
	if rate != 50.0 {
		t.Errorf("MatchRate(4) = %f, want 50.0", rate)
	}

	rate0 := results.MatchRate(0)
	if rate0 != 0.0 {
		t.Errorf("MatchRate(0) should be 0.0, got %f", rate0)
	}
}

func TestRecordWithDateStruct(t *testing.T) {
	rec := RecordWithDate{
		LotNumber: "TEST001",
		ItemName:  "测试耗材",
		Spec:      "测试规格",
		Quantity:  50,
		Date:      time.Now(),
		Dept:      "测试科室",
		PatientID: "TEST_PATIENT_001",
	}

	if rec.LotNumber != "TEST001" {
		t.Errorf("LotNumber = %s, want TEST001", rec.LotNumber)
	}
	if rec.ItemName != "测试耗材" {
		t.Errorf("ItemName = %s, want 测试耗材", rec.ItemName)
	}
	if rec.Quantity != 50 {
		t.Errorf("Quantity = %d, want 50", rec.Quantity)
	}
	if rec.Dept != "测试科室" {
		t.Errorf("Dept = %s, want 测试科室", rec.Dept)
	}
	if rec.PatientID != "TEST_PATIENT_001" {
		t.Errorf("PatientID = %s, want TEST_PATIENT_001", rec.PatientID)
	}
}

func TestIsLotMissing(t *testing.T) {
	m := NewLotMatcher()

	tests := []struct {
		lotNumber string
		expected  bool
	}{
		{"", true},
		{"   ", true},
		{"<EXAMPLE_LOT>", true},
		{"N/A", true},
		{"NA", true},
		{"none", true},
		{"NONE", true},
		{"LOT001", false},
		{"LOT-2024-001", false},
		{"某批次", false},
	}

	for _, tt := range tests {
		got := m.IsLotMissing(tt.lotNumber)
		if got != tt.expected {
			t.Errorf("IsLotMissing(%q) = %v, want %v", tt.lotNumber, got, tt.expected)
		}
	}
}

func TestDetectLotMissing(t *testing.T) {
	m := NewLotMatcher()

	// Test empty lot
	result := m.DetectLotMissing("")
	if !result.IsMissing {
		t.Error("expected IsMissing=true for empty lot")
	}
	if result.Reason != "lot_number_empty" {
		t.Errorf("expected reason 'lot_number_empty', got %s", result.Reason)
	}
	if !result.Recoverable {
		t.Error("expected Recoverable=true for empty lot")
	}

	// Test placeholder lot
	result = m.DetectLotMissing("<EXAMPLE_LOT>")
	if !result.IsMissing {
		t.Error("expected IsMissing=true for placeholder lot")
	}
	if result.Reason != "lot_number_placeholder" {
		t.Errorf("expected reason 'lot_number_placeholder', got %s", result.Reason)
	}

	// Test valid lot
	result = m.DetectLotMissing("LOT001")
	if result.IsMissing {
		t.Error("expected IsMissing=false for valid lot")
	}
	if result.Reason != "" {
		t.Errorf("expected empty reason for valid lot, got %s", result.Reason)
	}
}

func TestFilterMissingLots(t *testing.T) {
	m := NewLotMatcher()

	records := []RecordWithDate{
		{LotNumber: "LOT001", ItemName: "耗材1", Spec: "5ml"},
		{LotNumber: "", ItemName: "耗材2", Spec: "10ml"},
		{LotNumber: "LOT003", ItemName: "耗材3", Spec: "20ml"},
		{LotNumber: "<EXAMPLE_LOT>", ItemName: "耗材4", Spec: "50ml"},
	}

	missing := m.FilterMissingLots(records)
	if len(missing) != 2 {
		t.Errorf("expected 2 missing lots, got %d", len(missing))
	}

	valid := m.FilterValidLots(records)
	if len(valid) != 2 {
		t.Errorf("expected 2 valid lots, got %d", len(valid))
	}
}

func TestMarkAsMissing(t *testing.T) {
	rec := RecordWithDate{
		LotNumber: "LOT001",
		ItemName:  "注射器",
		Spec:      "5ml",
		Quantity:  100,
		Date:      time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC),
		Dept:      "内科",
		PatientID: "P001",
	}

	marked := rec.MarkAsMissing()

	if marked.LotNumber != "" {
		t.Errorf("expected empty LotNumber, got %s", marked.LotNumber)
	}
	if marked.ItemName != rec.ItemName {
		t.Errorf("expected ItemName %s, got %s", rec.ItemName, marked.ItemName)
	}
	if marked.Spec != rec.Spec {
		t.Errorf("expected Spec %s, got %s", rec.Spec, marked.Spec)
	}
	if marked.Quantity != rec.Quantity {
		t.Errorf("expected Quantity %d, got %d", rec.Quantity, marked.Quantity)
	}
}

func TestInferFromSpecAndTime(t *testing.T) {
	m := NewLotMatcher()

	spdRecord := RecordWithDate{
		LotNumber: "", // Missing lot
		ItemName:  "注射器",
		Spec:      "5ml",
		Quantity:  100,
		Date:      time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC),
	}

	hisRecords := []RecordWithDate{
		{LotNumber: "LOT001", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 16, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT002", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 17, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT003", ItemName: "注射器", Spec: "10ml", Quantity: 80, Date: time.Date(2024, 1, 18, 0, 0, 0, 0, time.UTC)},
	}

	result := m.InferFromSpecAndTime(spdRecord, hisRecords)

	if !result.Inferred {
		t.Error("expected inference to succeed")
	}
	if result.InferredLot != "LOT001" {
		t.Errorf("expected LOT001 (closest date), got %s", result.InferredLot)
	}
	if result.Method != "spec_plus_time" {
		t.Errorf("expected method 'spec_plus_time', got %s", result.Method)
	}
	if result.Confidence <= 0 {
		t.Error("expected positive confidence")
	}
}

func TestInferFromSpecAndTimeNoCandidates(t *testing.T) {
	m := NewLotMatcher()

	spdRecord := RecordWithDate{
		LotNumber: "", // Missing lot
		ItemName:  "注射器",
		Spec:      "5ml",
		Quantity:  100,
		Date:      time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC),
	}

	// No candidates in time window
	hisRecords := []RecordWithDate{
		{LotNumber: "LOT001", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 25, 0, 0, 0, 0, time.UTC)},
	}

	result := m.InferFromSpecAndTime(spdRecord, hisRecords)

	if result.Inferred {
		t.Error("expected inference to fail with no candidates in window")
	}
}

func TestInferBatch(t *testing.T) {
	m := NewLotMatcher()

	spdRecords := []RecordWithDate{
		{LotNumber: "", ItemName: "注射器1", Spec: "5ml", Quantity: 100, Date: time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT001", ItemName: "注射器2", Spec: "5ml", Quantity: 100, Date: time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC)}, // Valid lot
		{LotNumber: "", ItemName: "注射器3", Spec: "10ml", Quantity: 100, Date: time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC)},
	}

	hisRecords := []RecordWithDate{
		{LotNumber: "LOT_A", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 16, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT_B", ItemName: "注射器", Spec: "10ml", Quantity: 80, Date: time.Date(2024, 1, 17, 0, 0, 0, 0, time.UTC)},
	}

	results := m.InferBatch(spdRecords, hisRecords)

	// Should have 2 results (only records with missing lots)
	if len(results) != 2 {
		t.Errorf("expected 2 inference results, got %d", len(results))
	}

	// Check that only inferred=true results are returned
	for _, r := range results {
		if r.SourceRecord.LotNumber != "" {
			t.Error("batch should only process records with missing lots")
		}
	}
}