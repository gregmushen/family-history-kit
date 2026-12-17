// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
//
// Resumable ancestral tree walk.
//
// FamilySearch's portrait-pedigree endpoint returns a bounded number of
// generations per call, but every node carries parent1ParentIds/parent2ParentIds
// pointing at the next generation up -- including for nodes at the returned
// depth limit. That turns a deep walk into a frontier traversal: fetch a slice,
// record the couples it contains, enqueue the parent couples it points at, and
// repeat until nothing is pending.
//
// Traversal state lives in SQLite (fs_walk_state), so an interrupted run --
// rate limit, expired cookie, Ctrl-C -- resumes from the frontier instead of
// restarting from the root.

package fstree

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"familysearch-pp-cli/internal/cliutil"
)

// PedigreePath is the endpoint template the walk drives.
const PedigreePath = "/service/tree/tree-data/r9/portrait-pedigree/"

// Getter is the subset of the generated client the walker needs.
type Getter interface {
	Get(ctx context.Context, path string, params map[string]string) (json.RawMessage, error)
}

// Person is one individual as it appears inside a pedigree payload.
type Person struct {
	ID               string `json:"id"`
	Name             string `json:"name"`
	Gender           string `json:"gender"`
	Lifespan         string `json:"lifespan"`
	Living           bool   `json:"living"`
	Skeleton         bool   `json:"skeleton"`
	Deleted          bool   `json:"deleted"`
	ReadOnly         bool   `json:"readOnly"`
	SourceCount      int    `json:"sourceCount"`
	MemoryCount      int    `json:"memoryCount"`
	NoteCount        int    `json:"noteCount"`
	DiscussionCount  int    `json:"discussionCount"`
	CollaborateCount int    `json:"collaborateCount"`
	HasRecordHints   bool   `json:"hasRecordHints"`
	PortraitURL      string `json:"portraitUrl"`
	TreeType         string `json:"treeType"`
}

// ParentIDs points at the couple one generation up.
type ParentIDs struct {
	Parent1ID string `json:"parent1Id"`
	Parent2ID string `json:"parent2Id"`
}

// CoupleID renders the anchor form the pedigree endpoint accepts. Returns ""
// when neither parent is known, which is how a line terminates.
func (p ParentIDs) CoupleID() string {
	if p.Parent1ID == "" && p.Parent2ID == "" {
		return ""
	}
	return p.Parent1ID + "_" + p.Parent2ID
}

// Couple is one node of the pedigree: a pair plus pointers to their parents.
type Couple struct {
	CoupleID                     string    `json:"coupleId"`
	CoupleIDFromChildPerspective string    `json:"coupleIdFromChildPerspective"`
	ID                           string    `json:"id"`
	HasChildren                  bool      `json:"hasChildren"`
	Preferred                    bool      `json:"preferred"`
	Parent1                      *Person   `json:"parent1"`
	Parent2                      *Person   `json:"parent2"`
	Parent1ParentIDs             ParentIDs `json:"parent1ParentIds"`
	Parent2ParentIDs             ParentIDs `json:"parent2ParentIds"`
}

// Pedigree is the endpoint envelope. ancestors is generation-indexed:
// ancestors[0] is the anchor generation, ancestors[n] is n generations up.
type Pedigree struct {
	Ancestors [][]Couple `json:"ancestors"`
	Children  []Couple   `json:"children"`
}

// Options controls a walk.
type Options struct {
	NumGenerations int    // generations requested per call
	MaxGenerations int    // stop enqueueing past this depth; 0 = unlimited
	MaxRequests    int    // safety ceiling on total fetches; 0 = unlimited
	TreeID         string // e.g. PRIVATE
	IncludeHints   bool
	IncludePhotos  bool
	IncludeSpouse  bool
	Progress       func(fetched, pending int, coupleID string)
}

// Result summarizes one walk run.
type Result struct {
	Requests   int `json:"requests"`
	Couples    int `json:"couples"`
	Persons    int `json:"persons"`
	Terminal   int `json:"terminal"`
	Errors     int `json:"errors"`
	Pending    int `json:"pending"`
	MaxDepth   int `json:"max_depth"`
	Exhausted  bool `json:"exhausted"`
	StoppedFor string `json:"stopped_for,omitempty"`
}

