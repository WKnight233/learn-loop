"""Single-goal commands. Caller owns revision checks, local date and persistence."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path

from . import review

RULES = json.loads((Path(__file__).resolve().parents[1] / "config" / "xp.json")
                   .read_text(encoding="utf8"))
ALIASES = dict(zip("启动 核心 巩固 实践 挑战 拓展".split(), RULES["completion"]))
ALIASES.update(warmup="start", consolidation="review", expand="extension")


def _day(value):
    return review._day(value).isoformat()


def _find(rows, key):
    for row in rows:
        if key and row.get("id") == key:
            return row
    raise ValueError("记录不存在")


def _category(task):
    key = task.get("category") or task.get("type") or task.get("kind") or task.get("action")
    return ALIASES.get(key, key) if key in ALIASES or key in RULES["completion"] else "core"


def _settle(data, source, day, units, price):
    rows = [r for r in data["ledger"] if r["source"] == source]
    rule = rows[0] if rows else {}
    price = rule.get("price", price)
    delta = units * price - sum(r["delta"] for r in rows)
    if delta:
        data["ledger"].append(dict(source=source, date=day, delta=delta, price=price,
                                   version=rule.get("version", RULES["version"])))


def _check(data, p):
    tid = p.get("task_id")
    task = _find(data["tasks"], tid)
    day = _day(p.get("date", task.get("date")))
    status = p.get("status")
    if status not in ("open", "doing", "partial", "done", "paused", "skipped", "deferred"):
        raise ValueError("无效打卡状态")
    minutes = p.get("minutes")
    if minutes is not None and (type(minutes) is not int or not 0 <= minutes <= 1440):
        raise ValueError("无效打卡时长")
    checks = data["checkins"]
    old = checks.get(tid, {})
    days = old.get("days", {})
    if "days" not in old and old.get("status") in ("partial", "doing", "done"):
        days[old.get("date", task["date"])] = old.copy()
    affected = {day}
    for stamp, entry in days.items():
        if entry.pop("estimated", False):
            entry["minutes"] = None
            affected.add(stamp)
    previous = days.get(day, {})
    if status == "open":
        days.pop(day, None)
    else:
        if "minutes" not in p:
            minutes = previous.get("minutes")
        if status in ("skipped", "paused", "deferred"):
            minutes = None
        days[day] = {**previous, **p, "date": day, "minutes": minutes}
        days[day].pop("estimated", None)
    latest = days[max(days)] if days else dict(task_id=tid, date=day, status="open")
    completed = sorted(k for k, v in days.items() if v["status"] == "done")
    if completed:
        entry = days[completed[0]]
        if entry.get("confirm_estimate") is True and entry.get("minutes") is None:
            total = task.get("original_minutes", task.get("minutes", 0))
            actual = sum(v.get("minutes") or 0 for v in days.values())
            entry.update(estimated=True, minutes=max(0, total - actual))
            affected.add(completed[0])
    for stamp in sorted(affected):
        units = days.get(stamp, {}).get("minutes") or 0
        _settle(data, f"time:{tid}:{stamp}", stamp, units, RULES["minute"])
    checks[tid] = dict(latest, days=days, minutes=sum(v["minutes"] or 0 for v in days.values()),
                       status="done" if completed else latest["status"])
    finished = [step for v in days.values() for step in v.get("completed_steps", [])]
    remaining = [s for s in task.get("steps", []) if s not in finished]
    checks[tid]["remaining_steps"] = [] if completed else remaining
    category = _category(task)
    participated = category == "challenge" and any(
        a.get("task_id") == tid and a.get("answered") for a in data["activities"])
    source = f"task:{tid}"
    # Move the single completion credit when an earlier day is added or undone.
    if not participated:
        by_day = {}
        for entry in data["ledger"]:
            if entry["source"] == source:
                stamp = entry["date"]
                by_day[stamp] = by_day.get(stamp, 0) + entry["delta"]
        for stamp, net in by_day.items():
            if net and (not completed or stamp != completed[0]):
                _settle(data, source, stamp, 0, RULES["completion"][category])
    _settle(data, source, completed[0] if completed else day,
            int(bool(completed or participated)), RULES["completion"][category])


def _activity(data, p):
    key = p.get("id")
    if not isinstance(key, str) or not key.strip():
        raise ValueError("activity id")
    rows = data["activities"]
    if "order" in p:
        order = p["order"]
        if (not isinstance(order, list) or not order or
                not all(isinstance(q, str) and q.strip() for q in order)
                or any(a["id"] == key for a in rows)):
            raise ValueError("活动重复或题序无效")
        if p.get("task_id"):
            _find(data["tasks"], p["task_id"])
        rows.append(dict(id=key, order=order, pending=order[0], index=0, answered=0,
                         version=1, status="active", scope=p.get("scope"), skipped=[],
                         task_id=p.get("task_id"), mode=p.get("mode", "text")))
        return
    a = _find(rows, key)
    status = p.get("status")
    if status not in ("paused", "active", "ended") or a["status"] in ("ended", "done"):
        raise ValueError("活动状态无效")
    a.update(status=status, version=a["version"] + 1)


def _attempt(data, p):
    a = None
    if "activity_id" in p or "item_id" in p:
        a = _find(data["activities"], p.get("activity_id"))
        i = p.get("item_id")
        if (a["status"] != "active" or type(i) is not int or i != a["index"]
                or p.get("activity_version", a["version"]) != a["version"]):
            raise ValueError("请刷新活动断点")
        p = dict(p, question=a["pending"])
        if p.get("skip") is True:
            a["skipped"].append(i)
        a.update(index=i+1, version=a["version"]+1)
        if a["index"] == len(a["order"]):
            a.update(status="done", pending=None)
        else:
            a["pending"] = a["order"][i+1]
        if p.get("skip") is True:
            return
    _find(data.get("nodes", []), p.get("node_id"))
    row = review.assess(p)
    result = ("掌握良好" if review._passed(row) else
              "建议复习" if row["critical"] or row["score"] < 5 else "需要巩固")
    row.update(result=result, reason=p.get("reason", ""), explanation=p.get("explanation", row["feedback"]))
    if a:
        row.update(activity_id=a["id"], item_id=i)
        if not row["answer"]:
            raise ValueError("回答不能为空")
        a["answered"] += 1
        source = "activity:" + a["id"]
        if a["task_id"] and _category(_find(data["tasks"], a["task_id"])) == "challenge":
            source = "task:" + a["task_id"]
        _settle(data, source, row["date"], 1, RULES["participation"])
    elif row["answer"]:
        # A legacy standalone submission represents one single-question assessment.
        _settle(data, f"attempt:{len(data['attempts'])}", row["date"], 1, RULES["participation"])
    data["attempts"].append(row)
    latest = {r["node_id"]: r for r in sorted(data["attempts"], key=lambda r: r["date"])}
    data["weaknesses"] = [dict(node_id=k, due=r.get("due"), result=r.get("result", "需要巩固"))
                          for k, r in latest.items() if not review._passed(r)]


def titles(count):
    pool = RULES["titles"]
    if count == 4:
        return [pool[i] for i in (0, 3, 4, 6)]
    return [pool[round(i * 9 / max(count-1, 1))] for i in range(count)]


def _award(data, p):
    key = p.get("phase_id")
    final = key == "final"
    if p.get("confirmed") is not True:
        raise ValueError("需要确认验收")
    if any(r["phase_id"] == key for r in data["achievements"]):
        return
    phases = data.get("phases", [])
    phase = {} if final else _find(phases, key)
    day = _day(p.get("date") or data.get("today") or str(date.today()))
    title = p.get("title") or phase.get("achievement") or (
        "目标达成" if final else titles(len(phases))[phases.index(phase)])
    data["achievements"].append(dict(phase_id=key, title=title, date=day, evidence=p.get("evidence", "")))
    _settle(data, "achievement:" + key, day, 1, RULES["final" if final else "phase"])


def apply(data, kind, p):
    """Mutate only after validation. Batch items are daily checkin snapshots."""
    handlers = dict(checkin=_check, batch=_check, activity=_activity, attempt=_attempt,
                    achievement=_award)
    if kind not in handlers or not isinstance(p, dict):
        raise ValueError("命令无效")
    items = p.get("items") if kind == "batch" else [p]
    if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
        raise ValueError("需要打卡列表")
    state = deepcopy(data)
    for key in ("activities", "attempts", "ledger", "achievements"):
        state.setdefault(key, [])
    state.setdefault("checkins", {})
    for item in items:
        handlers[kind](state, deepcopy(item))
    data.update(state)


def _daily(data):
    dates = {t["id"]: t["date"] for t in data.get("tasks", [])}
    for tid, check in data.get("checkins", {}).items():
        if "days" in check:
            for day, row in check["days"].items():
                yield tid, day, row
        elif check.get("date") or tid in dates:
            yield tid, check.get("date") or dates[tid], check


def statistics(data, start="0001-01-01", end="9999-12-31"):
    checks = data.get("checkins", {})
    tasks = {t["id"]: t for t in data.get("tasks", []) if start <= t["date"] <= end}
    required = {k for k, t in tasks.items() if t.get("required", True)}
    done = {k for k in tasks if checks.get(k, {}).get("status") == "done"}
    heat = {}
    for _, day, v in _daily(data):
        if start <= day <= end and v["status"] in ("doing", "partial", "done"):
            heat[day] = heat.get(day, 0) + (v.get("minutes") or 0)
    for row in data.get("attempts", []):
        if row.get("answer") and start <= row["date"] <= end:
            heat.setdefault(row["date"], 0)
    xp = sum(r["delta"] for r in data.get("ledger", []) if start <= r["date"] <= end)
    return dict(days=len(heat), minutes=sum(heat.values()), heatmap=heat, xp=xp,
                required=len(required), completed=len(done & required),
                required_rate=len(done & required)/len(required) if required else None)


def overview(goals):
    """Deduplicate repeated goal snapshots and shared event IDs across goals."""
    seen, events, days = set(), set(), set()
    xp = minutes = 0
    for goal in goals:
        key = goal.get("goal_id") or goal.get("id") or id(goal)
        if key in seen:
            continue
        seen.add(key)
        days.update(statistics(goal)["heatmap"])
        for tid, day, row in _daily(goal):
            event = row.get("event_id") or (key, tid, day)
            if event not in events and row["status"] in ("doing", "partial", "done"):
                minutes += row.get("minutes") or 0
                events.add(event)
        for i, entry in enumerate(goal.get("ledger", [])):
            event = ("xp", entry.get("event_id") or (key, i))
            if event not in events:
                xp += entry["delta"]
                events.add(event)
    return dict(days=len(days), minutes=minutes, xp=xp)


def feedback(data, day, enabled=True, style="目标驱动"):
    summary = statistics(data, _day(day), day)
    checks = data.get("checkins", {})
    done = {_category(t) for t in data.get("tasks", []) if t["date"] == day
            and checks.get(t["id"], {}).get("status") == "done"}
    standard = summary["required_rate"] == 1
    message = "今日必做已完成。" if standard else RULES["styles"].get(style, "")
    return dict(summary, minimum="start" in done, standard=standard,
                challenge=standard and "challenge" in done, message=message if enabled else "")


def report(data):
    stats = statistics(data)
    ratio = f"{stats['completed']}/{stats['required']}" if stats["required"] else "暂无"
    lines = ["# 学习复盘", f"必做完成度 {ratio} · 累计 {stats['days']} 天 · "
             f"已记录 {stats['minutes']} 分钟 · {stats['xp']} XP"]
    groups = review._groups(data.get("attempts", []))
    for node in data.get("nodes", []):
        rows = groups.get(node["id"], [])
        name = review._inline(node.get("name") or node["id"])
        lines.append(f"\n## {name}")
        if not rows:
            lines.append("未测")
            continue
        reasons = review.Counter()
        for row in rows:
            reason = review._inline(row.get("reason") or row.get("feedback", ""))
            if reason and not review._passed(row):
                reasons[reason] += 1
            explanation = review._inline(row.get("explanation", ""))
            if explanation == reason:
                explanation = ""
            lines.append(f"- {row['date']} {row.get('result', '历史评测')} {reason} {explanation}")
        lines.extend(f"重复错误 {reason}（{count} 次）" for reason, count in reasons.items() if count > 1)
        if not review._passed(rows[-1]):
            lines.append(f"建议复测 {rows[-1].get('due', '')}")
    return "\n".join(lines) + "\n"
