# -*- coding: utf-8 -*-
"""光伏层压台 · 行业规则册（功能题切口预留）。"""
from __future__ import annotations
from typing import Any

CHAIN = '玻璃到料 → 串焊排版 → 层压批 → 抽真空段 → 固化温区 → EL 检测 → 边框封装 → 出厂层压签'
FORBID = '硫化Tc90/生胎入模/鞣制灰碱/游丝位差/试块标养/F0杀菌/窑火入窑'
PRODUCT = 'cc-pvlamin-lab'

def rule_glasses_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """玻璃到料入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '草稿')
    return {
        "step": 1,
        "slug": 'glasses',
        "title": '玻璃到料',
        "table": 'glass_inbound',
        "status": status,
        "default_status": '草稿',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_glasses_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """玻璃到料阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_glasses_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("玻璃到料仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("玻璃到料失败档禁止签发类写口")
    return out

def rule_strings_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """串焊排版入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '试排')
    return {
        "step": 2,
        "slug": 'strings',
        "title": '串焊排版',
        "table": 'string_layout',
        "status": status,
        "default_status": '试排',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_strings_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """串焊排版阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_strings_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("串焊排版仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("串焊排版失败档禁止签发类写口")
    return out

def rule_batches_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """层压批入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '试压')
    return {
        "step": 3,
        "slug": 'batches',
        "title": '层压批',
        "table": 'lamin_batch',
        "status": status,
        "default_status": '试压',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_batches_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """层压批阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_batches_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("层压批仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("层压批失败档禁止签发类写口")
    return out

def rule_vacuums_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """抽真空段入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '待开')
    return {
        "step": 4,
        "slug": 'vacuums',
        "title": '抽真空段',
        "table": 'vacuum_segment',
        "status": status,
        "default_status": '待开',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_vacuums_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """抽真空段阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_vacuums_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("抽真空段仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("抽真空段失败档禁止签发类写口")
    return out

def rule_cures_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """固化温区入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '升温中')
    return {
        "step": 5,
        "slug": 'cures',
        "title": '固化温区',
        "table": 'cure_zone',
        "status": status,
        "default_status": '升温中',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_cures_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """固化温区阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_cures_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("固化温区仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("固化温区失败档禁止签发类写口")
    return out

def rule_els_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """EL检测入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '待测')
    return {
        "step": 6,
        "slug": 'els',
        "title": 'EL检测',
        "table": 'el_inspect',
        "status": status,
        "default_status": '待测',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_els_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """EL检测阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_els_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("EL检测仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("EL检测失败档禁止签发类写口")
    return out

def rule_frames_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """边框封装入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '未封')
    return {
        "step": 7,
        "slug": 'frames',
        "title": '边框封装',
        "table": 'frame_pack',
        "status": status,
        "default_status": '未封',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_frames_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """边框封装阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_frames_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("边框封装仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("边框封装失败档禁止签发类写口")
    return out

def rule_certs_entry(row: dict[str, Any] | None = None) -> dict[str, Any]:
    """出厂层压签入口规则：状态与邻工序对照。"""
    row = row or {}
    status = str(row.get("status") or '草稿')
    return {
        "step": 8,
        "slug": 'certs',
        "title": '出厂层压签',
        "table": 'lamin_cert',
        "status": status,
        "default_status": '草稿',
        "hint": f"{title}当前态={{status}}；主链={{CHAIN}}",
    }

def rule_certs_blockers(row: dict[str, Any] | None = None) -> list[str]:
    """出厂层压签阻断文案（基线占位，出题时钉死真门闩）。"""
    info = rule_certs_entry(row)
    out = []
    if info["status"] in {"草稿", "试硫", "试排", "试压", "试灰", "试酸"}:
        out.append("出厂层压签仍为试/草稿档，下游正式写口应拒")
    if info["status"] in {"失败"}:
        out.append("出厂层压签失败档禁止签发类写口")
    return out

def all_rule_entries() -> list[dict[str, Any]]:
    return [
        rule_glasses_entry(),
        rule_strings_entry(),
        rule_batches_entry(),
        rule_vacuums_entry(),
        rule_cures_entry(),
        rule_els_entry(),
        rule_frames_entry(),
        rule_certs_entry(),
    ]

def rules_bundle() -> dict[str, Any]:
    return {
        "product": PRODUCT,
        "chain": CHAIN,
        "forbid": FORBID,
        "entries": all_rule_entries(),
    }

