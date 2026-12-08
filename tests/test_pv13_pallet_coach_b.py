# -*- coding: utf-8 -*-
"""乙路 · 教练改档意图写入旁路账册：双写两轨练习影子条。

主层压批席仍离厂态；追溯服务只读离厂批集合，教练影子进只读历史层。
钉死「泵段复审灯误认教练档可改真空段假绿」：
  1. 教练意图只落 coach_shadow，主 lamin_batch 零改；
  2. 现行读引用（gate snapshot / list / 追溯集合）不含教练影子；
  3. 泵段复审灯对离厂+教练影子判红，真空段写口对该批拒改（不得假绿）；
  4. 固化温区席继续引用离厂批集合；
  5. 半修证详情封存条救不了泵段假绿：证笺封存与泵段门闩各自独立。
"""
from __future__ import annotations

import json

import pytest


def _depart(svc):
    lab = svc.lab
    return svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")


def test_pg9_coach_intent_writes_shadow_keeps_main_sealed(svc):
    lab = svc.lab
    _depart(svc)
    before = svc.batches.get_item(lab.batch_id)
    shadow = svc.coach.request_shadow(lab.PALLET, lab.BATCH, "试压", "dispatcher", intent="离场后教练试压练习")

    assert shadow["pallet_no"] == lab.PALLET
    assert shadow["batch_no"] == lab.BATCH
    assert shadow["intended_status"] == "试压"
    assert shadow["layer"] == "只读历史层"

    after = svc.batches.get_item(lab.batch_id)
    assert after["status"] == svc.seal.SEALED
    assert after["updated_at"] == before["updated_at"]

    with svc.db.connect() as conn:
        n_shadow = conn.execute(
            "SELECT COUNT(*) c FROM coach_shadow WHERE pallet_no=? AND batch_no=? AND intended_status='试压'",
            (lab.PALLET, lab.BATCH),
        ).fetchone()["c"]
        n_lineage = conn.execute(
            "SELECT COUNT(*) c FROM seal_lineage WHERE pallet_no=? AND lineage_edge='旁路教练影子'",
            (lab.PALLET,),
        ).fetchone()["c"]
    assert n_shadow == 1
    assert n_lineage == 1


def test_pg9_shadow_excluded_from_current_reads(svc):
    lab = svc.lab
    _depart(svc)
    svc.coach.request_shadow(lab.PALLET, lab.BATCH, "试压", "dispatcher")

    listed = svc.batches.list_items()
    assert all(r["status"] != "试压" or r["batch_no"] != lab.BATCH for r in listed)

    snap = svc.gate.snapshot(lab.BATCH)
    snap_statuses = {r["batch_no"]: r["status"] for r in snap["pages"]["batches"]}
    assert snap_statuses.get(lab.BATCH) == svc.seal.SEALED
    assert "coach_shadow" not in snap["pages"]

    current = {b["batch_no"]: b["status"] for b in svc.gate.traceable_batches()}
    assert lab.BATCH in current
    assert current[lab.BATCH] == svc.seal.SEALED
    history = svc.gate.coach_shadow_history()
    assert history and all(s["layer"] == "只读历史层" for s in history)


def test_pg9_pump_review_lamp_red_and_vacuum_write_blocked(svc):
    lab = svc.lab
    _depart(svc)
    svc.coach.request_shadow(lab.PALLET, lab.BATCH, "试压", "dispatcher")

    lamp = svc.gate.pump_review_lamp(lab.BATCH)
    assert lamp["green"] is False
    assert lamp["reason"]

    with pytest.raises(svc.seal.CoachSealError):
        svc.vacuums.update_status(lab.vac_id, "试压", "dispatcher")
    with pytest.raises(svc.seal.CoachSealError):
        svc.vacuums.create_item(
            {"vac_no": "VAC-PG9-X", "batch_no": lab.BATCH, "mbar": 1.0, "status": "试压"},
            "dispatcher",
        )

    vac = svc.vacuums.get_item(lab.vac_id)
    assert vac["status"] == "已完成"

    st, body, *_ = lab.req("GET", f"/api/gate/pump-review?batch_no={lab.BATCH}")
    payload = json.loads(body)
    assert st == 200 and payload["green"] is False
    st2, body2, *_ = lab.req("POST", f"/api/vacuums/{lab.vac_id}/status", {"status": "试压"})
    assert st2 == 400
    msg = json.loads(body2)["error"]
    assert "离厂" in msg or "封存" in msg


def test_pg9_cure_zone_keeps_referencing_departed_set(svc):
    lab = svc.lab
    _depart(svc)
    svc.coach.request_shadow(lab.PALLET, lab.BATCH, "试压", "dispatcher")

    zones = [z for z in svc.cures.list_items() if z["batch_no"] == lab.BATCH]
    assert zones and zones[0]["status"] == "已完成"

    snap = svc.gate.snapshot(lab.BATCH)
    cure_rows = [r for r in snap["pages"]["cures"] if r["batch_no"] == lab.BATCH]
    assert cure_rows and cure_rows[0]["zone_no"] == "ZONE-PG9"
    assert any(b["batch_no"] == lab.BATCH for b in svc.gate.traceable_batches())


def test_pg9_cert_seal_note_does_not_save_pump_red(svc):
    lab = svc.lab
    _depart(svc)
    cert = svc.certs.get_item(lab.cert_id)
    assert lab.REASON in (cert["note"] or "")

    svc.coach.request_shadow(lab.PALLET, lab.BATCH, "试压", "dispatcher")
    assert svc.gate.pump_review_lamp(lab.BATCH)["green"] is False
    with pytest.raises(svc.seal.CoachSealError):
        svc.vacuums.update_status(lab.vac_id, "试压", "dispatcher")


def test_pg9_shadow_endpoint_http_dual_track(svc):
    lab = svc.lab
    _depart(svc)
    st, body, *_ = lab.req(
        "POST",
        "/api/gate/coach-shadow",
        {"pallet_no": lab.PALLET, "batch_no": lab.BATCH, "status": "试压", "intent": "练习"},
    )
    payload = json.loads(body)
    assert st == 200 and payload["item"]["layer"] == "只读历史层"

    st_ro, body_ro, *_ = lab.req(
        "POST",
        "/api/gate/coach-shadow",
        {"pallet_no": lab.PALLET, "batch_no": lab.BATCH, "status": "试压"},
        role="observer",
    )
    assert st_ro == 403
