"""Local command boundary. Reads never initialize a missing workspace."""
from contextlib import closing, contextmanager
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from scripts.store import Conflict


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def safe_root(path):
    root = Path(path).expanduser().resolve()
    repo = Path(__file__).resolve().parents[2]
    if root == repo or repo in root.parents or any(
            p.name.startswith("learn-loop") and (p/"SKILL.md").exists()
            for p in (root,*root.parents)):
        raise ValueError("请使用安装目录外的私人工作区")
    return root


def open_db(path):
    db = sqlite3.connect(path, timeout=5)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS identity(id INTEGER PRIMARY KEY CHECK(id=1), uid TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS goals(id TEXT PRIMARY KEY, revision INTEGER, status TEXT, priority INTEGER, title TEXT);
    CREATE TABLE IF NOT EXISTS fields(goal TEXT REFERENCES goals(id), key TEXT, value TEXT, PRIMARY KEY(goal,key));
    CREATE TABLE IF NOT EXISTS events(request_id TEXT PRIMARY KEY, digest TEXT, goal TEXT REFERENCES goals(id), revision INTEGER);
    CREATE TABLE IF NOT EXISTS versions(goal TEXT REFERENCES goals(id), id INTEGER, value TEXT, PRIMARY KEY(goal,id));
    CREATE TABLE IF NOT EXISTS previews(goal TEXT REFERENCES goals(id), token TEXT, value TEXT, PRIMARY KEY(goal,token));
    CREATE TABLE IF NOT EXISTS bindings(host TEXT, session TEXT, goal TEXT REFERENCES goals(id), PRIMARY KEY(host,session));
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    """)
    with db:
        db.execute("INSERT OR IGNORE INTO identity VALUES(1,?)",(uuid4().hex,))
    return db


def init(path):
    root = safe_root(path)
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    file = root/"learnloop.db"
    if file.is_symlink():
        raise ValueError("拒绝链接数据库")
    if not file.exists():
        if (root/"interview.db").exists():
            raise ValueError("检测到旧数据库，请先 migrate")
        with closing(open_db(file)):
            pass
    return state(root)


@contextmanager
def connection(root, write=False):
    path = safe_root(root)/"learnloop.db"
    if not path.is_file() or path.is_symlink():
        raise ValueError("工作区不存在，请核对目录或显式 init / migrate")
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=5)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db


def uid(db):
    return db.execute("SELECT uid FROM identity").fetchone()[0]


def summaries(db):
    return [dict(id=i,revision=r,status=s,priority=p,title=t)
            for i,r,s,p,t in db.execute("SELECT * FROM goals ORDER BY priority,rowid")]


def blank(db):
    return dict(workspace_id=uid(db),goal_id=None,revision=0,profile={},tasks=[],nodes=[],
                versions=[],phases=[],weeks=[],warnings=[],attempts=[],checkins={},requests=[],
                mastered=[],mastery={},notes={},activities=[],ledger=[],achievements=[])


def load(db,gid):
    rows = dict(db.execute("SELECT key,value FROM fields WHERE goal=?",(gid,)))
    if not rows:
        raise PermissionError("目标不存在")
    data = blank(db)
    data.update({k:json.loads(v) for k,v in rows.items()})
    return data


def save(db,d):
    gid=d["goal_id"]
    title=d["profile"].get("title") or d["profile"].get("role")
    if not title:
        raise ValueError("请输入学习目标")
    db.execute("""INSERT INTO goals VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
        revision=excluded.revision,status=excluded.status,priority=excluded.priority,title=excluded.title""",
        (gid,d["revision"],d["status"],d["priority"],title))
    db.executemany("""INSERT INTO fields VALUES(?,?,?) ON CONFLICT(goal,key)
        DO UPDATE SET value=excluded.value WHERE fields.value!=excluded.value""",
        [(gid,k,encode(v)) for k,v in d.items() if k not in ("goals","budgets")])


def resolve(ids,explicit=None,activity=None,bound=None,forced=None):
    chosen=explicit or activity or forced or bound or (ids[0] if len(ids)==1 else None)
    if chosen not in ids or any(x and x!=chosen for x in (activity,forced)):
        raise PermissionError("请指定匹配的目标")
    return chosen


def view(db,gid=None):
    from scripts.scenes import catalog
    items=summaries(db)
    if gid is None and len(items)==1:
        gid=items[0]["id"]
    if gid is None:
        return dict(blank(db),goals=items,**catalog())
    from scripts.progress import RULES, _category
    data=load(db,gid)
    for task in data["tasks"]:
        task["xp"]=task["minutes"]*RULES["minute"]+RULES["completion"][_category(task)]
    return dict(data,goals=[i for i in items if i["id"]==gid],**catalog(data["profile"].get("domain")))


def state(root,goal_id=None):
    with connection(root) as db:
        return view(db,goal_id)


def overview(root):
    with connection(root) as db:
        result=[]
        for item in summaries(db):
            d=load(db,item["id"])
            tasks=[{k:v for k,v in t.items() if k in
                    ("id","title","minutes","date","category","required","paused","node_id","phase_id")}
                    for t in d["tasks"]]
            checks={k:{"days":{day:{f:row.get(f) for f in ("minutes","status")} for day,row in v.get("days",{}).items()},"status":v.get("status"),"minutes":v.get("minutes",0)}
                    for k,v in d["checkins"].items()}
            awards=[{k:a[k] for k in ("phase_id","title","date")} for a in d["achievements"]]
            result.append(dict(item,tasks=tasks,checkins=checks,phases=d["phases"],
                               ledger=d["ledger"],achievements=awards,
                               assessment_days=sorted({a["date"] for a in d["attempts"] if a.get("answer")})))
        from scripts.sessions import global_state
        info=global_state(db)
        return dict(workspace_id=uid(db),goals=result,revision=info["revision"],
                    budgets={k:json.loads(v) for k,v in budget_map(db).items()},
                    limits=info.get("limits",{}),notes=info.get("notes",{}))


def budget_map(db):
    return {day:n for day,n in db.execute("SELECT key,value FROM settings")}


def plan(db,d,p):
    from scripts import schedule
    gid=d["goal_id"]
    args={k:v for k,v in p.items() if k not in ("confirm","preview_key")}
    base=[gid,d["revision"],args,budget_map(db),date.today().isoformat()]
    if p.get("confirm") is not True:
        if args.get("action")=="restore":
            row=db.execute("SELECT value FROM versions WHERE goal=? AND id=?",(gid,args["version_id"])).fetchone()
            if not row:
                raise ValueError("版本不存在")
            result=json.loads(row[0])
            keep={t["id"]:t for t in d["tasks"] if t.get("locked") or
                  d["checkins"].get(t["id"],{}).get("status") in ("done","partial","doing")}
            result["tasks"]=[t for t in result["tasks"] if t["id"] not in keep]+list(keep.values())
        else:
            budgets={day:json.loads(value).get(gid,0) for day,value in budget_map(db).items()}
            result=schedule.preview(dict(d,budgets=budgets),args)
        from scripts.progress import titles, RULES
        for phase,title in zip(result["phases"],titles(len(result["phases"]))):
            phase.setdefault("achievement",title)
            phase.setdefault("reward",str(RULES["phase"])+" XP")
        key=digest([base,result])
        db.execute("INSERT OR REPLACE INTO previews VALUES(?,?,?)",(gid,key,encode(result)))
        return dict(preview=result,preview_key=key)
    key=p.get("preview_key")
    row=db.execute("SELECT value FROM previews WHERE goal=? AND token=?",(gid,key)).fetchone()
    if not row or digest([base,json.loads(row[0])])!=key:
        raise ValueError("请重新预览后确认")
    number=d["revision"]+1
    db.execute("INSERT INTO versions VALUES(?,?,?)",(gid,number,row[0]))
    d.update(json.loads(row[0]))
    d["versions"].append(dict(id=number,reason=args.get("action","generate")))


def apply(db,d,kind,p):
    if kind in ("create","profile","import","node","mastery","resource"):
        from scripts import curriculum
        curriculum.apply(d,kind,p)
    elif kind=="reuse":
        from scripts import curriculum
        if p.get("confirm") is not True or p["source_goal"]==d["goal_id"]:
            raise PermissionError("请明确确认跨目标复用")
        source=load(db,p["source_goal"])
        if source["revision"]!=p["source_revision"]:
            raise Conflict("来源目标已变化")
        level=source["mastery"].get(p["source_node"])
        if level is None:
            raise ValueError("没有可复用的掌握度")
        evidence={k:p[k] for k in ("source_goal","source_revision","source_node")}
        curriculum.apply(d,"mastery",dict(node_id=p["node_id"],source="ai",
                                           level=level,evidence=evidence))
    elif kind=="plan":
        return plan(db,d,p)
    elif kind=="task":
        from scripts.schedule import add_task
        add_task(d,p)
    elif kind in ("batch","checkin","activity","attempt","achievement"):
        from scripts import progress
        progress.apply(d,kind,p)
    elif kind=="note":
        day=date.fromisoformat(p["date"]).isoformat()
        if not isinstance(p["text"],str):
            raise ValueError("笔记格式错误")
        d["notes"][day]=p["text"]
    elif kind=="goal":
        status=p.get("status",d["status"])
        priority=p.get("priority",d["priority"])
        if status not in ("active","draft","completed","paused","archived") or type(priority)!=int:
            raise ValueError("目标状态或优先级错误")
        d.update(status=status,priority=priority)
    elif kind=="request":
        request=next((x for x in d["requests"] if x["id"]==p["id"]),None)
        if request is None:
            d["requests"].append(p)
        else:
            request.update(p)
    else:
        raise ValueError("未知操作")


def command(root,body,forced=None):
    try:
        with connection(root,True) as db:
            if body["workspace_id"]!=uid(db):
                raise PermissionError("工作区不匹配")
            rid,rev,kind,p=(body[k] for k in ("request_id","expected_revision","kind","payload"))
            gid=body.get("goal_id")
            if not isinstance(rid,str) or not rid or type(rev)!=int or not isinstance(p,dict):
                raise ValueError("命令格式错误")
            if body.get("scope")=="global":
                if forced:
                    raise PermissionError("目标会话不能写全局状态")
                from scripts.sessions import global_command
                return global_command(db,body)
            if body.get("scope","goal")!="goal":
                raise PermissionError("未知范围")
            if forced and (gid!=forced or kind=="reuse"):
                raise PermissionError("目标越界")
            if kind=="create":
                if gid or rev!=0:
                    raise ValueError("新建目标版本必须为零")
            elif not isinstance(gid,str) or not gid:
                raise ValueError("必须指定目标")
            fingerprint=digest(body)
            prior=db.execute("SELECT digest,goal FROM events WHERE request_id=?",(rid,)).fetchone()
            if prior:
                if fingerprint!=prior[0]:
                    raise Conflict("请求 ID 冲突")
                return dict(view(db,prior[1]),execute=False) if kind=="automation_run" else view(db,prior[1])
            if kind=="create":
                gid=uuid4().hex
                d=dict(blank(db),goal_id=gid,status="active",priority=1)
            else:
                d=load(db,gid)
            if rev!=d["revision"]:
                raise Conflict("版本已变化，请刷新")
            if d["status"]!="active" and kind not in ("goal","automation"):
                raise PermissionError("请先恢复目标")
            extra={}
            if kind in ("automation","automation_run"):
                from scripts import automation
                before=encode(d)
                record=automation.apply(d,kind,dict(p,request_id=p.get("request_id",rid)))
                extra=dict(record=record,execute=record.get("execute",False))
                if before==encode(d):
                    db.execute("INSERT INTO events VALUES(?,?,?,?)",(rid,fingerprint,gid,rev))
                    return dict(view(db,gid),**extra)
                preview=None
            else:
                preview=apply(db,d,kind,p)
            if preview:
                return dict(view(db,gid),**preview)
            if kind=="goal" and d["status"]!="active":
                for binding in d.get("automations",{}).values():
                    if binding["status"]=="active":
                        binding["status"]="paused"
            d["revision"]+=1
            save(db,d)
            db.execute("INSERT INTO events VALUES(?,?,?,?)",(rid,fingerprint,gid,d["revision"]))
            db.execute("DELETE FROM previews WHERE goal=?",(gid,))
            return dict(view(db,gid),**extra)
    except (TypeError,KeyError,IndexError,AttributeError,OverflowError) as exc:
        raise ValueError("请核对命令字段与类型") from exc