// Walker performs a resumable traversal.
type Walker struct {
	Client  Getter
	DB      *sql.DB
	Opts    Options
	limiter *cliutil.AdaptiveLimiter
}

// New builds a Walker with a conservative starting rate. FamilySearch's rate
// limits are undocumented; the limiter adapts upward on sustained success.
func New(c Getter, db *sql.DB, opts Options) *Walker {
	if opts.NumGenerations <= 0 {
		opts.NumGenerations = 8
	}
	if opts.NumGenerations > 8 {
		// Verified 2026-08-01: the endpoint accepts up to 8 and errors at 12.
		opts.NumGenerations = 8
	}
	return &Walker{Client: c, DB: db, Opts: opts, limiter: cliutil.NewAdaptiveLimiterAuto(2.0)}
}

// Seed places an anchor couple on the frontier. Idempotent: re-seeding an
// already-walked anchor does not reset its status.
func (w *Walker) Seed(ctx context.Context, coupleID string) error {
	if coupleID == "" {
		return errors.New("empty anchor couple id")
	}
	_, err := w.DB.ExecContext(ctx,
		`INSERT INTO fs_walk_state (couple_id, status, generation, attempts, updated_at)
		 VALUES (?, 'pending', 0, 0, ?)
		 ON CONFLICT(couple_id) DO NOTHING`,
		coupleID, now())
	return err
}

// Pending reports how many anchors remain unwalked.
func (w *Walker) Pending(ctx context.Context) (int, error) {
	var n int
	err := w.DB.QueryRowContext(ctx,
		`SELECT COUNT(*) FROM fs_walk_state WHERE status = 'pending'`).Scan(&n)
	return n, err
}

// Run drains the frontier. Safe to call repeatedly; each call resumes.
func (w *Walker) Run(ctx context.Context) (Result, error) {
	var res Result

	// Live dogfood runs under a per-command timeout. Curtail to a single
	// fetch so the matrix exercises the real path without a full traversal.
	maxReq := w.Opts.MaxRequests
	if cliutil.IsDogfoodEnv() && (maxReq == 0 || maxReq > 1) {
		maxReq = 1
	}

	for {
		if err := ctx.Err(); err != nil {
			res.StoppedFor = "cancelled"
			res.Pending, _ = w.Pending(ctx)
			return res, nil
		}
		if maxReq > 0 && res.Requests >= maxReq {
			res.StoppedFor = "request-limit"
			break
		}

		coupleID, gen, ok, err := w.next(ctx)
		if err != nil {
			return res, err
		}
		if !ok {
			res.Exhausted = true
			break
		}

		if w.Opts.Progress != nil {
			pending, _ := w.Pending(ctx)
			w.Opts.Progress(res.Requests, pending, coupleID)
		}

		w.limiter.Wait()
		ped, err := w.fetch(ctx, coupleID)
		res.Requests++
		if err != nil {
			var rle *cliutil.RateLimitError
			if errors.As(err, &rle) {
				w.limiter.OnRateLimit()
				// Leave the anchor pending so the next run retries it.
				_ = w.mark(ctx, coupleID, "pending", "rate-limited")
				res.StoppedFor = "rate-limited"
				res.Pending, _ = w.Pending(ctx)
				return res, err
			}
			res.Errors++
			_ = w.mark(ctx, coupleID, "error", truncate(err.Error(), 200))
			continue
		}
		w.limiter.OnSuccess()

		c, p, term, depth := w.absorb(ctx, coupleID, gen, ped)
		res.Couples += c
		res.Persons += p
		res.Terminal += term
		if depth > res.MaxDepth {
			res.MaxDepth = depth
		}
		_ = w.mark(ctx, coupleID, "done", "")
	}

	res.Pending, _ = w.Pending(ctx)
	return res, nil
}

