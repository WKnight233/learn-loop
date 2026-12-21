# 本地自动化绑定

源码从仓库根、安装包从主控根读取 adapters/codex/automation.md 或 adapters/claude-code/automation.md。用户明确要求后才配置。先核实设备、宿主账号、私人目录、目标或全局、周期、时区、输出和停止条件。检查同范围已有任务，原会话消失时先查旧任务，不能核实则手动继续。禁止根据聊天内容改绑。通知仅显示通用状态。

## 主控接入

从 shared 导入 scripts.automation.apply(data, kind, p)。原地更新 JSON 兼容字典，返回结果字典，拒绝时抛 ValueError。仅可信调度端调用，禁止把公开请求体直接透传。由主控从可信来源重建身份与已授权动作，核验宿主任务有效、周期命中、停止条件和当前目标状态。每次在同一 SQLite 写事务中先锁定再读取最新数据、调用、按版本保存并提交。进程内锁只保护同一对象。重复领取不推进版本。执行前必须已成功提交领取结果。

- data 包含 workspace_id，目标另含 goal_id、status 和 tasks。全局使用独立工作区记录，不带 goal_id。目标仅使用本目标已分配分钟。全局仅允许 budget 或 summary，不传目标任务或笔记。
- kind 为 automation 时 p 完整提供 id（稳定绑定 ID）、host、device、account（非凭据标识）、workspace_id、scope（goal 或 global）、目标的 goal_id、action、timezone、schedule、output、stop、status（active、paused、invalid、disabled）。同 ID 不得改变身份、范围或操作。配置保存在 automations[id]。目标暂停、归档、完成或失效时停止执行，更新绑定并核对宿主停用状态。
- kind 为 automation_run 时传同一身份字段和 action，另传计划窗口起点 window_utc（如 2030-01-01T07:00:00Z）、业务 request_id、可选本目标 task_id。省略 status 领取，或显式传 running。automation_runs 按绑定、动作和窗口去重。仅 execute 为真时执行。手动重跑沿用原窗口。使用返回的 request_id 提交业务，外层状态转换各用独立命令 ID。
- 完成或失败以相同身份、窗口、业务 ID 和任务回写 status 为 done 或 failed。失败重领复用原业务 ID。中断先核对业务提交结果，已完成补记 done，确认失败才标 failed，未知时保持 running 待核对。宿主停用或身份冲突时不得继续写业务。
