package engine

import (
	"encoding/json"
	"os"
	"strings"
)

// SpecMappingEntry represents a single mapping between SPD and HIS specifications
type SpecMappingEntry struct {
	SPDspec   string   // SPD specification pattern
	HISspec   string   // HIS specification pattern
	Category  string   // mapping category (e.g., "volume", "size", "material")
	Confidence float64  // mapping confidence (0.0-1.0)
}

// MappingTable provides specification mapping between SPD and HIS systems
type MappingTable struct {
	entries    []SpecMappingEntry
	matcher    *LotMatcher
}

// NewMappingTable creates a new mapping table with default entries
func NewMappingTable() *MappingTable {
	mt := &MappingTable{
		entries: make([]SpecMappingEntry, 0),
		matcher: NewLotMatcher(),
	}
	mt.initDefaultMappings()
	return mt
}

// initDefaultMappings populates common SPD-HIS specification mappings
func (mt *MappingTable) initDefaultMappings() {
	defaultMappings := []SpecMappingEntry{
		// Volume mappings
		{SPDspec: "5ml", HISspec: "5ml", Category: "volume", Confidence: 1.0},
		{SPDspec: "10ml", HISspec: "10ml", Category: "volume", Confidence: 1.0},
		{SPDspec: "20ml", HISspec: "20ml", Category: "volume", Confidence: 1.0},
		{SPDspec: "50ml", HISspec: "50ml", Category: "volume", Confidence: 1.0},
		{SPDspec: "1ml", HISspec: "1ml", Category: "volume", Confidence: 1.0},
		{SPDspec: "2ml", HISspec: "2ml", Category: "volume", Confidence: 1.0},

		// Size mappings
		{SPDspec: "0.5mm", HISspec: "0.5mm", Category: "size", Confidence: 1.0},
		{SPDspec: "0.6mm", HISspec: "0.6mm", Category: "size", Confidence: 1.0},
		{SPDspec: "0.7mm", HISspec: "0.7mm", Category: "size", Confidence: 1.0},
		{SPDspec: "0.8mm", HISspec: "0.8mm", Category: "size", Confidence: 1.0},
		{SPDspec: "1.0mm", HISspec: "1.0mm", Category: "size", Confidence: 1.0},

		// Material mappings
		{SPDspec: "不锈钢", HISspec: "不锈钢", Category: "material", Confidence: 1.0},
		{SPDspec: "塑料", HISspec: "塑料", Category: "material", Confidence: 1.0},
		{SPDspec: "硅胶", HISspec: "硅胶", Category: "material", Confidence: 1.0},

		// Common variations
		{SPDspec: "5mL", HISspec: "5ml", Category: "volume", Confidence: 0.95},
		{SPDspec: "10mL", HISspec: "10ml", Category: "volume", Confidence: 0.95},
		{SPDspec: "0.6毫米", HISspec: "0.6mm", Category: "size", Confidence: 0.95},
		{SPDspec: "5 毫升", HISspec: "5ml", Category: "volume", Confidence: 0.9},
	}

	mt.entries = append(mt.entries, defaultMappings...)
}

// LoadFromJSON loads mapping entries from a JSON file
func (mt *MappingTable) LoadFromJSON(path string) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return err
	}

	var entries []SpecMappingEntry
	if err := json.Unmarshal(data, &entries); err != nil {
		return err
	}

	mt.entries = append(mt.entries, entries...)
	return nil
}

// SaveToJSON saves mapping entries to a JSON file
func (mt *MappingTable) SaveToJSON(path string) error {
	data, err := json.MarshalIndent(mt.entries, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, data, 0644)
}

// AddMapping adds a new mapping entry
func (mt *MappingTable) AddMapping(spdSpec, hisSpec, category string, confidence float64) {
	entry := SpecMappingEntry{
		SPDspec:    spdSpec,
		HISspec:    hisSpec,
		Category:   category,
		Confidence: confidence,
	}
	mt.entries = append(mt.entries, entry)
}

