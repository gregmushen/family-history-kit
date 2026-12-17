// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
// Novel command. Implemented.

package cli

import (
	"database/sql"
	"fmt"
	"sort"
	"strings"

	"github.com/spf13/cobra"
)

// frontierRow is one place the tree stops.
type frontierRow struct {
	CoupleID   string `json:"couple_id"`
	Generation int    `json:"generation"`
	Reason     string `json:"reason"`
	Name       string `json:"name,omitempty"`
	Lifespan   string `json:"lifespan,omitempty"`
	PID        string `json:"pid,omitempty"`
}

func newNovelFrontierCmd(flags *rootFlags) *cobra.Command {
	var dbPath, reasonFilter string
	var limit int
	var pendingToo bool

	cmd := &cobra.Command{
		Use:   "frontier",
		Short: "List every place the tree stops and why",
		Long: "Report the terminal edges of the walk: the brick walls.\n\n" +
			"Each row is a line that ended, with the reason -- no parents recorded\n" +
			"upstream, a skeleton stub record, a living person whose data FamilySearch\n" +
			"restricts, or a fetch error. This is the research work queue the website\n" +
			"cannot produce, because it only ever shows one person at a time.",
		Example: strings.Trim(`
  familysearch-pp-cli frontier
  familysearch-pp-cli frontier --agent --select couple_id,generation,reason
  familysearch-pp-cli frontier --reason no-parents-recorded --limit 50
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

			statuses := "'terminal'"
			if pendingToo {
				statuses = "'terminal','pending','error'"
			}
			q := `SELECT w.couple_id, w.generation, COALESCE(w.reason,''),
			             COALESCE(p.name,''), COALESCE(p.lifespan,''), COALESCE(p.pid,'')
			      FROM fs_walk_state w
			      LEFT JOIN fs_persons p
			        ON p.pid = substr(w.couple_id, 1, instr(w.couple_id || '_', '_') - 1)
			      WHERE w.status IN (` + statuses + `)`
			qargs := []any{}
			if reasonFilter != "" {
				q += ` AND w.reason = ?`
				qargs = append(qargs, reasonFilter)
			}
			q += ` ORDER BY w.generation DESC, w.couple_id`
			if limit > 0 {
				q += fmt.Sprintf(" LIMIT %d", limit)
			}

			rows, err := st.TreeDB().QueryContext(ctx, q, qargs...)
			if err != nil {
				return fmt.Errorf("querying frontier: %w", err)
			}
			defer rows.Close()

			out := []frontierRow{}
			for rows.Next() {
				var cid, reason, name, lifespan, pid sql.NullString
				var gen sql.NullInt64
				if err := rows.Scan(&cid, &gen, &reason, &name, &lifespan, &pid); err != nil {
					continue
				}
				out = append(out, frontierRow{
					CoupleID:   cid.String,
					Generation: int(gen.Int64),
					Reason:     reason.String,
					Name:       name.String,
					Lifespan:   lifespan.String,
					PID:        pid.String,
				})
			}

			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), out, flags)
			}
			if len(out) == 0 {
				fmt.Fprintln(cmd.OutOrStdout(), "No frontier recorded yet. Run 'tree export --deep' first.")
				return nil
			}
			byReason := map[string]int{}
			for _, r := range out {
				byReason[r.Reason]++
			}
			reasons := make([]string, 0, len(byReason))
			for k := range byReason {
				reasons = append(reasons, k)
			}
			sort.Strings(reasons)

			fmt.Fprintf(cmd.OutOrStdout(), "%d brick walls\n\n", len(out))
			for _, reason := range reasons {
				label := reason
				if label == "" {
					label = "(unrecorded)"
				}
				fmt.Fprintf(cmd.OutOrStdout(), "  %-24s %d\n", label, byReason[reason])
			}
			fmt.Fprintln(cmd.OutOrStdout())
			for _, r := range out {
				label := r.Name
				if label == "" {
					label = r.CoupleID
				}
				fmt.Fprintf(cmd.OutOrStdout(), "  gen %-3d  %-28s %-22s %s\n",
					r.Generation, truncStr(label, 28), truncStr(r.Lifespan, 22), r.Reason)
			}
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().StringVar(&reasonFilter, "reason", "", "Only show one reason (no-parents-recorded, skeleton-record, living-restricted, max-generations)")
	cmd.Flags().IntVar(&limit, "limit", 200, "Maximum rows to return")
	cmd.Flags().BoolVar(&pendingToo, "include-pending", false, "Also include anchors not yet walked")
	return cmd
}

func truncStr(s string, n int) string {
	r := []rune(s)
	if len(r) <= n {
		return s
	}
	if n <= 1 {
		return string(r[:n])
	}
	return string(r[:n-1]) + "…"
}
