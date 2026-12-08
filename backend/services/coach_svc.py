# -*- coding: utf-8 -*-
"""教练改档门闩 · 离厂后两轨（pv13）。

甲路（主边）：离厂后改教练 -> 同事务拒写、主档零改，留零改档血缘边。
乙路（旁路）：教练意图写 coach_shadow（只读历史层）+ 旁路血缘边，主 lamin_batch 零改。

并发：按托盘串行。每托盘一把可重入锁，配合 sqlite BEGIN IMMEDIATE，
保证同托盘双会话并发时至多一路在锁上等待、无数据库锁异常、不跨托盘误伤。
"""
from __future__ import annotations

import threading
from typing import Any

from db import audit, connect, now_iso
from services.seal_svc import CoachSealError, SEALED, get_departure_by_batch

#: 每托盘一把锁（同一进程内的双会话由 waitress 线程承载）
_PALLET_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()

#: 测试缝：在每托盘临界区内回调（用于确定性复现「一路等待」）
_hold_hook = None
#: 统计每个托盘有多少线程在锁上等待（断言「至多一路被挡」）
_LOCK_WAITS: dict[str, int] = {}
_WAITS_GUARD = threading.Lock()

SHADOW_LAYER = "只读历史层"


def _pallet_lock(pallet_no: str) -> threading.RLock:
    with _LOCKS_GUARD:
        lock = _PALLET_LOCKS.get(pallet_no)
        if lock is None:
            lock = threading.RLock()
            _PALLET_LOCKS[pallet_no] = lock
        return lock


class _PalletGuard:
    """按托盘临界区：记录等待次数，进入后调用测试缝。"""

    def __init__(self, pallet_no: str):
        self.pallet_no = pallet_no
        self.lock = _pallet_lock(pallet_no)
        self.waited = False

    def __enter__(self):
        if self.lock.acquire(blocking=False):
            self.waited = False
        else:
            self.waited = True
            with _WAITS_GUARD:
                _LOCK_WAITS[self.pallet_no] = _LOCK_WAITS.get(self.pallet_no, 0) + 1
            self.lock.acquire()
        hook = globals().get("_hold_hook")
        if callable(hook):
            hook(self.pallet_no)
        return self

    def __exit__(self, exc_type, exc, tb):
        self.lock.release()
        return False


def _pallet_of_batch(conn, batch_no: str) -> str | None:
    dep = get_departure_by_batch(conn, str(batch_no))
    return dep["pallet_no"] if dep else None


# --------------------------------------------------------------------------- #
# 甲路：主边教练写（离厂即拒，零改档）
# --------------------------------------------------------------------------- #
def request_main_edge(batch_id: int, intended_status: str, actor: str) -> dict[str, Any]:
    if not intended_status:
        raise CoachSealError("目标状态不能为空")
    with connect() as conn:
        conn.isolation_level = None
        row = conn.execute(
            "SELECT id, batch_no, status FROM lamin_batch WHERE id=?",
            (int(batch_id),),
        ).fetchone()
        if row is None:
            raise CoachSealError("层压批记录不存在")
        batch_no = row["batch_no"]
        dep = get_departure_by_batch(conn, batch_no)

    if dep is None:
        # 未离场：回到普通状态写口（不在离厂门闩管辖内）
        from services import batches_svc
        return batches_svc.update_status(int(batch_id), intended_status, actor)

    pallet_no = dep["pallet_no"]
    # 已离场：主边唯一咽喉 batches_svc.update_status 会同事务拒写、主档零改并留零改档血缘。
    # 经托盘锁串行，保证同托盘双会话并发时的争用语义。
    with _PalletGuard(pallet_no):
        from services import batches_svc
        return batches_svc.update_status(int(batch_id), intended_status, actor)


# --------------------------------------------------------------------------- #
# 乙路：旁路教练影子（双写两轨，只读历史层）
# --------------------------------------------------------------------------- #
def request_shadow(pallet_no: str, batch_no: str, intended_status: str, actor: str,
                   intent: str = "") -> dict[str, Any]:
    if not pallet_no:
        raise CoachSealError("pallet_no 不能为空")
    if not intended_status:
        raise CoachSealError("目标状态不能为空")

    with _PalletGuard(pallet_no):
        with connect() as conn:
            conn.isolation_level = None
            dep = get_departure_by_batch(conn, str(batch_no))
            if dep is None:
                raise CoachSealError(
                    f"批 {batch_no} 尚未离场封存；教练旁路账册仅承接离场后的练习意图"
                )
            if dep["pallet_no"] != pallet_no:
                raise CoachSealError("托盘号与离厂批不匹配，拒绝旁路教练写")
            stamp = dep["seal_stamp"]
            batch = conn.execute(
                "SELECT id, status FROM lamin_batch WHERE batch_no=? ORDER BY id DESC LIMIT 1",
                (batch_no,),
            ).fetchone()
            if batch is None or batch["status"] != SEALED:
                raise CoachSealError("离厂批主边状态异常，拒绝旁路教练写")
            batch_id = int(batch["id"])

            conn.execute("BEGIN IMMEDIATE")
            try:
                cur = conn.execute(
                    "INSERT INTO coach_shadow(pallet_no, batch_no, intended_status, layer, intent, actor, created_at) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (pallet_no, batch_no, intended_status, SHADOW_LAYER,
                     intent or "离场后教练试压练习", actor, now_iso()),
                )
                shadow_id = int(cur.lastrowid)
                conn.execute(
                    """INSERT INTO seal_lineage
                       (pallet_no, batch_id, seal_stamp, lineage_edge, mutation, detail, actor, created_at)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (pallet_no, batch_id, stamp, "旁路教练影子", "主档零改",
                     f"教练意图({intended_status})入旁路只读历史层，不污染现行读", actor, now_iso()),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

    audit("coach_shadow", shadow_id, "coach-shadow", f"{pallet_no} 旁路教练影子 {intended_status}", actor)
    return {
        "id": shadow_id,
        "pallet_no": pallet_no,
        "batch_no": batch_no,
        "intended_status": intended_status,
        "layer": SHADOW_LAYER,
        "intent": intent or "离场后教练试压练习",
        "actor": actor,
    }


def list_shadows(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM coach_shadow ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]
