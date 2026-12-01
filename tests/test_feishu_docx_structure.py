"""Reading order follows the saved document's explicit tree, not API page order."""
from smm_local.core import Archive
from smm_local.feishu_cloud import Capture
from feishu_knowledge_fixture import KnowledgeRig


def test_docx_explicit_children_keep_reading_order(tmp_path):
    rig=KnowledgeRig(Archive(tmp_path/'order.sqlite3'),tmp_path/'profile');rig.configure()
    result=Capture(rig.manager._client()).docx('documentOne')
    assert result['text']=='文档开头 docxheadunique\n表内原文 docxcellunique\n零点发布约定\n文档末尾 docxtailunique'
    assert [u['location']['block_id'] for u in result['units']]==['intro','cell-a','cell-b','tail']
