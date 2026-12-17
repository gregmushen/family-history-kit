// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
// Novel command. Implemented.
//
// Scope note, verified against the live API on 2026-08-01: the portrait-pedigree
// endpoint is a lightweight view. It returns the sourceCount / memoryCount /
// noteCount / skeleton fields, but leaves every one of them at zero for every
// person -- confirmed across a 9-generation slice (192/192 zero) and a
// 16,961-person walk (16961/16961 zero). Real evidence counts live behind the
// per-person details endpoint, which would cost one request per person.
//
// So this command measures the completeness signal the pedigree data actually
// carries: how many ancestors per generation have full birth-death date ranges
// versus partial or missing dates, plus hint density and privacy restriction.
// It does not pretend to report source counts it cannot see.

package cli

import (
	"database/sql"
	"fmt"
	"strings"

	"github.com/spf13/cobra"
)

type evidenceRow struct {
	Generation   int     `json:"generation"`
	Persons      int     `json:"persons"`
	FullDates    int     `json:"full_dates"`
	PartialDates int     `json:"partial_dates"`
	NoDates      int     `json:"no_dates"`
	Living       int     `json:"living"`
	WithHints    int     `json:"with_hints"`
	Hydrated     int     `json:"hydrated"`
	Sourced      int     `json:"sourced"`
	PctComplete  float64 `json:"pct_complete"`
	PctSourced   float64 `json:"pct_sourced,omitempty"`
}

type evidenceReport struct {
	Generations     []evidenceRow `json:"generations"`
	TotalPersons    int           `json:"total_persons"`
	MaxGeneration   int           `json:"max_generation"`
	CliffGeneration int           `json:"cliff_generation"`
	CliffNote       string        `json:"cliff_note"`
	DataNote        string        `json:"data_note"`
	HydratedTotal   int           `json:"hydrated_total"`
}

// completenessCliff is the share of a generation with full date ranges below
// which the tree is treated as thinning out.
const completenessCliff = 50.0

