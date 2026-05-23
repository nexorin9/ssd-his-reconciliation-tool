package engine

import (
	"strings"
	"time"
)

// MatchThreshold holds matching thresholds
type MatchThreshold struct {
	SpecSimilarity float64 // Minimum specification similarity (0.0-1.0)
	ItemSimilarity float64 // Minimum item name similarity (0.0-1.0)
	TimeWindowDays int     // Days window for time-based matching
}

// LotMatcher performs lot number fuzzy matching between SPD and HIS records
type LotMatcher struct {
	threshold MatchThreshold
}

// MatchResult represents a matching result
type MatchResult struct {
	 SPDLotNumber string
	 HISLotNumber string
	 SPDItemName  string
	 HISItemName  string
	 SPDSpec      string
	 HISSpec      string
	 SpecScore    float64
	 ItemScore    float64
	 Inferred     bool // True if lot was inferred from specification
}

// NewLotMatcher creates a new lot matcher with default thresholds
func NewLotMatcher() *LotMatcher {
	return &LotMatcher{
		threshold: MatchThreshold{
			SpecSimilarity: 0.7,
			ItemSimilarity: 0.6,
			TimeWindowDays: 7,
		},
	}
}

// SetThreshold sets custom matching thresholds
func (m *LotMatcher) SetThreshold(t MatchThreshold) {
	m.threshold = t
}

// GetThreshold returns current thresholds
func (m *LotMatcher) GetThreshold() MatchThreshold {
	return m.threshold
}

// LevenshteinDistance calculates edit distance between two strings
func LevenshteinDistance(s1, s2 string) int {
	if len(s1) == 0 {
		return len(s2)
	}
	if len(s2) == 0 {
		return len(s1)
	}

	r1 := []rune(s1)
	r2 := []rune(s2)

	matrix := make([][]int, len(r1)+1)
	for i := range matrix {
		matrix[i] = make([]int, len(r2)+1)
		matrix[i][0] = i
	}
	for j := 0; j <= len(r2); j++ {
		matrix[0][j] = j
	}

	for i := 1; i <= len(r1); i++ {
		for j := 1; j <= len(r2); j++ {
			cost := 1
			if r1[i-1] == r2[j-1] {
				cost = 0
			}
			matrix[i][j] = min(
				matrix[i-1][j]+1,       // deletion
				min(matrix[i][j-1]+1, matrix[i-1][j-1]+cost), // insertion and substitution
			)
		}
	}

	return matrix[len(r1)][len(r2)]
}

// SimilarityScore calculates similarity score (0.0-1.0) based on edit distance
func SimilarityScore(s1, s2 string) float64 {
	if len(s1) == 0 && len(s2) == 0 {
		return 1.0
	}
	if len(s1) == 0 || len(s2) == 0 {
		return 0.0
	}

	maxLen := len(s1)
	if len(s2) > maxLen {
		maxLen = len(s2)
	}

	dist := LevenshteinDistance(s1, s2)
	return 1.0 - float64(dist)/float64(maxLen)
}

// normalizePinyinTone removes tone numbers from pinyin (4th tone -> none)
// Simple implementation: strips numbers 1-5 at end of syllables
func normalizePinyinTone(s string) string {
	// Simplified: just return lowercase version for now
	// Full implementation would use a pinyin library
	return strings.ToLower(s)
}

// PinyinSimilarity calculates similarity between pinyin representations
// This is a simplified implementation - real version would need pinyin library
func PinyinSimilarity(s1, s2 string) float64 {
	// Normalize tones
	p1 := normalizePinyinTone(s1)
	p2 := normalizePinyinTone(s2)

	// Use basic similarity for now
	return SimilarityScore(p1, p2)
}

// SpecSimilarity calculates specification similarity combining edit distance and pinyin
func (m *LotMatcher) SpecSimilarity(spdSpec, hisSpec string) float64 {
	// Direct edit distance similarity
	directScore := SimilarityScore(spdSpec, hisSpec)

	// Pinyin-based similarity for Chinese text
	pinyinScore := PinyinSimilarity(spdSpec, hisSpec)

	// Weight: 60% direct, 40% pinyin
	combined := 0.6*directScore + 0.4*pinyinScore

	return combined
}

// ItemSimilarity calculates item name similarity
func (m *LotMatcher) ItemSimilarity(spdItem, hisItem string) float64 {
	directScore := SimilarityScore(spdItem, hisItem)
	pinyinScore := PinyinSimilarity(spdItem, hisItem)

	// Weight: 60% direct, 40% pinyin
	return 0.6*directScore + 0.4*pinyinScore
}

