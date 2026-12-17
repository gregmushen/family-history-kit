// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
// Novel command. Implemented.

package cli

import (
	"database/sql"
	"fmt"
	"strings"

	"github.com/spf13/cobra"
)

// collapseRow is one ancestor reachable through more than one line.
type collapseRow struct {
	PID        string   `json:"pid"`
	Name       string   `json:"name"`
	Lifespan   string   `json:"lifespan"`
	Paths      int      `json:"paths"`
	CoupleIDs  []string `json:"couple_ids"`
	Generation int      `json:"generation"`
}

func newNovelCollapseCmd(flags *rootFlags) *cobra.Command {
	var dbPath string
	var limit int

	cmd := &cobra.Command{
		Use:   "collapse",
		Short: "Find ancestors reachable through more than one line",
		Long: "Detect pedigree collapse: ancestors who appear in the tree via two or more\n" +
			"distinct descent paths.\n\n" +
			"This happens whenever cousins marry, which is common in geographically or\n" +
			"religiously isolated populations. It is also the reason a naive recursive\n" +
			"walk never terminates -- the same ancestor keeps being rediscovered. The\n" +
			"walk deduplicates by person ID, so the duplicates fall out as data.",
		Example: strings.Trim(`
  familysearch-pp-cli collapse
  familysearch-pp-cli collapse --agent --select pid,name,paths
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

			// A person appearing as a partner in more than one couple, where
			// those couples sit at different points in the descent graph, is
			// reachable by more than one path.
			q := `SELECT p.pid,
			             COALESCE(p.name,''),
			             COALESCE(p.lifespan,''),
			             COALESCE(p.generation,0),
			             COUNT(DISTINCT c.couple_id) AS paths,
			             GROUP_CONCAT(DISTINCT c.couple_id)
			      FROM fs_persons p
			      JOIN fs_couples c
			        ON c.parent1_pid = p.pid OR c.parent2_pid = p.pid
			      WHERE p.deleted = 0
			      GROUP BY p.pid
			      HAVING paths > 1
			      ORDER BY paths DESC, p.generation ASC`
			if limit > 0 {
				q += fmt.Sprintf(" LIMIT %d", limit)
			}

			rows, err := st.TreeDB().QueryContext(ctx, q)
			if err != nil {
				return fmt.Errorf("querying pedigree collapse: %w", err)
			}
			defer rows.Close()

			out := []collapseRow{}
			for rows.Next() {
				var pid, name, lifespan, couples sql.NullString
				var gen, paths sql.NullInt64
				if err := rows.Scan(&pid, &name, &lifespan, &gen, &paths, &couples); err != nil {
					continue
				}
				ids := []string{}
				if couples.String != "" {
					ids = strings.Split(couples.String, ",")
				}
				out = append(out, collapseRow{
					PID:        pid.String,
					Name:       name.String,
					Lifespan:   lifespan.String,
					Paths:      int(paths.Int64),
					CoupleIDs:  ids,
					Generation: int(gen.Int64),
				})
			}

			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), out, flags)
			}
			if len(out) == 0 {
				fmt.Fprintln(cmd.OutOrStdout(),
					"No pedigree collapse detected. Either the tree has no intermarriage in the synced range, or the walk has not gone deep enough yet.")
				return nil
			}
			fmt.Fprintf(cmd.OutOrStdout(), "%d ancestors reachable through multiple lines\n\n", len(out))
			for _, r := range out {
				fmt.Fprintf(cmd.OutOrStdout(), "  %-10s %-28s %-20s %d paths (gen %d)\n",
					r.PID, truncStr(r.Name, 28), truncStr(r.Lifespan, 20), r.Paths, r.Generation)
			}
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().IntVar(&limit, "limit", 100, "Maximum rows to return")
	return cmd
}
