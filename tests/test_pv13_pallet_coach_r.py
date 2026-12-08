# -*- coding: utf-8 -*-
"""争用 · 同托盘两名工艺并发改教练，至多一路被挡。

门闩按托盘串行（每托盘一把锁 + sqlite 即时事务）：
  - 两路旁路影子都干净落地，主层压批席零改，无 OperationalError/死锁；
  - 至多一路在锁上等待（另一路直通）；
  - 主边两路都干净拒写，留两条零改档血缘，不产生影子；
  - 锁按托盘隔离，不跨托盘误伤；
  - 争用结束后离厂戳不揭、真空台仍是离厂快照。
"""
from __future__ import annotations

import json
import threading


def _depart(svc):
    lab = svc.lab
    svc.seal.depart_pallet(lab.PALLET, lab.BATCH, lab.REASON, "dispatcher")


def test_pg9_parallel_shadow_serializes_at_most_one_blocked(svc):
    lab = svc.lab
    coach = svc.coach
    _depart(svc)
    coach._LOCK_WAITS.clear()

    entered = threading.Event()
    release = threading.Event()

    def hook(pallet):
        if pallet == lab.PALLET and not entered.is_set():
            entered.set()
            release.wait(timeout=5)

    coach._hold_hook = hook
    errors: list[Exception] = []
    threads = []

    def fire(idx):
        try:
            coach.request_shadow(lab.PALLET, lab.BATCH, "试压", f"tech{idx}", intent=f"race-{idx}")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    for i in (1, 2):
        t = threading.Thread(target=fire, args=(i,))
        threads.append(t)
        t.start()

    assert entered.wait(timeout=5), "首个线程未进入临界区"
    deadline = 0
    while coach._LOCK_WAITS.get(lab.PALLET, 0) < 1 and deadline < 50:
        threading.Event().wait(0.05)
        deadline += 1
    release.set()
    for t in threads:
        t.join(timeout=10)

    coach._hold_hook = None
    assert not errors, f"并发出现未处理异常: {errors!r}"
    assert coach._LOCK_WAITS.get(lab.PALLET, 0) <= 1, "同托盘并发只能有一路在锁上等待"
    assert all(not t.is_alive() for t in threads)

    with svc.db.connect() as conn:
        n_shadow = conn.execute(
            "SELECT COUNT(*) c FROM coach_shadow WHERE pallet_no=? AND intended_status='试压'",
            (lab.PALLET,),
        ).fetchone()["c"]
        status = conn.execute(
            "SELECT status FROM lamin_batch WHERE id=?", (lab.batch_id,)
        ).fetchone()["status"]
    assert n_shadow == 2
    assert status == svc.seal.SEALED


def test_pg9_parallel_main_edge_both_cleanly_rejected(svc):
    lab = svc.lab
    _depart(svc)
    outcomes: list[str] = []
    lock = threading.Lock()

    def fire(idx):
        try:
            svc.coach.request_main_edge(lab.batch_id, "试压", f"tech{idx}")
            with lock:
                outcomes.append("unexpected-ok")
        except svc.seal.CoachSealError:
            with lock:
                outcomes.append("rejected")
        except Exception as exc:  # noqa: BLE001
            with lock:
                outcomes.append(f"error:{type(exc).__name__}")

    threads = [threading.Thread(target=fire, args=(i,)) for i in (1, 2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert sorted(outcomes) == ["rejected", "rejected"]

    with svc.db.connect() as conn:
        status = conn.execute(
            "SELECT status, updated_at FROM lamin_batch WHERE id=?", (lab.batch_id,)
        ).fetchone()
        n_lineage = conn.execute(
            "SELECT COUNT(*) c FROM seal_lineage WHERE pallet_no=? AND lineage_edge='主边教练拒写' AND mutation='零改档'",
            (lab.PALLET,),
        ).fetchone()["c"]
        n_shadow = conn.execute(
            "SELECT COUNT(*) c FROM coach_shadow WHERE pallet_no=?", (lab.PALLET,)
        ).fetchone()["c"]
    assert status["status"] == svc.seal.SEALED
    assert n_lineage == 2
    assert n_shadow == 0


def test_pg9_parallel_http_two_sessions_shadow(svc):
    lab = svc.lab
    _depart(svc)
    results: list[tuple] = []
    rlock = threading.Lock()

    def fire(token, idx):
        from http_core import handle
        st, body, *_ = handle(
            "POST",
            "/api/gate/coach-shadow",
            {"pallet_no": lab.PALLET, "batch_no": lab.BATCH, "status": "试压", "intent": f"http-race-{idx}"},
            {},
            {"X-Pvlamin-Token": token},
        )
        with rlock:
            results.append((st, json.loads(body)))

    import auth
    t1 = threading.Thread(target=fire, args=(auth.login("dispatcher", "pvlamin"), 1))
    t2 = threading.Thread(target=fire, args=(auth.login("dispatcher", "pvlamin"), 2))
    t1.start(); t2.start()
    t1.join(timeout=10); t2.join(timeout=10)

    assert len(results) == 2
    assert all(st == 200 for st, _ in results)

    with svc.db.connect() as conn:
        n = conn.execute(
            "SELECT COUNT(*) c FROM coach_shadow WHERE pallet_no=? AND intended_status='试压'",
            (lab.PALLET,),
        ).fetchone()["c"]
        status = conn.execute(
            "SELECT status FROM lamin_batch WHERE id=?", (lab.batch_id,)
        ).fetchone()["status"]
    assert n == 2
    assert status == svc.seal.SEALED


def test_pg9_lock_scoped_per_pallet_no_cross_blocking(svc):
    lab = svc.lab
    other = svc.batches.create_item(
        {"batch_no": "BAT-OTHER", "layout_no": "LAYO-PG9", "stack_pcs": 12, "status": "正式", "note": "other"},
        "dispatcher",
    )
    _depart(svc)

    pg9_lock = svc.coach._pallet_lock(lab.PALLET)
    pg9_lock.acquire()
    try:
        updated = svc.batches.update_status(int(other["id"]), "试压", "dispatcher")
        assert updated["status"] == "试压"
    finally:
        pg9_lock.release()

    assert svc.batches.get_item(lab.batch_id)["status"] == svc.seal.SEALED


def test_pg9_stamp_and_vacuum_snapshot_survive_contention(svc):
    lab = svc.lab
    _depart(svc)
    threads = []

    def shadow(idx):
        svc.coach.request_shadow(lab.PALLET, lab.BATCH, "试压", f"tech{idx}")

    def main_edge(idx):
        try:
            svc.coach.request_main_edge(lab.batch_id, "试压", f"tech{idx}")
        except svc.seal.CoachSealError:
            pass

    for i in range(2):
        threads.append(threading.Thread(target=shadow, args=(i,)))
        threads.append(threading.Thread(target=main_edge, args=(i,)))
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    with svc.db.connect() as conn:
        n_depart = conn.execute(
            "SELECT COUNT(*) c FROM pallet_departure WHERE pallet_no=? AND seal_stamp IS NOT NULL",
            (lab.PALLET,),
        ).fetchone()["c"]
    assert n_depart == 1
    vac = svc.vacuums.get_item(lab.vac_id)
    assert vac["status"] == "已完成"
    assert vac["note"] == "pg9-vac"
