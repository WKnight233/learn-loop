"""Offline engineering curriculum and immutable graph updates."""
from copy import deepcopy
import re
from uuid import NAMESPACE_URL, uuid5
from urllib.parse import urlsplit

TOPICS = [
    ("http", (), "HTTP 基础", "MDN HTTP", "https://developer.mozilla.org/zh-CN/docs/Web/HTTP",
     "哪些请求可以安全重试？", "画出一次请求超时后的重试流程，标记重复写入风险。"),
    ("frontend", ("前端", "frontend", "front-end", "全栈", "react", "vue"),
     "浏览器事件冒泡", "MDN 事件", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/Event_bubbling",
     "动态列表如何用事件委托处理点击？", "实现可增删列表，验证点击嵌套图标时的事件目标。"),
    ("backend", ("后端", "后台", "服务端", "backend", "back-end", "全栈", "java", "golang"),
     "数据库事务", "PostgreSQL", "https://www.postgresql.org/docs/current/tutorial-transactions.html",
     "事务失败时如何避免部分写入？", "写一个两步库存更新事务，模拟第二步失败并验证回滚。"),
    ("ai", ("ai", "人工智能", "机器学习", "大模型", "算法", "llm", "深度学习"),
     "模型评估", "scikit-learn", "https://scikit-learn.org/stable/modules/model_evaluation.html",
     "类别失衡时准确率为何会误导？", "为虚构分类结果画混淆矩阵并计算召回率。"),
    ("testing", ("测试", "测开", "qa", "test", "sdet"),
     "自动化测试", "Python unittest", "https://docs.python.org/zh-cn/3/library/unittest.html",
     "如何保证测试用例相互独立？", "为虚构分页接口编写正常、边界和异常用例。"),
    ("ops", ("运维", "devops", "sre", "云原生", "可靠性", "operations"),
     "容器故障排查", "Kubernetes", "https://kubernetes.io/docs/tasks/debug/debug-application/",
     "如何区分启动失败和就绪探针失败？", "为虚构服务列出排查顺序及每步预期证据。"),
]


def build(profile):
    roles = [profile["role"], *profile.get("directions", [])]
    nodes = []
    for key, terms, name, title, url, question, exercise in TOPICS:
        scenarios = [r for r in roles if not terms or any(t in r.casefold() for t in terms)]
        if scenarios:
            resource = dict(title=title, url=url, language="zh" if "/zh-" in url else "en",
                            version=None, verified_at=None, status="待核验")
            nodes.append(dict(id=key, name=name, scenarios=list(dict.fromkeys(scenarios)),
                              depends=["http"] if terms else [], aliases=[], depth="应用",
                              minutes=30, resources=[resource], question=question, exercise=exercise))
    modules = profile.get("modules", [])
    if isinstance(modules, str):
        modules = re.split(r"[,，、;；\n]", modules)
    for name in modules:
        if name.strip():
            nodes = merge_nodes(nodes, {"name": name.strip()})
    return nodes


def _validate(nodes):
    graph = {n["id"]: n.get("depends", []) for n in nodes}
    done = set()
    path = []

    def visit(key):
        if key in done:
            return
        if key in path:
            raise ValueError("循环依赖 " + " -> ".join(path[path.index(key):] + [key]))
        if key not in graph:
            raise ValueError("缺少依赖 " + key)
        path.append(key)
        for dep in graph[key]:
            visit(dep)
        path.pop()
        done.add(key)

    for key in graph:
        visit(key)


def _names(node):
    return {s.strip().casefold() for s in [node.get("name", ""), *node.get("aliases", [])] if s}


def merge_nodes(nodes, new_node):
    if not isinstance(new_node, dict):
        raise ValueError("节点应为对象")
    for key in ("id", "name"):
        if key in new_node and (not isinstance(new_node[key], str) or not new_node[key].strip()):
            raise ValueError("无效字段 " + key)
    for key in ("aliases", "depends", "scenarios", "resources"):
        items = new_node.get(key, [])
        expected = dict if key == "resources" else str
        if not isinstance(items, list) or not all(isinstance(i, expected) for i in items):
            raise ValueError("无效列表 " + key)
    result = deepcopy(nodes)
    patch = deepcopy(new_node)
    names = _names(patch)
    matches = [n for n in result if n["id"] == patch.get("id") or names & _names(n)]
    if len(matches) > 1:
        raise ValueError("别名有歧义，请确认节点")
    if matches:
        target = matches[0]
        patch.pop("id", None)
        if "name" in patch and patch["name"] != target["name"]:
            patch.setdefault("aliases", []).append(patch.pop("name"))
    else:
        name = patch.get("name", "").strip()
        if not name:
            raise ValueError("缺少知识点名称")
        target = dict(id=str(uuid5(NAMESPACE_URL, name.casefold())), name=name,
                      depends=[], resources=[], minutes=30, depth="应用",
                      question=f"如何验证{name}的效果？", exercise=f"演示{name}的一个实例。")
        result.append(target)
    if patch.pop("replace_resources", False) and "resources" in patch:
        target["resources"] = []
    for field in ("aliases", "scenarios", "resources"):
        values = target.setdefault(field, [])
        for item in patch.pop(field, []):
            if item not in values:
                values.append(item)
    target.update(patch)
    if type(target["minutes"]) is not int or target["minutes"] <= 0:
        raise ValueError("耗时须为正整数")
    for resource in target["resources"]:
        if not isinstance(resource.get("url"), str):
            raise ValueError("缺少资料链接")
        url = urlsplit(resource.get("url", ""))
        if re.fullmatch(r"/api/materials/[\w-][\w.-]*", resource["url"]):
            continue
        if url.scheme not in ("http", "https") or not url.hostname:
            raise ValueError("无效资料链接")
    if not target["resources"]:
        target["resource_status"] = "待补充"
    else:
        target.pop("resource_status", None)
    _validate(result)
    return result


def rank(node):
    if "weight" in node:
        return node["weight"], {"manual": 1}
    weights = dict(match=25, gap=25, importance=20, project=15, impact=10, freshness=5)
    known = {k: v for k, v in weights.items() if node.get(k) is not None}
    if not known:
        return 1 / node.get("count", 1), {k: 1 / len(weights) for k in weights}
    total = sum(known.values())
    basis = {k: v / total for k, v in known.items()}
    return sum(node[k] * v for k, v in basis.items()), basis
