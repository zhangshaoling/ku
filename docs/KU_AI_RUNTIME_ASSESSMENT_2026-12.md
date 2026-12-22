# Ku 智能系统运行时升级报告（2026-12）

> 文档类型：架构评估与可执行实施方案  
> 评估日期：2026-12-23  
> 仓库：zhangshaoling/ku  
> 基线分支：main；评估时基线提交：f0ede57dfbd8501221755e8420dca588e5cc964d  
> 目标：保留 Ku 语言、编译器与 VM 既有资产，将项目演进为可验证、可恢复、可治理的智能系统运行时。

---

## 0. 执行摘要

### 结论

**Ku 的总体方向没有过时，但现有 Agent Runtime 与长期运行基础设施尚不足以支撑其目标。建议保留现有语言和内核路线，升级 Agent、工具契约、记忆生命周期、持久化执行和安全治理层。**

Ku 的差异化机会不应是再造一个通用 Agent SDK，而是提供模型无关的语言与执行底座，使 Agent 的计划、工具、记忆、状态和执行结果能够被统一描述、验证、追踪和恢复。

将“数据 = 代码 = 记忆”解释为统一身份、类型、来源和存储机制，而不是将所有对象混为同一种语义。事实、假设、经验、技能和可执行模块可以共享统一 Record 基础设施，但必须保留不同类型、信任等级和执行权限。

### 关键决策

1. **不推翻 Ku Kernel。** 保留编译器、自举、Binary Module、Verifier、Register VM、C ABI 等已有资产。
2. **把 Agent Runtime 从简单循环升级为持久化任务状态机。** Session、Run、Task、ToolCall、EventLog、Checkpoint、Trace 必须成为明确对象。
3. **先建立 Tool/Thought 契约，再扩大自主执行。** 工具身份、版本、输入输出 Schema、权限、副作用、超时和重试策略必须可验证。
4. **把 Outcome 与 Result 分离。** 工具返回成功不等于目标完成；完成必须由独立验收条件证明。
5. **把记忆来源、冲突、可信度和生命周期纳入设计。** 召回次数不等于真实性。
6. **MCP/A2A 作为互操作协议，不作为 Ku 内部核心模型。** 内部保持稳定的 Tool/Agent 契约，通过适配器对接外部协议。
7. **安全策略必须位于模型决策与工具执行之间。** 模型不能自行授予自己权限。

### 当前成熟度判断

| 子系统 | 当前判断 | 下一步 |
|---|---|---|
| 语言、编译器、VM、C ABI | 有实际工程基础 | 稳定 ABI、补齐类型与 Record 边界 |
| Binary Module / Verifier | 已有基础能力 | 完整性、来源、大小限制和安全边界 |
| Agent 状态机 | 原型阶段，PR #35 提交了 A0 改造 | CI 验证后再进入契约层 |
| Tool / Thought | 抽象尚不完整 | 设计统一调用契约 |
| TaskPlanner | 规划能力不足 | DAG、依赖、失败传播和重规划 |
| Memory | 有模块身份与记忆原型 | 证据、冲突、版本与生命周期 |
| 持久化执行 | 需要系统化建设 | EventLog、Checkpoint、幂等恢复 |
| 安全与可观测性 | 需要提升为核心能力 | Capability、Policy、Sandbox、Trace |

> 本报告是架构评估和实施计划，不代表尚未实现的功能已经存在。代码状态以评估时仓库和 PR 为准。

---

## 1. 市场技术基线：2026 年值得吸收的变化

本节不是对所有模型能力做排名，而是提取会直接影响 Ku 架构的工程趋势。

### 1.1 Agent 从工具调用循环转向可持续运行的任务系统

Agent 已经不只是“模型思考—调用工具—返回结果”的短循环。生产系统需要处理长时间运行、等待人工审批、进程重启、网络中断、任务恢复和跨执行环境迁移。

对 Ku 的影响：