// IsSpecMatch checks if specifications match above threshold
func (m *LotMatcher) IsSpecMatch(spdSpec, hisSpec string) bool {
	return m.SpecSimilarity(spdSpec, hisSpec) >= m.threshold.SpecSimilarity
}

// IsItemMatch checks if item names match above threshold
func (m *LotMatcher) IsItemMatch(spdItem, hisItem string) bool {
	return m.ItemSimilarity(spdItem, hisItem) >= m.threshold.ItemSimilarity
}

// MatchByLotNumber performs exact lot number matching
func (m *LotMatcher) MatchByLotNumber(spdLot, hisLot string) bool {
	return strings.TrimSpace(spdLot) == strings.TrimSpace(hisLot) && spdLot != ""
}

// TimeWindowMatch checks if two dates are within the configured time window
func (m *LotMatcher) TimeWindowMatch(spdDate, hisDate time.Time) bool {
	diff := hisDate.Sub(spdDate)
	days := int(diff.Hours() / 24)
	return days >= 0 && days <= m.threshold.TimeWindowDays
}

// TimeWindowDays returns the configured time window in days
func (m *LotMatcher) TimeWindowDays() int {
	return m.threshold.TimeWindowDays
}

// RecordWithDate holds a record with its parsed date for time window matching
type RecordWithDate struct {
	LotNumber   string
	ItemName    string
	Spec        string
	Quantity    int
	Date        time.Time
	Dept        string
	PatientID   string
}

// FindCandidatesInTimeWindow finds all HIS records within the time window of the SPD record
func (m *LotMatcher) FindCandidatesInTimeWindow(spdRecord RecordWithDate, hisRecords []RecordWithDate) []RecordWithDate {
	var candidates []RecordWithDate

	for _, his := range hisRecords {
		// Check time window: SPD in_date should be <= HIS charge_date (incoming first)
		if spdRecord.Date.Before(his.Date) {
			diff := his.Date.Sub(spdRecord.Date)
			days := int(diff.Hours() / 24)
			if days <= m.threshold.TimeWindowDays {
				candidates = append(candidates, his)
			}
		}
	}

	return candidates
}

// BestMatchBySpec finds the best spec match from candidates within time window
func (m *LotMatcher) BestMatchBySpec(spdSpec string, candidates []RecordWithDate) (bestSpec string, bestScore float64) {
	bestSpec = ""
	bestScore = 0.0

	for _, cand := range candidates {
		specScore := m.SpecSimilarity(spdSpec, cand.Spec)
		if specScore > bestScore {
			bestScore = specScore
			bestSpec = cand.Spec
		}
	}

	return bestSpec, bestScore
}

// FindBestSpecMatchString finds the best specification match from a string array (backward compatibility)
func (m *LotMatcher) FindBestSpecMatchString(targetSpec string, candidateSpecs []string) (bestSpec string, score float64) {
	bestSpec = ""
	score = 0.0

	for _, spec := range candidateSpecs {
		specScore := m.SpecSimilarity(targetSpec, spec)
		if specScore > score {
			score = specScore
			bestSpec = spec
		}
	}

	return bestSpec, score
}

// MatchResults holds multiple match results for analysis
type MatchResults struct {
	Matches    []MatchResult
	Unmatched  []RecordWithDate
}

// NewMatchResults creates a new MatchResults container
func NewMatchResults() *MatchResults {
	return &MatchResults{
		Matches:   make([]MatchResult, 0),
		Unmatched: make([]RecordWithDate, 0),
	}
}

// AddMatch adds a match result
func (r *MatchResults) AddMatch(mr MatchResult) {
	r.Matches = append(r.Matches, mr)
}

// AddUnmatched adds an unmatched record
func (r *MatchResults) AddUnmatched(rec RecordWithDate) {
	r.Unmatched = append(r.Unmatched, rec)
}

// MatchRate calculates the matching rate as a percentage
func (r *MatchResults) MatchRate(total int) float64 {
	if total == 0 {
		return 0.0
	}
	return float64(len(r.Matches)) / float64(total) * 100.0
}

// min returns the minimum of two integers
func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}

// IsLotMissing checks if a lot number is missing or invalid
func (m *LotMatcher) IsLotMissing(lotNumber string) bool {
	trimmed := strings.TrimSpace(lotNumber)
	return trimmed == "" || trimmed == "<EXAMPLE_LOT>" || trimmed == "N/A" || trimmed == "NA" || strings.ToUpper(trimmed) == "NONE"
}

// LotMissingResult holds the result of lot missing detection
type LotMissingResult struct {
	LotNumber   string
	IsMissing   bool
	Reason      string
	Recoverable bool // True if spec-based inference can recover
}

