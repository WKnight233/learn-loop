# 建档

对话、用户指定的 Markdown 模板和本地档案表单均可开始。通用模板每行一个字段，依次填写 title、domain、start、end、weekday、weekend，role 可选。日期用当地 ISO 日期，预算用整数分钟。逐项标注来源和假设，未知只问影响下一步的内容，空项不覆盖旧值。

默认 general。通过 scenes 命令获取场景名称与目录 ID，按用户明确选择填写 domain，遇到未安装或报错的场景先说明。核对目标、验收标准和预算后用 create 新建。已有目标用 profile 更新，或预览差异后以 import 提交 {"markdown":"原文"}。未确认项保留在用户指定草稿。可选一道场景题摸底，跳过则标待验证。按目标拆节点，参照 planning.md 安排首个具有明确产出、时长和验收条件的任务。

## 按目标生成个人学习路线

1. 先分清目标技术与已有背景。确认目标、水平、成果、可用时间、岗位或作品约束，沿用用户计划和自评。把“从 Java 转 Go”的 Java 视为背景。通用学习不自动加载专业库。
2. 运行 python3 -m scripts.cli scenes 获取 knowledge_packs。对明确选择且 DOMAIN.md 标有“知识匹配：按目标”的场景，仅用 python3 -m scripts.cli --topic go scenes 等命令按需读相关参考库。场景提供练法，参考库提供候选素材。不得原样套入无关专题。
3. 对照授权资料和用户需求，先列出能力缺口，再按通用主题词搜索官方来源与可运行示例。不得上传个人资料。核验适用版本和链接后挂到具体练习。无匹配库也生成专属内容，离线时缺失链接留空并列出待补项。
生成清单前先确定考法。programming 把目标拆为最小语法使用、结果预测、原理解释和作品变式。software-interview 先读 domains/software-interview/resources.md（domains 与 shared 同级），按说明搜索近期面经，将可比样本里的形式、重复主题和项目追问融入个人练习，至少给出一例“知识点 → 项目事实或模拟情境 → 验证证据”。分清实习、校招和社招，未核验的题目不称真题。

4. 按先修顺序生成 outline，合并重复主题，允许独立分支并行。每项包含 id、name、depends、minutes、exercise、acceptance、resources。第一项 5–10 分钟。展示取舍及首日样例，确认后将完整 outline 和档案一起放入 create 的 payload。不要先 create 再追加默认模板。下面仅示范单个节点的格式。

    {"title":"Go 后端面试","domain":"software-interview","outline":[{"id":"cancel","name":"取消传播","minutes":10,"depends":[],"exercise":"写一个可以取消的读取循环","acceptance":"说明如何验证协程退出","resources":[{"title":"Go 流水线","url":"https://go.dev/blog/pipelines"}]}]}

5. 读取保存结果后再预览计划。已有目标或本地初排的待办先读 state，逐项用 node、resource 增补，保留已做练习与用户自评。需要排除默认节点时经用户确认用 node 设置 inactive_seed=true，确认新计划后再结束对应 request。切勿静默重建。每轮评测只使用本目标有效节点。
