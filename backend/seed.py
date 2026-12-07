# -*- coding: utf-8 -*-
from __future__ import annotations
from db import connect, ensure_db, now_iso
from auth import ensure_users


def seed_data() -> None:
    ensure_users()
    ensure_db()
    with connect() as conn:
        # 任取第一业务表判断是否已有种子
        first = 'glass_inbound'
        n = conn.execute(f"SELECT COUNT(*) AS c FROM {first}").fetchone()["c"]
        if n:
            return
        conn.execute("INSERT INTO glass_inbound(glass_lot, vendor, thick_mm, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['GLAS-01', 'VEND-01', 11.0, '草稿', 'seed-glasses', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO string_layout(layout_no, glass_lot, cell_count, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['LAYO-02', 'GLAS-02', 12.0, '试排', 'seed-strings', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO lamin_batch(batch_no, layout_no, stack_pcs, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['BATC-03', 'LAYO-03', 13.0, '试压', 'seed-batches', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO vacuum_segment(vac_no, batch_no, mbar, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['VAC_-04', 'BATC-04', 14.0, '待开', 'seed-vacuums', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO cure_zone(zone_no, batch_no, hold_c, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['ZONE-05', 'BATC-05', 15.0, '升温中', 'seed-cures', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO el_inspect(el_no, batch_no, dark_pct, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['EL_N-06', 'BATC-06', 16.0, '待测', 'seed-els', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO frame_pack(frame_no, batch_no, seal_mm, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['FRAM-07', 'BATC-07', 17.0, '未封', 'seed-frames', 'seeder', now_iso(), now_iso()])
        conn.execute("INSERT INTO lamin_cert(cert_no, batch_no, power_w, status, note, actor, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ['CERT-08', 'BATC-08', 18.0, '草稿', 'seed-certs', 'seeder', now_iso(), now_iso()])
        conn.commit()