// DetectLotMissing detects if a lot number is missing and provides details
func (m *LotMatcher) DetectLotMissing(lotNumber string) LotMissingResult {
	if m.IsLotMissing(lotNumber) {
		trimmed := strings.TrimSpace(lotNumber)
		reason := "lot_number_empty"
		if trimmed == "<EXAMPLE_LOT>" || trimmed == "N/A" || trimmed == "NA" || strings.ToUpper(trimmed) == "NONE" {
			reason = "lot_number_placeholder"
		}
		return LotMissingResult{
			LotNumber:   lotNumber,
			IsMissing:   true,
			Reason:      reason,
			Recoverable: true, // Spec-based inference can recover
		}
	}
	return LotMissingResult{
		LotNumber: lotNumber,
		IsMissing: false,
		Reason:    "",
	}
}

// FilterMissingLots filters a list of records and returns those with missing lot numbers
func (m *LotMatcher) FilterMissingLots(records []RecordWithDate) []RecordWithDate {
	var missing []RecordWithDate
	for _, rec := range records {
		if m.IsLotMissing(rec.LotNumber) {
			missing = append(missing, rec)
		}
	}
	return missing
}

// FilterValidLots filters a list of records and returns those with valid lot numbers
func (m *LotMatcher) FilterValidLots(records []RecordWithDate) []RecordWithDate {
	var valid []RecordWithDate
	for _, rec := range records {
		if !m.IsLotMissing(rec.LotNumber) {
			valid = append(valid, rec)
		}
	}
	return valid
}

// MarkAsMissing creates a copy of the record with lot_missing flag
func (r RecordWithDate) MarkAsMissing() RecordWithDate {
	return RecordWithDate{
		LotNumber: "",
		ItemName:  r.ItemName,
		Spec:      r.Spec,
		Quantity:  r.Quantity,
		Date:      r.Date,
		Dept:      r.Dept,
		PatientID: r.PatientID,
	}
}

// InferenceResult holds the result of spec-based inference when lot is missing
type InferenceResult struct {
	SourceRecord RecordWithDate
	InferredLot  string
	InferredSpec string
	InferredDate time.Time
	SpecScore    float64
	TimeScore    float64
	Confidence   float64 // Combined confidence score
	Inferred     bool    // True if inference was successful
	Method       string  // "spec_only" or "spec_plus_time"
}

// InferFromSpecAndTime performs inference when lot number is missing
// Uses specification similarity + time window to find best candidate
func (m *LotMatcher) InferFromSpecAndTime(spdRecord RecordWithDate, hisRecords []RecordWithDate) InferenceResult {
	bestResult := InferenceResult{
		SourceRecord: spdRecord,
		Inferred:     false,
	}

	// Filter candidates within time window first
	candidates := m.FindCandidatesInTimeWindow(spdRecord, hisRecords)
	if len(candidates) == 0 {
		return bestResult
	}

	var bestCandidate RecordWithDate
	bestScore := 0.0

	for _, cand := range candidates {
		specScore := m.SpecSimilarity(spdRecord.Spec, cand.Spec)

		// Time proximity score: closer dates get higher scores
		daysDiff := int(cand.Date.Sub(spdRecord.Date).Hours() / 24)
		timeScore := 1.0 - (float64(daysDiff) / float64(m.threshold.TimeWindowDays+1))

		// Combined score: 70% spec similarity, 30% time proximity
		combinedScore := 0.7*specScore + 0.3*timeScore

		if combinedScore > bestScore {
			bestScore = combinedScore
			bestCandidate = cand
		}
	}

	if bestScore > 0 {
		// Calculate individual scores for the best match
		specScore := m.SpecSimilarity(spdRecord.Spec, bestCandidate.Spec)
		daysDiff := int(bestCandidate.Date.Sub(spdRecord.Date).Hours() / 24)
		timeScore := 1.0 - (float64(daysDiff) / float64(m.threshold.TimeWindowDays+1))

		bestResult = InferenceResult{
			SourceRecord: spdRecord,
			InferredLot:  bestCandidate.LotNumber,
			InferredSpec: bestCandidate.Spec,
			InferredDate: bestCandidate.Date,
			SpecScore:    specScore,
			TimeScore:    timeScore,
			Confidence:   bestScore,
			Inferred:     true,
			Method:       "spec_plus_time",
		}
	}

	return bestResult
}

// InferBatch performs inference for multiple records with missing lots
func (m *LotMatcher) InferBatch(spdRecords []RecordWithDate, hisRecords []RecordWithDate) []InferenceResult {
	results := make([]InferenceResult, 0, len(spdRecords))

	for _, spd := range spdRecords {
		if m.IsLotMissing(spd.LotNumber) {
			result := m.InferFromSpecAndTime(spd, hisRecords)
			results = append(results, result)
		}
	}

	return results
}