package engine

import (
	"testing"
	"time"
)

func TestNewMappingTable(t *testing.T) {
	mt := NewMappingTable()
	if mt == nil {
		t.Fatal("NewMappingTable returned nil")
	}
	if mt.Size() == 0 {
		t.Error("expected default mappings to be initialized")
	}
}

func TestInitDefaultMappings(t *testing.T) {
	mt := NewMappingTable()

	// Check that volume mappings exist
	volumeMappings := mt.GetMappingsByCategory("volume")
	if len(volumeMappings) == 0 {
		t.Error("expected volume mappings to be present")
	}

	// Check specific mapping
	hisSpec, conf := mt.FindHISSpec("5ml")
	if hisSpec != "5ml" {
		t.Errorf("expected 5ml mapping, got %s", hisSpec)
	}
	if conf != 1.0 {
		t.Errorf("expected confidence 1.0, got %f", conf)
	}
}

func TestFindHISSpec(t *testing.T) {
	mt := NewMappingTable()

	tests := []struct {
		spdSpec   string
		wantHis   string
		wantConf  float64
	}{
		{"5ml", "5ml", 1.0},
		{"10ml", "10ml", 1.0},
		{"20ml", "20ml", 1.0},
		{"unknown", "", 0.0},
		{"", "", 0.0},
	}

	for _, tt := range tests {
		hisSpec, conf := mt.FindHISSpec(tt.spdSpec)
		if hisSpec != tt.wantHis {
			t.Errorf("FindHISSpec(%q) = %q, want %q", tt.spdSpec, hisSpec, tt.wantHis)
		}
		if conf != tt.wantConf {
			t.Errorf("FindHISSpec(%q) confidence = %f, want %f", tt.spdSpec, conf, tt.wantConf)
		}
	}
}

func TestFindSPDspec(t *testing.T) {
	mt := NewMappingTable()

	spdSpec, conf := mt.FindSPDspec("5ml")
	if spdSpec != "5ml" {
		t.Errorf("expected 5ml, got %s", spdSpec)
	}
	if conf != 1.0 {
		t.Errorf("expected confidence 1.0, got %f", conf)
	}

	// Non-existent
	spdSpec, conf = mt.FindSPDspec("unknown")
	if spdSpec != "" {
		t.Errorf("expected empty for unknown, got %s", spdSpec)
	}
}

func TestFindBestMatch(t *testing.T) {
	mt := NewMappingTable()

	// Exact match
	hisSpec, score := mt.FindBestMatch("5ml")
	if hisSpec != "5ml" {
		t.Errorf("expected 5ml, got %s", hisSpec)
	}
	if score < 0.99 {
		t.Errorf("expected high score for exact match, got %f", score)
	}

	// Variation (5mL vs 5ml)
	hisSpec, score = mt.FindBestMatch("5mL")
	if hisSpec != "5ml" {
		t.Errorf("expected 5ml for 5mL variation, got %s", hisSpec)
	}

	// Unknown should return empty with 0 score if below threshold
	hisSpec, score = mt.FindBestMatch("xyz123456789")
	if hisSpec != "" {
		t.Errorf("expected empty for unknown, got %s", hisSpec)
	}
}

func TestAddMapping(t *testing.T) {
	mt := NewMappingTable()
	initialSize := mt.Size()

	mt.AddMapping("100ml", "100ml", "volume", 1.0)

	if mt.Size() != initialSize+1 {
		t.Errorf("expected size %d, got %d", initialSize+1, mt.Size())
	}

	hisSpec, conf := mt.FindHISSpec("100ml")
	if hisSpec != "100ml" {
		t.Errorf("expected 100ml, got %s", hisSpec)
	}
	if conf != 1.0 {
		t.Errorf("expected confidence 1.0, got %f", conf)
	}
}

func TestGetMappingsByCategory(t *testing.T) {
	mt := NewMappingTable()

	volumeMappings := mt.GetMappingsByCategory("volume")
	if len(volumeMappings) == 0 {
		t.Error("expected volume mappings")
	}

	// All should have category
	for _, m := range volumeMappings {
		if m.Category != "volume" {
			t.Errorf("expected category 'volume', got %s", m.Category)
		}
	}

	// Non-existent category
	emptyMappings := mt.GetMappingsByCategory("nonexistent")
	if len(emptyMappings) != 0 {
		t.Error("expected empty for non-existent category")
	}
}

