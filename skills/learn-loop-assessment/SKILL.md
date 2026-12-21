---
name: learn-loop-assessment
description: 用户需要主动出题、口试、实践、模拟或续答时使用。
---

# 主动出题、口试、实践、模拟或续答

## 输入与恢复

考核范围、活动 ID 和形式。从本文件目录定位 ../learn-loop/shared/（安装）或 ../../shared/（源码），先读其 references/protocol.md，按协议核验工作区、目标和版本，独立恢复。默认 general，仅显式选定领域才加载专属资料。下文参考文件位于 shared/references/。

## 步骤与范围

仅处理核定范围。先查 activities，复用未完顺序。新 activity 写 id、order 题目字符串数组。逐题等待作答，按验收标准反馈，attempt 附 activity_id、从零开始的 item_id

## 输出与交接

已答序号、依据与恢复点 → review。只交接必要 ID 和摘要，接手重读状态。

## 失败处理

中断后核对已存答案，语音不可用转文字。缺协议或运行时则停止并提示重装完整包。
