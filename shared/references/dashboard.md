# 本地看板

从 shared/ 运行 `python3 -m scripts.cli --workspace DIR serve`，只打开服务输出的回环地址。端口占用时使用自动选择的新端口，绑定失败检查本机回环权限后重试。无法启动时按协议用 state 和 command 继续。

今日查看任务与阶段，复习计划查看日历和版本，知识地图核对依赖，学习资料修复链接，考核活动进入训练和报告，薄弱知识筛选复测，个人设置调整档案和主题。

GET /api/state?goal_id=... 直接返回状态。POST /api/commands 使用与 command 同一信封。读取 requests，按用户选定的待办核对 ID、种类和状态，接手前刷新。用 request 提交 id、kind、status、result，沿用看板状态值。失败写明原因和重试入口，重试前核对已有成果，完成后回写结果并刷新。
