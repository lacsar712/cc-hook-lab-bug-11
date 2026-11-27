from __future__ import annotations
from app.db import 连接
from app.services import 校验
from app.services.时间 import 此刻


def 登记(body: dict) -> dict:
    端点键 = 校验.非空("端点键", body.get("端点键"))
    名称 = 校验.非空("名称", body.get("名称"))
    url = 校验.非空("回调URL", body.get("回调URL"))
    版本 = str(body.get("密钥版本") or "v1")
    说明 = str(body.get("说明") or "")
    conn = 连接()
    try:
        if conn.execute("SELECT 1 FROM 投递端点 WHERE 端点键=?", (端点键,)).fetchone():
            raise ValueError("端点键已存在")
        conn.execute(
            "INSERT INTO 投递端点(端点键,名称,回调URL,密钥版本,启用,说明) VALUES (?,?,?,?,1,?)",
            (端点键, 名称, url, 版本, 说明),
        )
        conn.execute("INSERT INTO 操作留痕(时刻,操作,事件号,详情) VALUES (?,?,?,?)",
                     (此刻(), "登记端点", "", 端点键))
        conn.commit()
        return dict(conn.execute("SELECT * FROM 投递端点 WHERE 端点键=?", (端点键,)).fetchone())
    finally:
        conn.close()


def 改启用(端点键: str, 启用: bool) -> dict:
    """停用回写只翻启用标记；签名材料列保持原值。

    回写目标列收进独立凭证：SET 子句只允许出现「启用」。
    并发停用靠 BEGIN IMMEDIATE 互斥，避免互相覆盖材料列。
    """
    conn = 连接()
    try:
        conn.isolation_level = None
        # 争用停用时给写锁更长的等待，避免把 database is locked 抛给操作者。
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute("SELECT * FROM 投递端点 WHERE 端点键=?", (端点键,)).fetchone()
            if not row:
                raise ValueError("无此端点")
            原材料 = str(row["密钥版本"] or "")
            # 只命中启用标记列，绝不把密钥版本写进 SET。
            conn.execute(
                "UPDATE 投递端点 SET 启用=? WHERE 端点键=?",
                (1 if 启用 else 0, 端点键),
            )
            after = conn.execute("SELECT * FROM 投递端点 WHERE 端点键=?", (端点键,)).fetchone()
            if str(after["密钥版本"] or "") != 原材料:
                # 清空签名材料的回刷一律拒绝。
                raise RuntimeError("停用回写不得清空签名材料")
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        from app.services.签名目录 import 停用是否成功
        return 停用是否成功(dict(after))
    finally:
        conn.close()
