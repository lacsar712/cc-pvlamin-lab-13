# -*- coding: utf-8 -*-
"""pv13 共用夹具：每测独立 sqlite 库 + PALLET-GONE-9 离厂全链。

模块只导入一次；每个测试把 db.DB_PATH 重绑定到独立临时文件
（DB_PATH 在 connect() 调用时才读取，重绑定即整链换库），既隔离又无重载开销。
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND = Path(__file__).resolve().parents[1] / "backend"
FRONTEND = BACKEND.parent / "frontend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.fixture()
def lab(tmp_path, monkeypatch):
    monkeypatch.setenv("PVLAMIN_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("LAB_FRONTEND", str(FRONTEND))

    import auth
    import db
    import seed
    from services import batches_svc, certs_svc, cures_svc, els_svc, frames_svc, glasses_svc, strings_svc, vacuums_svc

    # 整链换库：重绑定模块级路径（connect 时读取）
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(db, "DATA", data_dir)
    monkeypatch.setattr(db, "DB_PATH", data_dir / "pvlamin.sqlite3")

    db.ensure_db()
    auth.ensure_users()
    seed.seed_data()

    actor = "dispatcher"
    glasses_svc.create_item(
        {"glass_lot": "GLAS-PG9", "vendor": "VEND-PG9", "thick_mm": 3.2, "status": "已完成", "note": "pg9-glass"},
        actor,
    )
    strings_svc.create_item(
        {"layout_no": "LAYO-PG9", "glass_lot": "GLAS-PG9", "cell_count": 60, "status": "已完成", "note": "pg9-layout"},
        actor,
    )
    batch = batches_svc.create_item(
        {"batch_no": "BAT-PG9", "layout_no": "LAYO-PG9", "stack_pcs": 60, "status": "正式", "note": "pg9-batch"},
        actor,
    )
    vac = vacuums_svc.create_item(
        {"vac_no": "VAC-PG9", "batch_no": "BAT-PG9", "mbar": 0.8, "status": "已完成", "note": "pg9-vac"},
        actor,
    )
    cures_svc.create_item(
        {"zone_no": "ZONE-PG9", "batch_no": "BAT-PG9", "hold_c": 145.0, "status": "已完成", "note": "pg9-cure"},
        actor,
    )
    els_svc.create_item(
        {"el_no": "EL-PG9", "batch_no": "BAT-PG9", "dark_pct": 1.2, "status": "已完成", "note": "pg9-el"},
        actor,
    )
    frames_svc.create_item(
        {"frame_no": "FRAM-PG9", "batch_no": "BAT-PG9", "seal_mm": 2.0, "status": "已封", "note": "pg9-frame"},
        actor,
    )
    cert = certs_svc.create_item(
        {"cert_no": "CERT-PG9", "batch_no": "BAT-PG9", "power_w": 450.0, "status": "已签发", "note": "pg9-cert"},
        actor,
    )

    class Lab:
        PALLET = "PALLET-GONE-9"
        BATCH = "BAT-PG9"
        VAC = "VAC-PG9"
        CERT = "CERT-PG9"
        REASON = "托盘已离场，封存离厂快照，客商追溯备查"
        batch_id = int(batch["id"])
        vac_id = int(vac["id"])
        cert_id = int(cert["id"])

        def token(self, role: str = "dispatcher") -> str:
            return auth.login(role, "pvlamin")

        def headers(self, role: str = "dispatcher") -> dict:
            return {"X-Pvlamin-Token": self.token(role)}

        def req(self, method: str, path: str, body: dict | None = None, role: str = "dispatcher"):
            from http_core import handle
            return handle(method, path, body or {}, {}, self.headers(role))

    return Lab()


@pytest.fixture()
def svc(lab):
    import db as _db
    from services import seal_svc, coach_svc, lamin_gate, batches_svc, vacuums_svc, cures_svc, certs_svc
    return SimpleNamespace(
        lab=lab,
        db=_db,
        seal=seal_svc,
        coach=coach_svc,
        gate=lamin_gate,
        batches=batches_svc,
        vacuums=vacuums_svc,
        cures=cures_svc,
        certs=certs_svc,
    )
