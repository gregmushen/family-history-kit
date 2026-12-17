// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
//
// Hand-authored. The deep ancestral walk and its companions.
//
// Named `tree` rather than `export` because the framework already ships an
// `export` command (JSONL/JSON dump of synced resources); reusing the name
// silently loses this one.

package cli

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"os"
	"strings"
	"time"

	"familysearch-pp-cli/internal/cliutil"
	"familysearch-pp-cli/internal/fstree"
	"familysearch-pp-cli/internal/store"

	"github.com/spf13/cobra"
)

func newTreeCmd(flags *rootFlags) *cobra.Command {
	cmd := &cobra.Command{
		Use:         "tree",
		Short:       "Walk, inspect, and export your ancestral tree",
		Long: "Walk your FamilySearch ancestry into a local database.\n\n" +
			"The walk is resumable: traversal state is checkpointed to SQLite, so a run\n" +
			"interrupted by a rate limit, an expired session, or Ctrl-C picks up from the\n" +
			"frontier rather than starting over.",
		Annotations: map[string]string{"mcp:read-only": "true"},
		RunE:        func(c *cobra.Command, _ []string) error { return c.Help() },
	}
	cmd.AddCommand(newTreeExportCmd(flags))
	cmd.AddCommand(newTreeStatusCmd(flags))
	cmd.AddCommand(newTreeHydrateCmd(flags))
	cmd.AddCommand(newTreeGedcomCmd(flags))
	return cmd
}

// openTree opens the local store and guarantees the tree schema exists.
func openTree(ctx context.Context, dbPath string) (*store.Store, error) {
	if dbPath == "" {
		dbPath = defaultDBPath("familysearch-pp-cli")
	}
	st, err := store.OpenWithContext(ctx, dbPath)
	if err != nil {
		return nil, fmt.Errorf("opening local store: %w", err)
	}
	if err := st.EnsureTreeSchema(ctx); err != nil {
		st.Close()
		return nil, err
	}
	return st, nil
}

// resolveAnchor determines which couple anchor to start from.
//
// The pedigree endpoint takes a {personId}_{spouseId} couple anchor, but
// /platform/users/current only yields a personId. Rather than assume a form,
// probe the plausible candidates and keep the first that returns a payload
// with ancestors in it.
func resolveAnchor(ctx context.Context, c fstree.Getter, from string) (string, error) {
	if strings.Contains(from, "_") {
		return from, nil
	}

	pid := from
	if pid == "" {
		raw, err := c.Get(ctx, "/platform/users/current", nil)
		if err != nil {
			return "", fmt.Errorf("resolving current user (is your session valid? try 'auth login --chrome'): %w", err)
		}
		var env struct {
			Users []struct {
				PersonID string `json:"personId"`
			} `json:"users"`
		}
		if err := json.Unmarshal(raw, &env); err != nil {
			return "", fmt.Errorf("parsing current user: %w", err)
		}
		if len(env.Users) == 0 || env.Users[0].PersonID == "" {
			return "", fmt.Errorf("current user has no personId; the account may not have a tree yet")
		}
		pid = env.Users[0].PersonID
	}

	var lastErr error
	for _, cand := range fstree.AnchorCandidates(pid, "") {
		raw, err := c.Get(ctx, fstree.PedigreePath+cand, map[string]string{"numGenerations": "1"})
		if err != nil {
			lastErr = err
			continue
		}
		var ped fstree.Pedigree
		if err := json.Unmarshal(raw, &ped); err != nil {
			lastErr = err
			continue
		}
		if len(ped.Ancestors) > 0 {
			return cand, nil
		}
	}
	if lastErr != nil {
		return "", fmt.Errorf("could not resolve a pedigree anchor for %s: %w", pid, lastErr)
	}
	return "", fmt.Errorf("could not resolve a pedigree anchor for %s; pass one explicitly with --from <personId>_<spouseId>", pid)
}

