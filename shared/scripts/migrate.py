"""Offline, single-goal migration. Stop legacy clients before switching."""
from contextlib import closing
import json
import os
import shutil
import sqlite3
from tempfile import TemporaryDirectory, mkdtemp
from pathlib import Path
from uuid import uuid4

from scripts import runtime


def _check(db):
    if (db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchone()):
        raise ValueError("数据库完整性检查失败")


def backup(source, target):
    source.backup(target)
    _check(target)


def _read(db):
    _check(db)
    events = db.execute("SELECT revision,request_id,body FROM events ORDER BY revision").fetchall()
    snapshots = dict(db.execute("SELECT id,data FROM snapshots ORDER BY id"))
    signature = runtime.digest([events, list(snapshots.items())])
    current = json.loads(snapshots.pop(0, "{}"))
    if (current.get("revision", 0) != len(events)
            or any(r != i for i, (r, _, _) in enumerate(events, 1))
            or sorted(snapshots) != sorted(v["id"] for v in current.get("versions", []))):
        raise ValueError("旧库版本与历史不一致")
    versions = {}
    for key, raw in snapshots.items():
        plan = json.loads(raw)
        if (not 0 < key <= len(events) or not isinstance(plan.get("tasks"), list)
                or set(plan) - {"tasks", "weeks", "phases", "warnings"}):
            raise ValueError("无法恢复旧计划")
        versions[key] = runtime.encode(plan)
    return signature, current, versions, events


def _archive(root, source, signature):
    folder = root / "backups"
    if folder.is_symlink():
        raise ValueError("拒绝链接备份目录")
    folder.mkdir(mode=0o700, exist_ok=True)
    files = sorted(str(p.relative_to(root)) for p in root.rglob("*")
                   if folder not in p.parents and not p.is_symlink() and p.is_file())
    dest = Path(mkdtemp(prefix="migration-", dir=folder))
    path = dest / "interview.db"
    with closing(sqlite3.connect(path)) as copy:
        backup(source, copy)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as copy:
        restored = _read(copy)
    if restored[0] != signature:
        raise ValueError("备份摘要不匹配")
    (dest / "manifest.json").write_text(runtime.encode(
        dict(files=files, source_digest=signature)), encoding="utf-8")
    return restored


def _build(stage, signature, current, versions, events):
    gid = uuid4().hex
    with closing(runtime.open_db(stage / "learnloop.db")) as db, db:
        data = runtime.blank(db)
        data.update(current)
        data.update(goal_id=gid, workspace_id=runtime.uid(db), status="active", priority=1,
                    ledger=[], achievements=[], activities=[])
        profile = data["profile"]
        profile.update(domain="general", title=profile.get("title") or profile.get("role") or "迁移目标")
        runtime.save(db, data)
        db.executemany("INSERT INTO versions VALUES(?,?,?)",
                       ((gid, key, value) for key, value in versions.items()))
        history = [(rid, runtime.digest(["legacy", body]), gid, rev)
                   for rev, rid, body in events]
        db.executemany("INSERT INTO events VALUES(?,?,?,?)", history)
        db.execute("CREATE TABLE legacy_migration(source_digest TEXT PRIMARY KEY)")
        db.execute("INSERT INTO legacy_migration VALUES(?)", (signature,))
    # Only the main file is published. Never leave committed pages in the WAL.
    with closing(sqlite3.connect(stage / "learnloop.db")) as db:
        if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise ValueError("临时库日志未写回")
    with runtime.connection(stage) as db:
        _check(db)
        if (runtime.load(db, gid) != data
                or dict(db.execute("SELECT id,value FROM versions WHERE goal=?", (gid,))) != versions
                or db.execute("SELECT * FROM events ORDER BY revision").fetchall() != history):
            raise ValueError("迁移记录校验失败")


def migrate(root):
    root = runtime.safe_root(root)
    old, new = root / "interview.db", root / "learnloop.db"
    if old.is_symlink() or not old.is_file() or new.is_symlink():
        raise ValueError("请核对旧库和目标路径")
    # Reserve the writer slot separately so SQLite backup can read a stable source.
    with closing(sqlite3.connect(old.as_uri()+"?mode=rw", uri=True)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        with closing(sqlite3.connect(old.as_uri()+"?mode=ro", uri=True)) as source:
            signature = _read(source)[0]
            if new.exists():
                try:
                    with runtime.connection(root) as db:
                        marker = db.execute("SELECT source_digest FROM legacy_migration").fetchone()
                except sqlite3.DatabaseError as exc:
                    raise ValueError("无法确认新库来源") from exc
                if marker != (signature,):
                    raise ValueError("新旧库并存，请明确选择工作区")
                return runtime.state(root)
            if any((root / ("learnloop.db"+s)).exists() for s in ("-wal", "-shm", "-journal")):
                raise ValueError("存在未恢复的新库日志")
            if shutil.disk_usage(root).free < 4 * old.stat().st_size:
                raise OSError(28, "迁移空间不足")
            restored = _archive(root, source, signature)
        with TemporaryDirectory(dir=root) as temp:
            stage = Path(temp)
            _build(stage, *restored)
            path = stage / new.name
            path.chmod(0o600)
            # Publish the closed database atomically without replacing a concurrent file.
            os.link(path, new)
    return runtime.state(root)
