// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
//
// Hand-authored. Backfills real evidence counts from the person-details endpoint.
//
// Why this exists: the portrait-pedigree endpoint used by `tree export` is a
// lightweight view. It returns sourceCount / memoryCount / noteCount and leaves
// every one of them at zero -- verified across a full 16,961-person walk. The
// per-person details endpoint has the real values (a person the pedigree
// reported as sourceCount 0 came back with sourceCount 7).
//
// So `tree export` builds the graph cheaply, and `tree hydrate` fills in the
// evidence afterwards at one request per person. Splitting it this way keeps the
// walk fast and lets the expensive part be scoped to the ancestors you care
// about.
//
// Hydration is resumable: hydrated_at is stamped per person and already-hydrated
// rows are skipped unless --refresh is passed.

package cli

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"strings"
	"time"

	"familysearch-pp-cli/internal/cliutil"

	"github.com/spf13/cobra"
)

// eventPlace / eventDate / vitalEvent mirror the nested shape the details
// endpoint uses for BIRTH, DEATH, CHRISTENING and BURIAL. Places carry a
// geocode, which is what makes mapping possible later.
type eventPlace struct {
	LocalizedText  string `json:"localizedText"`
	NormalizedText string `json:"normalizedText"`
	GeoCode        *struct {
		Latitude  float64 `json:"latitude"`
		Longitude float64 `json:"longitude"`
	} `json:"geoCode"`
}

type eventDate struct {
	LocalizedText string `json:"localizedText"`
	FormalText    string `json:"formalText"`
}

type vitalEvent struct {
	Details *struct {
		Date  *eventDate  `json:"date"`
		Place *eventPlace `json:"place"`
	} `json:"details"`
}

// dateText returns the human-readable date, or "".
func (e *vitalEvent) dateText() string {
	if e == nil || e.Details == nil || e.Details.Date == nil {
		return ""
	}
	if e.Details.Date.LocalizedText != "" {
		return e.Details.Date.LocalizedText
	}
	return e.Details.Date.FormalText
}

// placeText returns the human-readable place, or "".
func (e *vitalEvent) placeText() string {
	if e == nil || e.Details == nil || e.Details.Place == nil {
		return ""
	}
	if e.Details.Place.LocalizedText != "" {
		return e.Details.Place.LocalizedText
	}
	return e.Details.Place.NormalizedText
}

// latLon returns the place's coordinates; ok is false when unavailable, so a
// genuine 0,0 is never confused with "not recorded".
func (e *vitalEvent) latLon() (lat, lon float64, ok bool) {
	if e == nil || e.Details == nil || e.Details.Place == nil || e.Details.Place.GeoCode == nil {
		return 0, 0, false
	}
	return e.Details.Place.GeoCode.Latitude, e.Details.Place.GeoCode.Longitude, true
}

// personDetails is the subset of the details payload worth persisting.
type personDetails struct {
	ID               string `json:"id"`
	Name             string `json:"name"`
	SourceCount      int    `json:"sourceCount"`
	MemoryCount      int    `json:"memoryCount"`
	NoteCount        int    `json:"noteCount"`
	DiscussionCount  int    `json:"discussionCount"`
	CollaborateCount int    `json:"collaborateCount"`
	PortraitURL      string `json:"portraitUrl"`
	FullLifespan     string `json:"fullLifespan"`
	AgeAtDeath       int    `json:"ageAtDeath"`
	Skeleton         bool   `json:"skeleton"`
	Living           bool   `json:"living"`

	Birth       *vitalEvent `json:"birth"`
	Death       *vitalEvent `json:"death"`
	Christening *vitalEvent `json:"christening"`
	Burial      *vitalEvent `json:"burial"`
}

// ensureHydrateColumns adds the hydration bookkeeping columns if absent.
// SQLite has no ADD COLUMN IF NOT EXISTS, so check PRAGMA first. Safe to run
// while a walk is writing: WAL allows one writer and this is a no-op after the
// first successful call.
func ensureHydrateColumns(ctx context.Context, db *sql.DB) error {
	rows, err := db.QueryContext(ctx, `PRAGMA table_info(fs_persons)`)
	if err != nil {
		return err
	}
	have := map[string]bool{}
	for rows.Next() {
		var cid sql.NullInt64
		var name, ctype sql.NullString
		var notnull, pk sql.NullInt64
		var dflt sql.NullString
		if err := rows.Scan(&cid, &name, &ctype, &notnull, &dflt, &pk); err != nil {
			continue
		}
		have[name.String] = true
	}
	rows.Close()

	for col, decl := range map[string]string{
		"hydrated_at":      "TEXT",
		"age_at_death":     "INTEGER",
		"full_lifespan":    "TEXT",
		"birth_date":       "TEXT",
		"birth_place":      "TEXT",
		"birth_lat":        "REAL",
		"birth_lon":        "REAL",
		"death_date":       "TEXT",
		"death_place":      "TEXT",
		"death_lat":        "REAL",
		"death_lon":        "REAL",
		"christening_date": "TEXT",
		"christening_place": "TEXT",
		"burial_date":      "TEXT",
		"burial_place":     "TEXT",
	} {
		if have[col] {
			continue
		}
		if _, err := db.ExecContext(ctx, fmt.Sprintf(`ALTER TABLE fs_persons ADD COLUMN %s %s`, col, decl)); err != nil {
			// Another process may have added it between the PRAGMA and here.
			if !strings.Contains(strings.ToLower(err.Error()), "duplicate column") {
				return fmt.Errorf("adding column %s: %w", col, err)
			}
		}
	}
	return nil
}

