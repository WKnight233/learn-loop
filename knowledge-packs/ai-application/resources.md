# ai-application

## 适用：模型调用与上下文、Agent 编排、项目综合答辩
对照工作流和动态决策，给出何时无需 Agent 的反例。
- [Anthropic · Agent 工程模式](https://www.anthropic.com/engineering/building-effective-agents)
- [Datawhale · Hello Agents](https://github.com/datawhalechina/hello-agents)

## 适用：MCP 工具接入、SaaS 接入 Agent
区分协议职责、应用权限和工具实现，画出失败回路。
- [MCP · 架构](https://modelcontextprotocol.io/docs/learn/architecture)
- [Spring AI · 工具调用](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Anthropic · 工具设计与评测](https://www.anthropic.com/engineering/writing-tools-for-agents)

## 适用：Skill 设计维护
- [Agent Skills · 规范](https://agentskills.io/specification)
- [GitHub Spec Kit · 规格示例](https://github.com/github/spec-kit)

## 适用：领域知识库、RAG 故障定位
按入库、召回、重排、引用逐步检查，先找最早出错的一步。
- [Spring AI · RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Anthropic · 上下文检索](https://www.anthropic.com/engineering/contextual-retrieval)
- [Datawhale · All-in-RAG](https://github.com/datawhalechina/all-in-rag)
- [微软 · RAG 概览](https://learn.microsoft.com/zh-cn/azure/search/retrieval-augmented-generation-overview)

## 适用：评测集与回归
选一个检索指标和一个回答指标，明确样本分母、标注依据与失败处理。
- [Ragas · 指标目录](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/)
- [LangSmith · 评测流程](https://docs.langchain.com/langsmith/evaluation)

## 适用：规格与代码审查
按规格、实现、审查三步练习，只选一个工具跑通。
- [GitHub Spec Kit](https://github.com/github/spec-kit)
- [Copilot 实战案例](https://docs.github.com/en/copilot/tutorials/copilot-chat-cookbook)
- [Aider 使用指南](https://aider.chat/docs/usage.html)

## 适用：检索与引用
先手工比较召回片段，再按所用框架实现。
- [Datawhale · All-in-RAG](https://github.com/datawhalechina/all-in-rag)
- [Spring AI · RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

## 适用：工具接入
先写输入输出契约，再对照工具调用示例。
- [Spring AI · 工具调用](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Datawhale · Hello Agents](https://github.com/datawhalechina/hello-agents)

## 适用：评测回归
先保存少量有预期输出的样例，再比较指标定义。
- [LangSmith · 评测](https://docs.langchain.com/langsmith/evaluation)
- [Ragas · 指标目录](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/)
