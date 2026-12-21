---
name: learn-loop-automation
description: 用户需要配置、暂停、恢复定时学习或手动重跑时使用。
---

# 配置、暂停、恢复定时学习或手动重跑

## 输入与恢复

用户授权、可信身份、范围、周期与停止条件。从本文件目录定位 ../learn-loop/shared/（安装）或 ../../shared/（源码），先读其 references/protocol.md，按协议核验工作区、目标和版本，独立恢复。默认 general，仅显式选定领域才加载专属资料。下文参考文件位于 shared/references/。

## 步骤与范围

仅处理核定范围。先读 automation.md 与对应 adapters 下的 automation.md。查重后核验绑定，按计划窗口领取，只有 execute 为真才执行并回写结果

## 输出与交接

绑定状态、窗口结果与手动入口 → daily 或 planning。只交接必要 ID 和摘要，接手重读状态。

## 失败处理

身份不符立即停止，宿主不可用仅给手动步骤。缺协议或运行时则停止并提示重装完整包。
