"""停用回写清错键读轨审计。"""
from __future__ import annotations

from app.services import wipe as core
from app.services import wipe_cutover as cutover
from app.services import wipe_dualwrite as dual


def audit_summary() -> dict:
    return {
        "title": "停用回写清错键审计",
        "core": core.dashboard(),
        "cutover": cutover.board(),
        "dualwrite": dual.dual_board(),
        "half": core.half_fix_display(),
    }
