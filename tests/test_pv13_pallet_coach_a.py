# -*- coding: utf-8 -*-
"""甲路 · 离厂后改教练：主边同事务拒写，主边批档与离厂戳零改档。

先以 PALLET-GONE-9 复现「离厂后教练扫码闸仍放行」挂红，再钉门闩：
  1. 离场封存三件套（离场导出条 / 批历程交接册 / 泵段复审附页）同打封存戳，原子落库；
  2. 主边写口对已离场批改教练，同事务拒写并回滚，lamin_batch 零改档；
  3. 层压批席教练灯不亮（不允许把正式批改成试压教练）；
  4. 主边零改档血缘边（拒写留痕）与离厂戳同源可联查；
  5. 封存缘由写入层压证详情，离厂戳不揭；
  6. 闸口对教练/试压批不放行。
"""
from __future__ import annotations

import json

import pytest


def test_pg9_depart_stamps_three_artifacts_atomically(svc):
    lab = svc.lab
    result = svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")

    assert result["seal_no"] == lab.PALLET
    assert result["batch_no"] == lab.BATCH
    assert result["status"] == svc.seal.SEALED
    assert {a["kind"] for a in result["artifacts"]} == {
        "离场导出条",
        "批历程交接册",
        "泵段复审附页",
    }
    stamps = {a["seal_stamp"] for a in result["artifacts"]}
    assert len(stamps) == 1 and stamps.pop()

    with svc.db.connect() as conn:
        n_export = conn.execute(
            "SELECT COUNT(*) c FROM pallet_departure WHERE pallet_no=? AND seal_stamp IS NOT NULL",
            (lab.PALLET,),
        ).fetchone()["c"]
        n_history = conn.execute(
            "SELECT COUNT(*) c FROM batch_handoff WHERE pallet_no=? AND seal_stamp IS NOT NULL",
            (lab.PALLET,),
        ).fetchone()["c"]
        n_pump = conn.execute(
            "SELECT COUNT(*) c FROM pump_review WHERE pallet_no=? AND seal_stamp IS NOT NULL",
            (lab.PALLET,),
        ).fetchone()["c"]
        n_lineage = conn.execute(
            "SELECT COUNT(*) c FROM seal_lineage WHERE pallet_no=? AND lineage_edge='离厂戳' AND batch_id=?",
            (lab.PALLET, lab.batch_id),
        ).fetchone()["c"]
    assert (n_export, n_history, n_pump, n_lineage) == (1, 1, 1, 1)


def test_pg9_seal_is_all_or_nothing(svc, monkeypatch):
    lab = svc.lab
    calls = {"n": 0}

    def boom(*args, **kwargs):
        calls["n"] += 1
        raise RuntimeError("simulated pump review failure")

    monkeypatch.setattr(svc.seal, "_insert_pump_review", boom)
    with pytest.raises(RuntimeError):
        svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")
    assert calls["n"] == 1

    with svc.db.connect() as conn:
        for table in ("pallet_departure", "batch_handoff", "pump_review", "seal_lineage"):
            n = conn.execute(f"SELECT COUNT(*) c FROM {table} WHERE pallet_no=?", (lab.PALLET,)).fetchone()["c"]
            assert n == 0, f"{table} 出现半成品封存记录"
        still_formal = conn.execute(
            "SELECT status FROM lamin_batch WHERE id=?", (lab.batch_id,)
        ).fetchone()["status"]
    assert still_formal == "正式"


def test_pg9_main_edge_coach_write_rejected_in_same_transaction(svc):
    lab = svc.lab
    svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")
    before = svc.batches.get_item(lab.batch_id)

    with pytest.raises(svc.seal.CoachSealError):
        svc.coach.request_main_edge(lab.batch_id, "试压", "dispatcher")

    after = svc.batches.get_item(lab.batch_id)
    assert after["status"] == svc.seal.SEALED
    assert after["status"] == before["status"]
    assert after["updated_at"] == before["updated_at"]
    assert after["note"] == before["note"]


