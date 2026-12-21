---
name: learn-loop-daily
description: 用户需要今天学什么、继续任务、打卡或记笔记时使用。
---

# 今天学什么、继续任务、打卡或记笔记

## 输入与恢复

日期、任务 ID、实际分钟和卡点。从本文件目录定位 ../learn-loop/shared/（安装）或 ../../shared/（源码），先读其 references/protocol.md，按协议核验工作区、目标和版本，独立恢复。默认 general，仅显式选定领域才加载专属资料。下文参考文件位于 shared/references/。

## 步骤与范围

仅处理核定范围。读取 tasks、checkins 和 notes，给出操作步骤与验收条件。按 planning.md 写 checkin，补任务用 task 直接传字段，日记用 note 合并 date、text

## 输出与交接

完成情况与下一步 → planning 或用户发起的 assessment。只交接必要 ID 和摘要，接手重读状态。

## 失败处理

任务归属不明停止，未确认完成不代打卡。缺协议或运行时则停止并提示重装完整包。
