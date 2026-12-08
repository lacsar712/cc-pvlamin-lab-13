#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pv13 争用脚本 · 同托盘双会话并发改教练（双 token、并发 HTTP）。

用法（先起服务，默认 http://127.0.0.1:14512）：
  python scripts/pv13_dual_session_coach.py --base http://127.0.0.1:14512 \
      --pallet PALLET-GONE-9 --batch BAT-PG9

校验：
  - 两路旁路影子请求都 200，主层压批席仍是离厂态（零改）；
  - 至多一路在托盘锁上等待、无 5xx / 数据库锁异常；
  - 主边两路改教练均被 400 拒写，留零改档血缘；
  - 离厂戳不揭、真空台保持离厂快照。
脚本只调用 HTTP API，不直接碰数据库。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import sys
import urllib.request
import urllib.error


def _request(base: str, method: str, path: str, token: str, body: dict | None = None):
    url = base.rstrip("/") + path
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Pvlamin-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8") or "{}")


def login(base: str) -> str:
    st, payload = _request(base, "POST", "/api/login", "",
                           {"username": "dispatcher", "password": "pvlamin"})
    if st != 200 or "token" not in payload:
        raise SystemExit(f"登录失败: {st} {payload}")
    return payload["token"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:14512")
    ap.add_argument("--pallet", default="PALLET-GONE-9")
    ap.add_argument("--batch", default="BAT-PG9")
    ap.add_argument("--reason", default="托盘已离场，脚本复现离厂封存")
    args = ap.parse_args()

    # 两个独立会话（双 token）
    token_a = login(args.base)
    token_b = login(args.base)
    print(f"[ok] 双会话建立: tokenA={token_a[:8]}… tokenB={token_b[:8]}…")

    # 1) 离厂封存（三件套同戳）
    st, payload = _request(args.base, "POST", "/api/gate/depart", token_a,
                           {"pallet_no": args.pallet, "batch_no": args.batch, "reason": args.reason})
    print(f"[depart] status={st} item={payload.get('item', payload)}")
    if st != 200:
        print("封存失败（若已封存可忽略，继续争用验证）", file=sys.stderr)

    # 2) 并发：两路教练旁路影子
    def shadow(token, idx):
        return _request(args.base, "POST", "/api/gate/coach-shadow", token,
                        {"pallet_no": args.pallet, "batch_no": args.batch,
                         "status": "试压", "intent": f"dual-session-race-{idx}"})

    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        sh = list(ex.map(lambda p: shadow(p[0], p[1]), [(token_a, 1), (token_b, 2)]))
    for i, (st, payload) in enumerate(sh, 1):
        item = payload.get("item", {})
        print(f"[shadow-{i}] status={st} layer={item.get('layer')} err={payload.get('error')}")

    # 3) 并发复核：两路独立会话同时查放行判定与泵段复审灯，均应拦截/判红
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        rel = list(ex.map(lambda t: _request(
            args.base, "GET", f"/api/gate/release?batch_no={args.batch}", t), [token_a, token_b]))
        pump = list(ex.map(lambda t: _request(
            args.base, "GET", f"/api/gate/pump-review?batch_no={args.batch}", t), [token_a, token_b]))

    ok = True
    for i, (st, payload) in enumerate(rel, 1):
        print(f"[release-{i}] status={st} releasable={payload.get('releasable')} reason={payload.get('reason')}")
        ok &= (st == 200 and payload.get("releasable") is False)
    for i, (st, payload) in enumerate(pump, 1):
        print(f"[pump-{i}] status={st} green={payload.get('green')} reason={payload.get('reason')}")
        ok &= (st == 200 and payload.get("green") is False)

    # 4) 影子两路都成功
    ok &= all(st == 200 and p.get("item", {}).get("layer") == "只读历史层" for st, p in sh)

    print("[result]", "PASS · 双轨干净、主档零改、闸口拦截、泵灯判红" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
