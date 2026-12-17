// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
// Novel command. Implemented.
//
// Scope note: the pedigree payload carries a per-person `hasRecordHints`
// boolean, not the hint records themselves -- `includeRecordHints=true` sets the
// flag. Hint titles live behind a separate endpoint that has not been mapped.
// This command therefore reports WHICH ancestors have hints waiting, ranked by
// how likely they are to be worth opening. It does not invent hint titles.

package cli

import (
	"database/sql"
	"fmt"
	"strings"

	"github.com/spf13/cobra"
)

type hintRow struct {
	PID         string `json:"pid"`
	Name        string `json:"name"`
	Lifespan    string `json:"lifespan"`
	Generation  int    `json:"generation"`
	SourceCount int    `json:"source_count"`
	Hydrated    bool   `json:"hydrated"`
	Skeleton    bool   `json:"skeleton"`
	Priority    string `json:"priority"`
}

func newNovelHintsCmd(flags *rootFlags) *cobra.Command {
	var dbPath string
	var closeOnly bool
	var limit int

	cmd := &cobra.Command{
		Use:   "hints",
		Short: "List ancestors with record hints waiting, worst-documented first",
		Long: "Find every synced ancestor that has FamilySearch record hints pending.\n\n" +
			"The website shows hints one person at a time, so working through them means\n" +
			"clicking every ancestor individually. This produces the whole worklist at\n" +
			"once, closest ancestors first -- those are the ones a researcher can act on.\n\n" +
			"Populated by 'tree export --with-hints'. Note that the pedigree API returns a\n" +
			"has-hints flag rather than the hint records, so this reports who to look at,\n" +
			"not what the hints say.",
		Example: strings.Trim(`
  familysearch-pp-cli hints
  familysearch-pp-cli hints --close --agent
  familysearch-pp-cli hints --agent --select pid,name,generation,priority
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

			q := `SELECT pid, COALESCE(name,''), COALESCE(lifespan,''),
			             COALESCE(generation,0), COALESCE(source_count,0), COALESCE(skeleton,0),
			             CASE WHEN hydrated_at IS NOT NULL AND hydrated_at <> '' THEN 1 ELSE 0 END
			      FROM fs_persons
			      WHERE has_record_hints = 1 AND deleted = 0`
			if closeOnly {
				q += ` AND COALESCE(generation,0) <= 8`
			}
			// Once hydration has run, rank by real documentary support: someone with
			// hints AND no sources is the highest-value lead. Before that, source_count
			// is uniformly zero, so fall back to proximity.
			var hydratedN sql.NullInt64
			_ = st.TreeDB().QueryRowContext(ctx,
				`SELECT COUNT(*) FROM fs_persons WHERE has_record_hints = 1 AND hydrated_at IS NOT NULL AND hydrated_at <> ''`).Scan(&hydratedN)
			useSources := hydratedN.Int64 > 0
			if useSources {
				// Confirmed-unsourced first, then never-checked by proximity, then
				// the well-sourced. Ordering never conflates "0" with "unknown".
				q += ` ORDER BY CASE
				         WHEN hydrated_at IS NOT NULL AND hydrated_at <> '' AND COALESCE(source_count,0) = 0 THEN 0
				         WHEN hydrated_at IS NULL OR hydrated_at = '' THEN 1
				         ELSE 2 END ASC, generation ASC, pid`
			} else {
				q += ` ORDER BY generation ASC, pid`
			}
			if limit > 0 {
				q += fmt.Sprintf(" LIMIT %d", limit)
			}

			rows, err := st.TreeDB().QueryContext(ctx, q)
			if err != nil {
				return fmt.Errorf("querying hint worklist: %w", err)
			}
			defer rows.Close()

			out := []hintRow{}
			for rows.Next() {
				var pid, name, lifespan sql.NullString
				var gen, sc, sk, hy sql.NullInt64
				if err := rows.Scan(&pid, &name, &lifespan, &gen, &sc, &sk, &hy); err != nil {
					continue
				}
				r := hintRow{
					PID: pid.String, Name: name.String, Lifespan: lifespan.String,
					Generation: int(gen.Int64), SourceCount: int(sc.Int64),
					Skeleton: sk.Int64 == 1,
					Hydrated: hy.Int64 == 1,
				}
				// sourceCount is uniformly zero from the pedigree endpoint, so
				// rank by proximity instead: hints on close ancestors are the
				// ones a researcher can actually act on.
				switch {
				case r.Hydrated && r.SourceCount == 0:
					r.Priority = "high" // confirmed: hints waiting, no sources attached
				case r.Hydrated && r.SourceCount < 3:
					r.Priority = "medium"
				case r.Hydrated:
					r.Priority = "low"
				default:
					r.Priority = "unchecked" // source count not fetched yet
				}
				out = append(out, r)
			}

			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), out, flags)
			}
			if len(out) == 0 {
				var total sql.NullInt64
				_ = st.TreeDB().QueryRowContext(ctx, `SELECT COUNT(*) FROM fs_persons`).Scan(&total)
				if total.Int64 == 0 {
					fmt.Fprintln(cmd.OutOrStdout(), "No tree synced yet. Run 'tree export --deep --with-hints' first.")
				} else {
					fmt.Fprintln(cmd.OutOrStdout(),
						"No ancestors have pending hints. If you synced without --with-hints, re-run 'tree export --with-hints' to populate the flag.")
				}
				return nil
			}
			high := 0
			for _, r := range out {
				if r.Priority == "high" {
					high++
				}
			}
			checked, unchecked := 0, 0
			for _, r := range out {
				if r.Hydrated {
					checked++
				} else {
					unchecked++
				}
			}
			if useSources {
				fmt.Fprintf(cmd.OutOrStdout(), "%d ancestors with record hints waiting\n", len(out))
				fmt.Fprintf(cmd.OutOrStdout(), "  %d confirmed to have no sources · %d not yet checked\n\n", high, unchecked)
				if unchecked > 0 {
					fmt.Fprintf(cmd.OutOrStdout(), "  run 'tree hydrate --hints-only' to check the remaining %d\n\n", unchecked)
				}
			} else {
				fmt.Fprintf(cmd.OutOrStdout(), "%d ancestors with record hints waiting (%d within 4 generations)\n\n", len(out), high)
				fmt.Fprintln(cmd.OutOrStdout(), "  ranked by proximity — run 'tree hydrate --hints-only' to rank by documentary support instead")
			}
			for _, r := range out {
				if useSources {
					srcCol := "not checked"
					if r.Hydrated {
						srcCol = fmt.Sprintf("%d sources", r.SourceCount)
					}
					fmt.Fprintf(cmd.OutOrStdout(), "  %-9s %-10s %-28s %-20s gen %-3d %s\n",
						r.Priority, r.PID, truncStr(r.Name, 28), truncStr(r.Lifespan, 20), r.Generation, srcCol)
				} else {
					fmt.Fprintf(cmd.OutOrStdout(), "  %-6s %-10s %-28s %-20s gen %d\n",
						r.Priority, r.PID, truncStr(r.Name, 28), truncStr(r.Lifespan, 20), r.Generation)
				}
			}
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().BoolVar(&closeOnly, "close", false, "Only ancestors within 8 generations, where hints are most actionable")
	cmd.Flags().IntVar(&limit, "limit", 200, "Maximum rows to return")
	return cmd
}