// FindHISSpec finds the HIS specification matching the given SPD specification
func (mt *MappingTable) FindHISSpec(spdSpec string) (string, float64) {
	spdSpec = strings.TrimSpace(spdSpec)

	for _, entry := range mt.entries {
		if strings.TrimSpace(entry.SPDspec) == spdSpec {
			return entry.HISspec, entry.Confidence
		}
	}
	return "", 0.0
}

// FindSPDspec finds the SPD specification matching the given HIS specification (reverse lookup)
func (mt *MappingTable) FindSPDspec(hisSpec string) (string, float64) {
	hisSpec = strings.TrimSpace(hisSpec)

	for _, entry := range mt.entries {
		if strings.TrimSpace(entry.HISspec) == hisSpec {
			return entry.SPDspec, entry.Confidence
		}
	}
	return "", 0.0
}

// FindBestMatch uses fuzzy matching to find the best HIS specification match
func (mt *MappingTable) FindBestMatch(targetSpec string) (string, float64) {
	targetSpec = strings.TrimSpace(targetSpec)

	bestHisSpec := ""
	bestScore := 0.0

	for _, entry := range mt.entries {
		// Try matching against both SPDspec and HISspec for bidirectional inference
		score := mt.matcher.SpecSimilarity(targetSpec, entry.SPDspec)
		if score > bestScore {
			bestScore = score
			bestHisSpec = entry.HISspec
		}

		// Also check reverse mapping
		revScore := mt.matcher.SpecSimilarity(targetSpec, entry.HISspec)
		if revScore > bestScore {
			bestScore = revScore
			bestHisSpec = entry.HISspec
		}
	}

	// Only return if score exceeds threshold
	if bestScore >= mt.matcher.GetThreshold().SpecSimilarity {
		return bestHisSpec, bestScore
	}

	return "", 0.0
}

// InferFromSpec performs inference when lot number is missing
// Uses specification similarity + time window to find best candidate
func (mt *MappingTable) InferFromSpec(spdSpec string, candidates []RecordWithDate, spdDate string) (string, float64, bool) {
	// First try exact mapping table match
	if mappedHisSpec, conf := mt.FindHISSpec(spdSpec); conf > 0 {
		// Filter candidates by mapped HIS spec match
		for _, cand := range candidates {
			if mt.matcher.SpecSimilarity(mappedHisSpec, cand.Spec) >= mt.matcher.GetThreshold().SpecSimilarity {
				return cand.LotNumber, conf, true
			}
		}
	}

	// Fall back to fuzzy matching
	bestSpec, bestScore := mt.FindBestMatch(spdSpec)
	if bestScore > 0 {
		// Find the candidate with matching spec
		for _, cand := range candidates {
			if mt.matcher.SpecSimilarity(bestSpec, cand.Spec) >= mt.matcher.GetThreshold().SpecSimilarity {
				return cand.LotNumber, bestScore, true
			}
		}
	}

	return "", 0.0, false
}

// GetMappingsByCategory returns all mappings in a specific category
func (mt *MappingTable) GetMappingsByCategory(category string) []SpecMappingEntry {
	var result []SpecMappingEntry
	for _, entry := range mt.entries {
		if entry.Category == category {
			result = append(result, entry)
		}
	}
	return result
}

// GetAllCategories returns all unique categories in the mapping table
func (mt *MappingTable) GetAllCategories() []string {
	categorySet := make(map[string]bool)
	for _, entry := range mt.entries {
		categorySet[entry.Category] = true
	}

	categories := make([]string, 0, len(categorySet))
	for cat := range categorySet {
		categories = append(categories, cat)
	}
	return categories
}

// Size returns the number of mapping entries
func (mt *MappingTable) Size() int {
	return len(mt.entries)
}

// Clear removes all mapping entries
func (mt *MappingTable) Clear() {
	mt.entries = make([]SpecMappingEntry, 0)
}