# Java · 学习主线与导师出题参考

## 学习主线

先在 JavaGuide 选择当天小节，闭卷回答一个问题，再对照原文修正。进阶材料按需查询，不增加每日必做量。

## 适用：集合与并发、线程池与异步、JVM 与排障
- [JavaGuide · Java 专区](https://www.javaguide.cn/java/)

## 适用：集合与并发、JVM 与排障
- [Dev.java · 官方教程](https://dev.java/learn/)

## 适用：线程池与异步
- [JavaGuide · 线程池详解](https://www.javaguide.cn/java/concurrent/java-thread-pool-summary.html)

## 适用：Spring 与事务
- [JavaGuide · 后端备考路线](https://www.javaguide.cn/interview-preparation/backend-interview-plan.html)
- [Spring · 声明式事务](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)

## 适用：类型与表达式、对象与方法、泛型与集合操作、异常与资源释放
- [JavaGuide · Java 基础](https://www.javaguide.cn/java/)
- [Dev.java · 语法与 API 示例](https://dev.java/learn/)

## 导师出题参考

先确认学习或面试目标。入门优先短代码和 API 用法，面试结合本人项目与对应轮次，性能、源码和版本差异仅在目标需要时使用。以下编号链接供导师选题和核对答案，不自动绑定到学习卡。先确认项目实际 JDK、Spring 版本。每次选当前范围内的一行，用公开资料设计原创变式。规范界定行为，源码只说明特定实现，实验结果须注明条件。

### 集合与并发

1. [OpenJDK 21u · HashMap 源码](https://github.com/openjdk/jdk21u/blob/master/src/java.base/share/classes/java/util/HashMap.java)。给出初始容量、负载因子和键的哈希值，让学习者跟踪 putVal、resize 和冲突处理。追问哪些结论可以推广到 Map 接口。记录查阅的提交版本。
2. [Java 语言规范 §17 · 线程与锁](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html)。给两个线程的读写序列，让学习者标出 happens-before 边。再把普通字段改成 volatile，追问复合操作的原子性。
3. [Shipilëv · Java 内存模型实战](https://shipilev.net/blog/2014/jmm-pragmatics/) 与 [OpenJDK jcstress](https://github.com/openjdk/jcstress)。让学习者设计最小并发实验，先预测允许和禁止的结果。追问多次未观察到某结果能否证明它不可能。
4. [OpenJDK JMH](https://github.com/openjdk/jmh)。审查一段集合性能对比，找出预热不足、结果未消费或数据分布偏差。让学习者只改变一个变量重做实验。

### 线程池与异步

1. [JDK 21 · ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)。核心线程 2、最大线程 4、队列容量 2，默认拒绝策略。连续提交 7 个任务，已启动任务全部阻塞且提交期间不释放。逐个推演去向，再换无界队列。
2. [JDK 21 · CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)。给出两个依赖调用，一个超时一个成功，要求画出组合、异常传播和降级路径。追问调用方超时后底层请求是否仍占资源。
3. [JDK 21 · 虚拟线程](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) 与 [JDK 24 · 虚拟线程](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html)。比较两个版本下同步区阻塞的诊断方式。追问数据库连接数受限时如何限制并发。答案按版本核对。

### JVM 与排障

1. [JVM 规范 §5 · 加载、链接与初始化](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-5.html)。设计常量读取、静态字段访问和构造实例的对照题。要求区分加载与初始化，并解释类加载器对类型身份的影响。
2. [Oracle · jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) 与 [Dev.java · JFR](https://dev.java/learn/jvm/jfr/)。提供虚构的延迟曲线、CPU 和线程状态摘要。先让学习者选下一份证据，再给一条反例，检查能否修正判断。只在授权实验环境操作。
3. [Oracle · G1 调优指南](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector-tuning.html)。给出吞吐稳定但尾延迟恶化的场景，要求先区分 GC 暂停、分配压力和外部阻塞，再提出可回退的单变量实验。

### Spring 与事务

1. [Spring Framework · @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)。比较代理外部调用和同类自调用，指定事务管理方式和异常类型。要求用集成测试证明最终落库状态，再改变调用路径。
2. [Spring Boot · 自动配置](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html)。给出用户自定义 Bean 和默认配置，追问条件匹配、配置顺序及如何验证自动配置退让。适用于 Spring Boot 目标。

### 选题更新

[Inside Java](https://inside.java/) 用于查找新特性和工程案例。先确认项目版本和特性状态，再回到规范或 API 核验。资料不可访问时改用可核验来源，不编造出处。贡献者可在相应主题下追加编号链接、适用版本、题型和追问，保留学习主线的短横线链接。