func newTreeExportCmd(flags *rootFlags) *cobra.Command {
	var (
		dbPath      string
		from        string
		deep        bool
		numGens     int
		maxGens     int
		maxRequests int
		treeID      string
		withHints   bool
		withPhotos  bool
		withSpouse  bool
		snapshot    bool
	)

	cmd := &cobra.Command{
		Use:   "export",
		Short: "Walk your ancestry into the local store (resumable)",
		Long: "Walk the ancestral tree from an anchor person to its furthest recorded edge.\n\n" +
			"Traversal state is checkpointed, so re-running resumes from the frontier.\n" +
			"Without --deep the walk stops after --max-generations (default 8).",
		Example: strings.Trim(`
  familysearch-pp-cli tree export --deep
  familysearch-pp-cli tree export --from ABCD-123_ABCD-456 --max-generations 6
  familysearch-pp-cli tree export --deep --num-generations 8 --agent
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

			c, err := flags.newClient()
			if err != nil {
				return err
			}

			anchor, err := resolveAnchor(ctx, c, from)
			if err != nil {
				return err
			}

			effMax := maxGens
			if deep {
				effMax = 0
			} else if effMax == 0 {
				effMax = 8
			}

			opts := fstree.Options{
				NumGenerations: numGens,
				MaxGenerations: effMax,
				MaxRequests:    maxRequests,
				TreeID:         treeID,
				IncludeHints:   withHints,
				IncludePhotos:  withPhotos,
				IncludeSpouse:  withSpouse,
			}
			if !flags.asJSON && !cliutil.IsVerifyEnv() {
				opts.Progress = func(fetched, pending int, coupleID string) {
					fmt.Fprintf(os.Stderr, "\rwalking: %d fetched, %d pending (%s)      ", fetched, pending, coupleID)
				}
			}

			w := fstree.New(c, st.TreeDB(), opts)
			if err := w.Seed(ctx, anchor); err != nil {
				return err
			}

			res, runErr := w.Run(ctx)
			if opts.Progress != nil {
				fmt.Fprintln(os.Stderr)
			}

			if snapshot && res.Persons > 0 {
				if err := takeSnapshot(ctx, st.TreeDB(), ""); err != nil {
					fmt.Fprintf(os.Stderr, "warning: snapshot failed: %v\n", err)
				}
			}

			out := map[string]any{
				"anchor":     anchor,
				"requests":   res.Requests,
				"couples":    res.Couples,
				"persons":    res.Persons,
				"terminal":   res.Terminal,
				"errors":     res.Errors,
				"pending":    res.Pending,
				"max_depth":  res.MaxDepth,
				"exhausted":  res.Exhausted,
				"stopped_for": res.StoppedFor,
			}
			if runErr != nil {
				out["error"] = runErr.Error()
			}
			if flags.asJSON {
				if err := printJSONFiltered(cmd.OutOrStdout(), out, flags); err != nil {
					return err
				}
				return runErr
			}

			fmt.Fprintf(cmd.OutOrStdout(),
				"anchor      %s\nrequests    %d\ncouples     %d\npersons     %d\nterminal    %d\nerrors      %d\npending     %d\nmax depth   %d\n",
				anchor, res.Requests, res.Couples, res.Persons, res.Terminal, res.Errors, res.Pending, res.MaxDepth)
			switch {
			case res.Exhausted:
				fmt.Fprintln(cmd.OutOrStdout(), "\nWalk complete — the frontier is empty.")
			case res.Pending > 0:
				fmt.Fprintf(cmd.OutOrStdout(), "\n%d anchors still pending. Re-run to continue where this left off.\n", res.Pending)
			}
			return runErr
		},
	}

	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().StringVar(&from, "from", "", "Anchor to start from: a couple ID (PID_PID) or a person ID. Defaults to the signed-in user.")
	cmd.Flags().BoolVar(&deep, "deep", false, "Walk until the tree runs out, ignoring --max-generations")
	cmd.Flags().IntVar(&numGens, "num-generations", 8, "Generations requested per API call. 8 is the server-side maximum (verified 2026-08-01); the website itself only asks for 3.")
	cmd.Flags().IntVar(&maxGens, "max-generations", 0, "Stop walking past this depth (default 8 unless --deep)")
	cmd.Flags().IntVar(&maxRequests, "max-requests", 0, "Safety ceiling on API calls for this run (0 = unlimited)")
	cmd.Flags().StringVar(&treeID, "tree-id", "PRIVATE", "Tree identifier")
	cmd.Flags().BoolVar(&withHints, "with-hints", false, "Include record hints in the walk (feeds the hints command)")
	cmd.Flags().BoolVar(&withPhotos, "with-photos", false, "Include portrait URLs")
	cmd.Flags().BoolVar(&withSpouse, "with-spouse-ancestry", false, "Also walk spouse ancestral lines")
	cmd.Flags().BoolVar(&snapshot, "snapshot", true, "Record a snapshot after the walk so diff can compare later runs")
	return cmd
}

func newTreeStatusCmd(flags *rootFlags) *cobra.Command {
	var dbPath string
	cmd := &cobra.Command{
		Use:         "status",
		Short:       "Show walk progress and what remains on the frontier",
		Example:     "  familysearch-pp-cli tree status --agent",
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

			counts := map[string]int{}
			rows, err := st.TreeDB().QueryContext(ctx,
				`SELECT status, COUNT(*) FROM fs_walk_state GROUP BY status`)
			if err != nil {
				return err
			}
			for rows.Next() {
				var s sql.NullString
				var n int
				if err := rows.Scan(&s, &n); err != nil {
					continue
				}
				counts[s.String] = n
			}
			rows.Close()

			var persons, couples, maxGen sql.NullInt64
			_ = st.TreeDB().QueryRowContext(ctx, `SELECT COUNT(*) FROM fs_persons`).Scan(&persons)
			_ = st.TreeDB().QueryRowContext(ctx, `SELECT COUNT(*) FROM fs_couples`).Scan(&couples)
			_ = st.TreeDB().QueryRowContext(ctx, `SELECT MAX(generation) FROM fs_persons`).Scan(&maxGen)

			out := map[string]any{
				"persons":         persons.Int64,
				"couples":         couples.Int64,
				"max_generation":  maxGen.Int64,
				"pending":         counts["pending"],
				"done":            counts["done"],
				"terminal":        counts["terminal"],
				"errors":          counts["error"],
				"walk_complete":   counts["pending"] == 0,
			}
			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), out, flags)
			}
			fmt.Fprintf(cmd.OutOrStdout(),
				"persons         %d\ncouples         %d\nmax generation  %d\n\nfrontier\n  pending   %d\n  done      %d\n  terminal  %d\n  errors    %d\n",
				persons.Int64, couples.Int64, maxGen.Int64,
				counts["pending"], counts["done"], counts["terminal"], counts["error"])
			if counts["pending"] == 0 && persons.Int64 > 0 {
				fmt.Fprintln(cmd.OutOrStdout(), "\nWalk complete.")
			} else if counts["pending"] > 0 {
				fmt.Fprintln(cmd.OutOrStdout(), "\nRun 'tree export --deep' to continue.")
			}
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	return cmd
}

func newTreeGedcomCmd(flags *rootFlags) *cobra.Command {
	var dbPath, outPath string
	cmd := &cobra.Command{
		Use:   "gedcom",
		Short: "Write the synced tree out as a GEDCOM 5.5.1 file",
		Long: "Emit GEDCOM from the local store. Because it reads the database rather than\n" +
			"the API, this needs no network access and can be re-run after any walk.",
		Example:     "  familysearch-pp-cli tree gedcom --output family.ged",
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

			w := cmd.OutOrStdout()
			if outPath != "" {
				f, err := os.Create(outPath)
				if err != nil {
					return fmt.Errorf("creating %s: %w", outPath, err)
				}
				defer f.Close()
				w = f
			}

			rows, err := st.TreeDB().QueryContext(ctx,
				`SELECT pid, name, gender, lifespan FROM fs_persons WHERE deleted = 0 ORDER BY generation, pid`)
			if err != nil {
				return err
			}
			defer rows.Close()

			fmt.Fprintf(w, "0 HEAD\n1 SOUR familysearch-pp-cli\n1 GEDC\n2 VERS 5.5.1\n2 FORM LINEAGE-LINKED\n1 CHAR UTF-8\n1 DATE %s\n",
				strings.ToUpper(time.Now().Format("2 Jan 2006")))

			n := 0
			for rows.Next() {
				var pid, name, gender, lifespan sql.NullString
				if err := rows.Scan(&pid, &name, &gender, &lifespan); err != nil {
					continue
				}
				n++
				fmt.Fprintf(w, "0 @%s@ INDI\n", pid.String)
				if name.String != "" {
					fmt.Fprintf(w, "1 NAME %s\n", gedcomName(name.String))
				}
				switch strings.ToUpper(gender.String) {
				case "MALE":
					fmt.Fprintln(w, "1 SEX M")
				case "FEMALE":
					fmt.Fprintln(w, "1 SEX F")
				}
				if lifespan.String != "" {
					fmt.Fprintf(w, "1 NOTE Lifespan: %s\n", lifespan.String)
				}
				fmt.Fprintf(w, "1 REFN %s\n", pid.String)
			}
			fmt.Fprintln(w, "0 TRLR")

			if outPath != "" {
				fmt.Fprintf(os.Stderr, "wrote %d individuals to %s\n", n, outPath)
			}
			return nil
		},
	}
	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().StringVarP(&outPath, "output", "o", "", "Write to a file instead of stdout")
	return cmd
}

// gedcomName renders "Given /Surname/" from a display name, GEDCOM's convention
// for delimiting the surname. Best-effort: the API returns a single display
// string, so the last token is treated as the surname.
func gedcomName(full string) string {
	parts := strings.Fields(full)
	if len(parts) < 2 {
		return full
	}
	sur := parts[len(parts)-1]
	given := strings.Join(parts[:len(parts)-1], " ")
	return fmt.Sprintf("%s /%s/", given, sur)
}

// takeSnapshot records a fingerprint of every person so diff can detect
// changes other FamilySearch users make to the shared tree.
func takeSnapshot(ctx context.Context, db *sql.DB, label string) error {
	res, err := db.ExecContext(ctx,
		`INSERT INTO fs_snapshots (taken_at, person_count, label)
		 SELECT ?, COUNT(*), ? FROM fs_persons`, time.Now().UTC().Format(time.RFC3339), label)
	if err != nil {
		return err
	}
	id, err := res.LastInsertId()
	if err != nil {
		return err
	}
	_, err = db.ExecContext(ctx,
		`INSERT INTO fs_snapshot_persons (snapshot_id, pid, fingerprint, name, lifespan)
		 SELECT ?, pid,
		        COALESCE(name,'') || '|' || COALESCE(lifespan,'') || '|' ||
		        CAST(source_count AS TEXT) || '|' || CAST(memory_count AS TEXT),
		        name, lifespan
		 FROM fs_persons`, id)
	return err
}