def test_pg9_coach_lamp_never_lights_after_departure(svc):
    lab = svc.lab
    assert svc.seal.coach_lamp_on(lab.BATCH) is False
    svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")
    assert svc.seal.coach_lamp_on(lab.BATCH) is False

    with pytest.raises(svc.seal.CoachSealError):
        svc.coach.request_main_edge(lab.batch_id, "试压", "dispatcher")
    assert svc.seal.coach_lamp_on(lab.BATCH) is False


def test_pg9_rejected_write_records_zero_change_lineage(svc):
    lab = svc.lab
    svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")
    with pytest.raises(svc.seal.CoachSealError):
        svc.coach.request_main_edge(lab.batch_id, "试压", "dispatcher")

    with svc.db.connect() as conn:
        rows = conn.execute(
            """
            SELECT l.lineage_edge, l.mutation, l.seal_stamp, d.seal_stamp AS depart_stamp, b.status
            FROM seal_lineage l
            JOIN pallet_departure d ON d.pallet_no = l.pallet_no
            JOIN lamin_batch b ON b.id = l.batch_id
            WHERE l.pallet_no=? AND l.batch_id=?
            ORDER BY l.id
            """,
            (lab.PALLET, lab.batch_id),
        ).fetchall()
    edges = {r["lineage_edge"]: dict(r) for r in rows}
    assert "离厂戳" in edges
    assert "主边教练拒写" in edges
    rejected = edges["主边教练拒写"]
    assert rejected["mutation"] == "零改档"
    assert rejected["status"] == svc.seal.SEALED
    assert rejected["seal_stamp"] == rejected["depart_stamp"]


def test_pg9_seal_reason_written_into_cert_detail_and_stamp_not_removed(svc):
    lab = svc.lab
    svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")
    cert = svc.certs.get_item(lab.cert_id)
    assert lab.REASON in (cert["note"] or "")

    with svc.db.connect() as conn:
        stamp_before = conn.execute(
            "SELECT seal_stamp FROM pallet_departure WHERE pallet_no=?", (lab.PALLET,)
        ).fetchone()["seal_stamp"]

    with pytest.raises(svc.seal.CoachSealError):
        svc.seal.depart_pallet(lab.PALLET, lab.BATCH, "再次封存", "dispatcher")

    with svc.db.connect() as conn:
        stamp_after = conn.execute(
            "SELECT seal_stamp FROM pallet_departure WHERE pallet_no=?", (lab.PALLET,)
        ).fetchone()["seal_stamp"]
        n = conn.execute(
            "SELECT COUNT(*) c FROM pallet_departure WHERE pallet_no=?", (lab.PALLET,)
        ).fetchone()["c"]
    assert stamp_after == stamp_before
    assert n == 1


def test_pg9_gate_does_not_release_coach_batch(svc):
    lab = svc.lab
    decision = svc.gate.release_decision(lab.BATCH)
    assert decision["releasable"] is True  # 正式且未离场可放行
    svc.batches.update_status(lab.batch_id, "试压", "dispatcher")
    decision = svc.gate.release_decision(lab.BATCH)
    assert decision["releasable"] is False
    assert decision["reason"]

    st, body, *_ = lab.req("GET", f"/api/gate/release?batch_no={lab.BATCH}")
    assert st == 200
    payload = json.loads(body)
    assert payload["releasable"] is False


def test_pg9_http_batch_status_endpoint_rejects_coach_after_departure(svc):
    """真实主边写口 /api/batches/{id}/status：离厂后改试压必须 400 拒写、主档零改（抓过的放行红）。"""
    lab = svc.lab
    svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")
    before = svc.batches.get_item(lab.batch_id)

    st, body, *_ = lab.req(
        "POST", f"/api/batches/{lab.batch_id}/status", {"status": "试压"}
    )
    assert st == 400
    msg = json.loads(body)["error"]
    assert "离厂" in msg or "封存" in msg

    after = svc.batches.get_item(lab.batch_id)
    assert after["status"] == svc.seal.SEALED
    assert after["updated_at"] == before["updated_at"]

    # observer 只读也不能借门闩口写
    st_ro, *_ = lab.req(
        "POST", f"/api/batches/{lab.batch_id}/status", {"status": "试压"}, role="observer"
    )
    assert st_ro == 403
