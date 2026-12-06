# 知识库视图：架构、仓库协作、技术与数据存储

2026-12-06。本文集中保存三张公共组件视图及可编辑 Mermaid 图源，并由相关仓库首页链接到同一份图源。**图二的当前协作范围是 7 个 Public 组件与 2 个 Private 应用／内容仓库，共 9 个仓库；图一采用通用角色解释较宽范围的架构和存储。** **这是目标设计与实现顺序的说明，不是能力全部交付或部署成功的证明。**

两个新公共组件当前仍处于设计与初始化阶段；文中的“已有”指集成宿主的源码基础，不代表本仓提供工作台，也不代表某个部署已经升级。关系图是接口协作图，不是安装依赖清单。箭头旁的文字说明其含义；虚线用于经宿主适配、可选能力、参考或验收约束，不代表所有虚线都有相同运行状态。

<a id="architecture"></a>
## 图一：架构、仓库职责与数据存储总图（七个 public 组件仓库及宿主角色）

回答“公共组件分几层、业务语义落在哪里、数据库保存什么”。同一张图覆盖 K、P、Local Hand 以及各自的数据归属；理论资料、工程规范、经验内容库、宿主工作台及业务应用以通用角色表示。下图以已有工作台的嵌入式组合为落地示例；其他宿主可提供不同存储适配，并不要求公共库只能使用 SQLite。

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 290, "nodeSpacing": 28, "rankSpacing": 42}}}%%
flowchart TB
    U["人 / 获准的 AI 使用者"]
    subgraph SUPPORT["横向支撑层：设计依据与工程方法"]
        T["宿主理论与设计资料<br/>讨论来源与架构推导"]
        SOP["宿主工程规范<br/>流程、测试、Review 与证据规则"]
    end
    subgraph APP["业务应用层：具体含义、权限与采用决定"]
        WB["宿主工作台<br/>材料、阅读、搜索、编辑、任务与发布"]
        FB["具体业务应用 · 接入待实现<br/>领域研究、业务制作与成果验收"]
    end
    subgraph KNOW["知识与内容层"]
        W["llm-wiki-core · 待实现<br/>生成候选与更新提案，交宿主保存"]
        S["knowledge-semantics · 待实现<br/>定义版本、关系、证据与血缘机制"]
        K["domain-operational-knowledge-core · K<br/>正式知识审查、有效版本、采用与反馈"]
        EX["宿主经验内容库<br/>经验正文、案例、适用条件与修订"]
    end
    subgraph EXEC["生产控制与执行层：按业务需要使用"]
        P["control-production-plane · P<br/>目标、任务尝试、执行协调与验证"]
        H["infra-local-hand<br/>获准机器执行、原任务状态与证据"]
    end
    subgraph INFRA["公共基础层：模型调用与内容保存机制"]
        R["infra-model-runtime<br/>模型配置、调用身份、预算与恢复"]
        L["infra-artifact-ledger<br/>准确内容、稳定身份与不可变版本"]
    end
    subgraph DATA["数据持久化与存储层：逻辑归属，不代表新增仓库或统一一个库"]
        DB[("工作台协调 SQLite<br/>业务、任务和 Runtime 调用记录")]
        CONTENT[("Ledger 内容存储<br/>版本元数据与原文 / 成果文件")]
        KS[("K 自有状态存储<br/>知识版本、审查、采用与反馈")]
        PS[("P 自有状态存储<br/>生产运行、尝试与验收记录")]
        HS[("Local Hand 自有状态与文件<br/>执行账本、工作副本、封存证据")]
        DOC[("各文档库分别保存<br/>Markdown、Git 历史与证据文件")]
        INDEX[("可选派生索引 · 待建设<br/>全文 / 向量 / 图投影，可重建")]
        MEDIA[("业务应用存储 · 待设计实现<br/>业务状态、输入素材与成果文件")]
    end
    subgraph MODEL["外部模型服务：计算资源，不属于数据库层"]
        LOCAL["本地模型"]
        CLOUD["商业模型"]
    end
    U --> WB
    U -.->|"目标产品"| FB
    T -.->|"设计依据"| WB
    SOP -.->|"工程方法"| WB
    FB -.->|"计划：研究输入与反馈"| WB
    WB -.->|"计划：输入与候选交付"| W
    WB -.->|"计划：语义查询"| S
    W -.->|"计划：仅依赖轻量合同"| S
    W -.->|"计划：经宿主模型端口"| R
    WB -->|"已有：按配置提案与发布"| EX
    WB -.->|"正式知识需求"| K
    WB -.->|"生产任务需求"| P
    P -->|"已有执行适配"| H
    P -->|"已有可选采用与反馈"| K
    P -->|"已有成果归档"| L
    K -->|"已有材料读写"| L
    H -->|"已有可选归档"| L
    WB -->|"已有模型调用"| R
    WB -->|"已有准确内容保存"| L
    WB -->|"所属业务记录"| DB
    R -->|"既有同库事务协作"| DB
    S -.->|"计划：宿主存储适配"| DB
    S -.->|"可选：查询适配"| INDEX
    L -->|"准确内容与版本"| CONTENT
    K -->|"知识状态"| KS
    P -->|"生产状态"| PS
    H -->|"执行状态与证据"| HS
    T -->|"本仓文档与历史"| DOC
    SOP -->|"本仓规程与历史"| DOC
    EX -->|"本仓经验正文与历史"| DOC
    FB -.->|"未来业务持久化"| MEDIA
    R --> LOCAL
    R --> CLOUD

