"""Goal-local planning. The caller owns global ordering and plan versions."""
from copy import deepcopy
from datetime import date
from uuid import uuid4, uuid5, NAMESPACE_URL

from scripts import planning, curriculum

DAY = planning.DAY


def _minutes(value):
    if type(value) is not int or value < 0:
        raise ValueError("时长应为非负整数")
    return value


def allocate(minutes, fixed, ordered):
    free = _minutes(minutes) - _minutes(fixed)
    if free < 0:
        raise ValueError("锁定任务超预算")
    result = []
    for key, need in ordered:
        used = min(free, _minutes(need))
        result.append((key, used))
        free -= used
    return result


def add_task(data, p):
    """Expand daily/weekly repeats through until (inclusive) or the goal end."""
    title = p.get("title", "").strip()
    minutes = _minutes(p.get("minutes", 15))
    if not title or not minutes:
        raise ValueError("请填写任务名称和正时长")
    day = date.fromisoformat(p.get("date") or data.get("today") or str(date.today()))
    repeat = p.get("repeat") or p.get("recurrence") or "none"
    stride = {"none": 0, "daily": 1, "weekly": 7}.get(repeat)
    if stride is None:
        raise ValueError("未知重复周期")
    end = day
    if stride:
        until = p.get("until") or p.get("repeat_until") or data.get("profile", {}).get("end")
        if not until or date.fromisoformat(until) < day:
            raise ValueError("请指定有效的重复截止日")
        end = date.fromisoformat(until)
    rule = p.get("series_id") or p.get("id") or str(uuid5(
        NAMESPACE_URL, repr((title, str(day), repeat, p.get("node_id")))))
    tasks = data.setdefault("tasks", [])
    known = {t["id"] for t in tasks}
    for offset in range(0, (end - day).days + 1, stride or 1):
        stamp = str(day + offset * DAY)
        ident = f"{rule}-{stamp}" if stride else p.get("id") or str(uuid4())
        if ident in known:
            continue
        task = dict(node_id="", required=True, locked=False, paused=False,
                    resources=[], steps=[title], acceptance="完成并记录学习结果")
        task.update(deepcopy(p))
        task.update(id=ident, date=stamp, title=title, minutes=minutes, action="manual")
        if stride:
            task.update(series_id=rule, repeat=repeat, planned_date=stamp)
        tasks.append(task)


def _capacity(data, day, scale):
    key, default = ("weekday", 60) if day.weekday() < 5 else ("weekend", 240)
    override=data["profile"].get("exceptions",{}).get(str(day))
    if override in ("holiday","假期"):
        override=data["profile"].get("weekend",240)
    elif override in ("workday","工作日"):
        override=data["profile"].get("weekday",60)
    limit = _minutes(data["profile"].get(key, default) if override is None else override) * scale // 4
    return min(limit, _minutes(data.get("budgets", {}).get(str(day), limit)))


def _prioritize(nodes, limits, fixed):
    """Back-propagate latest start dates through prerequisite edges."""
    weights = {n["id"]: planning.rank(n)[0] for n in nodes}
    deadlines = {n["id"]: n["deadline"] for n in nodes if n.get("deadline")}
    days = sorted(limits, reverse=True)
    latest = {}
    for _ in range(len(nodes)):
        changed = False
        for node in nodes:
            key = node["id"]
            if key not in deadlines:
                continue
            due = deadlines[key]
            need = node.get("minutes", 60)
            start = due
            for stamp in days:
                if stamp <= due:
                    start = stamp
                    need -= max(0, limits[stamp] - fixed[stamp])
                    if need <= 0:
                        break
            latest[key] = start
            for parent in node.get("depends", []):
                if start < deadlines.get(parent, "9999-12-31"):
                    deadlines[parent] = start
                    changed = True
        if not changed:
            break
    ordered = sorted(nodes, key=lambda n: (latest.get(n["id"], "9999-12-31"),
                                           -n.get("priority", 0), -weights[n["id"]]))
    for index, node in enumerate(ordered):
        node["weight"] = len(nodes) - index
    return weights


def _assign_phases(plan):
    for task in plan["tasks"]:
        phase = next((p for p in plan["phases"] if p["start"] <= task["date"] <= p["end"]), None)
        if phase:
            task["phase_id"] = phase["id"]
        else:
            task.pop("phase_id", None)
    return plan