// next claims the shallowest pending anchor.
func (w *Walker) next(ctx context.Context) (string, int, bool, error) {
	var id string
	var gen sql.NullInt64
	err := w.DB.QueryRowContext(ctx,
		`SELECT couple_id, generation FROM fs_walk_state
		 WHERE status = 'pending' ORDER BY generation ASC, couple_id ASC LIMIT 1`).Scan(&id, &gen)
	if errors.Is(err, sql.ErrNoRows) {
		return "", 0, false, nil
	}
	if err != nil {
		return "", 0, false, err
	}
	return id, int(gen.Int64), true, nil
}

func (w *Walker) mark(ctx context.Context, coupleID, status, reason string) error {
	_, err := w.DB.ExecContext(ctx,
		`UPDATE fs_walk_state SET status = ?, reason = ?, attempts = attempts + 1, updated_at = ?
		 WHERE couple_id = ?`, status, reason, now(), coupleID)
	return err
}

func (w *Walker) fetch(ctx context.Context, coupleID string) (*Pedigree, error) {
	params := map[string]string{
		"numGenerations": fmt.Sprintf("%d", w.Opts.NumGenerations),
	}
	if w.Opts.TreeID != "" {
		params["treeId"] = w.Opts.TreeID
	}
	if w.Opts.IncludeHints {
		params["includeRecordHints"] = "true"
		params["goldenHintsEx"] = "true"
	}
	if w.Opts.IncludePhotos {
		params["includePhotos"] = "true"
	}
	if w.Opts.IncludeSpouse {
		params["includeSpouseAncestry"] = "true"
	}

	raw, err := w.Client.Get(ctx, PedigreePath+coupleID, params)
	if err != nil {
		return nil, err
	}
	var ped Pedigree
	if err := json.Unmarshal(raw, &ped); err != nil {
		return nil, fmt.Errorf("parsing pedigree for %s: %w", coupleID, err)
	}
	return &ped, nil
}

// absorb records everything in one pedigree slice and enqueues its frontier.
func (w *Walker) absorb(ctx context.Context, anchor string, anchorGen int, ped *Pedigree) (couples, persons, terminal, maxDepth int) {
	tx, err := w.DB.BeginTx(ctx, nil)
	if err != nil {
		return
	}
	defer func() { _ = tx.Commit() }()

	deepest := len(ped.Ancestors) - 1

	for gi, gen := range ped.Ancestors {
		absGen := anchorGen + gi
		if absGen > maxDepth {
			maxDepth = absGen
		}
		for _, cp := range gen {
			couples++
			persons += upsertCouple(tx, cp, absGen)

			for _, side := range []struct {
				ids ParentIDs
				via string
				who *Person
			}{
				{cp.Parent1ParentIDs, "parent1", cp.Parent1},
				{cp.Parent2ParentIDs, "parent2", cp.Parent2},
			} {
				nextID := side.ids.CoupleID()
				if nextID == "" {
					// A missing parent is a brick wall wherever it appears, not
					// only at a slice boundary.
					terminal++
					recordTerminal(tx, cp, side.via, side.who, absGen)
					continue
				}

				// Record the structural link for EVERY couple in the slice.
				// Restricting this to the deepest generation left every
				// intra-slice couple stored but unconnected.
				edge(tx, cp.CoupleID, nextID, side.via)

				// Only the deepest generation defines the frontier; shallower
				// parents already arrived inside this same payload.
				if gi != deepest {
					continue
				}
				if w.Opts.MaxGenerations > 0 && absGen+1 > w.Opts.MaxGenerations {
					recordStop(tx, nextID, absGen+1, "max-generations")
					continue
				}
				enqueue(tx, nextID, absGen+1)
			}
		}
	}

	for _, cp := range ped.Children {
		couples++
		persons += upsertCouple(tx, cp, anchorGen-1)
	}
	_ = anchor
	return
}

