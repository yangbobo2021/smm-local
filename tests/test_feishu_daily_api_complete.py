"""Strengthen the existing API acceptance without changing its frozen TDD test."""
import pytest
from fastapi.testclient import TestClient
from test_feishu_knowledge_interfaces import test_daily_api_boundary_full_members_and_offline_refs as baseline_daily

EXPECTED = {'before':'beforemidnightunique','after':'aftermidnightunique',
            'tie-a':'dailysharedunique first','tie-b':'dailysharedunique second',
            'other':'otherconversationunique'}


def exact(items):
    for item in items:
        assert item['text'] == EXPECTED[item['feishu']['message_id']]


def test_daily_api_every_existing_message_has_its_own_body(tmp_path, monkeypatch):
    # The same predicate observes the real API; calibrate the specific copied
    # body counterexample independently before relying on that observer.
    exact([{'feishu':{'message_id':'tie-b'},'text':'dailysharedunique second'}])
    with pytest.raises(AssertionError):
        exact([{'feishu':{'message_id':'tie-b'},'text':'dailysharedunique first'}])
    original = TestClient.post
    observed = set()
    def checked(self, url, *args, **kwargs):
        response = original(self, url, *args, **kwargs)
        if str(url) == '/api/feishu/knowledge/read' and response.status_code == 200:
            items = response.json()['messages']
            exact(items)
            observed.update(m['feishu']['message_id'] for m in items)
        return response
    monkeypatch.setattr(TestClient, 'post', checked)
    baseline_daily(tmp_path, monkeypatch)
    assert observed == set(EXPECTED)
