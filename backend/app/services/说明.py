from __future__ import annotations
from app.services import 签名目录


def 仓情() -> dict:
    from app.services import wipe as _wipe
    _snap = _wipe.dashboard()
    _账 = 签名目录.停用对账()
    return {
        "产品": "投递台",
        "领域": "应用开发/全栈开发",
        "主链": "端点登记→事件入队→签名投递→失败重试与死信→投递账互证",
        "声明": "Webhook投递控制台，非工单客服/OA/CRM，非数据工程采集入库",
        "概览": 签名目录.概览(),
        "wipe_board": _snap,
        "wipe_chip": _snap.get("panel_chip", "停用已亮"),
        "wipe_truth": _snap.get("truth", "误清材料"),
        "wipe_aligned": bool(_账["对齐"]),
        "停用对账": _账,
        "wipe_title": "停用回写清错键",
    }


def 主链说明() -> str:
    return 仓情()["主链"]
