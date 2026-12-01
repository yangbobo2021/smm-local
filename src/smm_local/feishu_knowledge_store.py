"""Local-only derived Feishu knowledge. Never part of the upload inventory."""
import json

SCHEMA = """
CREATE TABLE IF NOT EXISTS feishu_knowledge_policy (
 source TEXT PRIMARY KEY REFERENCES feishu_sources(id), enabled INTEGER NOT NULL DEFAULT 0,
 organized INTEGER NOT NULL DEFAULT 0, revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS feishu_days (
 id TEXT PRIMARY KEY, source TEXT NOT NULL, generation INTEGER NOT NULL, date TEXT NOT NULL,
 version INTEGER NOT NULL, fingerprint TEXT NOT NULL, payload TEXT NOT NULL,
 UNIQUE(source,generation,date));
CREATE TABLE IF NOT EXISTS feishu_resources (
 id TEXT PRIMARY KEY, account TEXT NOT NULL, type TEXT NOT NULL, token TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 0, epoch INTEGER NOT NULL DEFAULT 1,
 fingerprint TEXT, payload TEXT, status TEXT NOT NULL DEFAULT 'unread', error TEXT,
 published_epoch INTEGER NOT NULL DEFAULT 0,
 UNIQUE(account,type,token));
CREATE TABLE IF NOT EXISTS feishu_resource_links (
 source TEXT NOT NULL, generation INTEGER NOT NULL, message_id TEXT NOT NULL,
 target_type TEXT NOT NULL, target_token TEXT NOT NULL, resource_id TEXT NOT NULL,
 historical INTEGER NOT NULL DEFAULT 0,
 parent_resource_id TEXT,
 PRIMARY KEY(source,generation,message_id,target_type,target_token));
CREATE TABLE IF NOT EXISTS feishu_capture_pages (
 task TEXT NOT NULL, resource TEXT NOT NULL, sequence INTEGER NOT NULL,
 request TEXT NOT NULL, response TEXT NOT NULL, raw_size INTEGER NOT NULL,
 PRIMARY KEY(task,resource,sequence));
CREATE TABLE IF NOT EXISTS feishu_capture_done (
 task TEXT NOT NULL, resource TEXT NOT NULL, version INTEGER NOT NULL, epoch INTEGER NOT NULL,
 PRIMARY KEY(task,resource));
CREATE TABLE IF NOT EXISTS feishu_capture_budget (
 task TEXT PRIMARY KEY, raw_bytes INTEGER NOT NULL DEFAULT 0,
 result_bytes INTEGER NOT NULL DEFAULT 0, resources INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS feishu_knowledge_dirty (source TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS feishu_knowledge_tasks (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, account TEXT NOT NULL, config_revision INTEGER NOT NULL,
 sources TEXT NOT NULL, fences TEXT NOT NULL, status TEXT NOT NULL,
 cancel_requested INTEGER NOT NULL DEFAULT 0, progress TEXT NOT NULL DEFAULT '{}',
 created_at TEXT NOT NULL, finished_at TEXT, error TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS feishu_knowledge_fts USING fts5(
 key UNINDEXED, kind UNINDEXED, text, tokenize='unicode61');
"""


def initialize(con):
    con.executescript(SCHEMA)
    if 'published_epoch' not in {r[1] for r in con.execute('PRAGMA table_info(feishu_resources)')}:
        con.execute('ALTER TABLE feishu_resources ADD COLUMN published_epoch INTEGER NOT NULL DEFAULT 0')
    if 'parent_resource_id' not in {r[1] for r in con.execute('PRAGMA table_info(feishu_resource_links)')}:
        con.execute('ALTER TABLE feishu_resource_links ADD COLUMN parent_resource_id TEXT')


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def index(con, key, kind, text):
    from .core import tokens
    con.execute("DELETE FROM feishu_knowledge_fts WHERE key=?", (key,))
    con.execute("INSERT INTO feishu_knowledge_fts VALUES(?,?,?)", (key, kind, " ".join(tokens(text))))


def mark_dirty(con, source):
    if con.execute("SELECT organized FROM feishu_knowledge_policy WHERE source=?", (source,)).fetchone():
        con.execute("INSERT OR IGNORE INTO feishu_knowledge_dirty VALUES(?)", (source,))
