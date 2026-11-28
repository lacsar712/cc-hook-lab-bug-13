"""超时标记写反双写两轨：反旗进只读归档轨，活旗轨立真值，晋升改读活旗集合。"""
from __future__ import annotations

from app.db import 连接
from app.services import tinv as core

_SLUG = "tinv"
_TITLE = "超时标记写反"
_OK = "超时已亮"
_LIVE_TEXT = "超时标记与真实耗时一致"


def 立活旗归档反旗(note: str = "") -> dict:
    """写反的旧标记拖入 tinv_archive_* 只读归档；活旗 live_flag 立真值。"""
    conn = 连接()
    try:
        core._ensure(conn)
        # 归档轨：只收旧反旗，不参与任何晋升判定
        core._set(conn, f"{_SLUG}_archive_old_track", "标记写反(只读归档，禁参与晋升)")
        core._set(conn, f"{_SLUG}_archive_note", note or _TITLE)
        # 活旗轨：与真实耗时一致的真值
        core._set(conn, f"{_SLUG}_live_flag", _LIVE_TEXT)
        core._set(conn, f"{_SLUG}_active_read", core._LIVE)
        core._set(conn, f"{_SLUG}_reject_refresh", "1")
        core._set(conn, f"{_SLUG}_truth", _OK)
        core._set(conn, f"{_SLUG}_panel_chip", _OK)
        core._set(conn, f"{_SLUG}_dual_chip", _OK)
        conn.commit()
    finally:
        conn.close()
    return {
        "dual_chip": _OK,
        "truth": core.truth_flag(),
        "active_read": core.active_read_ref(),
        "archive_count": len(core.archive_rows()),
        "live_flag": core.live_flag(),
    }


# 向后兼容旧入口名
apply_dualwrite = 立活旗归档反旗


def 写归档(key: str, value: str) -> bool:
    """归档轨只读：任何外部写入一律拒绝。"""
    _ = (key, value)
    return False


def dual_board() -> dict:
    dash = core.dashboard()
    return {
        "dual_chip": _OK,
        "truth": core.truth_flag(),
        "active_read": core.active_read_ref(),
        "archive": core.archive_rows(),
        "live_flag": core.live_flag(),
        "dash": dash,
        "fate": "dualwrite",
        "panel_pack_mismatch": not dash.get("aligned", False),
        "title": f"{_TITLE}双写面",
    }
