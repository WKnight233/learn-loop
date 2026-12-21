# 把自己的学习方法做成 LearnLoop 场景

[返回首页](README.md) · [项目地图和字段表](docs/data-model.md)

如果你已经用一套方法学会了某件事，最有价值的贡献是让另一个人也能照着练，并知道自己有没有学会。这里用 **摄影入门** 演示。它是扩展示例，当前安装包没有内置摄影场景。

## 先选适合你的方式

|你的目的|从哪里开始|成果放在哪里|
|---|---|---|
|只给自己排一次计划|在通用学习里说出方法、时间和资料|个人学习工作区，无需 Git|
|反复使用自己的课程|从通用代码起点建个人分支，参考下方示例|个人分支，无需提交 PR|
|让多数人能直接选用|先在个人分支验证，再邀请其他人试用|向上游默认分支发 PR，由维护者评审|
|改进所有场景的打卡或排程|先看[共享运行时](docs/data-model.md)|单独提交通用功能改动，便于独立审核|

### 从哪个分支开始？

`general` 是学习场景 ID。仓库当前默认分支为 `main`，目前没有单独发布的通用代码分支。若维护者提供了通用分支，直接以它为起点。只需克隆选定分支，无需另外检出主分支。想推送到自己的远端时，先在托管平台创建自己的 fork，确认它包含所选分支。

```sh
# 用你自己的仓库地址替换示例值。BASE 填远端实际存在的起点分支。
REPO="你的仓库地址"
BASE="main"
git clone --single-branch --branch "$BASE" "$REPO" learn-loop
cd learn-loop
git switch -c scene/photography
cp -R domains/_template domains/photography
```

如果已经有源码，在干净的起点分支上执行最后两行即可。个人分支也可能公开，学习记录、个人照片、付费讲义、令牌和本机绝对路径都应留在仓库之外。

## 第一步 · 把教学经验写成五个文件

先对照两个现有例子。[编程学习](domains/programming/knowledge.md) 从输入输出走到回归测试，适合以作品验收。[程序员面试](domains/software-interview/knowledge.md) 从岗位证据走到模拟追问，适合用表达和实际操作验收。摄影可以组合「实践」与「项目」两种方法。

|文件|摄影示例|谁读取|
|---|---|---|
|DOMAIN.md|面向能调节快门的初学者，目标是独立拍出一组清晰夜景。阶段为稳定、控光、独立拍摄|宿主了解适用对象、前提与阶段建议|
|knowledge.md|按学习顺序排列的具体练习，见下方|Python 建档时读取，生成初始节点|
|resources.md|相机说明书的快门章节、适用型号、来源、核验日期、离线替代练习|宿主核验后绑定到节点|
|assessment.md|展示两张不同快门的照片，解释模糊原因，并说出下一次怎么改|宿主据此提问和反馈|
|achievements.md|独立完成三张夜景，逐张说明参数和取舍，用户确认达标|宿主参考条件，调用阶段验收|

把下列内容写入 `domains/photography/knowledge.md`，替换模板里的示例行。

```markdown
# 摄影入门

- 稳定机位｜在相同光线下分别手持和固定相机拍摄｜能指出两张照片清晰度的差异
- 控制快门｜固定机位仅改变快门速度拍两张照片｜能解释亮度与运动模糊如何变化
- 独立拍摄｜换一个夜景地点独立拍三张作品｜逐张说明设置并提出一项改进
```

**格式要求**　每个节点独占一行，以短横线和空格开头，用两个全角 `｜` 分开名称、练习和验收标准。不要把普通项目符号混进这个文件。运行时按行号生成 `photography-0` 等 ID，后一项依赖前一项。已有用户后优先在末尾追加，调整顺序前需处理历史 ID 对应关系。

## 第二步 · 让用户能选到这个场景

当前采用显式注册。只复制目录还不能让新场景出现在看板。以下路径从源码根开始。

|位置|要改什么|漏掉会怎样|
|---|---|---|
|`shared/scripts/curriculum.py`|在 DOMAINS 元组末尾加入 `"photography"`|运行时回落到通用练习|
|`shared/scripts/schedule.py`|找到包含 `"programming-0"` 的判断，加入 `"photography-0"`|第一项不会按启动任务分类|
|`shared/assets/dashboard/app.js`|在建档表单的 `pick('domain'` 选项中加入 `photography:'摄影入门'`|看板无法选择|
|`scripts/package.py`|在 EXTRAS 生成五份领域文件的元组中加入 `"photography"`|源码能跑，安装包缺资料|
|`shared/references/protocol.md` 和 `shared/references/onboarding.md`|登记场景 ID 和显式选择条件，加入下方读取规则|宿主不知道何时使用这套方法|
|两份 README|列出适用对象、第一步和对话示例|新用户难以发现|

可把下面这段加入建档说明，按你的场景改写。

> 仅当用户明确选择摄影入门时，使用 photography。读取与 shared 同级的 domains/photography/DOMAIN.md，以用户可用设备和时间为准。按需读取 resources.md 并核验来源，使用 resource 绑定资料。评测时参考 assessment.md，阶段验收时参考 achievements.md。不要自动发奖。未选场景时沿用 general。

四份说明文件由宿主按指引读取，Python 不会自动把 Markdown 里的网址、阶段和奖励导入数据库。若需要新的运行时行为，请在 PR 中单列说明。新增内容场景通常不必新建 SubSkill。

## 第三步 · 用虚构目标验证

在源码根执行以下命令，使用临时工作区，不写入真实学习记录。

```sh
python3 -B -m scripts.package
python3 -B - <<'PY'
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from scripts import runtime

with ZipFile("dist/learn-loop.zip") as bundle:
    for name in ("DOMAIN", "knowledge", "resources", "assessment", "achievements"):
        assert f"learn-loop/domains/photography/{name}.md" in bundle.namelist()
with TemporaryDirectory() as root:
    workspace = runtime.init(root)
    for i, domain in enumerate((None, "photography")):
        payload = {"title": "夜景练习", "weekday": 20, "weekend": 60}
        if domain:
            payload["domain"] = domain
        goal = runtime.command(root, dict(workspace_id=workspace["workspace_id"],
            request_id=str(i), expected_revision=0, kind="create", payload=payload))
        assert goal["nodes"][0]["id"] == (domain or "general") + "-0"
        print(goal["profile"]["domain"], goal["nodes"][0]["name"])
PY
```

预期第一行是 `general 闭卷初试`，第二行是 `photography 稳定机位`。再从看板新建摄影目标，确认能选到它、能预览计划、能记录第一次练习。若源码包含 tests 目录，再执行 `python3 -B -m unittest discover -s tests`。

## 第四步 · 决定是否贡献回社区

适合个人设备、私人教材或独特节奏的版本，保留在自己的分支即可。希望合入公共版本时，请在 PR 中回答四个问题。

- **谁会用？** 写明适用人群、必要基础，以及不适用的情况。
- **别人能复现吗？** 给一句建档示例、第一周的练习和可观察的验收标准。
- **材料能共享吗？** 标明来源、适用版本、访问条件和替代方案。未经授权只提供合法公开入口。
- **会影响其他人吗？** 附上默认场景隔离、原有两种专属场景、打包与看板验证结果。

维护者会根据通用性、可验证性、资料授权和维护成本决定是否合入上游默认分支。仓库许可证仍待确认，公开再分发前请核对授权。
