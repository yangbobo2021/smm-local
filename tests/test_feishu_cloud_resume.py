"""A verified cached page remains part of the published source provenance."""
from smm_local.feishu_cloud import Capture
from smm_local.feishu_knowledge_store import dumps
from test_feishu_cloud_documents import cloud


def test_reused_pages_keep_hashes_without_new_response_bytes(cloud):
    saved=[]
    first=Capture(cloud.manager._client(),checkpoint=saved.append)
    original=first.docx('documentOne')
    pages={dumps([p['path'],p['params']]):p['response'] for p in saved}
    resumed_pages=[];before=len(cloud.calls)
    second=Capture(cloud.manager._client(),checkpoint=resumed_pages.append,resume={'pages':pages,'doc_revision':1})
    resumed=second.docx('documentOne')
    assert resumed['text']==original['text']
    assert resumed['raw_response_sha256']==original['raw_response_sha256']
    assert len(resumed_pages)==2 and second.raw_bytes<first.raw_bytes
    assert not any('/open-apis/docx/v1/documents/documentOne/blocks' in a for a in cloud.calls[before:])
    cloud.cloud['doc_revision']=2
    cloud.cloud['blocks'][1]['text']['elements'][0]['text_run']['content']='newrevisioncacheunique'
    changed=Capture(cloud.manager._client(),resume={'pages':pages,'doc_revision':1}).docx('documentOne')
    assert changed['text'].startswith('newrevisioncacheunique') and changed['platform_version']==2
