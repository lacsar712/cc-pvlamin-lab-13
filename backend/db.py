# -*- coding: utf-8 -*-
from __future__ import annotations
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.environ.get("PVLAMIN_DATA") or "/data")
DB_PATH = DATA / "pvlamin.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS glass_inbound(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  glass_lot TEXT NOT NULL,
  vendor TEXT NOT NULL,
  thick_mm REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS string_layout(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  layout_no TEXT NOT NULL,
  glass_lot TEXT NOT NULL,
  cell_count REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS lamin_batch(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  batch_no TEXT NOT NULL,
  layout_no TEXT NOT NULL,
  stack_pcs REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS vacuum_segment(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  vac_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  mbar REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS cure_zone(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  zone_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  hold_c REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS el_inspect(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  el_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  dark_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS frame_pack(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  frame_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  seal_mm REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS lamin_cert(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cert_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  power_w REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pallet_departure(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pallet_no TEXT NOT NULL UNIQUE,
  batch_no TEXT NOT NULL,
  seal_stamp TEXT NOT NULL,
  reason TEXT,
  actor TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS batch_handoff(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pallet_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  batch_id INTEGER,
  seal_stamp TEXT NOT NULL,
  snapshot_status TEXT NOT NULL,
  detail TEXT,
  actor TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS pump_review(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pallet_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  vac_no TEXT,
  seal_stamp TEXT NOT NULL,
  snapshot_status TEXT NOT NULL,
  coach_pending INTEGER NOT NULL DEFAULT 0,
  detail TEXT,
  actor TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS coach_shadow(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pallet_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  intended_status TEXT NOT NULL,
  layer TEXT NOT NULL,
  intent TEXT,
  actor TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS seal_lineage(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pallet_no TEXT NOT NULL,
  batch_id INTEGER,
  seal_stamp TEXT,
  lineage_edge TEXT NOT NULL,
  mutation TEXT NOT NULL,
  detail TEXT,
  actor TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  table_name TEXT, row_id INTEGER, action TEXT, detail TEXT, actor TEXT, created_at TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DATA.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    # WAL + NORMAL：并发读写不互斥、fsync 开销大幅下降；崩溃不致库损坏。
    # 同步级别可由 PVLAMIN_SYNCHRONOUS 覆盖（测试可用 OFF 提速，默认 NORMAL）。
    sync = (os.environ.get("PVLAMIN_SYNCHRONOUS") or "NORMAL").strip().upper()
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(f"PRAGMA synchronous={sync}")
        conn.execute("PRAGMA busy_timeout=30000")
    except sqlite3.DatabaseError:
        pass
    return conn


def ensure_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def audit(table: str, row_id: int, action: str, detail: str, actor: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit_log(table_name, row_id, action, detail, actor, created_at) VALUES (?,?,?,?,?,?)",
            (table, row_id, action, detail, actor, now_iso()),
        )
        conn.commit()