- Agent 的状态不能只存在于进程内存。
- 执行过程需要事件日志与检查点。
- 每个外部副作用都需要幂等键或去重策略。
- 任务暂停、取消、超时、失败和恢复必须是正式状态迁移。
- 模型上下文不是系统状态的唯一事实来源。

Google Agent Executor 的公开架构强调持久化执行、事件日志和快照恢复；Google Cloud 在 2026-12-10 的 Agent 架构文章进一步讨论推理环境与执行沙箱的拓扑选择。

### 1.2 多 Agent 协作走向协议化

需要明确区分：

- **MCP：** 连接模型应用与工具、资源、上下文。
- **A2A：** Agent 与 Agent 之间进行任务委派和结果交接。

Ku 不应把 MCP 或 A2A 的数据结构直接变成内部 VM 类型。应设计自己的稳定内部对象，再通过 Adapter 进行协议映射。

### 1.3 工具调用正在成为有类型、有权限、有审批的操作

工具不能只是一个字符串名称和一个函数入口。工具调用必须明确：

- 调用者身份；
- 工具身份和版本；
- 输入结构与输出结构；
- 所需 capability；
- 副作用等级；
- 超时、预算和重试策略；
- 是否需要人工审批；
- 执行证据和结果验证。

### 1.4 安全与执行隔离成为架构问题

模型推理环境与执行环境应分离。工具执行必须受沙箱、文件系统边界、网络出口、凭证注入和资源预算约束。

**Ku Verifier 不等于操作系统沙箱。** 字节码验证器可以验证模块结构和语言执行约束，但不能自动隔离任意终端命令、浏览器、文件系统或网络访问。需要单独的 Sandbox / Executor 层。

### 1.5 MCP 协议自身也在演进

MCP 2026-07-28 规范强调无状态协议核心、请求级能力与版本信息、授权强化、多轮请求和扩展机制。Ku 应优先依赖官方 SDK/规范适配，不要自行实现一套与标准长期分叉的 MCP 协议。

### 参考资料（官方或项目一手资料）

1. OpenAI Agents SDK Releases（含 2026-12-18 v0.28.0、2026-12-21 v0.29.0）：  
   https://github.com/openai/openai-agents-python/releases
2. OpenAI Agents SDK Changelog：  
   https://github.com/openai/openai-agents-python/blob/main/CHANGELOG.md
3. MCP 2026-07-28 Specification：  
   https://modelcontextprotocol.io/specification/2026-07-28
4. MCP 2026-07-28 Key Changes：  
   https://modelcontextprotocol.org/specification/2026-07-28/changelog
5. Google Cloud：Introducing Agent Executor（2026-05-20）：  
   https://cloud.google.com/blog/products/ai-machine-learning/agent-executor-googles-distributed-agent-runtime
6. Google Cloud：How to choose the right architecture for your AI agents（2026-12-10）：  
   https://cloud.google.com/blog/topics/ai-infrastructure/choose-the-right-topology-for-ai-agents
7. OWASP Agentic Evidence：  
   https://owasp.org/projects/agentic-evidence

---

## 2. Ku 现状评估与问题定义

### 2.1 应当保留的技术资产

- 模型无关的语言与编译执行路线；
- Binary Module、Verifier、Register VM；
- C ABI 与 Python/Rust 绑定方向；
- ModuleStore 中已有的模块身份、版本和来源信息；
- 可执行记忆的研究方向；
- 以 Outcome 判断目标是否真正完成的设计。

这些构成 Ku 的基础，不建议为了追赶某个 Agent 框架而推倒重写。

### 2.2 当前需要解决的结构性问题

#### A. Agent 不应把“工具执行成功”当成“目标完成”

必须保留四个不同概念：

- Result：工具返回了什么；
- Outcome：目标是否满足验收条件；
- Evidence：用什么证据证明 Outcome；
- Memory：哪些信息值得持久保存。

完成状态必须由 Outcome Evaluator 给出，并记录所依赖的 Evidence。

