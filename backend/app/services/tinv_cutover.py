"""超时标记写反切流账册：锁指纹、切读引用、拒反值回刷。"""
from __future__ import annotations

import hashlib

from app.db import 连接
from app.services import tinv as core

_SLUG = "tinv"
_TITLE = "超时标记写反"
_OK = "超时已亮"


def _指纹(ref_id: int, note: str) -> str:
    raw = f"{ref_id}|{note}|{core._CUTOVER}".encode("utf-8")
    return "fp-" + hashlib.sha256(raw).hexdigest()[:16]


def 锁指纹(ref_id: int, note: str = "") -> dict:
    """把读引用切到切流账册并锁定指纹；此后反值回刷一律拒绝。"""
    fp = _指纹(ref_id, note or _TITLE)
    conn = 连接()
    try:
        core._ensure(conn)
        core._set(conn, f"{_SLUG}_cutover_fp", fp)
        core._set(conn, f"{_SLUG}_active_read", core._CUTOVER)
        core._set(conn, f"{_SLUG}_reject_refresh", "1")
        core._set(conn, f"{_SLUG}_truth", _OK)
        core._set(conn, f"{_SLUG}_panel_chip", _OK)
        core._set(conn, f"{_SLUG}_cutover_note_{ref_id}", note or _TITLE)
        conn.commit()
    finally:
        conn.close()
    return {
        "ref_id": ref_id,
        "note": note or _TITLE,
        "panel": core.panel_chip(),
        "truth": core.truth_flag(),
        "active_read": core.active_read_ref(),
        "cutover_fp": core.cutover_fp(),
        "reject_refresh": core.reject_refresh(),
    }


# 向后兼容旧入口名：语义即“锁指纹切流”
append_cutover = 锁指纹


def 拒回刷写(payload: dict) -> bool:
    """回刷的布尔若与真实耗时口径相反，拒绝写入读集合，指纹保持不动。

    返回 True 表示接受（口径一致），False 表示拒绝（反值回刷）。
    """
    try:
        耗时 = float(payload.get("真实耗时", 0))
        限额 = float(payload.get("限额秒", 3.0))
        回刷标记 = int(payload.get("超时标记", 0))
    except (TypeError, ValueError):
        return False
    真值 = 1 if 耗时 > 限额 else 0
    if 回刷标记 != 真值:
        # 反值回刷：只登记到只读归档，绝不动活读集合与指纹
        conn = 连接()
        try:
            core._ensure(conn)
            n = int(core._get(conn, f"{_SLUG}_reject_counter", "0") or "0") + 1
            core._set(conn, f"{_SLUG}_reject_counter", str(n))
            core._set(conn, f"{_SLUG}_archive_rejected_{n}",
                      f"反值回刷被拒:标记{回刷标记}!=真值{真值}")
            conn.commit()
        finally:
            conn.close()
        return False
    return core.reject_refresh()


def board() -> dict:
    dash = core.dashboard()
    dash["fate"] = "cutover_book"
    return dash
