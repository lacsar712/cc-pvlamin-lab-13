# -*- coding: utf-8 -*-
"""离厂封存席 · 托盘离场封存与教练门闩（pv13）。

规矩：
  - 离场封存三件套（离场导出条 / 批历程交接册 / 泵段复审附页）同打一个封存戳，单事务原子落库；
  - 离厂后正式批不得改成试压教练；主边教练写一律同事务拒写、主档零改，只留零改档血缘边；
  - 教练改档意图只能进旁路 coach_shadow（只读历史层），不得污染现行读引用；
  - 离厂戳不揭：重复离场拒绝，戳记保留。
"""
from __future__ import annotations

from typing import Any

from db import audit, connect, now_iso

#: 离厂封存态（正式批离场后的主边状态，冻结快照）
SEALED = "已封"

#: 教练/练习态集合（规则册里的试/草稿档）
COACH_STATUSES = {"试压", "草稿", "试排", "试硫", "试灰", "试酸"}

ARTIFACT_EXPORT = "离场导出条"
ARTIFACT_HANDOFF = "批历程交接册"
ARTIFACT_PUMP = "泵段复审附页"


class CoachSealError(ValueError):
    """离厂封存门闩拒绝：写口不得越过离厂戳。"""


# --------------------------------------------------------------------------- #
# 只读判定
# --------------------------------------------------------------------------- #
def get_departure_by_batch(conn, batch_no: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM pallet_departure WHERE batch_no=? ORDER BY id DESC LIMIT 1",
        (batch_no,),
    ).fetchone()
    return dict(row) if row else None


def is_batch_sealed(batch_no: str) -> bool:
    if not batch_no:
        return False
    with connect() as conn:
        return get_departure_by_batch(conn, str(batch_no)) is not None


def sealed_pallet_of(batch_no: str) -> str | None:
    with connect() as conn:
        dep = get_departure_by_batch(conn, str(batch_no))
    return dep["pallet_no"] if dep else None


def has_coach_shadow(batch_no: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM coach_shadow WHERE batch_no=?",
            (batch_no,),
        ).fetchone()
    return int(row["c"]) > 0


def coach_lamp_on(batch_no: str) -> bool:
    """层压批席教练灯：仅未离场且主边处于教练/练习态才亮；离厂后永不亮。"""
    with connect() as conn:
        row = conn.execute(
            "SELECT status FROM lamin_batch WHERE batch_no=? ORDER BY id DESC LIMIT 1",
            (batch_no,),
        ).fetchone()
        if row is None:
            return False
        if get_departure_by_batch(conn, str(batch_no)) is not None:
            return False
    return str(row["status"]) in COACH_STATUSES


def list_seals() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM pallet_departure ORDER BY id DESC LIMIT 200"
        ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["coach_lamp_on"] = False  # 离场批教练灯一律不亮
            item["coach_shadow_count"] = conn.execute(
                "SELECT COUNT(*) AS c FROM coach_shadow WHERE pallet_no=?",
                (item["pallet_no"],),
            ).fetchone()["c"]
            item["pump_green"] = False  # 离场批真空段冻结，复审灯不得假绿
            out.append(item)
    return out


# --------------------------------------------------------------------------- #
# 内部插入（_insert_pump_review 为 all-or-nothing 测试预留的可打断缝）
# --------------------------------------------------------------------------- #
def _insert_pump_review(conn, pallet_no, batch_no, vac_no, stamp, status, actor) -> None:
    conn.execute(
        """INSERT INTO pump_review
           (pallet_no, batch_no, vac_no, seal_stamp, snapshot_status, coach_pending, detail, actor, created_at)
           VALUES (?,?,?,?,?,0,?,?,?)""",
        (pallet_no, batch_no, vac_no, stamp, status, "离厂真空段快照封存", actor, stamp),
    )


def _immediate_conn():
    """开即时事务连接（autocommit 模式下手工 BEGIN IMMEDIATE，写入串行化）。"""
    conn = connect()
    conn.isolation_level = None
    conn.execute("BEGIN IMMEDIATE")
    return conn