#### B. Tool / Thought 缺少完整调用契约

当前 Thought/Tool 抽象需要从“名称、模块和参数名称”升级为机器可验证的调用协议。

建议的内部结构：

    ToolSpec {
        id: ToolId
        version: SemVer
        module_ref: ModuleRef
        module_digest: Digest

        input_schema: TypeSchema
        output_schema: TypeSchema

        required_capabilities: CapabilitySet
        permission_policy: PolicyRef
        side_effects: SideEffectClass

        timeout: Duration
        retry_policy: RetryPolicy
        resource_budget: ResourceBudget

        provenance: Provenance
    }

约束：

- Tool ID 稳定，版本不可隐式漂移；
- 调用前验证输入和权限；
- 调用后验证输出；
- 失败必须区分 Validation、Permission、Timeout、Runtime、Business、Transport；
- 重试必须判断副作用和幂等性；
- 工具版本或模块摘要变化时，不能静默沿用旧授权。

#### C. TaskPlanner 需要从关键词路由升级为任务图

规划结果应是可验证的 Task DAG，而不是自然语言列表。

每个 Task 至少包含：

- task_id、goal、dependencies；
- required_capabilities；
- input_refs、output_contract；
- acceptance_criteria；
- retry_policy、timeout、budget；
- status、attempt、evidence_refs。

Planner 输出必须经过验证器检查：依赖存在、无环、输入输出兼容、权限可满足、预算可接受。执行期间允许重规划，但重规划不能篡改已完成任务的证据和历史。

#### D. Memory 需要来源和生命周期

建议把统一 MemoryRecord 作为存储基础，但保留语义类型：

| 类型 | 含义 | 默认可执行 |
|---|---|---|
| Fact | 可核验事实 | 否 |
| Hypothesis | 未证实假设 | 否 |
| Experience | 执行经验 | 否 |
| Knowledge | 结构化知识 | 否 |
| Skill | 经过验证的操作技能 | 受权限约束 |
| Program | 可执行模块 | 受权限约束 |
| Evidence | 支撑判断的证据 | 否 |

每条记忆至少应记录：

- record_id、record_type、schema_version；
- content_digest、source、created_at；
- author/producer identity；
- confidence 与 verification_status（两者不可混为一谈）；
- provenance_refs、related_records；
- validity_scope、expires_at；
- access_policy、execution_policy；
- supersedes / conflicts_with；
- usage_feedback 与 lifecycle_state。

记忆生命周期建议：

    Candidate -> Validated -> Active -> Superseded -> Archived
          |          |
          v          v
       Rejected   Quarantined

置信度是系统估计，不是事实证明。频繁召回不能自动提高真实性。记忆冲突必须保留证据链，不应简单覆盖旧值。

#### E. 缺少完整的可恢复执行模型

建议把以下对象作为正式运行时实体：

    Session
      └── Run
           ├── Task[]
           │    ├── Thought
           │    ├── ToolCall[]
           │    ├── Result
           │    ├── Outcome
           │    └── Evidence[]
           ├── EventLog
           ├── Checkpoint
           ├── Trace
           └── MemoryUpdate[]

事件日志记录状态变化；Checkpoint 保存可恢复状态快照；Trace 关联模型调用、工具调用、耗时和资源使用。恢复必须校验版本兼容、外部副作用和已完成步骤，不能盲目重放。

---

## 3. 目标架构

