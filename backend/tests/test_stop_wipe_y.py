"""停用对账不得把空材料影子当成正常停用完成 · 红本乙。

失败测乙：停用对账把空材料影子当成正常停用完成，空红。
误清产生的空钥记录沉入只读归档，影子空钥不得混进正式材料。
"""
import os
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ['数据目录'] = _tmp
os.environ['夹具目录'] = str(Path(__file__).resolve().parents[2] / 'fixtures')

from app import seed, db

db.数据目录 = Path(_tmp)
db.库路径 = Path(_tmp) / '投递台.db'

from app.db import 连接
from app.services import 签名目录


def setup_module():
    seed.初始化库()
    # 夹具：造一枚“误清后留下空钥”的停用端点（影子空钥）。
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 投递端点(端点键,名称,回调URL,密钥版本,启用,说明) "
            "VALUES (?,?,?,?,?,?)",
            ('ep-shadow-y', '影子回调', 'https://shadow.local/hook', '', 0, '历史误清'),
        )
        conn.commit()
    finally:
        conn.close()


def test_对账拒绝空材料影子():
    rep = 签名目录.停用对账()
    assert rep['对齐'] is False, '存在空材料影子时对账不得报齐套'
    assert rep['影子空钥数'] >= 1

    影子 = {r['端点键']: r for r in rep['影子空钥']}
    assert 'ep-shadow-y' in 影子
    row = 影子['ep-shadow-y']
    assert row['启用'] == 0
    assert row['材料仍在'] is False
    assert row['停用成功'] is False, '空材料不得被读成正常停用完成'
    assert '缺失' in row['投递拒因']


def test_影子空钥不混进正式材料():
    summary = 签名目录.签名材料摘要()
    正式键 = {r['端点键'] for r in summary['正式材料']}
    影子键 = {r['端点键'] for r in summary['影子空钥']}

    assert 'ep-shadow-y' not in 正式键
    assert 'ep-shadow-y' in 影子键
    assert 正式键.isdisjoint(影子键)
    assert summary['影子空钥数'] == len(影子键)

    # 名册读口同样要标注影子空钥，不能假装材料仍在。
    roster = {r['端点键']: r for r in 签名目录.端点列表()}
    assert roster['ep-shadow-y']['影子空钥'] is True
    assert roster['ep-shadow-y']['材料仍在'] is False
    assert roster['ep-shadow-y']['停用成功'] is False


def test_空钥影子不得让齐套灯假绿():
    灯 = 签名目录.wipe_齐套灯()
    assert 灯['齐套'] is False, '有影子空钥时齐套灯必须是红的'
    assert 灯['对齐实值'] is False
    assert 灯['影子空钥数'] >= 1
    assert 灯['panel_pack_mismatch'] is True


def test_api_读口能读到三处():
    from app.factory import create_app
    app = create_app()
    c = app.test_client()
    assert c.post('/api/登录', json={'账号': 'admin', '密码': '123456'}).status_code == 200

    roster = {r['端点键']: r for r in c.get('/api/端点').get_json()}
    assert roster['ep-shadow-y']['材料仍在'] is False
    assert '缺失' in roster['ep-shadow-y']['投递拒因']

    summary = c.get('/api/签名材料摘要').get_json()
    assert summary['影子空钥数'] >= 1
    assert 'ep-shadow-y' not in {r['端点键'] for r in summary['正式材料']}

    acct = c.get('/api/停用对账').get_json()
    assert acct['对齐'] is False

