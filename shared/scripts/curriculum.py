"""Offline, goal-local curriculum commands. No workspace or network access."""
from datetime import date
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import uuid4

from scripts import knowledge, planning, profile, scenes

ROOT = Path(__file__).resolve().parents[2] / "domains"
FIELDS = {"目标": "title", "目标名称": "title", "学习目标": "title", "领域": "domain",
          "期望成果": "outcome", "验收条件": "acceptance", "模块": "modules"}


def local_file(base, relative):
    if Path(relative).is_absolute():
        raise ValueError("越界")
    target = (base / relative).resolve()
    target.relative_to(base.resolve())
    if not target.is_file():
        raise ValueError("资料不可用")
    return target


def _seed(pr, packs):
    domain = pr["domain"]
    pack = packs.get(domain)
    if pack:
        rows = pack["rows"]
    else:
        domain = "general"
        rows = [
            ("闭卷初试", "不查资料，写下一个具体问题并尝试解答", "留下初答并标出一处不确定的判断"),
            ("概念辨析", "选出初答中的关键概念，用自己的话解释", "各举一个符合与不符合定义的例子"),
            ("对照纠错", "对照可信示例逐步检查初答", "记录差异、修正理由和依据"),
            ("独立迁移", "改变一个条件后重新作答", "说明结果如何变化并独立验证"),
            ("间隔回忆", "隔日遮住笔记重做初题", "对照初答列出已纠正和仍遗漏的要点"),
        ]
    budget = min((pr[k] for k in ("weekday", "weekend") if pr[k]), default=10)
    nodes = []
    for i, (name, action, check) in enumerate(rows):
        links = pack["by_node"][name] if pack else []
        exercise = f"{pr['title']} · {action}"
        nodes.append(dict(id=f"{domain}-{i}", name=name, module=domain, aliases=[],
                          depends=[nodes[-1]["id"]] if nodes else [], scenarios=[pr["role"]],
                          minutes=min(budget, 10 if not i else 30), depth="应用", target_level=3,
                          resources=[r.copy() for r in links],
                          resource_status="待核验" if links else "待补充", exercise=exercise,
                          question=f"{exercise}。{check}。", acceptance=check))
    if pack and "知识匹配：按目标" in pack["docs"]["DOMAIN"]:
        selected = scenes.select_topics(pr)
        pr["matched_topics"] = list(selected)
        seen = {n["name"] for n in nodes}
        intent = " ".join([pr["title"], *pr.get("directions", [])]).casefold()
        for key, topic in selected.items():
            parent = nodes[0]["id"]
            for i, (name, action, check) in enumerate(topic["rows"]):
                triggers = topic["advanced"].get(name)
                if domain == "programming" and triggers and not any(t in intent for t in triggers):
                    continue
                if name in seen:
                    continue
                seen.add(name)
                ident = f"{domain}:topic:{key}:{i}"
                links = topic["by_node"][name]
                exercise = f"{pr['title']} · {action}"
                nodes.append(dict(id=ident, module=domain, topic=key, name=name,
                                  depends=[parent], scenarios=[pr["role"]], aliases=[],
                                  minutes=min(budget,30), depth="应用", target_level=3,
                                  resources=links, resource_status="待核验" if links else "待补充",
                                  exercise=exercise, question=exercise+"。"+check, acceptance=check))
                parent = ident
    return nodes


def outline(items, domain):
    if not isinstance(items,list) or not items:
        raise ValueError("outline 需要至少一项练习")
    nodes = []
    for item in items:
        if not isinstance(item,dict) or not all(isinstance(item.get(k),str) and item[k].strip()
                for k in ("id","name","exercise","acceptance")):
            raise ValueError("请补全练习 ID、名称、动作与验收")
        if any(n["id"]==item["id"] or n["name"]==item["name"] for n in nodes):
            raise ValueError("练习重复")
        for r in item.get("resources", []):
            _url_key(r["url"])
        nodes = knowledge.merge_nodes(nodes,dict(item,module=domain,custom_outline=True,
                                      question=item.get("question",item["acceptance"])))
    return nodes


def _identify_phases(phases, previous=()):
    seen = {"final"}
    for i, phase in enumerate(phases):
        matches = [p for p in previous if p.get("name") == phase.get("name")]
        prior = matches[0] if len(matches) == 1 else {}
        if not prior and len(previous) == len(phases):
            prior = previous[i]
        key = phase.get("id") or prior.get("id")
        if not key:
            key = str(uuid4()) if previous else f"phase-{i+1}"
        if not isinstance(key, str) or not key.strip() or key in seen:
            raise ValueError("阶段标识无效或重复")
        seen.add(key)
        phase["id"] = key
        phase.setdefault("goal", phase.get("name", "阶段验收"))