建议采用四层结构，另设贯穿各层的事件、策略与可观测性平面。

    +------------------------------------------------------+
    |                  Memory & Evolution                  |
    | Fact / Hypothesis / Experience / Skill / Program     |
    | Provenance / Conflict / Lifecycle / Retrieval        |
    +--------------------------+---------------------------+
                               |
    +--------------------------v---------------------------+
    |                    Agent Runtime                     |
    | Session / Run / Task DAG / Planner / Scheduler       |
    | State Machine / Checkpoint / Resume / Budget         |
    +--------------------------+---------------------------+
                               |
    +--------------------------v---------------------------+
    |              Capability / Policy / Adapter           |
    | ToolSpec / ThoughtContract / Approval / Sandbox      |
    | MCP Adapter / A2A Adapter / Model Adapter            |
    +--------------------------+---------------------------+
                               |
    +--------------------------v---------------------------+
    |                     Ku Kernel                        |
    | Language / Compiler / Typed IR / Record / Verifier   |
    | Binary Module / Register VM / ABI / Store            |
    +------------------------------------------------------+

    Cross-cutting plane:
    EventLog / Trace / Audit / Identity / Policy Decision

### 分层责任

**Ku Kernel**
- 提供确定性语言语义、类型检查、模块验证和执行 ABI；
- 不内置某个模型厂商的推理逻辑；
- 不把网络、文件和系统调用默认开放给 VM 模块。

**Agent Runtime**
- 管理 Session、Run、Task、状态迁移和调度；
- 支持并行、取消、暂停、恢复和预算；
- 不自行绕过 Policy 调用工具。

**Capability / Policy**
- 负责身份、能力声明、授权、审批和执行隔离；
- 统一内部 ToolSpec；
- 提供 MCP、A2A 和模型适配器。

**Memory & Evolution**
- 管理记忆类型、证据、来源、冲突、版本和生命周期；
- 对可执行记忆实施独立授权和验证；
- 不把未经验证的模型输出直接晋升为可信记忆。

---

## 4. 可执行实施路线

本路线按依赖关系排序。每个阶段都必须有可运行测试和明确验收条件。不得以“代码已写”代替“验收通过”。

### Phase 0：稳定当前 Agent 状态机（KU-A0）

**目标：** 先让 Agent 的生命周期与终态可信。

工作项：
1. 完成 PR #35 的代码审查和 CI 验证；
2. 验证 CREATED、RUNNING、WAITING、COMPLETED、FAILED、CANCELLED、LIMIT_EXCEEDED 的合法迁移；
3. 检查 reset、重复运行、异常清理和 callback 错误隔离；
4. 确保缺少 Outcome Evaluator 时不会虚报成功；
5. 更新 CLI 与 Demo 文档。

验收：
- 所有 Agent 测试通过；
- 非法状态迁移有明确错误；
- 达到 max_turns 必须进入 LIMIT_EXCEEDED；
- 工具返回成功但 Outcome 不成立时不得 COMPLETED；
- 运行结束后 runtime 引用被正确释放；
- CI 全绿。

依赖：无。

### Phase 1：Tool / Thought 调用契约（KU-A1）

**目标：** 让工具调用成为可验证、可版本化的操作。

工作项：
1. 定义 ToolId、ToolVersion、ModuleRef、Digest；
2. 定义输入与输出 TypeSchema；
3. 定义 CapabilitySet、PermissionPolicy、SideEffectClass；
4. 定义 Timeout、RetryPolicy、ResourceBudget；
5. 实现调用前参数校验、权限决策和版本校验；
6. 实现调用后输出校验与结构化错误；
7. 保持旧调用 API 兼容层，逐步迁移。

验收：
- 缺少必填参数时拒绝调用；
- 参数类型错误时拒绝调用；
- 输出类型不匹配时标记为契约失败；
- 未授权能力不能执行；
- Tool 版本或 Digest 不匹配时拒绝静默执行；
- 超时与业务错误可以区分；
- 非幂等工具不会被无条件自动重试。

### Phase 2：Outcome 与 Evidence（KU-A2）

**目标：** 将执行结果与目标完成证明分离。

工作项：
1. 定义 OutcomeSpec 和 EvidenceRef；
2. 支持确定性验收器与可插拔评估器；
3. 每个 COMPLETED 状态必须关联验收结果；
4. 支持部分完成、失败、待人工确认；
5. 记录验收器版本和输入证据摘要。