func upsertCouple(tx *sql.Tx, cp Couple, gen int) int {
	n := 0
	if cp.CoupleID != "" {
		_, _ = tx.Exec(
			`INSERT INTO fs_couples (couple_id, parent1_pid, parent2_pid, generation, first_seen)
			 VALUES (?, ?, ?, ?, ?)
			 ON CONFLICT(couple_id) DO UPDATE SET
			   generation = MIN(generation, excluded.generation)`,
			cp.CoupleID, pidOf(cp.Parent1), pidOf(cp.Parent2), gen, now())
	}
	for _, p := range []*Person{cp.Parent1, cp.Parent2} {
		if p == nil || p.ID == "" {
			continue
		}
		blob, _ := json.Marshal(p)
		_, err := tx.Exec(
			`INSERT INTO fs_persons
			   (pid, name, gender, lifespan, living, skeleton, deleted, read_only,
			    source_count, memory_count, note_count, discussion_count, collaborate_count,
			    has_record_hints, portrait_url, tree_type, generation, first_seen, last_seen, data)
			 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
			 ON CONFLICT(pid) DO UPDATE SET
			   name = excluded.name,
			   lifespan = excluded.lifespan,
			   source_count = excluded.source_count,
			   memory_count = excluded.memory_count,
			   has_record_hints = excluded.has_record_hints,
			   generation = MIN(fs_persons.generation, excluded.generation),
			   last_seen = excluded.last_seen,
			   data = excluded.data`,
			p.ID, p.Name, p.Gender, p.Lifespan, b2i(p.Living), b2i(p.Skeleton), b2i(p.Deleted), b2i(p.ReadOnly),
			p.SourceCount, p.MemoryCount, p.NoteCount, p.DiscussionCount, p.CollaborateCount,
			b2i(p.HasRecordHints), p.PortraitURL, p.TreeType, gen, now(), now(), string(blob))
		if err == nil {
			n++
		}
	}
	return n
}

func enqueue(tx *sql.Tx, coupleID string, gen int) {
	_, _ = tx.Exec(
		`INSERT INTO fs_walk_state (couple_id, status, generation, attempts, updated_at)
		 VALUES (?, 'pending', ?, 0, ?)
		 ON CONFLICT(couple_id) DO NOTHING`, coupleID, gen, now())
}

func recordStop(tx *sql.Tx, coupleID string, gen int, reason string) {
	_, _ = tx.Exec(
		`INSERT INTO fs_walk_state (couple_id, status, generation, reason, attempts, updated_at)
		 VALUES (?, 'terminal', ?, ?, 0, ?)
		 ON CONFLICT(couple_id) DO NOTHING`, coupleID, gen, reason, now())
}

// recordTerminal notes a line that ends, and why. This is what `frontier` reads.
func recordTerminal(tx *sql.Tx, cp Couple, via string, who *Person, gen int) {
	reason := "no-parents-recorded"
	switch {
	case who == nil:
		reason = "no-person-record"
	case who.Living:
		reason = "living-restricted"
	case who.Skeleton:
		reason = "skeleton-record"
	}
	key := cp.CoupleID + "#" + via
	_, _ = tx.Exec(
		`INSERT INTO fs_walk_state (couple_id, status, generation, reason, attempts, updated_at)
		 VALUES (?, 'terminal', ?, ?, 0, ?)
		 ON CONFLICT(couple_id) DO UPDATE SET reason = excluded.reason`,
		key, gen, reason, now())
}

func edge(tx *sql.Tx, child, parent, via string) {
	if child == "" || parent == "" {
		return
	}
	_, _ = tx.Exec(
		`INSERT INTO fs_edges (child_couple_id, parent_couple_id, via)
		 VALUES (?, ?, ?) ON CONFLICT DO NOTHING`, child, parent, via)
}

func pidOf(p *Person) string {
	if p == nil {
		return ""
	}
	return p.ID
}

func b2i(b bool) int {
	if b {
		return 1
	}
	return 0
}

func now() string { return time.Now().UTC().Format(time.RFC3339) }

func truncate(s string, n int) string {
	if len(s) <= n {
		return s
	}
	return s[:n]
}

// AnchorCandidates returns the couple-anchor forms worth trying for a bare
// person ID, most likely first. The pedigree endpoint is undocumented, so the
// exact anchor form is confirmed empirically rather than assumed.
func AnchorCandidates(personID, spouseID string) []string {
	personID = strings.TrimSpace(personID)
	if personID == "" {
		return nil
	}
	out := []string{}
	if spouseID != "" {
		out = append(out, personID+"_"+spouseID)
	}
	out = append(out, personID+"_", personID)
	return out
}
