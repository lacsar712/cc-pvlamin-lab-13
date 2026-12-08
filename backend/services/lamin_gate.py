# -*- coding: utf-8 -*-
"""联读门闩 · 光伏层压台。"""
from __future__ import annotations
from typing import Any
from db import connect

from services.seal_svc import COACH_STATUSES, SEALED


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "glasses": conn.execute("SELECT * FROM glass_inbound ORDER BY id DESC LIMIT 8").fetchall(),
        "strings": conn.execute("SELECT * FROM string_layout ORDER BY id DESC LIMIT 8").fetchall(),
        "batches": conn.execute("SELECT * FROM lamin_batch ORDER BY id DESC LIMIT 8").fetchall(),
        "vacuums": conn.execute("SELECT * FROM vacuum_segment ORDER BY id DESC LIMIT 8").fetchall(),
        "cures": conn.execute("SELECT * FROM cure_zone ORDER BY id DESC LIMIT 8").fetchall(),
        "els": conn.execute("SELECT * FROM el_inspect ORDER BY id DESC LIMIT 8").fetchall(),
        "frames": conn.execute("SELECT * FROM frame_pack ORDER BY id DESC LIMIT 8").fetchall(),
        "certs": conn.execute("SELECT * FROM lamin_cert ORDER BY id DESC LIMIT 8").fetchall(),
        }
        seals = conn.execute(
            "SELECT pallet_no, batch_no, seal_stamp, reason, created_at FROM pallet_departure ORDER BY id DESC LIMIT 20"
        ).fetchall()
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    from services.rules import rules_bundle
    return {
        "ref": ref,
        "pages": out,
        "rules": rules_bundle(),
        # pv13：封存席只读展示；教练影子不进入 pages 现行读
        "seals": [dict(r) for r in seals],
        "coach_lamps": {r["batch_no"]: False for r in seals},
        "readiness": {
            "summary_zh": "联读齐套概览（离厂封存批冻结快照，教练影子入只读历史层）",
            "checks": checks,
        },
    }


def release_decision(batch_no: str) -> dict[str, Any]:
    """闸口放行判定：教练/试压批与已离厂批均不得放行扫码。"""
    batch_no = str(batch_no or "")
    with connect() as conn:
        row = conn.execute(
            "SELECT status FROM lamin_batch WHERE batch_no=? ORDER BY id DESC LIMIT 1",
            (batch_no,),
        ).fetchone()
        if row is None:
            return {"batch_no": batch_no, "releasable": False, "reason": "层压批不存在"}
        status = str(row["status"])
        from services.seal_svc import get_departure_by_batch
        dep = get_departure_by_batch(conn, batch_no)
    if dep is not None:
        return {
            "batch_no": batch_no,
            "releasable": False,
            "reason": f"托盘 {dep['pallet_no']} 已离场封存，离厂戳不揭，禁止放行",
            "status": status,
        }
    if status in COACH_STATUSES:
        return {
            "batch_no": batch_no,
            "releasable": False,
            "reason": f"层压批处于{status}教练/练习档，教练扫码闸不放行",
            "status": status,
        }
    return {"batch_no": batch_no, "releasable": True, "reason": "", "status": status}


def pump_review_lamp(batch_no: str) -> dict[str, Any]:
    """泵段复审灯：离厂批一律判红；若有教练影子则点明教练档不得改真空段。"""
    batch_no = str(batch_no or "")
    with connect() as conn:
        from services.seal_svc import get_departure_by_batch
        dep = get_departure_by_batch(conn, batch_no)
        if dep is None:
            return {"batch_no": batch_no, "green": True, "reason": "", "sealed": False}
        shadow_n = conn.execute(
            "SELECT COUNT(*) AS c FROM coach_shadow WHERE batch_no=?",
            (batch_no,),
        ).fetchone()["c"]
    reason = (
        f"离厂批存在 {shadow_n} 条教练影子，教练档不得改真空段，泵段复审判红（真空台保持离厂快照）"
        if shadow_n else "批已离场封存，真空台段冻结为离厂快照，泵段复审判红"
    )
    return {
        "batch_no": batch_no,
        "green": False,
        "reason": reason,
        "sealed": True,
        "coach_shadow_count": int(shadow_n),
    }


def traceable_batches(limit: int = 200) -> list[dict[str, Any]]:
    """追溯服务现行读集合：只取主边 lamin_batch（含离厂封存批），教练影子不入。"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, batch_no, layout_no, status, updated_at FROM lamin_batch ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def coach_shadow_history(limit: int = 200) -> list[dict[str, Any]]:
    """教练影子只读历史层（独立于现行读引用）。"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM coach_shadow ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"]:
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试硫", "试排", "试压", "试灰", "试酸", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '光伏层压台', "triage": t, "chain": '玻璃到料 → 串焊排版 → 层压批 → 抽真空段 → 固化温区 → EL 检测 → 边框封装 → 出厂层压签', "rules": rules_bundle()}