验收：
- 无 Evidence 的关键任务不能被标记为已验证完成；
- Outcome=false 时不得完成；
- Evaluator 异常必须进入明确失败状态；
- 同一证据与同一验收器版本应得到可复现结果；
- 人工审批不能伪装成自动验收。

### Phase 3：Task DAG 与动态规划（KU-A3）

**目标：** 支持依赖、并行、失败传播和重规划。

工作项：
1. 定义 Task DAG 数据模型；
2. 实现环检测、依赖解析和输入输出兼容检查；
3. 实现可并行任务调度；
4. 定义失败传播、重试和补偿策略；
5. 支持 Planner 生成新计划，但保护已完成任务与证据；
6. 为每个任务设置预算、超时和最大尝试次数。

验收：
- 循环依赖在执行前被拒绝；
- 无依赖的任务可并行；
- 依赖失败按策略阻断下游；
- 重规划不能篡改历史完成结果；
- 重试次数、成本和超时有硬上限；
- 任务图可序列化、读取和恢复。

### Phase 4：Executable Memory 生命周期（KU-M1）

**目标：** 让记忆可追溯、可验证、可冲突处理。

工作项：
1. 统一 MemoryRecord 基础结构；
2. 明确 Fact、Hypothesis、Experience、Knowledge、Skill、Program、Evidence 类型；
3. 增加 provenance、digest、schema_version 和 validity_scope；
4. 实现冲突关系与 supersedes 关系；
5. 实现 Candidate、Validated、Active、Quarantined、Archived 等生命周期；
6. 建立记忆写入策略：哪些内容可自动写入，哪些必须审批；
7. 将记忆召回结果附带来源和可信状态。

验收：
- 每条 Active 记忆可追溯来源；
- 未验证假设不能被静默提升为事实；
- 冲突记忆可并存并保留证据；
- 过期记忆按策略降级或归档；
- 可执行记忆必须通过模块验证和权限检查；
- 记忆更新有审计事件。

### Phase 5：EventLog、Checkpoint 与恢复（KU-R1）

**目标：** 支持长时间任务的可靠执行。

工作项：
1. 定义不可变 RunEvent；
2. 定义 Checkpoint 格式与版本；
3. 实现状态快照与事件重放；
4. 定义 ToolCall 幂等键与副作用登记；
5. 支持暂停、人工审批后恢复、进程重启后恢复；
6. 对不支持幂等的外部操作增加“结果未知”状态与人工对账流程；
7. 建立存储写入、原子发布和崩溃恢复测试。

验收：
- 进程在任意事件边界退出后可恢复；
- 恢复后不重复执行已确认的非幂等副作用；
- Checkpoint 与 EventLog 版本不兼容时拒绝恢复并给出诊断；
- 人工审批等待期间不占用持续轮询资源；
- 故障恢复过程可审计；
- 存储损坏或摘要不匹配时拒绝加载。

### Phase 6：身份、权限与执行隔离（KU-S1）

**目标：** 将模型建议与真实执行权限分离。

工作项：
1. 定义 AgentIdentity、ToolIdentity 和 RunIdentity；
2. 定义最小权限 Capability；
3. 对敏感工具实施逐次调用授权；
4. 实现审批策略与审批结果绑定；
5. 设计独立 Executor/Sandbox；
6. 限制文件系统、网络出口、环境变量、凭证和资源；
7. 建立模块签名或可信发布机制；
8. 明确 Verifier 与 OS Sandbox 的安全边界。

验收：
- Agent 不能自行提升权限；
- 权限与身份、工具版本和调用参数绑定；
- 未授权文件/网络操作被拒绝；
- Sandbox 逃逸测试有明确范围和结果；
- 凭证不进入不可信模型上下文或工具输出；
- 审批过期或参数变化后必须重新审批。

### Phase 7：Model Capability ABI 与上下文管理（KU-C1）

**目标：** 让模型成为可替换的推理后端。