# --------------------------------------------------------------------------- #
# 离场封存：三件套同戳、单事务原子
# --------------------------------------------------------------------------- #
def depart_pallet(pallet_no: str, batch_no: str, reason: str, actor: str) -> dict[str, Any]:
    if not pallet_no:
        raise CoachSealError("pallet_no 不能为空")
    if not batch_no:
        raise CoachSealError("batch_no 不能为空")
    reason = reason or "托盘离场封存"

    conn = _immediate_conn()
    try:
        existing = conn.execute(
            "SELECT id, seal_stamp FROM pallet_departure WHERE pallet_no=?",
            (pallet_no,),
        ).fetchone()
        if existing is not None:
            # 离厂戳不揭：拒绝重复封存，事务内零写入后回滚
            raise CoachSealError(f"托盘 {pallet_no} 已封存离厂，离厂戳不可揭")

        batch = conn.execute(
            "SELECT id, status FROM lamin_batch WHERE batch_no=? ORDER BY id DESC LIMIT 1",
            (batch_no,),
        ).fetchone()
        if batch is None:
            raise CoachSealError(f"层压批 {batch_no} 不存在，无法封存")
        batch_id = int(batch["id"])

        vac = conn.execute(
            "SELECT vac_no, status FROM vacuum_segment WHERE batch_no=? ORDER BY id DESC LIMIT 1",
            (batch_no,),
        ).fetchone()
        vac_no = vac["vac_no"] if vac else None
        vac_status = vac["status"] if vac else "无真空段"

        stamp = now_iso()

        # 1) 离场导出条
        conn.execute(
            """INSERT INTO pallet_departure
               (pallet_no, batch_no, seal_stamp, reason, actor, created_at)
               VALUES (?,?,?,?,?,?)""",
            (pallet_no, batch_no, stamp, reason, actor, stamp),
        )
        # 2) 批历程交接册
        conn.execute(
            """INSERT INTO batch_handoff
               (pallet_no, batch_no, batch_id, seal_stamp, snapshot_status, detail, actor, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (pallet_no, batch_no, batch_id, stamp, str(batch["status"]),
             "批历程交接册·离厂快照", actor, stamp),
        )
        # 3) 泵段复审附页（可打断缝：失败则整笔回滚）
        _insert_pump_review(conn, pallet_no, batch_no, vac_no, stamp, vac_status, actor)

        # 主边批档冻结为离厂封存态
        conn.execute(
            "UPDATE lamin_batch SET status=?, updated_at=? WHERE id=?",
            (SEALED, stamp, batch_id),
        )
        # 封存缘由写入层压证详情（保留原详情，追加封存条）
        cert_rows = conn.execute(
            "SELECT id, note FROM lamin_cert WHERE batch_no=?",
            (batch_no,),
        ).fetchall()
        for c in cert_rows:
            old_note = c["note"] or ""
            new_note = (old_note + " | 封存缘由:" + reason) if old_note else ("封存缘由:" + reason)
            conn.execute(
                "UPDATE lamin_cert SET note=?, updated_at=? WHERE id=?",
                (new_note, stamp, c["id"]),
            )

        # 离厂戳血缘边（与主边批档同源，可跨表联查）
        conn.execute(
            """INSERT INTO seal_lineage
               (pallet_no, batch_id, seal_stamp, lineage_edge, mutation, detail, actor, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (pallet_no, batch_id, stamp, "离厂戳", "封存",
             "主边批档与离厂戳同事务双写", actor, stamp),
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()

    audit("pallet_departure", batch_id, "depart", f"{pallet_no} 离厂封存·封存戳 {stamp}", actor)
    return {
        "seal_no": pallet_no,
        "pallet_no": pallet_no,
        "batch_no": batch_no,
        "batch_id": batch_id,
        "status": SEALED,
        "seal_stamp": stamp,
        "reason": reason,
        "artifacts": [
            {"kind": ARTIFACT_EXPORT, "seal_stamp": stamp},
            {"kind": ARTIFACT_HANDOFF, "seal_stamp": stamp},
            {"kind": ARTIFACT_PUMP, "seal_stamp": stamp},
        ],
    }


def append_rejected_main_edge(pallet_no: str, batch_id: int, stamp: str, intended: str, actor: str) -> None:
    """主边拒写留痕：零改档血缘边，独立事务（拒写事务已回滚）。"""
    with connect() as conn:
        conn.execute(
            """INSERT INTO seal_lineage
               (pallet_no, batch_id, seal_stamp, lineage_edge, mutation, detail, actor, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (pallet_no, batch_id, stamp, "主边教练拒写", "零改档",
             f"离场后改教练({intended})被同事务拒写，主边批档零改", actor, now_iso()),
        )
        conn.commit()
    audit("seal_lineage", batch_id, "coach-reject", f"{pallet_no} 主边教练拒写·零改档", actor)
