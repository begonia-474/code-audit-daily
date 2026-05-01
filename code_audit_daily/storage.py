"""SQLite storage for audit results."""

import json
import logging
import sqlite3
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

CACHE_DIR = Path.home() / ".audit_cache"
DB_PATH = CACHE_DIR / "audit.db"


def get_db() -> sqlite3.Connection:
    """Get or create the SQLite database connection."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables if they don't exist."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS repositories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS audits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            repo_id INTEGER NOT NULL,
            file_path TEXT NOT NULL,
            audit_date TEXT NOT NULL,
            score INTEGER,
            issues TEXT,
            suggestion TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (repo_id) REFERENCES repositories(id),
            UNIQUE(repo_id, file_path, audit_date)
        );

        CREATE INDEX IF NOT EXISTS idx_audits_date ON audits(audit_date);
        CREATE INDEX IF NOT EXISTS idx_audits_repo ON audits(repo_id);
    """)
    conn.commit()


def get_or_create_repo(conn: sqlite3.Connection, repo_path: str) -> int:
    """Get repo ID, creating the entry if needed."""
    path_str = str(Path(repo_path).resolve())
    name = Path(repo_path).name
    cursor = conn.execute(
        "INSERT OR IGNORE INTO repositories (path, name) VALUES (?, ?)",
        (path_str, name),
    )
    if cursor.rowcount == 0:
        row = conn.execute("SELECT id FROM repositories WHERE path = ?", (path_str,)).fetchone()
        return row["id"]
    return cursor.lastrowid


def save_audit(
    conn: sqlite3.Connection,
    repo_id: int,
    file_path: str,
    audit_date: str,
    result: Optional[Dict],
) -> None:
    """Save or update an audit result."""
    score = result.get("score") if result else None
    issues = json.dumps(result.get("issues", []), ensure_ascii=False) if result else "[]"
    suggestion = result.get("suggestion", "") if result else ""

    conn.execute(
        """INSERT OR REPLACE INTO audits
           (repo_id, file_path, audit_date, score, issues, suggestion)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (repo_id, file_path, audit_date, score, issues, suggestion),
    )
    conn.commit()


def get_today_audits(conn: sqlite3.Connection, audit_date: Optional[str] = None) -> List[Dict]:
    """Get all audits for a given date (default: today)."""
    if audit_date is None:
        audit_date = date.today().isoformat()

    rows = conn.execute(
        """SELECT r.name as repo_name, r.path as repo_path,
                  a.file_path, a.score, a.issues, a.suggestion, a.audit_date
           FROM audits a
           JOIN repositories r ON a.repo_id = r.id
           WHERE a.audit_date = ?
           ORDER BY r.name, a.file_path""",
        (audit_date,),
    ).fetchall()

    return [dict(row) for row in rows]


def get_repo_stats(conn: sqlite3.Connection, audit_date: Optional[str] = None) -> List[Dict]:
    """Get per-repo summary stats for a given date."""
    if audit_date is None:
        audit_date = date.today().isoformat()

    rows = conn.execute(
        """SELECT r.name as repo_name,
                  COUNT(a.id) as file_count,
                  ROUND(AVG(a.score), 1) as avg_score,
                  MIN(a.score) as min_score,
                  MAX(a.score) as max_score
           FROM audits a
           JOIN repositories r ON a.repo_id = r.id
           WHERE a.audit_date = ?
           GROUP BY r.id
           ORDER BY r.name""",
        (audit_date,),
    ).fetchall()

    return [dict(row) for row in rows]


def has_today_audit(conn: sqlite3.Connection, repo_id: int, file_path: str) -> bool:
    """Check if an audit for today already exists."""
    today = date.today().isoformat()
    row = conn.execute(
        "SELECT 1 FROM audits WHERE repo_id = ? AND file_path = ? AND audit_date = ?",
        (repo_id, file_path, today),
    ).fetchone()
    return row is not None
