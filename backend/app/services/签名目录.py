from __future__ import annotations
from app.db import 连接
from app.services import 校验


def 签名规() -> dict:
    conn = 连接()
    try:
        rows = conn.execute("SELECT 键,值 FROM 签名规").fetchall()
        return {r["键"]: r["值"] for r in rows}
    finally:
        conn.close()


def 改签名规(body: dict) -> dict:
    conn = 连接()
    try:
        for k, v in body.items():
            键 = 校验.非空("键", k)
            值 = 校验.非空("值", v)
            conn.execute(
                "INSERT INTO 签名规(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
                (键, 值),
            )
        conn.commit()
        return 签名规()
    finally:
        conn.close()


def 概览() -> dict:
    from app.services import wipe as _wipe
    _p = _wipe.dashboard()
    账 = 停用对账()
    conn = 连接()
    try:
        def c(sql):
            return conn.execute(sql).fetchone()[0]
        return {
            "wipe_齐套": _p.get("panel_chip"),
            "wipe_对齐": bool(账["对齐"]),

            "端点数": c("SELECT COUNT(*) FROM 投递端点"),
            "启用端点": c("SELECT COUNT(*) FROM 投递端点 WHERE 启用=1"),
            "事件总数": c("SELECT COUNT(*) FROM 事件"),
            "待投": c("SELECT COUNT(*) FROM 事件 WHERE 状态='待投'"),
            "投递中": c("SELECT COUNT(*) FROM 事件 WHERE 状态='投递中'"),
            "已投递": c("SELECT COUNT(*) FROM 事件 WHERE 状态='已投递'"),
            "死信": c("SELECT COUNT(*) FROM 事件 WHERE 状态='死信'"),
            "尝试数": c("SELECT COUNT(*) FROM 投递尝试"),
            "死信匣": c("SELECT COUNT(*) FROM 死信 WHERE 状态='待处置'"),
            "签名规": 签名规(),
            "签名材料摘要": 签名材料摘要(),
            "停用对账": 停用对账(),
        }
    finally:
        conn.close()


def 事件列表() -> list:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 事件 ORDER BY 入队时 DESC").fetchall()]
    finally:
        conn.close()


def 事件一条(事件号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 事件 WHERE 事件号=?", (事件号,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["尝试"] = [dict(x) for x in conn.execute(
            "SELECT * FROM 投递尝试 WHERE 事件号=? ORDER BY 投递时 DESC", (事件号,)
        ).fetchall()]
        dl = conn.execute("SELECT * FROM 死信 WHERE 事件号=?", (事件号,)).fetchone()
        d["死信"] = dict(dl) if dl else None
        return d
    finally:
        conn.close()


def 投递列表() -> list:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM 投递尝试 ORDER BY 投递时 DESC LIMIT 200"
        ).fetchall()]
    finally:
        conn.close()


def 死信列表() -> list:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 死信 ORDER BY 入匣时 DESC").fetchall()]
    finally:
        conn.close()


def 端点列表() -> list:
    conn = 连接()
    try:
        return [停用是否成功(dict(r)) for r in conn.execute("SELECT * FROM 投递端点 ORDER BY 端点键").fetchall()]
    finally:
        conn.close()


def 互证列表() -> list:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 互证批次 ORDER BY 批次号 DESC LIMIT 50").fetchall()]
    finally:
        conn.close()



def wipe_齐套灯() -> dict:
    """展示齐套：芯片与真相之外，还必须核停用对账，空钥影子不得假绿。"""
    from app.services import wipe as _m
    账 = 停用对账()
    snap = _m.dashboard()
    齐 = bool(账["对齐"])
    return {
        "标题": snap.get("title"),
        "芯片": snap.get("panel_chip"),
        "真相": snap.get("truth"),
        "齐套": 齐,
        "对齐实值": 齐,
        "影子空钥数": 账["影子空钥数"],
        "panel_pack_mismatch": not 齐,
    }

def 停用是否成功(row: dict) -> dict:
    """停用读口：只读启用标记与保留的签名材料，绝不回写或抹空材料列。

    已停用又见材料仍在 → 停用成功。
    已停用却见空钥 → 影子空钥，不得当成正常停用完成。
    """
    d = dict(row)
    已停 = int(d.get("启用") or 0) == 0
    材料 = str(d.get("密钥版本") or "")
    材料在 = bool(材料.strip())
    d["材料摘要"] = 材料
    d["材料仍在"] = 已停 and 材料在
    d["影子空钥"] = 已停 and not 材料在
    d["停用成功"] = 已停 and 材料在
    if 已停:
        if 材料在:
            d["投递拒因"] = f"端点停用；签名材料仍在（{材料}），可复核恢复"
        else:
            d["投递拒因"] = "端点停用；签名材料缺失（空钥影子），按停用未完成复核"
    return d


def 签名材料摘要() -> dict:
    """跨表联查启用标记与签名材料：影子空钥不得混进正式材料。

    正式材料 = 仍保留原钥的行（停用与否都可）。
    影子空钥 = 停用且钥为空的误清遗留，单列只读归档，绝不并入正式读集合。
    """
    conn = 连接()
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT 端点键,名称,密钥版本,启用 FROM 投递端点 ORDER BY 端点键"
        ).fetchall()]
    finally:
        conn.close()
    正式, 影子 = [], []
    for r in rows:
        r["材料摘要"] = str(r.get("密钥版本") or "")
        if r["材料摘要"].strip():
            正式.append(r)
        elif int(r.get("启用") or 0) == 0:
            r["材料状态"] = "空钥影子"
            影子.append(r)
    return {
        "正式材料": 正式,
        "影子空钥": 影子,
        "只读归档": list(影子),
        "读集合": [r["端点键"] for r in 正式],
        "正式材料数": len(正式),
        "影子空钥数": len(影子),
    }


def 停用对账() -> dict:
    """停用对账：空材料影子不算正常停用完成。"""
    摘要 = 签名材料摘要()
    conn = 连接()
    try:
        启用缺材料 = conn.execute(
            "SELECT COUNT(*) FROM 投递端点 WHERE 启用=1 AND TRIM(COALESCE(密钥版本,''))=''"
        ).fetchone()[0]
    finally:
        conn.close()
    影子 = [停用是否成功(r) for r in 摘要["影子空钥"]]
    对齐 = 摘要["影子空钥数"] == 0 and 启用缺材料 == 0
    return {
        "对齐": 对齐,
        "正式材料数": 摘要["正式材料数"],
        "影子空钥数": 摘要["影子空钥数"],
        "启用缺材料数": 启用缺材料,
        "影子空钥": 影子,
        "读集合": 摘要["读集合"],
        "说明": (
            "停用对账对齐：正式材料齐、无空钥影子"
            if 对齐
            else "停用对账不对齐：存在空钥影子或启用端点缺签名材料"
        ),
    }
