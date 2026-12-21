"""Pure interview scoring and Markdown summaries."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from html import escape
import re


def _day(value):
    if not isinstance(value, str):
        raise ValueError("expected YYYY-MM-DD")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("expected YYYY-MM-DD")
    return parsed


def _passed(row):
    return row["independent"] and not row["critical"] and row["score"] >= 8


def assess(attempt):
    if not isinstance(attempt, dict):
        raise ValueError("expected attempt object")
    row = {}
    for key in ("node_id", "question", "answer", "feedback"):
        value = attempt.get(key, "")
        if not isinstance(value, str):
            raise ValueError(key)
        row[key] = value.strip()
    if not row["node_id"]:
        raise ValueError("node_id")
    score = attempt.get("score")
    if type(score) not in (int, float) or not 0 <= score <= 10:
        raise ValueError("score must be between 0 and 10")
    row["score"] = score
    for key in ("independent", "critical"):
        row[key] = attempt.get(key, False)
        if type(row[key]) is not bool:
            raise ValueError(key)
    day = _day(attempt.get("date"))
    row["date"] = day.isoformat()
    if attempt.get("due") in (None, ""):
        try:
            due = day + timedelta(days=7 if _passed(row) else 1)
        except OverflowError as exc:
            raise ValueError("due out of range") from exc
    else:
        due = _day(attempt["due"])
    if due < day:
        raise ValueError("due precedes attempt")
    row["due"] = due.isoformat()
    return row


def _groups(attempts):
    groups = defaultdict(list)
    for row in sorted(attempts, key=lambda a: a["date"]):
        groups[row["node_id"]].append(row)
    return groups


def mastered(attempts):
    return sorted(key for key, rows in _groups(attempts).items()
                  if not rows[-1]["critical"]
                  and len({r["date"] for r in rows if _passed(r)}) >= 3)


def _inline(text):
    return re.sub(r"([\\*_\[\]\x60])", r"\\\1", escape(" ".join(text.split())))


def report(state):
    attempts = state.get("attempts", [])
    groups = _groups(attempts)
    names = {n["id"]: _inline(n["name"]) for n in state.get("nodes", [])}
    stable = set(mastered(attempts))
    required = [t for t in state.get("tasks", []) if t.get("required")]
    checks = state.get("checkins", {})
    done = sum(checks.get(t["id"], {}).get("status") == "done" for t in required)

    def ratio(count, total):
        return f"{count}/{total}" if total else "暂无数据"

    unseen = [name for key, name in names.items() if key not in groups]
    lines = ["# 阶段复盘", "", f"必做完成度 {ratio(done, len(required))}",
             "", f"掌握度 {ratio(len(stable.intersection(names)), len(names))}",
             "", f"## 未测范围（{len(unseen)}）", "、".join(unseen) or "无",
             "", "## 考核记录"]
    repeats, targets = [], []
    for key, rows in groups.items():
        name = names.get(key, _inline(key))
        label = "稳定掌握" if key in stable else "待巩固"
        lines.append(f"\n### {name}（{label}）")
        errors = Counter()
        for row in rows:
            feedback = row.get("feedback", "").strip()
            if not _passed(row) and feedback:
                errors[feedback.splitlines()[0].strip()] += 1
            mode = "独立" if row["independent"] else "非独立"
            flag = "，关键错误" if row["critical"] else ""
            lines.append(f"- {row['date']} {row['score']}/10（{mode}{flag}） "
                         f"{_inline(row.get('question', ''))} {_inline(feedback)}")
        repeats.extend(f"- {name} · {_inline(reason)}（{count} 次）"
                       for reason, count in errors.items() if count > 1)
        last = rows[-1]
        targets.append((last.get("due") or assess(last)["due"], name))
    if not groups:
        lines.append("暂无数据")
    lines.extend(["", "## 重复错误", *(repeats or ["无"]), "", "## 下一轮重点"])
    lines.extend(f"- {day} 独立复测 {name}" for day, name in sorted(targets))
    lines.extend(f"- 首测 {name}" for name in unseen)
    if not targets and not unseen:
        lines.append("暂无数据")
    return "\n".join(lines) + "\n"
