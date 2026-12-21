---
name: learn-loop-dashboard
description: 用户需要打开本地看板、档案页或处理待办时使用。
---

# 打开本地看板、档案页或处理待办

## 输入与恢复

私人路径、目标与请求 ID。从本文件目录定位 ../learn-loop/shared/（安装）或 ../../shared/（源码），先读其 references/protocol.md，按协议核验工作区、目标和版本，独立恢复。默认 general，仅显式选定领域才加载专属资料。下文参考文件位于 shared/references/。

## 步骤与范围

仅处理核定范围。按 dashboard.md 启动回环服务，核对页面目标后刷新。先查 requests，按用户选择处理并用 request 回写结果

## 输出与交接

本地入口与待办状态 → 对应业务入口。只交接必要 ID 和摘要，接手重读状态。

## 失败处理

端口不可用转运行时查询，避免重复执行。缺协议或运行时则停止并提示重装完整包。