def preview(data, p):
    state = deepcopy(data)
    profile = state["profile"]
    today = date.fromisoformat(state.get("today") or str(date.today()))
    first = date.fromisoformat(profile.get("start") or p.get("start") or str(today))
    last = date.fromisoformat(profile.get("end") or p.get("end") or str(first + 29 * DAY))
    if last < first:
        raise ValueError("日期范围无效")
    profile.update(start=str(first), end=str(last))
    profile["role"] = profile.get("role") or profile.get("title") or "学习"
    if not profile.get("phases") and not state.get("phases"):
        final = profile.get("acceptance") or "独立完成目标并复盘"
        labels = [("基础", "掌握核心概念"), ("实践", "独立练习"), ("验收", final)]
        profile["phases"] = planning._goals(first, last, labels[-((last-first).days+1):],
                                             profile["role"])
    curriculum._identify_phases(profile.get("phases") or state["phases"])
    action = p.get("action", "generate")
    if action not in ("generate", "recover"):
        hard = {t["id"]: t for t in data.get("tasks", []) if t.get("hard")}
        if action == "move" and p.get("task_id") in hard:
            raise ValueError("硬节点不可改期")
        for task in state.get("tasks", []):
            if task["id"] in hard:
                task["locked"] = True
        plan = planning.preview(state, p)
        plan["tasks"] = [deepcopy(hard.get(t["id"], t)) for t in plan["tasks"]]
        return _assign_phases(plan)
    anchor = max(first, today) if today <= last else first
    start = date.fromisoformat(p.get("start") or str(anchor))
    end = date.fromisoformat(p.get("end") or str(min(last, start + 6 * DAY)))
    scale = planning.QUARTERS.get(p.get("mode", "standard"))
    if not scale or end < start:
        raise ValueError("强度或日期范围无效")
    limits = {str(start + i * DAY): _capacity(state, start + i * DAY, scale)
              for i in range((end - start).days + 1)}
    checks = state.get("checkins", {})
    tasks = state.setdefault("tasks", [])
    nodes = state["nodes"] = [n for n in state.get("nodes", []) if not n.get("inactive_seed")]

    # Charge actual minutes on their learning dates, including earlier tasks.
    for task in tasks:
        check = checks.get(task["id"], {})
        for stamp, row in check.get("days", {check.get("date") or task["date"]: check}).items():
            if stamp in limits:
                limits[stamp] = max(0, limits[stamp] - (row.get("minutes") or 0))
    protected = {}
    fixed = dict.fromkeys(limits, 0)
    for task in tasks:
        key = task["id"]
        status = checks.get(key, {}).get("status", "open")
        if task.get("action") in ("manual", "recover") or task.get("hard") or not task.get("node_id"):
            protected[key] = deepcopy(task)
            task.update(locked=True, node_id=task.get("node_id") or "")
        if status == "done" or task.get("locked") or task.get("paused"):
            protected.setdefault(key, deepcopy(task))
            total = task.setdefault("original_minutes", task["minutes"])
            task["minutes"] = 0 if status == "done" else max(0, total - (checks.get(key, {}).get("minutes") or 0))
        if (action == "recover" and task["date"] < str(start) and
                status in ("open", "partial", "doing") and
                not task.get("locked") and not task.get("paused")):
            task["date"] = str(start)
        if task["date"] in fixed and (task.get("locked") or task.get("paused") or status == "done"):
            fixed[task["date"]] += task["minutes"]

    warnings = []
    if action == "recover" and not any(t.get("action") == "recover" and
                                        t["date"] == str(start) for t in tasks):
        if limits[str(start)] - fixed[str(start)] >= 5:
            tasks.insert(0, dict(id=(str(data["goal_id"])+"-" if data.get("goal_id") else "")+f"recover-{start}", action="recover", date=str(start),
                                 title="回顾上次进度", minutes=5, node_id="", required=True,
                                 locked=True, paused=False, resources=[], steps=["写下下一步"],
                                 acceptance="明确下一步行动"))
        else:
            warnings.append("回归任务需要预留 5 分钟")

    # Reserve unavailable minutes locally so the legacy dependency scheduler
    # sees the exact daily cap without modifying its shared implementation.
    ceiling = max(limits.values())
    profile.update(weekday=ceiling, weekend=ceiling)
    reservations = set()
    for stamp, limit in limits.items():
        if fixed[stamp] > limit:
            warnings.append(f"{stamp} 固定任务超出预算 {fixed[stamp]-limit} 分钟")
        if limit < ceiling:
            ident = str(uuid4())
            reservations.add(ident)
            tasks.append(dict(id=ident, node_id="", date=stamp, locked=True,
                              minutes=ceiling-limit))
    state["attempts"] = [a for a in state.get("attempts", []) if a.get("node_id")]
    weights = _prioritize(nodes, limits, fixed)
    plan = planning.preview(state, dict(start=str(start), end=str(end)))
    plan["tasks"] = [protected.get(t["id"], t) for t in plan["tasks"]
                     if t["id"] not in reservations]
    remaining = {n["id"]: n.get("minutes", 60) for n in nodes
                 if n["id"] not in state.get("mastered", [])}
    for task in plan["tasks"]:
        key = task.get("node_id")
        if key in remaining and task.get("action") != "review":
            remaining[key] -= task.get("original_minutes", task["minutes"])
        if task.get("action") in ("study", "review"):
            if key in weights and "priority" in task and not task.get("locked"):
                task["priority"] = weights[key]
            if task["action"] == "study" and (key == (profile.get("domain") or "general") + "-0" or any(n["id"] == key and n.get("category") == "start" for n in nodes)):
                task.setdefault("category", "start")
            task.setdefault("steps", [task["title"], task.get("acceptance", "自测")])
    for node in nodes:
        due = node.get("deadline")
        key = node["id"]
        if due and key in remaining and due <= str(end):
            late = sum(t["minutes"] for t in plan["tasks"] if t.get("node_id") == key
                       and t["date"] > due and t.get("action") != "review")
            if remaining[key] + late > 0:
                warnings.append(f"{node['name']} 截至 {due} 缺口 {remaining[key]+late} 分钟")
    gap = sum(max(0, v) for v in remaining.values())
    if gap:
        warnings.append(f"当前排程未覆盖 {gap} 分钟")
    if warnings or plan["warnings"]:
        warnings.append("可缩减范围、增加预算或调整弹性日期")
    plan["warnings"].extend(warnings)
    return _assign_phases(plan)
