// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
// Novel command. Implemented.

package cli

import (
	"database/sql"
	"fmt"
	"strings"

	"github.com/spf13/cobra"
)

type diffChange struct {
	PID      string `json:"pid"`
	Name     string `json:"name"`
	Lifespan string `json:"lifespan"`
	Change   string `json:"change"` // added | removed | modified
	Before   string `json:"before,omitempty"`
	After    string `json:"after,omitempty"`
}

type diffReport struct {
	FromSnapshot int          `json:"from_snapshot"`
	FromTakenAt  string       `json:"from_taken_at"`
	Compared     int          `json:"compared_persons"`
	Added        int          `json:"added"`
	Removed      int          `json:"removed"`
	Modified     int          `json:"modified"`
	Changes      []diffChange `json:"changes"`
	Note         string       `json:"note,omitempty"`
}

func newNovelDiffCmd(flags *rootFlags) *cobra.Command {
	var dbPath, since string
	var limit int
	var listSnapshots bool

	cmd := &cobra.Command{
		Use:   "diff",
		Short: "Report what changed in the shared tree since a previous snapshot",
		Long: "Compare the current local tree against an earlier snapshot.\n\n" +
			"FamilySearch hosts a single collaborative tree: other users can and do edit\n" +
			"your ancestors. Each 'tree export' records a snapshot, so this reports which\n" +
			"person records were added, removed, or modified between runs -- something a\n" +
			"fetch-and-dump tool structurally cannot do, because it keeps no history.",
		Example: strings.Trim(`
  familysearch-pp-cli diff
  familysearch-pp-cli diff --since last --agent
  familysearch-pp-cli diff --list-snapshots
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
			db := st.TreeDB()

			if listSnapshots {
				rows, err := db.QueryContext(ctx,
					`SELECT id, taken_at, person_count, COALESCE(label,'') FROM fs_snapshots ORDER BY id DESC LIMIT 50`)
				if err != nil {
					return err
				}
				defer rows.Close()
				type snap struct {
					ID      int    `json:"id"`
					TakenAt string `json:"taken_at"`
					Persons int    `json:"person_count"`
					Label   string `json:"label,omitempty"`
				}
				out := []snap{}
				for rows.Next() {
					var id, n sql.NullInt64
					var at, label sql.NullString
					if err := rows.Scan(&id, &at, &n, &label); err != nil {
						continue
					}
					out = append(out, snap{int(id.Int64), at.String, int(n.Int64), label.String})
				}
				if flags.asJSON {
					return printJSONFiltered(cmd.OutOrStdout(), out, flags)
				}
				if len(out) == 0 {
					fmt.Fprintln(cmd.OutOrStdout(), "No snapshots yet. Run 'tree export' to record one.")
					return nil
				}
				for _, s := range out {
					fmt.Fprintf(cmd.OutOrStdout(), "  #%-4d %-22s %d persons %s\n", s.ID, s.TakenAt, s.Persons, s.Label)
				}
				return nil
			}

			// Resolve which snapshot to compare against. "last" and "" both
			// mean the most recent one; a bare integer selects by id.
			var snapID sql.NullInt64
			var takenAt sql.NullString
			query := `SELECT id, taken_at FROM fs_snapshots ORDER BY id DESC LIMIT 1`
			qargs := []any{}
			if since != "" && since != "last" {
				query = `SELECT id, taken_at FROM fs_snapshots WHERE id = ?`
				qargs = append(qargs, since)
			}
			if err := db.QueryRowContext(ctx, query, qargs...).Scan(&snapID, &takenAt); err != nil {
				if err == sql.ErrNoRows {
					rep := diffReport{Note: "No snapshot to compare against. Run 'tree export' at least twice."}
					if flags.asJSON {
						return printJSONFiltered(cmd.OutOrStdout(), rep, flags)
					}
					fmt.Fprintln(cmd.OutOrStdout(), rep.Note)
					return nil
				}
				return err
			}

			rep := diffReport{
				FromSnapshot: int(snapID.Int64),
				FromTakenAt:  takenAt.String,
				Changes:      []diffChange{},
			}

			// Modified + added, in one pass against the live persons table.
			q := `SELECT p.pid, COALESCE(p.name,''), COALESCE(p.lifespan,''),
			             s.fingerprint,
			             COALESCE(p.name,'') || '|' || COALESCE(p.lifespan,'') || '|' ||
			             CAST(p.source_count AS TEXT) || '|' || CAST(p.memory_count AS TEXT) AS current_fp
			      FROM fs_persons p
			      LEFT JOIN fs_snapshot_persons s
			        ON s.pid = p.pid AND s.snapshot_id = ?
			      WHERE p.deleted = 0`
			rows, err := db.QueryContext(ctx, q, snapID.Int64)
			if err != nil {
				return fmt.Errorf("comparing against snapshot: %w", err)
			}
			for rows.Next() {
				var pid, name, lifespan, oldFP, curFP sql.NullString
				if err := rows.Scan(&pid, &name, &lifespan, &oldFP, &curFP); err != nil {
					continue
				}
				rep.Compared++
				switch {
				case !oldFP.Valid:
					rep.Added++
					rep.Changes = append(rep.Changes, diffChange{
						PID: pid.String, Name: name.String, Lifespan: lifespan.String, Change: "added"})
				case oldFP.String != curFP.String:
					rep.Modified++
					rep.Changes = append(rep.Changes, diffChange{
						PID: pid.String, Name: name.String, Lifespan: lifespan.String,
						Change: "modified", Before: oldFP.String, After: curFP.String})
				}
			}
			rows.Close()

			// Removed: in the snapshot but no longer present.
			rrows, err := db.QueryContext(ctx,
				`SELECT s.pid, COALESCE(s.name,''), COALESCE(s.lifespan,'')
				 FROM fs_snapshot_persons s
				 LEFT JOIN fs_persons p ON p.pid = s.pid
				 WHERE s.snapshot_id = ? AND p.pid IS NULL`, snapID.Int64)
			if err == nil {
				for rrows.Next() {
					var pid, name, lifespan sql.NullString
					if err := rrows.Scan(&pid, &name, &lifespan); err != nil {
						continue
					}
					rep.Removed++
					rep.Changes = append(rep.Changes, diffChange{
						PID: pid.String, Name: name.String, Lifespan: lifespan.String, Change: "removed"})
				}
				rrows.Close()
			}

			if limit > 0 && len(rep.Changes) > limit {
				rep.Note = fmt.Sprintf("showing %d of %d changes (--limit)", limit, len(rep.Changes))
				rep.Changes = rep.Changes[:limit]
			}

			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), rep, flags)
			}
			fmt.Fprintf(cmd.OutOrStdout(), "compared against snapshot #%d (%s)\n\n  added     %d\n  modified  %d\n  removed   %d\n",
				rep.FromSnapshot, rep.FromTakenAt, rep.Added, rep.Modified, rep.Removed)
			if len(rep.Changes) == 0 {
				fmt.Fprintln(cmd.OutOrStdout(), "\nNothing changed.")
				return nil
			}
			fmt.Fprintln(cmd.OutOrStdout())
			for _, c := range rep.Changes {
				fmt.Fprintf(cmd.OutOrStdout(), "  %-9s %-10s %-28s %s\n",
					c.Change, c.PID, truncStr(c.Name, 28), truncStr(c.Lifespan, 20))
			}
			if rep.Note != "" {
				fmt.Fprintf(cmd.OutOrStdout(), "\n%s\n", rep.Note)
			}
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().StringVar(&since, "since", "last", "Snapshot to compare against: 'last' or a snapshot id")
	cmd.Flags().IntVar(&limit, "limit", 200, "Maximum changes to list")
	cmd.Flags().BoolVar(&listSnapshots, "list-snapshots", false, "List recorded snapshots instead of diffing")
	return cmd
}
