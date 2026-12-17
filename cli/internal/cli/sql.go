// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
// Novel command. Implemented.

package cli

import (
	"database/sql"
	"fmt"
	"strings"

	"github.com/spf13/cobra"
)

// sqlAllowedPrefixes gates the statement to read-only forms. The store is the
// user's own data, but an accidental UPDATE would silently corrupt a walk that
// took thousands of requests to build.
var sqlAllowedPrefixes = []string{"select", "with", "explain", "pragma table_info"}

func newNovelSqlCmd(flags *rootFlags) *cobra.Command {
	var dbPath string
	var limit int
	var showSchema bool

	cmd := &cobra.Command{
		Use:   "sql [query]",
		Short: "Run read-only SQL against the synced tree",
		Long: "Query every person, couple, edge, and snapshot the walk has stored.\n\n" +
			"Tables: fs_persons, fs_couples, fs_edges, fs_walk_state, fs_snapshots,\n" +
			"fs_snapshot_persons, fs_hints. Run with --schema to print their columns.\n\n" +
			"Only read-only statements are accepted.",
		Example: strings.Trim(`
  familysearch-pp-cli sql --schema
  familysearch-pp-cli sql "SELECT name, lifespan, source_count FROM fs_persons WHERE source_count = 0 ORDER BY generation DESC LIMIT 20" --agent
  familysearch-pp-cli sql "SELECT generation, COUNT(*) FROM fs_persons GROUP BY 1 ORDER BY 1"
`, "\n"),
		Annotations: map[string]string{"mcp:read-only": "true"},
		RunE: func(cmd *cobra.Command, args []string) error {
			if len(args) == 0 && !showSchema {
				return cmd.Help()
			}
			if dryRunOK(flags) {
				return nil
			}
			ctx := cmd.Context()
			st, err := openTree(ctx, dbPath)
			if err != nil {
				return err
			}
			defer st.Close()

			if showSchema {
				rows, err := st.TreeDB().QueryContext(ctx,
					`SELECT name, sql FROM sqlite_master WHERE type='table' AND name LIKE 'fs_%' ORDER BY name`)
				if err != nil {
					return err
				}
				defer rows.Close()
				out := map[string]string{}
				for rows.Next() {
					var n, s sql.NullString
					if err := rows.Scan(&n, &s); err != nil {
						continue
					}
					out[n.String] = s.String
				}
				if flags.asJSON {
					return printJSONFiltered(cmd.OutOrStdout(), out, flags)
				}
				for name, ddl := range out {
					fmt.Fprintf(cmd.OutOrStdout(), "%s\n%s\n\n", name, ddl)
				}
				return nil
			}

			query := strings.TrimSpace(strings.Join(args, " "))
			lower := strings.ToLower(query)
			ok := false
			for _, p := range sqlAllowedPrefixes {
				if strings.HasPrefix(lower, p) {
					ok = true
					break
				}
			}
			if !ok {
				return usageErr(fmt.Errorf("only read-only statements are allowed (SELECT, WITH, EXPLAIN); got: %.40s", query))
			}

			if limit > 0 && !strings.Contains(lower, " limit ") {
				query = fmt.Sprintf("SELECT * FROM (%s) LIMIT %d", query, limit)
			}

			rows, err := st.TreeDB().QueryContext(ctx, query)
			if err != nil {
				return fmt.Errorf("query failed: %w", err)
			}
			defer rows.Close()

			cols, err := rows.Columns()
			if err != nil {
				return err
			}

			out := []map[string]any{}
			for rows.Next() {
				vals := make([]any, len(cols))
				ptrs := make([]any, len(cols))
				for i := range vals {
					ptrs[i] = &vals[i]
				}
				if err := rows.Scan(ptrs...); err != nil {
					continue
				}
				rec := map[string]any{}
				for i, c := range cols {
					switch v := vals[i].(type) {
					case []byte:
						rec[c] = string(v)
					default:
						rec[c] = v
					}
				}
				out = append(out, rec)
			}
			if err := rows.Err(); err != nil {
				return err
			}

			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), out, flags)
			}
			if len(out) == 0 {
				fmt.Fprintln(cmd.OutOrStdout(), "(no rows)")
				return nil
			}
			fmt.Fprintln(cmd.OutOrStdout(), strings.Join(cols, "\t"))
			for _, rec := range out {
				cells := make([]string, len(cols))
				for i, c := range cols {
					cells[i] = fmt.Sprintf("%v", rec[c])
				}
				fmt.Fprintln(cmd.OutOrStdout(), strings.Join(cells, "\t"))
			}
			fmt.Fprintf(cmd.OutOrStdout(), "\n%d rows\n", len(out))
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().IntVar(&limit, "limit", 500, "Wrap the query in a LIMIT when it has none (0 to disable)")
	cmd.Flags().BoolVar(&showSchema, "schema", false, "Print the tree table definitions and exit")
	return cmd
}
