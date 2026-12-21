"""Local workspace selection and global commands inside runtime.connection(root, True)."""
from datetime import date
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from scripts import automation, runtime as rt, schedule


def registry(location, root=None):
    """Read the default Path or explicitly register an existing workspace."""
    file = Path(location).expanduser()
    if file.is_symlink():
        raise ValueError("拒绝链接注册表")
    if not file.exists() and root is None:
        return None
    data = json.loads(file.read_text(encoding="utf8")) if file.exists() else {
        "version": 1, "workspaces": {}}
    if data.get("version") != 1:
        raise ValueError("注册表版本不支持")
    paths = data["workspaces"]
    if root is None:
        wid = data["default"]
        path = rt.safe_root(paths[wid])
        with rt.connection(path) as db:
            if rt.uid(db) != wid or str(path) != paths[wid]:
                raise PermissionError("默认工作区已改变，请重新注册")
        return path
    path = rt.safe_root(root)
    with rt.connection(path) as db:
        wid = rt.uid(db)
    paths[wid] = str(path)
    data["default"] = wid
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=file.parent, encoding="utf8", delete=False) as tmp:
        tmp.write(rt.encode(data))
    Path(tmp.name).replace(file)
    return path


def _valid(*values):
    return all(isinstance(x, str) and x.strip() for x in values)


def bind(root, host, session, gid):
    if not _valid(host, session, gid):
        raise ValueError("绑定需要宿主、会话和目标")
    with rt.connection(root, True) as db:
        if not db.execute("SELECT 1 FROM goals WHERE id=?", (gid,)).fetchone():
            raise PermissionError("目标不存在")
        db.execute("INSERT OR REPLACE INTO bindings VALUES(?,?,?)", (host, session, gid))
    return gid


def bound(root, host, session):
    if not _valid(host, session):
        return None
    with rt.connection(root) as db:
        row = db.execute("SELECT goal FROM bindings WHERE host=? AND session=?",
                         (host, session)).fetchone()
        return row[0] if row else None


def global_state(db):
    data = dict(workspace_id=rt.uid(db), goal_id=None, revision=0, automations={},
                automation_runs=[])
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='global_state'").fetchone():
        row = db.execute("SELECT value FROM global_state WHERE id=1").fetchone()
        if row:
            data.update(json.loads(row[0]))
    return data


def _budget(db, data, p):
    day = date.fromisoformat(p["date"]).isoformat()
    goals = rt.summaries(db)
    ids = [g["id"] for g in goals if g["status"] == "active"]
    needs = p["needs"]
    if not isinstance(needs, dict) or set(needs) != set(ids) or not ids:
        raise ValueError("请提供所有活跃目标的需求分钟数")
    minutes = p["minutes"]
    if type(minutes) != int or not 0 <= minutes <= 1440:
        raise ValueError("每日预算应在 0 至 1440 分钟之间")
    reserved = {}
    for gid in ids:
        goal = rt.load(db, gid)
        reserved[gid] = 0
        for task in goal["tasks"]:
            check = goal["checkins"].get(task["id"], {})
            days = check.get("days", {check.get("date") or task["date"]: check})
            reserved[gid] += days.get(day, {}).get("minutes") or 0
            fixed = (task.get("locked") or task.get("hard") or task.get("paused")
                     or task.get("action") in ("manual", "recover") or not task.get("node_id")
                     or check.get("status") in ("doing", "partial"))
            if fixed and task["date"] == day and check.get("status") != "done":
                total = task.get("original_minutes", task["minutes"])
                reserved[gid] += max(0, total - (check.get("minutes") or 0))
        if type(needs[gid]) != int or needs[gid] < 0:
            raise ValueError("需求应为非负整数")
    ordered = [(gid, max(0, needs[gid] - reserved[gid])) for gid in ids]
    shares = schedule.allocate(minutes, sum(reserved.values()), ordered)
    after = {gid: reserved[gid] + n for gid, n in shares}
    before = json.loads(rt.budget_map(db).get(day, "{}"))
    preview = dict(date=day, minutes=minutes, before=before, after=after,
                   shortage={g: max(0, needs[g] - after[g]) for g in ids})
    args = {k: v for k, v in p.items() if k not in ("confirm", "preview_key")}
    key = rt.digest([data["workspace_id"], data["revision"], goals, args, preview])
    if p.get("confirm") is not True:
        db.execute("INSERT OR REPLACE INTO global_previews VALUES(?,?)",
                   (key, rt.encode(preview)))
        return dict(preview=preview, preview_key=key)
    row = db.execute("SELECT value FROM global_previews WHERE token=?", (key,)).fetchone()
    if p.get("preview_key") != key or not row:
        raise rt.Conflict("预算或目标已变化，请重新预览")
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",
               (day, rt.encode(json.loads(row[0])["after"])))
    data.setdefault("limits", {})[day] = minutes
    return dict(budget=preview)


def global_command(db, body):
    """Caller checks trusted global scope and host identity before dispatch."""
    if not db.in_transaction:
        raise ValueError("需要工作区写事务")
    data = global_state(db)
    if (body.get("workspace_id") != data["workspace_id"] or body.get("goal_id") is not None
            or body.get("scope", "global") != "global"):
        raise PermissionError("全局范围不匹配")
    rid, rev = body.get("request_id"), body.get("expected_revision")
    kind, p = body.get("kind"), body.get("payload")
    if not _valid(rid) or type(rev) != int or not isinstance(p, dict):
        raise ValueError("全局命令格式错误")
    fingerprint = rt.digest(body)
    prior = db.execute("SELECT digest,goal FROM events WHERE request_id=?", (rid,)).fetchone()
    if prior:
        if prior != (fingerprint, None):
            raise rt.Conflict("请求 ID 冲突")
        return dict(data, execute=False)
    if data["revision"] != rev:
        raise rt.Conflict("全局版本已变化，请刷新")
    db.execute("CREATE TABLE IF NOT EXISTS global_previews(token TEXT PRIMARY KEY, value TEXT)")
    if kind == "note":
        if not isinstance(p["text"], str):
            raise ValueError("笔记格式错误")
        data.setdefault("notes", {})[date.fromisoformat(p["date"]).isoformat()] = p["text"]
        result = {}
    elif kind == "budget":
        result = _budget(db, data, p)
        if "preview" in result:
            return dict(data, **result)
    elif kind in ("automation", "automation_run"):
        old = rt.encode(data)
        record = automation.apply(data, kind, dict(p, request_id=p.get("request_id", rid)))
        result = dict(record=record, execute=record.get("execute", False))
        if old == rt.encode(data):
            db.execute("INSERT INTO events VALUES(?,?,NULL,?)", (rid, fingerprint, rev))
            return dict(data, **result)
    else:
        raise ValueError("未知全局操作")
    data["revision"] += 1
    db.execute("CREATE TABLE IF NOT EXISTS global_state(id INTEGER PRIMARY KEY, value TEXT)")
    db.execute("INSERT OR REPLACE INTO global_state VALUES(1,?)", (rt.encode(data),))
    db.execute("INSERT INTO events VALUES(?,?,NULL,?)", (rid, fingerprint, data["revision"]))
    db.execute("DELETE FROM global_previews")
    return dict(data, **result)