def _onboard(data, kind, p):
    packs, errors = scenes.discover(ROOT)
    custom = p.get("outline")
    if custom is not None:
        if kind!="create":
            raise ValueError("已有目标请用 node 增量调整")
        p={k:v for k,v in p.items() if k!="outline"}
    old = data.get("profile", {})
    raw = profile._markdown(p["markdown"]) if kind == "import" else p
    patch = {FIELDS.get(k, k): v.strip() if isinstance(v, str) else v
             for k, v in raw.items() if v is not None and (not isinstance(v, str) or v.strip())}
    if not old.get("title") and patch.keys() <= {"theme", "appearance"} and kind == "profile":
        data["profile"] = {**old, **patch}
        return
    title = patch.get("title") or old.get("title") or patch.get("role") or old.get("role")
    domain = patch.get("domain", old.get("domain", "general"))
    if not isinstance(title, str) or not title.strip() or not isinstance(domain, str):
        raise ValueError("需要学习目标和有效领域")
    if domain in errors:
        raise ValueError(errors[domain])
    patch.update(title=title, domain=domain, domain_draft=domain != "general" and domain not in packs)
    patch.setdefault("role", title if old.get("role") == old.get("title") else old.get("role") or title)
    if "exceptions" in patch:
        exceptions=patch["exceptions"]
        if isinstance(exceptions,str):
            entries={}
            for line in exceptions.splitlines():
                if not line.strip():
                    continue
                day, value = line.replace("：","=").replace(":","=").split("=",1)
                value=value.strip()
                entries[day.strip()]=int(value) if value.isdecimal() else value
            exceptions=entries
        if not isinstance(exceptions,dict):
            raise ValueError("例外日期每行填写 YYYY-MM-DD=分钟、假期或工作日")
        for day,value in exceptions.items():
            if date.fromisoformat(day).isoformat()!=day or not (
                value in ("holiday","workday","工作日","假期") or type(value) is int and 0<=value<=1440):
                raise ValueError("例外日期或时长无效")
        patch["exceptions"]=exceptions
    pr, conflicts = profile.preview(old, patch)
    pr["sources"] = {**old.get("sources", {}), **dict.fromkeys(patch, p.get("source", kind))}
    pr["gaps"] = [k for k in ("outcome", "acceptance") if not pr.get(k)]
    if p.get("preview") or p.get("draft"):
        data["profile_draft"] = dict(profile=pr, conflicts=conflicts)
        return
    if "phases" not in patch and (not pr.get("phases") or old.get("auto_phases")):
        pr["phases"] = planning._goals(date.fromisoformat(pr["start"]), date.fromisoformat(pr["end"]),
                                      [("起步", "完成初试"), ("实践", "对照纠错"),
                                       ("独立验证", "迁移应用")], title)
        pr["auto_phases"] = True
    elif patch.get("phases"):
        pr["auto_phases"] = False
    _identify_phases(pr["phases"], old.get("phases", []))
    nodes = data.get("nodes", [])
    if domain != old.get("domain"):
        pr.pop("matched_topics", None)
        pr.pop("outline_source", None)
    if custom is not None:
        nodes = outline(custom,domain)
        nodes[0].setdefault("category","start")
        pr["outline_source"]="host"
    elif not nodes or domain != old.get("domain"):
        known = {n["id"] for n in nodes}
        nodes = nodes + [n for n in _seed(pr, packs) if n["id"] not in known]
    elif any(old.get(k) != pr[k] for k in ("title", "role", "weekday", "weekend")):
        previous = {n["id"]: n for n in _seed(old, packs)}
        refreshed = {n["id"]: n for n in _seed(pr, packs)}
        for node in nodes:
            key = node["id"]
            if key in previous and key in refreshed and not node.get("custom_outline") and previous[key]["name"] == refreshed[key]["name"] == node["name"]:
                for field in ("exercise", "question", "minutes", "scenarios"):
                    if node.get(field) == previous[key][field]:
                        node[field] = refreshed[key][field]
    # Keep historical seed nodes addressable without scheduling inactive domains.
    active = domain if domain in packs else "general"
    for node in nodes:
        module = node.get("module")
        if node.get("topic") or node.get("custom_outline"):
            node["inactive_seed"] = module != active
        elif module in (*packs, "general", old.get("domain")) and isinstance(module, str) and re.fullmatch(re.escape(module) + r"-[0-9]+", node["id"]):
            node["inactive_seed"] = module != active
    modules = [] if pr.get("outline_source") else pr.get("modules") or []
    if isinstance(modules, str):
        modules = re.split("[,，、;；\n]", modules)
    for name in modules:
        if name.strip():
            nodes = knowledge.merge_nodes(nodes, {"name": name.strip()})
    if not old and custom is None and domain in packs and "知识匹配：按目标" in packs[domain]["docs"]["DOMAIN"]:
        data.setdefault("requests", []).append(dict(id=uuid4().hex,kind="按目标核对知识点并补全资料",status="pending",result=""))
    data.update(profile=pr, nodes=nodes)
    data.pop("profile_draft", None)