```

- **图中的支撑层不是运行时必经链。** 理论和工程规范提供依据。K/P/Local Hand 已有自己的实现与适配，但宿主的新 Wiki 集成不能继承这些验收结果；图中明确标示已有、计划和按需关系。
- **语义含义在业务层。** 领域模块或版本化定义包拥有术语、适用条件和采用规则；knowledge-semantics 提供通用机制。人和 AI 都可以提出候选，采用依据是业务规则与明确决定。
- **内容只有原来的可编辑来源。** 研究稿、人工修改、审阅和发布由原内容系统管理；Ledger 保存准确内容版本。语义关系、索引与生成候选不建立第二套可编辑正文。
- **两个库不等于两个服务或两个数据库。** 首期嵌入宿主。数据库可共享，但组件不能直接改写别人的内部表；既有 Runtime 同库事务协作保留，跨 Ledger、语义记录和索引不假定全局原子提交。
- **模型调用经过宿主和 Runtime。** 核心不另建模型客户端、调用账或隐式重试；Runtime 不决定知识真假、采用或发布。实际输入、输出、策略与引用映射需要保存，不能用重新生成代替恢复。
- **模型模式仍待实现与验证。** 本地质量优先；商业三档分别为最高质量、达到相当高质量后的平衡、达到比较高质量后的节省。档位控制整套执行策略，输出长短独立。静态默认与动态选择共同解析，新任务使用新选择，已有任务保留策略与请求身份；当前许可、取消和预算仍需重新检查，自动升档须单独配置。
- 人和 AI 共用内容身份及证据含义，读取、模型处理、对外发送、修改和发布许可分别检查；普通阅读和人工编辑不以模型在线为前提。

<a id="storage"></a>
## 数据库与仓库怎样对应

**数据库属于数据持久化与存储层。** 仓库保存代码、合同或文档；运行时由应用和组件通过各自接口读写数据。图中圆柱表示数据的逻辑归属，不是新建仓库清单，也不要求每个圆柱都部署独立数据库服务。

| 数据归属 | 保存什么 | 与组件的关系 |
| --- | --- | --- |
| 宿主协调 SQLite | 业务操作、任务、模型调用状态及预算记录 | 工作台与 Runtime 按既有合同同库事务协作；共享数据库不等于任意读写对方内部表 |
| Ledger 内容存储 | 原文、实际输入输出与成果的准确字节、版本元数据和来源 | Ledger 管理其存储；宿主通过接口保存/读回，业务采用与发布状态仍由业务所有者管理 |
| K 自有状态存储 | 正式知识版本、审查、采用与反馈 | K 管理自己的知识生命周期记录，材料内容按已有接口使用 Ledger |
| P 自有状态存储 | 生产运行、尝试、验收与接续 | P 管理生产状态，成果通过已有 Ledger 适配保存 |
| Local Hand 自有状态和文件 | 执行状态、工作副本、结果清单与封存证据 | Local Hand 管理机器任务；可选归档不等于删除原执行记录 |
| 文档库各自的 Git / 文件 | 理论、规程、经验正文与证据 | 图中合并表示同类存储方式，各仓仍分别拥有内容与历史，不是一个共享文档仓 |
| 可选派生索引（待建设） | 全文、向量或图投影 | 按需要经查询适配使用，可以重建；不代替正文、准确引用或采用决定 |
| 业务应用未来存储（待实现） | 业务运行状态、素材和成果文件 | 随具体业务选择适配和存储方式，本图不提前指定数据库引擎 |

两个新库的落点也在同一张图中：**llm-wiki-core 返回候选，由宿主沿原保存流程持久化；knowledge-semantics 的新增记录经宿主存储适配保存。** 首期可以复用宿主数据库中的明确归属表，不要求再建两个服务或两个库；具体格式、迁移、备份和恢复随首次持久写入实现，当前不是已有表结构。引用、语义记录和索引之间仍须核对准确版本，跨存储更新不假定全局原子提交。

本地和商业模型属于外部计算服务，单独放在模型服务区域。Runtime 记录调用状态和消耗，模型生成内容经宿主保存；模型服务本身不承担上述业务数据库的职责。

<a id="repositories"></a>
## 图二：知识库仓库协作关系图

本图包括 **7 个 Public 组件 + 2 个 Private 应用／内容仓库**。经仓库所有者确认，按实际协作列出 knowledge-intake-workbench 和 engineering-experience 的名称与职责；链接访问仍受各仓可见性控制。公共组件可由其他宿主独立复用，不依赖这两个私有仓库。图一还保留设计、工程支撑与业务消费者的上下文，不把这些角色加入本图的核心协作清单。

实线表示已有接口或机制；虚线按标注表示计划接入或按需组合。职责包含目标设计，不代表所有功能已实现、宿主已接入或部署完成。箭头表示调用或委托方向，结果通过相应接口返回；它们不全部表示代码依赖。

[![知识库相关仓库协作：7 个 Public 组件与 2 个 Private 仓库](diagrams/knowledge-repositories.svg)](https://raw.githubusercontent.com/kongbu0621/llm-wiki-core/3a5fb3c35dffb09598d8182ee730a32daf24c349/docs/diagrams/knowledge-repositories.png)

[高清原图（点击放大）](https://raw.githubusercontent.com/kongbu0621/llm-wiki-core/3a5fb3c35dffb09598d8182ee730a32daf24c349/docs/diagrams/knowledge-repositories.png) · [SVG 图文件](diagrams/knowledge-repositories.svg) · [Mermaid 图源](diagrams/knowledge-repositories.mmd) · [生成说明](diagrams/README.md)

| 类型 | 仓库 | 职责与边界 |
| --- | --- | --- |
| Private | [knowledge-intake-workbench](https://github.com/kongbu0621/knowledge-intake-workbench) | 业务宿主：材料、阅读、搜索、编辑、权限、任务策略、质量验收、采用与发布；提供模型、内容、语义查询及存储适配 |
| Private | [engineering-experience](https://github.com/kongbu0621/engineering-experience) | 保存经验正文、成功与失败案例、适用条件、证据和 Git 修订；经验收录不自动完成 K 准入 |
| Public | [llm-wiki-core](https://github.com/kongbu0621/llm-wiki-core) | 待实现：组织获准证据、生成草稿候选、组装与检查引用、提出绑定基础修订的更新提案；候选由宿主保存和采用 |
| Public | [knowledge-semantics](https://github.com/kongbu0621/knowledge-semantics) | 待实现：定义版本、概念关系、证据关联、血缘及影响查询；具体含义与采用规则由业务层定义 |
| Public | [domain-operational-knowledge-core（K）](https://github.com/kongbu0621/domain-operational-knowledge-core) | 正式运行知识的审查、生效、采用、反馈、修订与退役；按需接入，不是普通阅读的前置 |
| Public | [control-production-plane（P）](https://github.com/kongbu0621/control-production-plane) | 生产目标、任务尝试、执行协调、验收和接续；已有 K、Local Hand、Ledger 适配，不据此推断工作台生产链已接通 |
| Public | [infra-local-hand](https://github.com/kongbu0621/infra-local-hand) | 获准机器任务的执行、状态、结果与封存证据；可以经 P 或由应用按需直接委托 |
| Public | [infra-model-runtime](https://github.com/kongbu0621/infra-model-runtime) | 模型服务配置、调用身份、协议、用量、预算、取消及恢复；不接管业务质量和发布决定 |
| Public | [infra-artifact-ledger](https://github.com/kongbu0621/infra-artifact-ledger) | 准确内容、稳定身份、不可变版本、来源与读写回执；不决定知识是否生效 |

新库之间计划保持唯一明确的代码依赖方向：**llm-wiki-core → knowledge-semantics 的轻量合同**。完整语义查询、内容存储与模型调用通过宿主端口组合，不将整套基础设施变成核心库的强制依赖。专用 Wiki 协作尚未验收，不能从箭头推断已集成。

经验内容库保存正文，Wiki 核心生成候选，K 管理正式运行知识生命周期。P 和 Local Hand 按需使用，普通阅读与编辑不必经过它们。数据库属于存储设施，组件数量不决定数据库数量；新增语义记录与生成依据的恢复合同随首次持久写入交付。

<a id="route"></a>
## 图三：六项技术怎样应用到各个仓库

[逐项阅读六张技术应用表：仓库用途、输入输出及数据库归属](TECHNICAL_ROADMAP.md#technology-usage-tables)

以 **Ontology、Graphiti、RAPTOR、GraphRAG、OWL 2、Harness** 为主节点，分别连向采用它们的仓库。每根线写明用途；一项技术涉及多个组件，就分别连线。同名仓库在各组重复展示同一组件，数据库作为节点中的辅助说明。

[![六项技术与九个仓库的应用关系：30 条用途连线](diagrams/knowledge-technical-roadmap.svg)](https://raw.githubusercontent.com/kongbu0621/llm-wiki-core/10d06bd3a2860e9d119b82c4498dcf4eb8f4d69a/docs/diagrams/knowledge-technical-roadmap.png)

[打开高清原图，点击放大](https://raw.githubusercontent.com/kongbu0621/llm-wiki-core/10d06bd3a2860e9d119b82c4498dcf4eb8f4d69a/docs/diagrams/knowledge-technical-roadmap.png) · [沿线阅读六种实际用法、存储归属与交付说明](TECHNICAL_ROADMAP.md) · [Mermaid 图源](diagrams/knowledge-technical-roadmap.mmd)

实线表示设计中的实现、应用或结果消费职责；虚线表示支撑、材料或按需关系，具体以线上文字为准。这里的连线不表示已经集成，也不是安装依赖。模型、内容和完整语义查询经宿主端口组合，公共组件不依赖私有工作台。Wiki 和语义组件仍待实现。

[数据库关系图与七张逐仓表](DATABASE_MAP.md)从 D1～D7 存储展开 25 条关系，区分管理者与经接口使用方；原交付流程图保留作流程参考。同名节点重复出现不增加数据库实例，共用 SQLite 也不授予任意跨表写入权限。

## 图源与维护

本文件是架构、协作、技术与数据存储视图的统一入口；协作关系图与技术路线图的唯一源码分别在 [协作 Mermaid](diagrams/knowledge-repositories.mmd) 和 [路线 Mermaid](diagrams/knowledge-technical-roadmap.mmd)，架构角色图源码保留在本文件。完整应用生态的仓库总览由宿主保存；公开视图中的通用角色不是新建仓库、服务或运行依赖。调整职责、依赖方向或技术顺序时，同时核对本仓 [README](../README.md) 与 [knowledge-semantics 的职责说明](https://github.com/kongbu0621/knowledge-semantics/blob/main/README.md)，保留已实现、待实现和可选范围的区分。相关仓库的 README 展示同一张 9 仓协作图和职责表，引用固定提交保留审阅版本；宿主可保留与公开图源字节一致的快照。固定提交链接用于保留本次评审版本。

本文公开的是已确认的仓库名称、职责与接口关系，不包含私有正文、业务配置、部署路径或凭据。组件的当前 API、版本与验收状态以各自仓库为准。
