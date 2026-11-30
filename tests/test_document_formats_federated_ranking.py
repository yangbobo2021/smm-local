"""Private processed text ranks locally; old Hub processing versions remain distinct."""
from contextlib import contextmanager
from collections import Counter
import json
import math
import sys
import time

import pytest

from document_helpers import observe, deny_source_reads
from document_formats_late_result import sha
from test_document_formats_processed_crash import NetworkWorld
from test_document_formats_retry import ENGINE, DATA, cli, retry_args, keep
from test_document_formats_source_result_budget import single_cell
from test_document_formats_upload_restart import Server

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA)), reason='requires explicitly prepared components for real CLI configuration')


@contextmanager
def wire_observer(port):
    active = True;events = []
    def audit(event, args):
        if not active or event != 'http.client.send' or args[0].host != '127.0.0.1' or args[0].port != port: return
        assert isinstance(args[1], (bytes, bytearray, memoryview))
        raw = bytes(args[1]);digest = sha(raw);keep('federated-rank/wire/'+digest, raw)
        events.append({'sha256': digest, 'bytes': len(raw), 'body': raw, 'monotonic_ns': time.monotonic_ns()})
    sys.addaudithook(audit)
    try: yield events
    finally: active = False


def test_private_processed_documents_rank_and_same_raw_processing_versions_are_not_merged(tmp_path, monkeypatch):
    hub = Server(tmp_path/'hub', 'hub');hub.db = hub.root/'smm-hub.sqlite3'
    try:
        hub.start();w = NetworkWorld(hub, tmp_path/'sender')
        public = w.local.request('POST', '/api/projects', {'name': 'shared corpus'})
        private = w.local.request('POST', '/api/projects', {'name': 'local only corpus'})
        shared_text = 'needle ' + 'dilution '*100
        private_text = 'needle needle needle needle PRIVATE_RANK_ONLY_008'
        materials = [('shared.docx', shared_text, public), ('unshared-secret.docx', private_text, private)]
        items = []
        with wire_observer(hub.port) as wire:
            for name, text, project in materials:
                raw = single_cell(text, False);path = w.local.file(name, raw=raw)
                source = w.local.add(path, projects=[project['id']]);w.local.refresh(source)
                row, = w.local.files(source)
                assert row['latest_attempt']['status'] == 'ready' and row['version'] == row['processing_version'] == 1
                canonical = (w.pair.local.db_path.parent/'.document-snapshots/results'/row['published_snapshot']['result_sha256']).read_bytes()
                result = json.loads(canonical);assert result['text'] == text and result['raw_sha256'] == sha(raw)
                table, = result['tables'];cell, = table['cells']
                assert (table['rows'], table['columns'], cell['row'], cell['column'], cell['row_span'], cell['column_span']) == (1,1,1,1,1,1)
                assert cell['text'] == text and cell['location'] == {'part': 'word/document.xml', 'path': 'body/table[1]/row[1]/cell[1]'}
                assert result['locations'] == [{'part': 'word/document.xml', 'path': 'body/table[1]/row[1]/cell[1]/paragraph[1]', 'start': 0, 'end': len(text)}]
                keep('federated-rank/inputs/'+name, raw);keep('federated-rank/canonical/'+sha(canonical)+'.json', canonical)
                items.append({'name': name, 'text': text, 'project': project, 'path': path, 'source': source,
                    'row': row, 'raw': raw, 'versions': {1: result}, 'canonical': {1: canonical}})
            shared, secret = items;w.policy(public['id'], True)
            assert not next(p for p in w.status()['projects'] if p['project_id'] == private['id'])['enabled']
            assert not w.sync()['pending']
            assert shared['raw'] in [e['body'] for e in wire] and shared['canonical'][1] in [e['body'] for e in wire]
            for item in items: item['path'].unlink()
            def identity(hit):
                return tuple(hit['origin'][k] for k in ('device_id','archive_id','document_id'))+(hit['version'],hit['processing_version'])
            def ranked():
                local=w.local.search('needle',local=True,limit=50)['results']
                remote=w.search_hub('needle',limit=50)['results']
                candidates={}
                for hit in local+remote:
                    item=secret if hit['origin']['document_id']==secret['row']['id'] else shared
                    assert hit['text']==item['text'] and hit['start']==0 and hit['end']==hit['text_length']==len(item['text'])
                    assert hit['text_sha256']==sha(item['text'].encode())
                    candidates[identity(hit)]=Counter(item['text'].lower().split())
                count=len(candidates);average=max(1,sum(sum(c.values()) for c in candidates.values())/count)
                frequency=sum('needle' in c for c in candidates.values());scores={}
                for key,counts in candidates.items():
                    tf=counts['needle']
                    scores[key]=math.log1p((count-frequency+.5)/(frequency+.5))*tf*2.2/(tf+1.2*(.25+.75*sum(counts.values())/average))
                hits=w.local.search('needle',limit=50)['results']
                assert [identity(h) for h in hits]==sorted(candidates,key=lambda key:(-scores[key],key))
                assert all(abs(h['rerank_score']-scores[identity(h)])<1e-9 for h in hits)
                observe('federated-rank-independent-candidates',{'local':local,'remote':remote,'merged':hits,'scores':[{'identity':k,'score':v} for k,v in scores.items()]})
                return hits
            def exact_read(hit, item, processing):
                origin = {'device_id': w.device, 'archive_id': w.archive, 'document_id': item['row']['id']}
                result = item['versions'][processing]
                assert hit['origin'] == origin and hit['version'] == 1 and hit['processing_version'] == processing
                assert hit['sha256'] == sha(item['raw']) and hit['result_sha256'] == sha(item['canonical'][processing])
                value = w.local.read(hit, start=0, end=len(item['text']))
                def bound(view):
                    assert view['origin']==origin and view['version']==1 and view['processing_version']==processing
                    assert view['sha256']==sha(item['raw']) and view['result_sha256']==sha(item['canonical'][processing])
                bound(value)
                for key in ('text','locations','coverage','profile'): assert value[key] == result[key]
                table, = result['tables']
                view = w.local.read(hit, view='table', table_id=table['table_id'], row_start=1, row_end=2, column_start=1, column_end=2)
                bound(view)
                assert all(view[k] == v for k,v in table.items())
                info = w.local.read(hit, view='original-info')
                bound(info)
                assert info['origin'] == origin and info['processing_version'] == processing and info['available'] and info['bytes'] == len(item['raw'])
                assert info['sha256'] == sha(item['raw']) and info['result_sha256'] == sha(item['canonical'][processing])
                raw = w.local.client.post('/api/documents/original', json={'reference':hit['reference']})
                assert raw.status_code == 200 and raw.content == item['raw']
                keep('federated-rank/downloads/'+sha(raw.content), raw.content)
            with monkeypatch.context() as guard:
                reads = deny_source_reads(guard, *[i['path'] for i in items])
                with pytest.raises(AssertionError): secret['path'].read_bytes()
                baseline = list(reads)
                first = ranked()
                assert len(first) == 2 and first[0]['origin']['document_id'] == secret['row']['id']
                for hit in first:
                    item = secret if hit['origin']['document_id'] == secret['row']['id'] else shared
                    assert hit['archive_scope'] == ('local' if item is secret else 'combined')
                    exact_read(hit, item, 1)
                w.policy(public['id'], False)
                revision = cli(w.local, 'processing-status')['config']['revision']
                cli(w.local, 'processing-configure', '--expected-revision', revision,
                    '--ocr-executable', ENGINE, '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')
                cli(w.local, *retry_args(shared['row'], shared['row']['retry_target']))
                row, = w.local.files(shared['source'])
                assert row['version'] == 1 and row['processing_version'] == 2 and row['latest_attempt']['status'] == 'ready'
                assert row['latest_attempt']['capture_id'] == shared['row']['latest_attempt']['capture_id']
                canonical = (w.pair.local.db_path.parent/'.document-snapshots/results'/row['published_snapshot']['result_sha256']).read_bytes()
                result = json.loads(canonical);assert result['text'] == shared_text and result['raw_sha256'] == sha(shared['raw'])
                shared['versions'][2] = result;shared['canonical'][2] = canonical
                keep('federated-rank/canonical/'+sha(canonical)+'.json', canonical)
                assert not w.sync()['pending']
                hits = ranked()
                assert len(hits) == 3 and hits[0]['origin']['document_id'] == secret['row']['id']
                assert {(h['origin']['document_id'],h['processing_version'],h['archive_scope']) for h in hits} == {
                    (secret['row']['id'],1,'local'),(shared['row']['id'],1,'hub'),(shared['row']['id'],2,'local')}
                assert hits[0]['rerank_score'] > max(h['rerank_score'] for h in hits[1:])
                for hit in hits: exact_read(hit, secret if hit['origin']['document_id']==secret['row']['id'] else shared, hit['processing_version'])
                private_hits = w.local.search('needle', scope='project', project_id=private['id'], limit=50)['results']
                assert len(private_hits)==1 and private_hits[0]['origin']['document_id']==secret['row']['id']
                public_hits = w.local.search('needle', scope='project', project_id=public['id'], limit=50)['results']
                assert len(public_hits)==2 and {h['processing_version'] for h in public_hits}=={1,2}
                def domain(archive):
                    with archive.connect() as db:
                        return {name:[dict(row) for row in db.execute('SELECT * FROM '+name+' ORDER BY rowid')]
                                for name in ('documents','document_captures','document_processing_attempts','document_snapshot_state')}
                before_rebuild=[domain(archive) for archive in (w.pair.local,w.pair.remote)]
                for archive in (w.pair.local,w.pair.remote):
                    with archive.connect() as db:db.execute("INSERT INTO document_fts(document_fts) VALUES('rebuild')")
                    observe('federated-real-fts-rebuild',{'database':str(archive.db_path),'sql':"INSERT INTO document_fts(document_fts) VALUES('rebuild')"})
                assert [domain(archive) for archive in (w.pair.local,w.pair.remote)]==before_rebuild
                rebuilt=ranked()
                assert [(identity(h),h['reference']) for h in rebuilt]==[(identity(h),h['reference']) for h in hits]
                for hit in hits:exact_read(hit,secret if hit['origin']['document_id']==secret['row']['id'] else shared,hit['processing_version'])
                observe('federated-fts-domain-unchanged',{'before':before_rebuild,
                    'after':[domain(archive) for archive in (w.pair.local,w.pair.remote)],'frozen_hits':hits,'fresh_hits':rebuilt})
                assert reads == baseline
            for event in wire:
                assert len(event['body'])==event['bytes'] and sha(event['body'])==event['sha256']
                for private_value in (secret['raw'], secret['canonical'][1], secret['text'].encode(), secret['name'].encode(),
                                      secret['row']['id'].encode(), secret['source']['id'].encode(), sha(secret['raw']).encode(), sha(secret['canonical'][1]).encode()):
                    assert private_value not in event['body']
            observe('federated-private-processing-versions-complete', {'initial': first, 'versions': hits,
                'private_scope': private_hits, 'shared_scope': public_hits,
                'wire': [{k:v for k,v in e.items() if k!='body'} for e in wire]})
    finally: hub.stop()
