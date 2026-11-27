"""停用回写只翻启用标记，签名材料列保持原值 · 红本甲。

失败测甲：停用完成后签名材料列变空，钥红。
摘要里要仍能看见原来的材料。
"""
import os
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ['数据目录'] = _tmp
os.environ['夹具目录'] = str(Path(__file__).resolve().parents[2] / 'fixtures')

from app import seed, db

# db.py 在导入时固化库路径；测试进程里可能已被别的测试模块导入过，这里显式改绑。
db.数据目录 = Path(_tmp)
db.库路径 = Path(_tmp) / '投递台.db'

from app.db import 连接
from app.services import 端点, 签名目录


def setup_module():
    seed.初始化库()


def _裸行(端点键: str) -> dict:
    conn = 连接()
    try:
        return dict(
            conn.execute("SELECT * FROM 投递端点 WHERE 端点键=?", (端点键,)).fetchone()
        )
    finally:
        conn.close()


def test_停用只翻启用标记_数据库材料保持原值():
    端点.登记({
        '端点键': 'ep-stop-x',
        '名称': '停用甲',
        '回调URL': 'https://x.local/hook',
        '密钥版本': 'v9',
    })
    rep = 端点.改启用('ep-stop-x', False)

    裸 = _裸行('ep-stop-x')
    assert 裸['启用'] == 0, '停用必须翻启用标记'
    assert 裸['密钥版本'] == 'v9', '停用不得擦签名材料列'

    # 回写结果读口：已停用又见材料仍在。
    assert rep['材料仍在'] is True
    assert rep['停用成功'] is True
    assert rep['材料摘要'] == 'v9'
    assert 'v9' in rep['投递拒因']
    assert '材料仍在' in rep['投递拒因']


def test_名册停用态仍见原签名材料():
    rows = {r['端点键']: r for r in 签名目录.端点列表()}
    # seed 预置的 ep-legacy 本来就是停用态且带材料 v1。
    legacy = rows['ep-legacy']
    assert legacy['启用'] == 0
    assert legacy['密钥版本'] == 'v1', '停用读口不得把原钥抹成空串'
    assert legacy['材料仍在'] is True
    assert legacy['材料摘要'] == 'v1'

    stopped = rows['ep-stop-x']
    assert stopped['启用'] == 0
    assert stopped['密钥版本'] == 'v9'
    assert stopped['材料仍在'] is True


def test_签名材料摘要仍见原来的材料():
    summary = 签名目录.签名材料摘要()
    正式 = {r['端点键']: r for r in summary['正式材料']}
    assert 正式['ep-stop-x']['密钥版本'] == 'v9'
    assert 正式['ep-legacy']['密钥版本'] == 'v1'
    assert all(str(r['密钥版本']).strip() for r in summary['正式材料']), '正式材料不得混入空钥'
    assert summary['影子空钥数'] == 0

    overview = 签名目录.概览()
    assert '签名材料摘要' in overview
    概览正式 = {r['端点键']: r for r in overview['签名材料摘要']['正式材料']}
    assert 概览正式['ep-stop-x']['密钥版本'] == 'v9'