工作项：
1. 定义 ModelProvider / ModelCapability；
2. 抽象文本、结构化输出、工具调用、多模态、流式和上下文窗口能力；
3. 定义 TokenBudget、ContextBudget 和 CostBudget；
4. 实现上下文压缩与摘要来源；
5. 模型路由依据能力、延迟、成本和策略；
6. 模型失败与工具失败分开记录。

验收：
- 同一任务可以替换模型后端；
- 不支持某能力的模型不会被错误分配该任务；
- 上下文压缩保留来源与可追溯摘要；
- 模型调用成本和延迟可观测；
- Provider 故障可按策略降级。

### Phase 8：MCP / A2A 与 Gateway（KU-G1）

**目标：** 连接外部工具生态和其他 Agent。

工作项：
1. 实现 MCP Client/Server Adapter；
2. 实现 A2A Client/Executor Adapter；
3. 协议对象映射到 Ku 内部 ToolSpec、Task、Artifact；
4. 处理版本协商、取消、授权、超时和错误映射；
5. 对外暴露受 Policy 控制的 Gateway；
6. 不允许外部 Agent 绕过本地权限与 Outcome 规则。

验收：
- MCP 工具调用经过统一 ToolSpec 和 Policy；
- A2A 任务委派保留调用方身份、预算和来源；
- 取消、超时、错误和部分结果语义明确；
- 外部 Agent 的结果不能自动成为可信记忆；
- 协议版本变化有兼容测试。

---

## 5. 推荐开发顺序与资源控制

不要同时启动所有阶段。推荐严格按以下依赖推进：

    A0
     |
     v
    A1 -----> A2
     |         |
     +----+----+
          |
          v
         A3
          |
          +----------+
          |          |
          v          v
         M1         R1
          |          |
          +-----+----+
                |
                v
               S1
                |
                v
               C1
                |
                v
               G1

建议每个阶段使用独立 PR，避免一个 PR 同时改动 VM、Agent、Memory 和协议适配器。

### 每个 PR 的最低要求

- 明确目标与非目标；
- 列出变更文件和兼容性影响；
- 先写接口契约，再写实现；
- 单元测试、集成测试和失败路径测试；
- 更新 README / API 文档 / Demo；
- 给出未实现项和风险；
- CI 通过后再考虑合并。

### 暂缓事项

在 A0—A3、M1、R1 未形成稳定闭环前，暂缓：

- 大规模扩充语言语法；
- 复杂多 Agent 自组织；
- 自动生成并自动执行未经验证的技能；
- 把所有记忆内容直接编译成可执行模块；
- 为某个模型厂商做深度绑定；
- 以“自主性”作为唯一目标而忽略可恢复性和权限。

---

## 6. 关键设计原则与不可妥协的约束

1. **模型输出不是事实。** 模型计划必须经过 Schema、Policy 和 Verifier。
2. **工具返回不是目标完成。** Outcome 必须独立验收。
3. **记忆不是天然可信。** 每条记忆都需要来源、状态和适用范围。
4. **可执行不等于可授权。** 模块验证通过不代表允许执行。
5. **重试不等于安全。** 有副作用的工具必须定义幂等和补偿语义。
6. **协议不等于内部架构。** MCP/A2A 通过 Adapter 接入，不污染 Ku 核心语义。
7. **状态不能只在上下文里。** Run 状态必须持久化并可恢复。
8. **安全不能只靠 Prompt。** 权限必须由运行时和执行环境强制实施。
9. **所有关键操作可审计。** 必须回答谁在什么权限下，基于哪些输入，调用了哪个版本的工具，产生了什么副作用，如何验证结果。
10. **先做可靠闭环，再追求自主程度。**

---

## 7. 评估指标（可量化验收）

