# 项目知识检索：父子意图导航

更新日期：2026-11-30。

本目录记录[父意图](intent.md)及六项独立变更的关系。005已由[PR #30](https://github.com/yangbobo2021/smm-local/pull/30)实现、验收并合并。维护者于2026-11-22授权代理自主推进006的SPEC、PLAN、实现与验证，每阶段经PR合并后继续；006的规格与计划已分别由[PR #31](https://github.com/yangbobo2021/smm-local/pull/31)和[PR #32](https://github.com/yangbobo2021/smm-local/pull/32)依序合并；实施、验收及独立审查记录见[PR #33](https://github.com/yangbobo2021/smm-local/pull/33)和[当前证据](../006-local-document-search/evidence/README.md)。006 实现 PR #33 已合并。007 的规格/计划和实现PR #39已按阶段合并，维护者接受剩余验收缺口，完整验收仍未通过；008已明确首版docx/xlsx/PDF文字表格、必要的本地PDF OCR及创建端处理/同步责任，暂不支持图片或外部模型，意图已由[PR #40](https://github.com/yangbobo2021/smm-local/pull/40)合并，SPEC已由[PR #41](https://github.com/yangbobo2021/smm-local/pull/41)合并，PLAN已确认，合并后进入实现与验证；009简化意图及SPEC已确认，实施计划PR #49已合并；候选实现PR #50为草稿，核心分配检查通过，按2026-12-01确认取消Windows/Ubuntu额外实机验收，保留本机剩余项及常规CI；010仍为草稿，不将其余范围一并视为确认。

## 子意图

| 编号 | 子意图 | 交付关系 | 当前阶段 | 功能 PR / 验收证据 |
|---|---|---|---|---|
| 005 | [对话上传控制与本机 / Hub 联合检索](../005-selective-conversation-upload/intent.md) | 首先形成对话联合检索语义；与 007 对齐上传边界 | 已实现并验收 | [PR #30](https://github.com/yangbobo2021/smm-local/pull/30)；[证据](../005-selective-conversation-upload/evidence/20261122-native-completion/README.md) |
| 006 | [本机文档检索](../006-local-document-search/intent.md) | Markdown/UTF-8文本、本机明确纳入与刷新 | [SPEC](../006-local-document-search/spec.md) / [PLAN](../006-local-document-search/plan.md)已合并；[实施与验收记录](../006-local-document-search/evidence/README.md) | [PR #31](https://github.com/yangbobo2021/smm-local/pull/31) / [#32](https://github.com/yangbobo2021/smm-local/pull/32) / [#33](https://github.com/yangbobo2021/smm-local/pull/33) |
| 007 | [Hub 文档检索与同步](../007-hub-document-search/intent.md) | 承接 006；按项目同步、两端网页资料库及创建端管理 | [SPEC](../007-hub-document-search/spec.md) / [PLAN](../007-hub-document-search/plan.md)及实现PR已合并；维护者接受验收缺口后合入，未标完整通过 | [#37](https://github.com/yangbobo2021/smm-local/pull/37) / [#38](https://github.com/yangbobo2021/smm-local/pull/38) / [#39](https://github.com/yangbobo2021/smm-local/pull/39)；[当前证据](../007-hub-document-search/evidence/README.md) |
| 008 | [常用文档格式支持](../008-document-format-support/intent.md) | 扩展006/007；首版docx/xlsx/PDF文字表格，图片留后续 | 意图及[SPEC](../008-document-format-support/spec.md)已合并；[PLAN](../008-document-format-support/plan.md)已确认，合并后进入实现与验证 | [意图PR #40](https://github.com/yangbobo2021/smm-local/pull/40)；[SPEC PR #41](https://github.com/yangbobo2021/smm-local/pull/41)；本阶段PLAN提交 |
| 009 | [本机飞书聊天历史检索](../009-feishu-history-search/intent.md) | 飞书内容统一项目；本机检索消息/回复并读原文，文档处理由010承接 | 意图及[SPEC](../009-feishu-history-search/spec.md)已确认；[PLAN](../009-feishu-history-search/plan.md)PR #49已合并；[实现PR #50](https://github.com/yangbobo2021/smm-local/pull/50)草稿，完整验收仍未通过 | [调研报告](../009-feishu-history-search/research.md)；[调研归档PR #45](https://github.com/yangbobo2021/smm-local/pull/45) |
| 010 | [飞书每日讨论与关联文档检索](../010-feishu-context-understanding/intent.md) | 承接009；按北京时间每天一段，关联Docx、普通表格及多维表格，会话统一选择且无外部处理 | [意图](../010-feishu-context-understanding/intent.md)、[SPEC](../010-feishu-context-understanding/spec.md)及[PLAN](../010-feishu-context-understanding/plan.md)已按2026-12-01决定修订并获准提交合并，尚未实现 | [意图PR #51](https://github.com/yangbobo2021/smm-local/pull/51)、[SPEC草稿PR #52](https://github.com/yangbobo2021/smm-local/pull/52)已合并；本轮为后续修订 |

以上是能力的交付关系，不预先约定代码结构，也不表示任一前置能力已经存在。推荐先推进 005、006，再推进 007；008 和 009 可按前置条件准备，010 在相关基础能力上推进。具体实施顺序由后续计划确认。

## 文档职责

- 父意图说明整体问题、用户目标、共同边界和共同待确认问题。
- 每份子意图按项目模板完整说明自身问题、用户、期望结果、范围和未决事项，并链接父意图及相关子项。
- 各子目录在自身意图确认后，分别生成 SPEC 和计划，独立记录平台覆盖、验收条件、实施及证据；按项目流程确认、提交后进入下一阶段。
- 父意图的共同边界与某个子意图确认后，该子意图可进入自己的下一阶段；无关子项仍为草稿不构成额外阻塞。
- 整体使用结果和跨子意图验证的安排，在后续规格、计划阶段明确，并在此汇总证据入口。当前不预先记录“已通过”。

## 边界与未决事项归属

本轮已明确：“全局项目”与普通项目同级，“全部项目检索”是不限定单个项目的查询；不上传正文的项目仍可登记名称供 Hub 配置关联；两端各自正常返回结果后，对合并集合按原查询重新检索排序。005 已确认必要稳定身份、同源去重和本机重排的约束，避免把应留在本机的候选隐式发送 Hub。停止确认与旧副本保留、全部未确认历史补齐、默认策略、联合查询范围、入口及首版来源也已确认，不再列为待决事项。

| 事项 | 主要归属 |
|---|---|
| 飞书新增入口/资料组织、长对话及未来图片的处理授权 | [父意图的共同问题](intent.md#待确认问题) |
| 005 的上传策略、停止恢复、历史补齐、默认选择、检索范围与入口、现有可汇总来源，均已确认 | [005 的已确认约束](../005-selective-conversation-upload/intent.md#范围与约束) |
| 基础文档首批格式、纳入与更新方式、旧版本及源文件移除后的原文 | [006](../006-local-document-search/intent.md#待确认问题) |
| Hub 自有文档、文档上传选择、重复来源与同步停止后的副本，已确认 | [007](../007-hub-document-search/intent.md#已确认的首版边界) |
| 文档创建端负责解析处理、本机同步原件及结果、Hub仅直接建索引，已明确 | [008已确认责任](../008-document-format-support/intent.md#已确认的处理责任2026-11-24) |
| 008首版docx/xlsx/PDF文字表格、本地PDF OCR、暂不支持图片或外部服务，已明确 | [008首版范围](../008-document-format-support/intent.md#范围与约束) |
| 飞书聊天检索、统一项目归属、更新与原文读取边界，已在规格确认 | [009 SPEC](../009-feishu-history-search/spec.md) |
| 010按天拆分、文档/普通表格/多维表格、会话统一选择、无外部处理及历史/验收原则已确认；图片留后续 | [010](../010-feishu-context-understanding/intent.md#范围与约束) |

005 后续仍需核实现有 Agent 实际记录怎样表示全局会话；额外 Agent 的上传扩展须另行明确。此类来源调查不能被写作已经验证，当前确认也不代表功能已实现。

只影响一个子意图的调整在该子项处理。影响共同边界时先更新并确认父意图，再同步受影响的子文档。日常进度、PR 和证据链接更新于本导航，避免用进度改动替代需求确认。
