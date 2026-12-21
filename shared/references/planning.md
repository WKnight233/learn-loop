# 计划与打卡

全周期按个人节点设里程碑，未来 30 天列周目标，7 天展开每日，也可指定 start/end。按预算选择 minimum 保底、light 轻量、standard 标准、intensive 强化。先保留完成项和锁定项，部分完成只排剩余，再按依赖、到期复测、权重安排。预算不足给出缩范围或延日期两案。

提交 plan，首次 confirm 为 false。按动作选择字段：

- generate 用 start、end、mode 生成或局部重排。
- move 用 task_id、date、locked 改期或锁定。
- shift 用 days 顺延，pause 暂停，resume 恢复。
- restore 用 version_id 回退，新增版本并保留打卡与考核。

对照 preview.tasks、preview.phases 与现状，列新增、移除、日期和分钟变化。逐项核对 node_id、动作、优先级、资料入口与 acceptance。确认后用新请求 ID、同一基准版本、携带原 preview_key、confirm 为 true 提交。版本变化重新预览。同日先查已有任务。

打卡以 checkin 提交 task_id、status、minutes、note。open 未开始、doing 进行中、partial 部分完成、done 已完成。用整数分钟记录实际耗时，笔记注明卡点与剩余工作。