| 指标 | 定义 | 目标方向 |
|---|---|---|
| Task Completion Accuracy | 经独立验收的任务完成率 | 持续提高 |
| False Completion Rate | 未满足条件却标记完成的比例 | 0 |
| Tool Contract Violation | 输入输出契约违规率 | 违规均被拦截 |
| Unauthorized Execution | 未授权副作用执行次数 | 0 |
| Recovery Success Rate | 故障后成功恢复的比例 | 持续提高 |
| Duplicate Side Effect Rate | 恢复/重试导致重复副作用的比例 | 0（受支持操作范围内） |
| Memory Provenance Coverage | 有完整来源链的 Active 记忆比例 | 100% |
| Memory Conflict Detection | 已知冲突样本的检测率 | 持续提高 |
| Trace Coverage | 关键模型/工具/状态事件可关联比例 | 100% |
| Cost per Verified Outcome | 每个已验证完成目标的成本 | 可观测并持续优化 |

任何指标都必须明确测试集、统计窗口和计算口径，不得只报告成功样例。

---

## 8. 风险清单

| 风险 | 后果 | 缓解措施 |
|---|---|---|
| 过早扩大语法 | 分散内核与运行时建设资源 | 优先稳定 ABI 与执行契约 |
| Tool 契约过于宽松 | 参数错配、错误副作用 | 强 Schema 与版本校验 |
| 记忆污染 | 错误知识长期影响决策 | 来源、隔离、冲突和验证 |
| 自动重试非幂等操作 | 重复付款、写入或外部动作 | 幂等键、补偿、人工对账 |
| 模型权限过大 | 越权访问和数据泄露 | Capability、Policy、Sandbox |
| Checkpoint 版本漂移 | 恢复错误状态 | Schema 版本与迁移策略 |
| 协议深度耦合 | 外部标准变化导致核心重构 | Adapter 隔离 |
| 只测试正常路径 | 生产故障无法恢复 | 故障注入与边界测试 |

---

## 9. 当前仓库状态与下一步动作

评估时核对到：

- PR #34：docs/next-implementation-plan-2026-12-23，开放、未合并；
- PR #35：feat/ku-a0-agent-state-machine，开放、未合并；
- PR #35 的提交为 f82d5382c886141bc1b09e585b633c2a022b286b；
- PR 的开放状态或代码提交不等同于 CI 验收通过；
- 本报告是架构与实施文档，不修改内核实现。

### 立即执行清单

- [ ] 检查 PR #35 最新 CI 与测试结果；
- [ ] 完成 A0 状态机代码审查，确认终态和取消/等待语义；
- [ ] 评审 ToolSpec / ThoughtContract 的类型设计；
- [ ] 先补 A1 契约 RFC，再开始实现；
- [ ] 为 A1 建立失败路径测试矩阵；
- [ ] 将 EventLog / Checkpoint 的数据模型提前设计，避免后续状态迁移返工；
- [ ] 明确 MemoryRecord 与可执行模块的安全边界；
- [ ] 为每个阶段建立独立验收 PR。

**建议下一张实施 PR：KU-A1 — Tool / Thought Contract RFC and Runtime Validation。**

该 PR 第一阶段只交付接口规范、类型定义、兼容策略和测试矩阵，不急于同时实现 MCP、A2A、Sandbox 或多 Agent 调度。

---

## 10. 最终判断

Ku 当前不是“设计过时”，而是“目标比现有运行时实现走得更远”。

最值得保留的核心思想，是模型无关的可执行语言、统一模块身份、可追溯记忆和可验证执行。最需要升级的，是 Agent 从短循环走向可恢复任务系统，以及工具、记忆和执行权限之间的正式契约。

**Ku 的长期定位建议：可验证、可恢复、可治理的智能系统语言与运行时。**

这不是要与所有 Agent 框架争夺应用层市场，而是建立它们可以使用的底层执行、类型、记忆和治理基础设施。

短期不要追求“让 Agent 什么都能做”，先证明它能在有限权限下，可靠地完成一个跨多个步骤、可中断、可恢复、可审计，并且结果经过独立验证的真实任务。
