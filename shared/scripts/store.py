from contextlib import closing
from scripts import profile, planning, knowledge, review
import json

class Conflict(ValueError):
    pass

import sqlite3

def connect(root):
    db = sqlite3.connect(root / "interview.db", timeout=5)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("""CREATE TABLE IF NOT EXISTS events(
        revision INTEGER PRIMARY KEY,
        request_id TEXT UNIQUE NOT NULL,
        body TEXT NOT NULL
    )""")
    db.execute("CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY, data TEXT)")
    return db


def submit(db, request_id, expected_revision, kind, payload, update=None):
    body = json.dumps([kind, payload], sort_keys=True, allow_nan=False)
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT revision,body FROM events WHERE request_id=?",
                         (request_id,)).fetchone()
        if old:
            if old[1] != body:
                raise Conflict("request conflict")
            return old[0]
        revision = db.execute("SELECT COALESCE(MAX(revision),0) FROM events").fetchone()[0]
        if revision != expected_revision:
            raise Conflict("refresh required")
        db.execute("INSERT INTO events VALUES(?,?,?)", (revision+1, request_id, body))
        if update:
            update(revision+1)
        return revision+1

def _load(db, key=0):
    row = db.execute("SELECT data FROM snapshots WHERE id=?", (key,)).fetchone()
    if row:
        return json.loads(row[0])
    if key:
        raise ValueError("计划版本不存在")
    return dict(revision=0, profile={}, nodes=[], tasks=[], versions=[], checkins={},
                attempts=[], requests=[], mastered=[], phases=[], weeks=[], warnings=[])


def state(root):
    from scripts.bootstrap import initialize
    with closing(connect(initialize(root))) as db:
        return _load(db)


def _plan(db, data, p):
    if p.get("action") == "restore":
        key = int(p["version_id"])
        if key <= 0:
            raise ValueError("无效版本")
        result = _load(db, key)
        preserved = {t["id"]: t for t in data["tasks"]
                     if t.get("locked") or data["checkins"].get(t["id"], {}).get("status") == "done"}
        result["tasks"] = [t for t in result["tasks"] if t["id"] not in preserved] + list(preserved.values())
        return result
    return planning.preview(data, p)


def _apply(db, data, kind, p):
    if kind in ("profile", "import"):
        patch = profile._markdown(p["markdown"]) if kind == "import" else p
        if not data["profile"].get("role") and set(patch) <= {"theme","appearance"}:
            data["profile"].update(patch)
            return
        old = data["profile"]
        current, _ = profile.preview(old, patch)
        if any(old.get(k) != current.get(k) for k in ("role","directions","modules")):
            known = {n["id"] for n in data["nodes"]}
            data["nodes"].extend(n for n in knowledge.build(current) if n["id"] not in known)
        data["profile"] = current
    elif kind == "plan":
        result = _plan(db, data, p)
        key = data["revision"]
        db.execute("INSERT INTO snapshots VALUES(?,?)", (key,json.dumps(result)))
        data.update(result)
        data["versions"].append(dict(id=key, reason=p.get("action","generate")))
    elif kind == "checkin":
        tid = p["task_id"]
        if tid not in {t["id"] for t in data["tasks"]} or p["status"] not in ("open","doing","done","partial"):
            raise ValueError("任务或打卡状态无效")
        if type(p.get("minutes",0)) is not int or not 0 <= p.get("minutes",0) <= 1440:
            raise ValueError("无效打卡时长")
        data["checkins"][tid] = dict({"minutes":0,"note":""}, **p)
    elif kind == "node":
        data["nodes"] = knowledge.merge_nodes(data["nodes"], p)
    elif kind == "attempt":
        if p["node_id"] not in {n["id"] for n in data["nodes"]}:
            raise ValueError("知识点不存在")
        data["attempts"].append(review.assess(p))
        data["mastered"] = review.mastered(data["attempts"])
    elif kind == "request":
        row = next((r for r in data["requests"] if r["id"] == p["id"]), None)
        if row is None:
            data["requests"].append(p)
        else:
            row.update(p)
    else:
        raise ValueError("未知命令")


def command(root, body):
    from scripts.bootstrap import initialize
    with closing(connect(initialize(root))) as db:
        try:
            rid, rev, kind, p = (body[k] for k in ("request_id","expected_revision","kind","payload"))
            if not isinstance(rid,str) or not rid or type(rev) is not int or not isinstance(p,dict):
                raise ValueError("无效命令")
            if kind == "plan" and p.get("confirm") is not True:
                data = _load(db)
                if rev != data["revision"]:
                    raise Conflict("refresh required")
                return dict(data, preview=_plan(db,data,p))
            def update(n):
                data = _load(db)
                data["revision"] = n
                _apply(db,data,kind,p)
                db.execute("INSERT OR REPLACE INTO snapshots VALUES(0,?)",
                           (json.dumps(data,allow_nan=False),))
            submit(db,rid,rev,kind,p,update)
            return _load(db)
        except (KeyError,TypeError,AttributeError,OverflowError) as exc:
            raise ValueError("命令字段缺失或格式有误") from exc
