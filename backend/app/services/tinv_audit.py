"""超时标记写反读轨审计。"""
from __future__ import annotations

from app.services import tinv as core
from app.services import tinv_cutover as cutover
from app.services import tinv_dualwrite as dual


def audit_summary() -> dict:
    return {
        "title": "超时标记写反审计",
        "core": core.dashboard(),
        "cutover": cutover.board(),
        "dualwrite": dual.dual_board(),
        "half": core.half_fix_display(),
    }
