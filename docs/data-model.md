# LearnLoop 项目地图

[使用指南](../README.md) · [新增场景实战](../CONTRIBUTING.md) · [字段与命令](#读写)

## 从一次学习请求看代码怎么走

假设用户说“我要用 Python 写一个词频工具，每天 20 分钟”。先确认用户要采用编程学习场景，再按以下流程处理。

```text
用户对话 → 主控 Skill → 建档、资料、计划等 SubSkill → CLI
                                                    ↓
本地看板 → 本地 HTTP 服务 ──────────────────────→ runtime.py → learnloop.db
                                                    ↓
                                   课程、排程、打卡、评测等业务模块
```

1. **理解目标**　主控选择入口。建档入口收集时间与成果，明确选择后才使用编程模板。
2. **创建练习**　curriculum.py 读取 programming/knowledge.md，把每一行转成“动作 + 验收标准”。资料入口负责补足参考来源。
3. **生成计划**　schedule.py 计算可用时间，planning.py 生成任务。用户核对预览，确认后才保存计划版本。
4. **记录学习**　用户在看板打卡，或让助手通过 CLI 打卡。两个入口都调用 runtime.command，progress.py 结算 XP。数据库按目标保存结果。
5. **在新会话继续**　用同一个工作区和目标 ID 读取 state。评测可以从活动断点继续，不依赖原聊天记录。

## 我应该改哪一层？

|想改的事|从这里读起|职责|
|---|---|---|
|让导师采用一套新教法|`domains/`|general 是通用说明，programming 和 software-interview 是专属示例，types 是方法参考，_template 是复制起点|
|改变助手什么时候提问、调用哪个能力|`skills/learn-loop/SKILL.md` 和各同级入口|主控分派，独立入口负责各自的对话步骤|
|改变多个入口共同遵循的操作规则|`shared/references/`|工作区、建档、资料与计划协议|
|改变任务安排、统计或保存方式|`shared/scripts/`|Python 运行时和业务模块，具体文件见下方维护表|
|调整奖励分值、称号或导师文案|`shared/config/xp.json`|经验与称号配置。看板交互文案也需核对 app.js|
|调整日历和任务卡|`shared/assets/dashboard/`|index.html、app.js 和 theme.css|
|支持不同宿主的定时执行|`adapters/`|按宿主说明核对绑定和权限|
|决定哪些文件随包安装|`scripts/package.py`|打包目录和资源白名单|

## 12 个入口怎么分工？

主控为 `learn-loop`。下表中的独立入口都带 `learn-loop-` 前缀，如 `learn-loop-daily`。可从主控进入，也可直接唤起某一项。

|学习环节|入口及职责|
|---|---|
|确定方向|onboarding 建档与导入，goals 管理目标、优先级和归档|
|准备内容|knowledge 拆知识点与管理掌握度，resources 搜集和核对资料|
|执行计划|planning 排期与回退，daily 读取任务与打卡|
|检验成果|assessment 逐题评测，review 整理薄弱点，growth 查询经验与成就|
|查看与提醒|dashboard 打开单目标或全局看板，automation 管理定时绑定|

**源码、安装包、学习数据分开放。** 源码的入口在 skills/ 下。安装包把十二个入口平铺，shared、domains、adapters 位于主控 learn-loop/ 内。个人工作区位于安装目录之外，里面的 learnloop.db 和 goals/ 不随包分发。

## 读写

`python3 -m scripts.cli --workspace DIR [--goal ID] ACTION` 的 ACTION 可为 init、migrate、overview、state、report、serve、submit。submit 从标准输入读取一个 JSON 对象。HTTP 写入使用 POST /api/commands，遵循服务的本机来源和令牌校验。以下 ID 均为占位符。

```json
{"workspace_id":"W","expected_revision":0,"request_id":"demo-1","kind":"create","payload":{"title":"星图练习","domain":"general"}}
```

创建省略 goal_id。后续使用返回的 workspace_id、goal_id 和当前 revision。相同请求重试保留 request_id，新意图换 ID。遇到冲突先重读并核对变更。成功返回目标状态。

|kind|payload 要点|
|---|---|
|create / profile|档案字段 title、role、domain、start、end、weekday、weekend 等|
|import / node / checkin / request|沿用原有导入、节点、打卡及宿主待办协议，见 [共享协议](../shared/references/protocol.md)|
|plan|沿用计划字段，确认附 preview_key，过期重新预览|
|resource|资料字段，见共享资料说明|
|task|直接传任务字段|
|mastery|node_id、level|
|goal|status、priority|
|activity|id 和 order，后者为题目字符串数组|
|attempt|原评测字段，可附 activity_id 与从 0 开始的 item_id|
|note|date、text，日期如 2030-01-01|

GET /api/state?goal_id=ID 保留旧状态字段，另含 workspace_id、goal_id、goals、profile、ledger、achievements、activities、mastery 和 notes。goals 每项含 id、title、status、priority、revision。ledger 每项含 date、delta、source。achievements 和 activities 为数组。mastery 从节点 ID 映射到整数，notes 从日期映射到文本。

GET /api/overview 返回 workspace_id 和 goals，各目标摘要另含 tasks、checkins、phases、ledger、achievements。汇总页避免读取私人笔记。写入以目标版本为准。

## 取值

- domain 默认 general，无专属库。显式选择 programming 或 software-interview 才加载对应资源。方法类型 exam、career、language、practical、knowledge、project 可组合。
- 掌握度 0 未学习、1 已接触、2 已理解、3 独立掌握、4 熟练应用、5 稳定掌握。评测表现与自评分开。
- 目标生命周期包括draft 草稿、active 进行中、paused 暂停、completed 完成、archived 归档，priority 为整数。任务可未开始、进行中、部分完成、完成、暂停、跳过、延期。以上为界面语义，客户端沿用运行时字段值。

## 维护入口

|变更|实现位置|配套更新|
|---|---|---|
|新增入口|skills/ 下独立 SKILL.md|主控路由、scripts/package.py 的 SKILLS、automation.entry、双语 README|
|扩展领域|domains/_template/ 复制成新目录|curriculum.DOMAINS、看板领域选择、打包 EXTRAS、离线种子测试。默认模板见 [通用学习](../domains/general/DOMAIN.md)|
|修改读写协议|shared/scripts/runtime.py 的 command 和 apply|cli.py、server.py、dashboard/app.js、共享协议、重放测试|
|模型与排程|curriculum.py、knowledge.py、schedule.py、planning.py|依赖校验、期限、容量、预算、保留已做任务与回退测试|
|成长与测评|progress.py、review.py、shared/config/xp.json|校验重复和撤销、跨天补录、评测断点|
|会话与定时|sessions.py、automation.py、adapters/|绑定冲突、旧窗口重放、全局隔离|
|数据库迁移|migrate.py、runtime.open_db|旧库备份、校验和回滚演练|

## 持久化取值与约束

|字段|取值与规则|
|---|---|
|scope|goal 单目标，global 工作区。全局独立 revision，不绑定单目标|
|checkin.status|open 撤回该日记录，doing 进行中，partial 部分完成，done 完成，paused 暂停，skipped 跳过，deferred 延期|
|category|start 启动、core 核心、review 复习、practice 实践、challenge 挑战、extension 扩展。required 决定是否计入必做|
|mastery.source|user 自评优先于 ai 建议。level 为 null 撤回该来源|
|activity.status|active、paused、ended、done。item_id 从 0 开始，提交时带 activity_version，跳过用 skip=true|
|attempt.result|掌握良好、需要巩固、建议复习。score 0–10，参加奖励按活动去重|
|automation.status|active、paused、invalid、disabled。automation_run.status 为 running、done、failed，去重键为绑定 ID、动作、UTC 窗口|
|导师风格|目标驱动、温和陪伴、理性专业、严格督学。奖励分值与阶段名见 [xp.json](../shared/config/xp.json)|

全局 budget 传 date、minutes、needs（各活跃目标 ID 到分钟的映射）。先预览，再用同一组参数及 preview_key、confirm=true 确认。全局 note 传 date、text。overview 返回 limits、budgets、notes、revision。预算影响后续排程，已有计划需另行预览确认。

跨目标复用仅允许未绑定的 CLI submit。kind 为 reuse，外层 goal_id 为目标端，payload 提供 source_goal、source_revision、source_node、node_id、confirm=true。只复制掌握度作为建议，记录来源引用，保留接收端自评，不复制答案或发奖。自动化命令传 --host，单目标还需 --goal，见 [绑定协议](../shared/references/automation.md)。

SQLite 的 identity 标识工作区，goals 持有版本和摘要，fields 按目标和字段存 JSON，events 记录请求摘要，versions 和 previews 保存计划快照和待确认预览，bindings 关联会话，settings 保存日分配，global_state 和 global_previews 按需创建。新增枚举先确保旧值可读，再更新验证器、界面文案、导入和迁移。
