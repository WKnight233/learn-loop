"""Pure scheduling previews. Persistence and version restoration belong to the caller."""
from scripts.knowledge import rank
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta

QUARTERS = {"minimum": 1, "light": 2, "standard": 4, "intensive": 6}
DAY = timedelta(days=1)


def _goals(start, end, labels, role):
    count = min(len(labels), (end - start).days + 1)
    size = (end - start).days + 1
    return [dict(name=name, start=str(start + DAY * (size * i // count)),
                 end=str(start + DAY * (size * (i + 1) // count - 1)),
                 goal=role + " · " + goal)
            for i, (name, goal) in enumerate(labels[:count])]


def _generate(state, tasks, start, end, scale, warnings):
    profile = state["profile"]
    checks = state.get("checkins", {})
    nodes = {n["id"]: n for n in state["nodes"]}
    attempts = sorted(state.get("attempts", []), key=lambda a: a.get("date", ""))
    due = {a["node_id"]: a.get("due") for a in attempts}
    remaining = {k: n.get("minutes", 60) for k, n in nodes.items()}
    for k in state.get("mastered", []):
        remaining[k] = 0
    kept, pending = [], []
    used = Counter()
    ready = {}
    for t in tasks:
        key = t["node_id"]
        check = checks.get(t["id"], {})
        status = check.get("status", "open")
        day = date.fromisoformat(t["date"])
        fixed = (status == "done" or t.get("locked") or t.get("paused")
                 or not start <= day <= end)
        if not fixed and status == "open":
            continue
        total = t.get("original_minutes", t["minutes"])
        if t.get("action") == "review":
            if t.get("due") == due.get(key):
                due.pop(key, None)
        else:
            remaining[key] = remaining.get(key, 0) - total
            if fixed and status != "done":
                ready[key] = max(ready.get(key, start), date.max if t.get("paused") else day)
        if fixed:
            kept.append(t)
            used[day] += t["minutes"]
        else:
            t["original_minutes"] = total
            t["minutes"] = max(0, total - check.get("minutes", 0))
            pending.append(t)

    ids = {t["id"] for t in kept + pending}
    ids.update(k for k, check in checks.items() if check.get("status") != "open")
    reviews = {k: d for k, d in due.items() if d and k in nodes and d <= str(end)}
    day = start
    while day <= end:
        budget = (profile.get("weekday", 60) if day.weekday() < 5
                  else profile.get("weekend", 240))
        free = budget * scale // 4 - used[day]
        while free > 0:
            blocked = {t["node_id"] for t in pending}
            def eligible(k):
                return all(remaining.get(dep, 1) <= 0 and dep not in blocked
                           and ready.get(dep, start) <= day for dep in nodes[k].get("depends", []))

            active = next((t for t in pending if t["node_id"] in nodes
                           and eligible(t["node_id"])), None)
            if active is not None:
                pending.remove(active)
                active["date"] = str(day)
                if active["minutes"] > free:
                    rest = active["minutes"] - free
                    active["original_minutes"] -= rest
                    active["minutes"] = free
                    remaining[active["node_id"]] += rest
                kept.append(active)
                free -= active["minutes"]
                continue
            candidates = [k for k in nodes if eligible(k) and
                          (remaining[k] > 0 or reviews.get(k, "9999-12-31") <= str(day))]
            if not candidates:
                break
            key = min(candidates, key=lambda k: (
                reviews.get(k, "9999-12-31") > str(day),
                -rank(nodes[k])[0]))
            node = nodes[key]
            review = key in reviews and reviews[key] <= str(day)
            action = "review" if review else "study"
            minutes = min(free, 15 if review else remaining[key])
            if not review:
                remaining[key] -= minutes
            base = f"{action}-{key}-{day}"
            if state.get("goal_id"):
                base = state["goal_id"] + "-" + base
            ident = base
            index = 1
            while ident in ids:
                index += 1
                ident = f"{base}-{index}"
            ids.add(ident)
            kept.append(dict(id=ident, node_id=key, date=str(day), action=action,
                             due=reviews.pop(key) if review else None,
                             title=("复测 · " if review else "学习 · ") + node["name"],
                             minutes=minutes, required=True, locked=False, paused=False,
                             resources=node.get("resources", []), priority=rank(node)[0],
                             acceptance=node.get("question") or node.get("exercise") or "独立讲解并举例"))
            free -= minutes
        if day == end:
            break
        day += DAY
    if pending or reviews or any(v > 0 for v in remaining.values()):
        warnings.append("存在未排任务，请检查前置依赖、缩减范围或延长日期")
    return kept + pending


def preview(state, payload):
    profile = state["profile"]
    action = payload.get("action", "generate")
    first = date.fromisoformat(profile.get("start") or payload.get("start") or str(date.today()))
    last = date.fromisoformat(profile.get("end") or payload.get("end") or str(first + 29 * DAY))
    today = date.fromisoformat(state.get("today") or str(date.today()))
    anchor = max(first, today) if today <= last else first
    start = date.fromisoformat(payload.get("start") or str(anchor))
    end = date.fromisoformat(payload.get("end") or str(
        min(last, start + 6 * DAY) if action == "generate" else last))
    if last < first or end < start:
        raise ValueError("日期范围无效")
    tasks = deepcopy(state.get("tasks", []))
    warnings = []
    if action == "generate":
        mode = payload.get("mode", "standard")
        if mode not in QUARTERS:
            raise ValueError("未知强度")
        tasks = _generate(state, tasks, start, end, QUARTERS[mode], warnings)
    elif action in ("move", "shift", "pause", "resume"):
        target = payload.get("task_id")
        if (action == "move" or target) and not any(t["id"] == target for t in tasks):
            raise ValueError("找不到任务")
        for t in tasks:
            if target and t["id"] != target:
                continue
            day = date.fromisoformat(t["date"])
            if state.get("checkins", {}).get(t["id"], {}).get("status") == "done":
                continue
            if action == "move":
                dest = date.fromisoformat(payload["date"])
                if t.get("locked") and dest != day and payload.get("locked") is not False:
                    raise ValueError("请先解锁任务")
                t.update(date=str(dest), locked=payload.get("locked", t.get("locked", False)))
            elif not t.get("locked") and start <= day <= end:
                if action == "shift":
                    t["date"] = str(day + DAY * payload.get("days", 1))
                else:
                    t["paused"] = action == "pause"
    else:
        raise ValueError("未知计划操作")
    role = profile.get("role") or "面试"
    phases = deepcopy(profile.get("phases") or state.get("phases")) or _goals(
        first, last, [("基础", "独立讲解核心知识"), ("实践", "完成方向练习"),
                      ("冲刺", "模拟面试并复测错题")], role)
    weeks = []
    cursor = start
    horizon = min(last, start + 29 * DAY)
    while cursor <= horizon:
        stop = min(horizon, cursor + 6 * DAY)
        goals = [p["goal"] for p in phases if p["start"] <= str(stop) and p["end"] >= str(cursor)]
        weeks.append(dict(start=str(cursor), end=str(stop), goal="、".join(goals) or role))
        cursor = stop + DAY
    return deepcopy(dict(tasks=sorted(tasks, key=lambda t: t["date"]),
                         phases=phases, weeks=weeks, warnings=warnings))
