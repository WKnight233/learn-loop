"""Normalize onboarding data without I/O."""
import re
from copy import deepcopy
from datetime import date, timedelta

KEYS = {
    "自定义模块": "modules", "主岗位": "role", "岗位": "role", "目标岗位": "role",
    "方向": "directions", "多个方向": "directions", "学习方向": "directions",
    "开始日期": "start", "结束日期": "end", "主题": "theme",
    "工作日": "weekday", "工作日预算": "weekday",
    "周末": "weekend", "周末预算": "weekend", "假期预算": "weekend",
}


def _markdown(text):
    fields = {}
    for line in text.splitlines():
        pair = re.split("[:：]", line.strip("- *\t"), maxsplit=1)
        if len(pair) == 2:
            key, value = (s.strip(" *\t") for s in pair)
            if key and value:
                fields[KEYS.get(key, key)] = value
    return fields


def normalize(source, data):
    if source == "markdown" and isinstance(data, str):
        data = _markdown(data)
    if not isinstance(data, dict):
        raise ValueError("档案需要字典或 Markdown")
    p = deepcopy(data)
    if not isinstance(p.get("role"), str) or not p["role"].strip():
        raise ValueError("请填写岗位")
    p["role"] = p["role"].strip()
    dirs = p.get("directions") or []
    if isinstance(dirs, str):
        dirs = re.split("[,，、;；\n]", dirs)
    if not isinstance(dirs, list) or not all(isinstance(d, str) for d in dirs):
        raise ValueError("方向应为文字列表")
    p["directions"] = list(dict.fromkeys(d.strip() for d in dirs if d.strip()))
    assumed = set(p.get("assumptions", []))
    for key, default in (("start", date.today()), ("end", None)):
        if not p.get(key):
            p[key] = (default or start + timedelta(days=29)).isoformat()
            assumed.add(key)
        if not isinstance(p[key], str):
            raise ValueError("日期应为 YYYY-MM-DD")
        day = date.fromisoformat(p[key])
        if key == "start":
            start = day
        elif day < start:
            raise ValueError("结束日期早于开始日期")
    for key, default in (("weekday", 60), ("weekend", 240)):
        if p.get(key) in (None, ""):
            assumed.add(key)
            p[key] = default
        value = re.fullmatch(r"(\d+)\s*(?:分钟|min)?", str(p[key]).strip())
        if not value or int(value[1]) > 1440:
            raise ValueError("每日预算应为 0 到 1440 分钟")
        p[key] = int(value[1])
    p["theme"] = p.get("theme") or "indigo"
    p.setdefault("assessment", "待验证")
    p["assumptions"] = sorted(assumed)
    return p


def preview(current, patch):
    candidate = {**current, **patch}
    assumed = set(current.get("assumptions", [])) - patch.keys()
    if "start" in patch and "end" in assumed:
        candidate.pop("end", None)
    candidate["assumptions"] = sorted(assumed)
    result = normalize("dict", candidate)
    return result, {k: (current[k], result[k]) for k in patch
                    if k in current and current[k] != result[k]}
