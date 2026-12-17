// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
//
// Hand-authored FamilySearch tree schema. Lives beside the generated store.go
// rather than inside it: generated files are overwritten by `generate --force`,
// so an inline migration would be lost on the next regen.
//
// Invoked lazily by the tree commands via EnsureTreeSchema.

package store

import (
	"context"
	"database/sql"
	"fmt"
	"sync"
)

var treeSchemaOnce sync.Once
var treeSchemaErr error

const treeSchemaDDL = `
-- One row per distinct person ever observed during a walk.
CREATE TABLE IF NOT EXISTS fs_persons (
	pid               TEXT PRIMARY KEY,
	name              TEXT,
	gender            TEXT,
	lifespan          TEXT,
	living            INTEGER DEFAULT 0,
	skeleton          INTEGER DEFAULT 0,
	deleted           INTEGER DEFAULT 0,
	read_only         INTEGER DEFAULT 0,
	source_count      INTEGER DEFAULT 0,
	memory_count      INTEGER DEFAULT 0,
	note_count        INTEGER DEFAULT 0,
	discussion_count  INTEGER DEFAULT 0,
	collaborate_count INTEGER DEFAULT 0,
	has_record_hints  INTEGER DEFAULT 0,
	portrait_url      TEXT,
	tree_type         TEXT,
	generation        INTEGER,
	first_seen        TEXT,
	last_seen         TEXT,
	data              TEXT
);
CREATE INDEX IF NOT EXISTS idx_fs_persons_generation ON fs_persons(generation);
CREATE INDEX IF NOT EXISTS idx_fs_persons_sources    ON fs_persons(source_count);
CREATE INDEX IF NOT EXISTS idx_fs_persons_hints      ON fs_persons(has_record_hints);

-- Couple anchors. coupleId is the {p1}_{p2} form the pedigree endpoint takes.
CREATE TABLE IF NOT EXISTS fs_couples (
	couple_id   TEXT PRIMARY KEY,
	parent1_pid TEXT,
	parent2_pid TEXT,
	generation  INTEGER,
	first_seen  TEXT
);

-- Child couple -> parent couple. 'via' records which parent the edge runs through.
CREATE TABLE IF NOT EXISTS fs_edges (
	child_couple_id  TEXT NOT NULL,
	parent_couple_id TEXT NOT NULL,
	via              TEXT NOT NULL,
	PRIMARY KEY (child_couple_id, parent_couple_id, via)
);
CREATE INDEX IF NOT EXISTS idx_fs_edges_parent ON fs_edges(parent_couple_id);

-- Traversal frontier. This is what makes a deep walk resumable: an interrupted
-- run leaves pending rows behind and the next run picks them up.
CREATE TABLE IF NOT EXISTS fs_walk_state (
	couple_id  TEXT PRIMARY KEY,
	status     TEXT NOT NULL DEFAULT 'pending', -- pending | done | terminal | error
	generation INTEGER DEFAULT 0,
	reason     TEXT,
	attempts   INTEGER DEFAULT 0,
	updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_fs_walk_status ON fs_walk_state(status);

-- Point-in-time captures so the diff command can report what other
-- FamilySearch users changed in the shared tree between runs.
CREATE TABLE IF NOT EXISTS fs_snapshots (
	id           INTEGER PRIMARY KEY AUTOINCREMENT,
	taken_at     TEXT NOT NULL,
	person_count INTEGER DEFAULT 0,
	label        TEXT
);

CREATE TABLE IF NOT EXISTS fs_snapshot_persons (
	snapshot_id INTEGER NOT NULL,
	pid         TEXT NOT NULL,
	fingerprint TEXT NOT NULL,
	name        TEXT,
	lifespan    TEXT,
	PRIMARY KEY (snapshot_id, pid)
);

-- Record hints harvested from pedigree payloads.
CREATE TABLE IF NOT EXISTS fs_hints (
	pid     TEXT NOT NULL,
	hint_id TEXT NOT NULL,
	title   TEXT,
	kind    TEXT,
	golden  INTEGER DEFAULT 0,
	data    TEXT,
	PRIMARY KEY (pid, hint_id)
);
`

// EnsureTreeSchema creates the FamilySearch tree tables if they do not exist.
// Safe to call repeatedly; the work happens once per process.
func (s *Store) EnsureTreeSchema(ctx context.Context) error {
	treeSchemaOnce.Do(func() {
		if _, err := s.db.ExecContext(ctx, treeSchemaDDL); err != nil {
			treeSchemaErr = fmt.Errorf("creating FamilySearch tree schema: %w", err)
		}
	})
	return treeSchemaErr
}

// TreeDB exposes the underlying handle for the hand-written tree commands.
func (s *Store) TreeDB() *sql.DB { return s.db }
