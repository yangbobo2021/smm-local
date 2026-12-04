"""Concurrent first policy discovery must not fail or undo a stored choice."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from smm_local.core import Archive
from smm_local.feishu_sync_store import ensure
from feishu_sync_fixture import IncrementalRig


def test_concurrent_policy_initialization_serializes_discovery(tmp_path):
    rig = IncrementalRig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    rig.configure()
    sources = rig.choose('group-a', 'group-b', 'human-dm')
    expected = {source['id']: (state, revision) for source, state, revision in zip(sources, ['sync', 'paused', 'excluded'], [7, 8, 9])}
    rig.manager.close()
    with rig.db.connect() as con:
        con.execute('DELETE FROM feishu_sync_policy')
    selected, peer_ready, first_committed = Event(), Event(), Event()

    class Cursor:
        def __init__(self, cursor, first):
            self.cursor, self.first = cursor, first

        def fetchall(self):
            rows = self.cursor.fetchall()
            if self.first:
                selected.set()
                assert peer_ready.wait(10), 'second initializer did not start'
            else:
                peer_ready.set()
                assert first_committed.wait(10), 'first initializer did not commit'
            return rows

    class Connection:
        def __init__(self, con, first):
            self.con, self.first = con, first

        def __getattr__(self, key):
            return getattr(self.con, key)

        def execute(self, sql, *args):
            # Signal before the second writer waits for the first transaction.
            if not self.first and sql.strip().upper() == 'BEGIN IMMEDIATE':
                peer_ready.set()
            result = self.con.execute(sql, *args)
            if sql.startswith('SELECT * FROM feishu_sources WHERE id NOT IN'):
                return Cursor(result, self.first)
            return result

    def initialize(first):
        if not first:
            assert selected.wait(10)
        with rig.db.connect() as con:
            ensure(Connection(con, first))
            if first:
                for source, (state, revision) in expected.items():
                    con.execute('UPDATE feishu_sync_policy SET state=?,revision=? WHERE source=?', (state, revision, source))
        if first:
            first_committed.set()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(initialize, True)
        second = pool.submit(initialize, False)
        first.result(timeout=20)
        second.result(timeout=20)
    with rig.db.connect() as con:
        actual = {row['source']: (row['state'], row['revision']) for row in con.execute('SELECT source,state,revision FROM feishu_sync_policy')}
        assert actual == expected
        assert con.execute('SELECT COUNT(*) FROM feishu_sync_policy').fetchone()[0] == 3
    assert rig.calls, 'fixture setup must have selected a real synthetic source'
