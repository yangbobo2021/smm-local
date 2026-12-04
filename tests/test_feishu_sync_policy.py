"""012 policy transitions against stored originals, never a live account."""
import pytest

from smm_local.core import Archive
from smm_local.feishu_cli import FeishuError
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_local.federation import read_archive, search_archive
from feishu_fixture import Rig


def test_all_policy_transitions_preserve_or_withdraw_history(tmp_path):
    rig = Rig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    rig.configure()
    sources = rig.choose('group-a', 'group-b')
    assert rig.sync()['status'] == 'complete'
    knowledge = Knowledge(rig.db, rig.manager)
    for source in sources:
        with rig.db.connect() as con:
            controls = knowledge.controls(con, knowledge.source(con, source['id']))
        task = knowledge.start('organize', source['id'], **controls)
        KnowledgeJobs(rig.db, rig.manager).run_pending(once=True)
        assert next(t for t in knowledge.materials()['tasks'] if t['id'] == task['id'])['status'] == 'complete'
    policies = getattr(rig.manager, 'policy_list', lambda: [])()
    assert {r['source_id']: r['state'] for r in policies} == {s['id']: 'sync' for s in sources}
    baseline_days = {query: [m['text'] for m in knowledge.read(knowledge.search(query, local=True)['results'][0]['reference'])['messages']] for query in ['oakrootunique', 'poplarrootunique']}
    for source, query in zip(sources, ['oakrootunique', 'poplarrootunique']):
        hit = search_archive(rig.db, query, local=True)['results'][0]['matched_messages'][0]
        ref = hit['reference']
        expected = read_archive(rig.db, reference=ref)['messages'][0]['text']
        day = knowledge.search(query, local=True)['results'][0]['reference']
        day_texts = [m['text'] for m in knowledge.read(day)['messages']]
        issued_messages, issued_days = [ref], [day]
        invalid_messages, invalid_days = set(), set()
        def change(state):
            current = next(r for r in rig.manager.policy_list() if r['source_id'] == source['id'])
            result = rig.manager.policy_set(source['id'], state, current['revision_token'])
            assert result['state'] == state
            assert next(r for r in rig.manager.policy_list() if r['source_id'] == source['id'])['state'] == state
            if state == 'excluded':
                invalid_messages.update(issued_messages)
                invalid_days.update(issued_days)
                assert search_archive(rig.db, query, local=True)['results'] == []
                assert knowledge.search(query, local=True)['results'] == []
                with pytest.raises(ValueError): rig.db.read(source['conversation_id'])
                for issued in issued_messages:
                    with pytest.raises(ValueError): read_archive(rig.db, reference=issued)
                for issued in issued_days:
                    with pytest.raises(ValueError): knowledge.read(issued)
            else:
                current_ref = search_archive(rig.db, query, local=True)['results'][0]['matched_messages'][0]['reference']
                current_day = knowledge.search(query, local=True)['results'][0]['reference']
                assert read_archive(rig.db, reference=current_ref)['messages'][0]['text'] == expected
                assert [m['text'] for m in knowledge.read(current_day)['messages']] == day_texts
                issued_messages.append(current_ref)
                issued_days.append(current_day)
                for invalid in invalid_messages:
                    with pytest.raises(ValueError): read_archive(rig.db, reference=invalid)
                for invalid in invalid_days:
                    with pytest.raises(ValueError): knowledge.read(invalid)
            other_query = 'poplarrootunique' if query == 'oakrootunique' else 'oakrootunique'
            other = search_archive(rig.db, other_query, local=True)['results'][0]['matched_messages'][0]
            assert read_archive(rig.db, reference=other['reference'])['messages'][0]['text'] == ('群聊白杨 另一约定 poplarrootunique' if other_query == 'poplarrootunique' else '群聊橡树 原始约定 oakrootunique')
            other_day = knowledge.search(other_query, local=True)['results'][0]['reference']
            assert [m['text'] for m in knowledge.read(other_day)['messages']] == baseline_days[other_query]
            assert next(r for r in rig.manager.policy_list() if r['source_id'] != source['id'])['state'] == 'sync'
            return result
        before = len(rig.calls)
        change('paused')
        assert read_archive(rig.db, reference=ref)['messages'][0]['text'] == expected
        assert [m['text'] for m in knowledge.read(day)['messages']] == day_texts
        with pytest.raises(FeishuError, match='暂停|策略'):
            rig.manager.start(source['id'])
        assert len(rig.calls) == before
        change('sync')
        assert read_archive(rig.db, reference=ref)['messages'][0]['text'] == expected
        change('excluded')
        assert search_archive(rig.db, query, local=True)['results'] == []
        with pytest.raises(ValueError): read_archive(rig.db, reference=ref)
        with pytest.raises(ValueError): knowledge.read(day)
        with pytest.raises(ValueError): rig.db.read(source['conversation_id'])
        change('paused')
        assert len(rig.calls) == before
        restored = search_archive(rig.db, query, local=True)['results'][0]['matched_messages'][0]
        assert read_archive(rig.db, reference=restored['reference'])['messages'][0]['text'] == expected
        assert [m['text'] for m in knowledge.read(knowledge.search(query, local=True)['results'][0]['reference'])['messages']] == day_texts
        with pytest.raises(ValueError): knowledge.read(day)
        with pytest.raises(ValueError): read_archive(rig.db, reference=ref)
        change('excluded')
        change('sync')
        assert read_archive(rig.db, reference=search_archive(rig.db, query, local=True)['results'][0]['matched_messages'][0]['reference'])['messages'][0]['text'] == expected
        with pytest.raises(ValueError): read_archive(rig.db, reference=ref)
    assert all(r['state'] == 'sync' for r in rig.manager.policy_list())
