"""双会话并发停用同一端点，材料列不得互相擦掉 · 红本丙。

争用失败测：双会话里大小两笔停用同一端点，材料列被互相擦掉，停红。
"""
import os
import tempfile
import threading
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ['数据目录'] = _tmp
os.environ['夹具目录'] = str(Path(__file__).resolve().parents[2] / 'fixtures')

from app import seed, db

db.数据目录 = Path(_tmp)
db.库路径 = Path(_tmp) / '投递台.db'

from app.db import 连接
from app.services import 端点


def setup_module():
    seed.初始化库()
    端点.登记({
        '端点键': 'ep-race-z',
        '名称': '争用回调',
        '回调URL': 'https://race.local/hook',
        '密钥版本': 'v2',
    })


def _裸行(端点键: str) -> dict:
    conn = 连接()
    try:
        return dict(
            conn.execute("SELECT * FROM 投递端点 WHERE 端点键=?", (端点键,)).fetchone()
        )
    finally:
        conn.close()


def test_并发双停用不擦材料列():
    结果 = []
    错误 = []
    闸门 = threading.Barrier(4)

    def 一笔停用():
        try:
            闸门.wait(timeout=10)
            结果.append(端点.改启用('ep-race-z', False))
        except Exception as exc:  # noqa: BLE001 - 争用下任何异常都要浮出
            错误.append(repr(exc))

    threads = [threading.Thread(target=一笔停用) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)

    assert not any(t.is_alive() for t in threads), '并发停用出现死锁'
    assert not 错误, f'并发停用抛错: {错误}'
    assert len(结果) == 4

    裸 = _裸行('ep-race-z')
    assert 裸['启用'] == 0
    assert 裸['密钥版本'] == 'v2', '并发回写互相覆盖，材料列被擦掉'
    assert all(r['材料仍在'] and r['材料摘要'] == 'v2' for r in 结果)