func newTreeHydrateCmd(flags *rootFlags) *cobra.Command {
	var (
		dbPath    string
		maxGen    int
		hintsOnly bool
		all       bool
		limit     int
		refresh   bool
		delaySec  float64
	)

	cmd := &cobra.Command{
		Use:   "hydrate",
		Short: "Backfill birth/death places, dates, and source counts from person details",
		Long: "Fill in everything the pedigree walk cannot see.\n\n" +
			"`tree export` builds the graph from portrait-pedigree, which carries names,\n" +
			"lifespans and relationships but no places and no evidence counts (it returns\n" +
			"sourceCount/memoryCount as zero for every person). This fetches each person's\n" +
			"detail record -- one request each -- and backfills:\n\n" +
			"  - birth and death dates and places, with latitude/longitude\n" +
			"  - christening and burial dates and places\n" +
			"  - source, memory, note and discussion counts\n\n" +
			"That is what makes `evidence` and `hints` report real documentary support,\n" +
			"and what makes the tree mappable.\n\n" +
			"Scope it. The default covers 8 generations; --hints-only is the cheapest\n" +
			"high-value subset; --all can mean thousands of requests.\n\n" +
			"Resumable: already-hydrated people are skipped unless --refresh is given.",
		Example: strings.Trim(`
  familysearch-pp-cli tree hydrate --hints-only
  familysearch-pp-cli tree hydrate --max-generations 8
  familysearch-pp-cli tree hydrate --all --agent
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

			if err := ensureHydrateColumns(ctx, db); err != nil {
				return err
			}

			q := `SELECT pid FROM fs_persons WHERE deleted = 0`
			switch {
			case hintsOnly:
				q += ` AND has_record_hints = 1`
			case all:
				// no scope filter
			default:
				q += fmt.Sprintf(` AND COALESCE(generation,0) <= %d`, maxGen)
			}
			if !refresh {
				q += ` AND (hydrated_at IS NULL OR hydrated_at = '')`
			}
			q += ` ORDER BY COALESCE(generation,0) ASC, pid`
			if limit > 0 {
				q += fmt.Sprintf(` LIMIT %d`, limit)
			}

			rows, err := db.QueryContext(ctx, q)
			if err != nil {
				return fmt.Errorf("selecting persons to hydrate: %w", err)
			}
			pids := []string{}
			for rows.Next() {
				var pid sql.NullString
				if err := rows.Scan(&pid); err != nil {
					continue
				}
				if pid.String != "" {
					pids = append(pids, pid.String)
				}
			}
			rows.Close()

			// Live dogfood runs under a per-command timeout; curtail to one call.
			if cliutil.IsDogfoodEnv() && len(pids) > 1 {
				pids = pids[:1]
			}

			if len(pids) == 0 {
				out := map[string]any{"hydrated": 0, "errors": 0, "note": "Nothing to hydrate. Either the scope is empty or everything is already hydrated (use --refresh to redo)."}
				if flags.asJSON {
					return printJSONFiltered(cmd.OutOrStdout(), out, flags)
				}
				fmt.Fprintln(cmd.OutOrStdout(), out["note"])
				return nil
			}

			c, err := flags.newClient()
			if err != nil {
				return err
			}
			limiter := cliutil.NewAdaptiveLimiterAuto(2.0)
			// An explicit --delay overrides adaptive pacing. Useful for long
			// runs where staying comfortably under the sustained-volume quota
			// matters more than finishing quickly: FamilySearch tolerates
			// bursts but throttles sustained traffic over a longer window.
			var fixedDelay time.Duration
			if delaySec > 0 {
				fixedDelay = time.Duration(delaySec * float64(time.Second))
			}

			var hydrated, failed, withSources, totalSources, withBirthPlace, withGeo int
			showProgress := !flags.asJSON && !cliutil.IsVerifyEnv()

			for i, pid := range pids {
				if err := ctx.Err(); err != nil {
					break
				}
				if showProgress {
					fmt.Fprintf(os.Stderr, "\rhydrating %d/%d (%s)      ", i+1, len(pids), pid)
				}
				if fixedDelay > 0 {
					select {
					case <-ctx.Done():
						return ctx.Err()
					case <-time.After(fixedDelay):
					}
				} else {
					limiter.Wait()
				}
				raw, err := c.Get(ctx, "/service/tree/tree-data/v8/person/"+pid+"/details", nil)
				if err != nil {
					var rle *cliutil.RateLimitError
					if errors.As(err, &rle) {
						limiter.OnRateLimit()
						// Surface throttling rather than reporting a short count
						// as if the work were complete.
						if showProgress {
							fmt.Fprintln(os.Stderr)
						}
						return fmt.Errorf("rate limited after hydrating %d of %d; re-run to continue: %w", hydrated, len(pids), err)
					}
					failed++
					continue
				}
				limiter.OnSuccess()

				var d personDetails
				if err := json.Unmarshal(raw, &d); err != nil {
					failed++
					continue
				}
				bLat, bLon, bOK := d.Birth.latLon()
				dLat, dLon, dOK := d.Death.latLon()
				var bLatV, bLonV, dLatV, dLonV any
				if bOK {
					bLatV, bLonV = bLat, bLon
				}
				if dOK {
					dLatV, dLonV = dLat, dLon
				}

				_, err = db.ExecContext(ctx, `
					UPDATE fs_persons SET
						source_count      = ?,
						memory_count      = ?,
						note_count        = ?,
						discussion_count  = ?,
						collaborate_count = ?,
						portrait_url      = COALESCE(NULLIF(?, ''), portrait_url),
						full_lifespan     = ?,
						age_at_death      = ?,
						skeleton          = ?,
						birth_date        = ?,
						birth_place       = ?,
						birth_lat         = ?,
						birth_lon         = ?,
						death_date        = ?,
						death_place       = ?,
						death_lat         = ?,
						death_lon         = ?,
						christening_date  = ?,
						christening_place = ?,
						burial_date       = ?,
						burial_place      = ?,
						hydrated_at       = ?
					WHERE pid = ?`,
					d.SourceCount, d.MemoryCount, d.NoteCount, d.DiscussionCount, d.CollaborateCount,
					d.PortraitURL, d.FullLifespan, d.AgeAtDeath, b2int(d.Skeleton),
					d.Birth.dateText(), d.Birth.placeText(), bLatV, bLonV,
					d.Death.dateText(), d.Death.placeText(), dLatV, dLonV,
					d.Christening.dateText(), d.Christening.placeText(),
					d.Burial.dateText(), d.Burial.placeText(),
					time.Now().UTC().Format(time.RFC3339), pid)
				if err != nil {
					failed++
					continue
				}
				hydrated++
				if d.Birth.placeText() != "" {
					withBirthPlace++
				}
				if bOK || dOK {
					withGeo++
				}
				if d.SourceCount > 0 {
					withSources++
					totalSources += d.SourceCount
				}
			}
			if showProgress {
				fmt.Fprintln(os.Stderr)
			}

			var remaining sql.NullInt64
			_ = db.QueryRowContext(ctx,
				`SELECT COUNT(*) FROM fs_persons WHERE deleted = 0 AND (hydrated_at IS NULL OR hydrated_at = '')`).Scan(&remaining)

			out := map[string]any{
				"hydrated":            hydrated,
				"errors":              failed,
				"with_sources":        withSources,
				"with_birth_place":    withBirthPlace,
				"with_coordinates":    withGeo,
				"total_sources":       totalSources,
				"unhydrated_remaining": remaining.Int64,
			}
			if flags.asJSON {
				return printJSONFiltered(cmd.OutOrStdout(), out, flags)
			}
			fmt.Fprintf(cmd.OutOrStdout(),
				"hydrated             %d\nerrors               %d\nwith sources         %d\ntotal sources found  %d\nwith birth place     %d\nwith coordinates     %d\nstill unhydrated     %d\n",
				hydrated, failed, withSources, totalSources, withBirthPlace, withGeo, remaining.Int64)
			if hydrated > 0 {
				fmt.Fprintln(cmd.OutOrStdout(), "\nRun 'evidence' and 'hints' again — they now have real source counts to work with.")
				fmt.Fprintln(cmd.OutOrStdout(), "Birth/death places and coordinates are now in fs_persons (birth_place, birth_lat, ...).")
			}
			return nil
		},
	}

	cmd.Flags().StringVar(&dbPath, "db", "", "Database path")
	cmd.Flags().IntVar(&maxGen, "max-generations", 8, "Hydrate ancestors within this many generations")
	cmd.Flags().BoolVar(&hintsOnly, "hints-only", false, "Only people who have record hints waiting (cheapest high-value subset)")
	cmd.Flags().BoolVar(&all, "all", false, "Hydrate every stored person (can be thousands of requests)")
	cmd.Flags().IntVar(&limit, "limit", 0, "Stop after this many people (0 = no cap)")
	cmd.Flags().BoolVar(&refresh, "refresh", false, "Re-hydrate people already hydrated")
	cmd.Flags().Float64Var(&delaySec, "delay", 0, "Fixed seconds between requests instead of adaptive pacing (e.g. 3). Slower but stays well under the sustained-volume quota on long runs.")
	return cmd
}

func b2int(b bool) int {
	if b {
		return 1
	}
	return 0
}
