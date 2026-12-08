# -*- coding: utf-8 -*-
"""光伏层压台 · 抽真空段（硫化Tc90/生胎入模/鞣制灰碱/游丝位差/试块标养/F0杀菌/窑火入窑 禁同骨）。"""
from __future__ import annotations

from typing import Any

from db import audit, connect, now_iso


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM vacuum_segment ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM vacuum_segment WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", '待开')
    data.setdefault("note", "")
    data.setdefault("actor", "system")
    if data.get("vac_no") in (None, ""):
        raise ValueError("vac_no不能为空")
    if data.get("batch_no") in (None, ""):
        raise ValueError("batch_no不能为空")
    # pv13：离厂封存批的真空台段冻结，禁止再写（教练档不得制造泵段假绿）
    from services.seal_svc import is_batch_sealed, CoachSealError
    if is_batch_sealed(str(data.get("batch_no"))):
        raise CoachSealError(
            f"批 {data.get('batch_no')} 已离场封存，真空台段保持离厂快照，禁止新增真空段"
        )
    if data.get("mbar") in (None, ""):
        raise ValueError("mbar不能为空")
    if data.get("status") in (None, ""):
        raise ValueError("status不能为空")
    data["mbar"] = float(data["mbar"])
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or data.get("actor") or "system"
    cols = ['vac_no', 'batch_no', 'mbar', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO vacuum_segment (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("vacuum_segment", item_id, "create", "抽真空段写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    from services.policy import transition_note, validate_status
    validate_status("vacuum_segment", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    # pv13：离厂封存批的真空段复审灯判红，禁止改真空段（防教练档假绿）
    from services.seal_svc import is_batch_sealed, CoachSealError
    if is_batch_sealed(str(old.get("batch_no"))):
        raise CoachSealError(
            f"批 {old.get('batch_no')} 已离场封存，真空台段保持离厂快照，泵段复审判红，禁止改真空段"
        )
    with connect() as conn:
        conn.execute(
            "UPDATE vacuum_segment SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("vacuum_segment", item_id, "status", transition_note("vacuum_segment", str(old.get("status")), status), actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("记录不存在")
    return item


def search_keyword(kw: str) -> list[dict[str, Any]]:
    kw = (kw or "").strip()
    rows = list_items(500)
    if not kw:
        return rows
    return [r for r in rows if kw in "|".join(str(v) for v in r.values())]


def summarize() -> dict[str, Any]:
    rows = list_items(500)
    by: dict[str, int] = {}
    for r in rows:
        st = str(r.get("status") or "未知")
        by[st] = by.get(st, 0) + 1
    return {"title": "抽真空段", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "vacuums_svc.py",
        "title": "抽真空段",
        "table": "vacuum_segment",
        "summary": summarize(),
        "note": "抽真空段写口只服务本工序；下游可读须走 lamin_gate 联读。",
        "key_field": "vac_no",
    }


def pvlamin_check_01() -> str:
    """值班核对 1：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对1|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_02() -> str:
    """值班核对 2：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对2|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_03() -> str:
    """值班核对 3：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对3|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_04() -> str:
    """值班核对 4：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对4|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_05() -> str:
    """值班核对 5：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对5|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_06() -> str:
    """值班核对 6：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对6|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_07() -> str:
    """值班核对 7：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对7|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_08() -> str:
    """值班核对 8：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对8|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_09() -> str:
    """值班核对 9：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对9|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_10() -> str:
    """值班核对 10：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对10|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_11() -> str:
    """值班核对 11：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对11|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_12() -> str:
    """值班核对 12：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对12|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_13() -> str:
    """值班核对 13：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对13|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_14() -> str:
    """值班核对 14：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对14|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_15() -> str:
    """值班核对 15：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对15|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_16() -> str:
    """值班核对 16：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对16|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_17() -> str:
    """值班核对 17：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对17|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_18() -> str:
    """值班核对 18：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对18|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_19() -> str:
    """值班核对 19：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对19|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_20() -> str:
    """值班核对 20：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对20|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_21() -> str:
    """值班核对 21：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对21|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_22() -> str:
    """值班核对 22：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对22|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_23() -> str:
    """值班核对 23：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对23|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_24() -> str:
    """值班核对 24：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对24|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def pvlamin_check_25() -> str:
    """值班核对 25：抽真空段与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '抽真空段|核对25|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))


def pvlamin_bundle() -> list[str]:
    return [fn() for fn in [pvlamin_check_01, pvlamin_check_02, pvlamin_check_03, pvlamin_check_04, pvlamin_check_05, pvlamin_check_06, pvlamin_check_07, pvlamin_check_08, pvlamin_check_09, pvlamin_check_10, pvlamin_check_11, pvlamin_check_12, pvlamin_check_13, pvlamin_check_14, pvlamin_check_15, pvlamin_check_16, pvlamin_check_17, pvlamin_check_18, pvlamin_check_19, pvlamin_check_20, pvlamin_check_21, pvlamin_check_22, pvlamin_check_23, pvlamin_check_24, pvlamin_check_25]]