func newNovelEvidenceCmd(flags *rootFlags) *cobra.Command {
	var dbPath string

	cmd := &cobra.Command{
		Use:   "evidence",
		Short: "Show how complete the tree's records are at each generation",
		Long: "Measure record completeness by generation and report where it degrades.\n\n" +
			"FamilySearch's tree is collaborative, and the deeper a line runs the more\n" +
			"likely it is to be an unverified guess. This reports, per generation, how\n" +
			"many ancestors carry a full birth-death date range versus only partial or\n" +
			"missing dates, and flags the depth where fewer than half are complete.\n\n" +
			"Note: the pedigree API returns source and memory counts as zero for every\n" +
			"person, so this measures date completeness rather than documentary sources.\n" +
			"Per-person source counts require 'person details <PID>', one call each.",
		Example: strings.Trim(`
  familysearch-pp-cli evidence
  familysearch-pp-cli evidence --agent
`, "\n"),
		Annotations: map[string]string{"mcp:read-only": "true"},
		RunE: func(cmd *cobra.Command, args []string) error {
			if dryRunOK(flags) {
				return nil
			}
			ctx := cmd.Context()
			st, err := openTree(ctx, dbPath)
			if err != nil {
				return err
			}
			defer st.Close()

			rows, err := st.TreeDB().QueryContext(ctx, `
				SELECT COALESCE(generation,0) AS g,
				       COUNT(*),
				       SUM(CASE WHEN lifespan LIKE '%-%' OR lifespan LIKE '%–%' THEN 1 ELSE 0 END),
				       SUM(CASE WHEN lifespan IS NULL OR lifespan = '' THEN 1 ELSE 0 END),
				       SUM(COALESCE(living,0)),
				       SUM(COALESCE(has_record_hints,0)),
				       SUM(CASE WHEN hydrated_at IS NOT NULL AND hydrated_at <> '' THEN 1 ELSE 0 END),
				       SUM(CASE WHEN COALESCE(source_count,0) > 0 THEN 1 ELSE 0 END)
				FROM fs_persons
				WHERE deleted = 0
				GROUP BY g ORDER BY g`)
			if err != nil {
				return fmt.Errorf("querying persons: %w", err)
			}
			defer rows.Close()

			rep := evidenceReport{Generations: []evidenceRow{}, CliffGeneration: -1}
			rep.DataNote = "Source counts are not populated by the pedigree API. Run 'tree hydrate' to backfill them from the person-details endpoint; until then completeness is measured from date ranges."

			for rows.Next() {
				var g, n, full, none, living, hints, hyd, srcd sql.NullInt64
				if err := rows.Scan(&g, &n, &full, &none, &living, &hints, &hyd, &srcd); err != nil {
					continue
				}
				if n.Int64 == 0 {
					continue
				}
				r := evidenceRow{
					Generation: int(g.Int64),
					Persons:    int(n.Int64),
					FullDates:  int(full.Int64),
					NoDates:    int(none.Int64),
					Living:     int(living.Int64),
					WithHints:  int(hints.Int64),
					Hydrated:   int(hyd.Int64),
					Sourced:    int(srcd.Int64),
				}
				if r.Hydrated > 0 {
					r.PctSourced = 100 * float64(r.Sourced) / float64(r.Hydrated)
				}
				rep.HydratedTotal += r.Hydrated
				r.PartialDates = r.Persons - r.FullDates - r.NoDates
				if r.PartialDates < 0 {
					r.PartialDates = 0
				}
				r.PctComplete = 100 * float64(r.FullDates) / float64(r.Persons)
				rep.Generations = append(rep.Generations, r)
				rep.TotalPersons += r.Persons
				if r.Generation > rep.MaxGeneration {
					rep.MaxGeneration = r.Generation
				}
			}

			// Cliff: shallowest generation under the completeness threshold
			// that never recovers above it.
			for i, row := range rep.Generations {
				if row.PctComplete >= completenessCliff {
					continue
				}
				stays := true
				for _, later := range rep.Generations[i:] {
					if later.PctComplete >= completenessCliff {
						stays = false
						break
					}
				}
				if stays {
					rep.CliffGeneration = row.Generation
					break
				}
			}
			switch {
			case rep.TotalPersons == 0:
				rep.CliffNote = "No persons synced yet. Run 'tree export --deep' first."
			case rep.CliffGeneration < 0:
				rep.CliffNote = fmt.Sprintf(
					"No completeness cliff found: every generation through %d keeps at least %.0f%% of people on full date ranges.",
					rep.MaxGeneration, completenessCliff)
			default:
				rep.CliffNote = fmt.Sprintf(
					"From generation %d onward fewer than %.0f%% of ancestors have complete dates. Treat lines beyond this depth as unverified.",
					rep.CliffGeneration, completenessCliff)
			}

			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), rep, flags)
			}
			if rep.TotalPersons == 0 {
				fmt.Fprintln(cmd.OutOrStdout(), rep.CliffNote)
				return nil
			}
			fmt.Fprintf(cmd.OutOrStdout(), "%d persons across %d generations\n\n", rep.TotalPersons, len(rep.Generations))
			if rep.HydratedTotal > 0 {
				fmt.Fprintf(cmd.OutOrStdout(), "  %-4s %-8s %-11s %-7s %-9s %-8s %s\n",
					"gen", "persons", "full dates", "hints", "hydrated", "sourced", "% sourced")
				for _, r := range rep.Generations {
					pct := "-"
					if r.Hydrated > 0 {
						pct = fmt.Sprintf("%.0f%%", r.PctSourced)
					}
					fmt.Fprintf(cmd.OutOrStdout(), "  %-4d %-8d %-11d %-7d %-9d %-8d %s\n",
						r.Generation, r.Persons, r.FullDates, r.WithHints, r.Hydrated, r.Sourced, pct)
				}
			} else {
				fmt.Fprintf(cmd.OutOrStdout(), "  %-4s %-8s %-11s %-9s %-8s %-7s %s\n",
					"gen", "persons", "full dates", "partial", "none", "hints", "% complete")
				for _, r := range rep.Generations {
					fmt.Fprintf(cmd.OutOrStdout(), "  %-4d %-8d %-11d %-9d %-8d %-7d %.0f%%\n",
						r.Generation, r.Persons, r.FullDates, r.PartialDates, r.NoDates, r.WithHints, r.PctComplete)
				}
			}
			fmt.Fprintf(cmd.OutOrStdout(), "\n%s\n", rep.CliffNote)
			if rep.HydratedTotal == 0 {
				fmt.Fprintf(cmd.OutOrStdout(), "%s\n", rep.DataNote)
			} else {
				fmt.Fprintf(cmd.OutOrStdout(), "%d of %d people hydrated with real source counts.\n", rep.HydratedTotal, rep.TotalPersons)
			}
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	return cmd
}