def _level(value):
    if type(value) is not int or not 0 <= value <= 5:
        raise ValueError("等级越界")
    return value


def _mastery(data, key, p):
    source = p.get("source", "user")
    if source not in ("user", "ai"):
        raise ValueError("未知评价来源")
    value = p.get("level", 3)
    if value is not None:
        _level(value)
    record = data.setdefault("evaluations", {}).setdefault(key, {})
    record[source] = value
    record.setdefault("history", []).append(dict(source=source, level=value, evidence=p.get("evidence")))
    effective = record.get("user")
    if effective is None:
        effective = record.get("ai") or 0
    data.setdefault("mastery", {})[key] = effective
    mastered = [k for k in data.get("mastered", []) if k != key]
    data["mastered"] = mastered + ([key] if effective >= 3 else [])


def _url_key(url):
    if not isinstance(url, str) or re.search(r'[\s\\\x00-\x1f]', url):
        raise ValueError("无效资料链接")
    if re.fullmatch(r"/api/materials/[\w-][\w.-]*", url):
        return url
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username is not None:
        raise ValueError("无效资料链接")
    port = u.port if u.port is not None else (443 if u.scheme == "https" else 80)
    return repr((u.scheme, u.hostname, port, u.path or "/", u.query))


def _resource(data, p):
    patch = {k: v for k, v in p.items() if k not in ("node_id", "task_id", "resource_id")}
    index = data.get("resources", [])
    rid = p.get("resource_id") or patch.pop("id", None)
    prior = next((r for r in index if r["id"] == rid), {})
    if rid and not prior:
        raise ValueError("找不到资料")
    key = _url_key(patch.get("url", prior.get("url")))
    same = next((r for r in index if _url_key(r["url"]) == key), {})
    if prior and same and prior != same:
        raise ValueError("链接已绑定其他资料")
    prior = prior or same
    item = {"title": patch.get("url"), "preference": "推荐", "usage": "主资料",
            "source": "user", "version": None, "verified_at": None, "status": "待核验",
            **prior, **patch, "id": prior.get("id") or str(uuid4())}
    if item["preference"] not in ("核心", "推荐", "补充", "收藏", "不再推荐"):
        raise ValueError("无效偏好")
    targets = []
    for field, group in (("node_id", "nodes"), ("task_id", "tasks")):
        rows = data.get(group, [])
        if field in p and not any(row["id"] == p[field] for row in rows):
            raise ValueError("找不到绑定对象")
        for row in rows:
            refs = row.get("resources", [])
            rest = [r for r in refs if r.get("id") != item["id"] and _url_key(r["url"]) != key]
            if len(rest) != len(refs) or row["id"] == p.get(field):
                targets.append((row, rest))
    for row, rest in targets:
        row["resources"] = rest + [item.copy()]
        row.pop("resource_status", None)
    data["resources"] = [r for r in index if r["id"] != item["id"]] + [item]


def apply(data, kind, p):
    if kind in ("create", "profile", "import"):
        _onboard(data, kind, p)
    elif kind == "node":
        candidate = knowledge.merge_nodes(data.get("nodes", []), p)
        for r in p.get("resources", []):
            _url_key(r.get("url"))
        if "target_level" in p:
            _level(p["target_level"])
        data["node_preview" if p.get("preview") else "nodes"] = candidate
    elif kind == "mastery":
        if not any(n["id"] == p.get("node_id") for n in data.get("nodes", [])):
            raise ValueError("找不到知识点")
        _mastery(data, p["node_id"], p)
    elif kind == "resource":
        _resource(data, p)
    else:
        raise ValueError("未知课程操作")
