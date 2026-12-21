"""Discover data-only learning packs. Never import code from a pack."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2] / "domains"
FILES = ("DOMAIN.md", "knowledge.md", "resources.md", "assessment.md", "achievements.md")


def read_pack(folder, files=FILES):
    docs = {}
    for name in files:
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1048576:
            raise ValueError(name + " 缺失、为链接或超过 1 MiB")
        content = path.read_text(encoding="utf-8-sig").strip()
        if re.search(r"(?i)/(users|home)/|[a-z]:\\users\\", content):
            raise ValueError(name + " 含私人路径")
        if not content:
            raise ValueError(name + " 内容为空")
        docs[name[:-3]] = content
    title = docs.get("DOMAIN", docs["knowledge"]).splitlines()[0]
    if not title.startswith("# ") or not title[2:].strip():
        raise ValueError(files[0] + " 首行应为 # 名称")
    rows, advanced, triggers = [], {}, []
    for line in docs["knowledge"].splitlines():
        if line.startswith("进阶："):
            triggers = [tag.strip().casefold() for tag in line[3:].split("、") if tag.strip()]
            continue
        if line.startswith("- "):
            fields = [v.strip() for v in line[2:].split("｜")]
            if len(fields) != 3 or not all(fields):
                raise ValueError("knowledge.md 应为 - 名称｜练习｜验收")
            rows.append(fields)
            if triggers:
                advanced[fields[0]] = triggers
    if not rows:
        raise ValueError("knowledge.md 缺少练习")
    links = []
    by_node = {row[0]: [] for row in rows}
    targets = list(by_node)
    for line in docs["resources"].splitlines():
        if line.startswith("## 适用："):
            names = line.split("：", 1)[1].strip()
            targets = list(by_node) if names == "全部" else [n.strip() for n in names.split("、")]
            unknown = set(targets) - set(by_node)
            if unknown:
                raise ValueError("resources.md 未找到练习 " + "、".join(sorted(unknown)))
            continue
        match = re.fullmatch(r"- \[([^\]]+)\]\((https?://[^\s()]+)\)", line)
        if match and "@" not in match[2].split("/")[2]:
            links.append(dict(title=match[1], url=match[2]))
            for key in targets:
                if not any(r["url"] == match[2] for r in by_node[key]):
                    by_node[key].append(links[-1])
    return dict(advanced=advanced, by_node=by_node, title=title[2:].strip(), rows=rows, links=links, docs=docs)


def discover(root=None, files=FILES):
    base = ROOT if root is None else root
    packs, errors = {}, {}
    if base.is_symlink():
        raise ValueError("场景目录不能为符号链接")
    for folder in sorted(base.iterdir()):
        key = folder.name
        if key in ("general", "types") or key.startswith(("_", ".")):
            continue
        if folder.is_symlink():
            errors[key] = "拒绝符号链接"
            continue
        if not folder.is_dir():
            continue
        if not re.fullmatch("[a-z][a-z0-9-]{0,63}", key):
            errors[key] = "请使用小写英文开头的场景 ID"
            continue
        try:
            packs[key] = read_pack(folder, files)
        except (ValueError, OSError) as exc:
            errors[key] = str(exc)
    return packs, errors


TOPICS = ROOT.parent / "knowledge-packs"
TOPIC_FILES = ("knowledge.md", "resources.md")


def topics(base=None):
    base = TOPICS if base is None else base
    if not base.exists():
        return {}, {}
    packs, errors = discover(base, TOPIC_FILES)
    for key, pack in list(packs.items()):
        line = next((x for x in pack["docs"]["knowledge"].splitlines()
                     if x.startswith("匹配：")), "")
        tags = [t.strip() for t in line[3:].split("、") if t.strip()]
        if not tags:
            errors[key] = "knowledge.md 缺少匹配词"
            del packs[key]
        else:
            pack["tags"] = tags
    return packs, errors


def select_topics(profile):
    packs, errors = topics()
    choices = profile.get("topic_ids")
    if choices is not None:
        if not isinstance(choices, list) or any(k not in packs for k in choices):
            raise ValueError("请核对 topic_ids")
        return {k:packs[k] for k in choices}
    text = " ".join([profile["title"], *profile.get("directions", [])])
    def matches(tag):
        return re.search(r"(?<![a-z0-9])" + re.escape(tag) + r"(?![a-z0-9])", text, re.I)
    return {k:v for k,v in packs.items() if any(matches(t) for t in v["tags"])}


def catalog(selected=None):
    packs, errors = discover()
    libraries, issues = topics()
    errors.update({"knowledge-packs/" + k:v for k,v in issues.items()})
    return dict(knowledge_packs={k:v["tags"] for k,v in libraries.items()}, scenes={"general": "通用学习", **{k:v["title"] for k,v in packs.items()}},
                scene_errors=errors, scene_docs=packs.get(selected, {}).get("docs", {}))