func TestGetAllCategories(t *testing.T) {
	mt := NewMappingTable()

	categories := mt.GetAllCategories()
	if len(categories) == 0 {
		t.Error("expected at least one category")
	}

	// Check for common categories
	catSet := make(map[string]bool)
	for _, c := range categories {
		catSet[c] = true
	}

	if !catSet["volume"] {
		t.Error("expected 'volume' category")
	}
	if !catSet["size"] {
		t.Error("expected 'size' category")
	}
}

func TestInferFromSpec(t *testing.T) {
	mt := NewMappingTable()

	candidates := []RecordWithDate{
		{LotNumber: "LOT001", ItemName: "注射器", Spec: "5ml", Quantity: 80, Date: time.Date(2024, 1, 15, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT002", ItemName: "注射器", Spec: "10ml", Quantity: 80, Date: time.Date(2024, 1, 16, 0, 0, 0, 0, time.UTC)},
		{LotNumber: "LOT003", ItemName: "注射器", Spec: "20ml", Quantity: 80, Date: time.Date(2024, 1, 17, 0, 0, 0, 0, time.UTC)},
	}

	// Test with exact match
	lot, _, ok := mt.InferFromSpec("5ml", candidates, "2024-01-15")
	if !ok {
		t.Error("expected inference to succeed for 5ml")
	}
	if lot != "LOT001" {
		t.Errorf("expected LOT001, got %s", lot)
	}

	// Test with variation
	lot, _, ok = mt.InferFromSpec("5mL", candidates, "2024-01-15")
	if !ok {
		t.Error("expected inference to succeed for 5mL variation")
	}

	// Test with no match ("XYZ123" has no mapping and won't fuzzy match candidates well)
	_, _, ok = mt.InferFromSpec("XYZ123", candidates, "2024-01-15")
	if ok {
		t.Error("expected inference to fail for non-existent spec with no candidate match")
	}
}

func TestSize(t *testing.T) {
	mt := NewMappingTable()
	size := mt.Size()
	if size == 0 {
		t.Error("expected non-zero size for default mappings")
	}

	mt.Clear()
	if mt.Size() != 0 {
		t.Error("expected zero size after Clear")
	}
}

func TestClear(t *testing.T) {
	mt := NewMappingTable()
	mt.Clear()

	if mt.Size() != 0 {
		t.Error("expected size 0 after Clear")
	}

	hisSpec, conf := mt.FindHISSpec("5ml")
	if hisSpec != "" {
		t.Error("expected empty after Clear")
	}
	if conf != 0.0 {
		t.Error("expected zero confidence after Clear")
	}
}

func TestBidirectionalMapping(t *testing.T) {
	mt := NewMappingTable()

	// Add a asymmetric mapping
	mt.AddMapping("5mL", "5ml", "volume", 0.95)

	// SPD -> HIS
	hisSpec, _ := mt.FindHISSpec("5mL")
	if hisSpec != "5ml" {
		t.Errorf("expected 5ml, got %s", hisSpec)
	}
}

func TestSaveAndLoadJSON(t *testing.T) {
	mt := NewMappingTable()
	mt.AddMapping("100ml", "100ml", "volume", 1.0)

	// Save to temp file
	path := "test_mapping.json"
	err := mt.SaveToJSON(path)
	if err != nil {
		t.Fatalf("SaveToJSON failed: %v", err)
	}

	// Load into new table
	mt2 := NewMappingTable()
	err = mt2.LoadFromJSON(path)
	if err != nil {
		t.Fatalf("LoadFromJSON failed: %v", err)
	}

	// Verify the mapping was loaded
	hisSpec, conf := mt2.FindHISSpec("100ml")
	if hisSpec != "100ml" {
		t.Errorf("expected 100ml in loaded table, got %s", hisSpec)
	}
	if conf != 1.0 {
		t.Errorf("expected confidence 1.0, got %f", conf)
	}
}

func TestInferFromSpecWithEmptyCandidates(t *testing.T) {
	mt := NewMappingTable()

	var emptyCandidates []RecordWithDate
	lot, score, ok := mt.InferFromSpec("5ml", emptyCandidates, "2024-01-15")

	if ok {
		t.Error("expected inference to fail with empty candidates")
	}
	if lot != "" {
		t.Errorf("expected empty lot, got %s", lot)
	}
	if score != 0.0 {
		t.Errorf("expected zero score, got %f", score)
	}
}