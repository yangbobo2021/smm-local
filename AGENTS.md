# SMM Local 项目指南

## 模块与关系

- **本机端**（`src/smm_local/`）导入各来源的对话，负责本机归档、项目关联和检索。
  CLI、MCP 和 Web UI 共用本机档案及检索逻辑。配置汇总服务后，本机端向 Hub 上传
  可汇总的记录，并通过 Hub 执行跨设备检索。
- **多机汇总端**（`src/smm_hub/`）接收多台设备上传的记录，提供跨设备检索。
  Hub 不可用时，本机端可回退到本机档案。
- **检索技能**（`skills/smm-search/`）指导 Agent 通过本机端的 MCP 或 CLI
  搜索历史对话、读取原文和维护同步。
- **来源适配技能**（`skills/smm-source-adapter/`）指导当前 Agent 为自身实现本机来源插件，
  使 SMM 本机端能够导入该 Agent 的对话记录。

## 开发流程

本项目采用 Anthropic 的 AI-native SDLC 实践。每项变更在
`changes/<id>-<short-name>/` 下记录意图、规格和实施计划。
维护者确认当前阶段的产物后，将该版本提交到 Git，再进入下一阶段。

1. **意图 `intent.md`**。说明现有问题、受影响的用户、期望结果、范围和约束，
   并列出待确认的问题。创建或修改意图时，均使用 [意图模板](changes/_templates/intent.md)
   和 [起草 Prompt](changes/_templates/intent.prompt.md)。先用一句用户语言表达核心想法，
   再展开期望结果及范围，以非项目开发人员、产品负责人能轻松读懂并判断是否符合预期为标准。
   保留用户明确要求和已确认约束；具体设计选择留给 SPEC，不作为意图确认的前置条件。
   提交或交维护者确认前，使用 [意图审查 Prompt](changes/_templates/intent-review.prompt.md)
   对照用户反馈和已确认要求审查，在 PR 中记录问题及处理结论；尚未创建 PR 时，
   在交付说明中记录。此要求适用于本项目所有变更的意图创建和修订。
2. **规格 `spec.md`**。根据已确认的意图，定义本次变更的可观察行为、
   关键边界和验收条件。编写或审阅规格时，使用 [规格模板](changes/_templates/spec.md)。
3. **计划 `plan.md`**。根据已确认的规格，列出要修改的位置、实施顺序、
   验证方法和通过条件。
4. **实现与验收**。按已确认的 `plan.md` 实施变更。需要改变已确认的行为或验收条件时，
   先更新 `spec.md` 并重新确认，再更新 `plan.md`。
   如果实际改动的模块、采用的方案或验证方法与 `plan.md` 中的约定不同，
   在提交相关改动时一并更新 `plan.md`，写明调整内容和原因。
   完成后，逐项核对 `spec.md` 的验收条件，执行 `plan.md` 约定的验证，
   并在 PR 中记录通过项、失败项和未验证项。实现 PR 创建后、交维护者审查前，
   在干净上下文中使用 [PR Review Prompt](changes/_templates/pr-review.prompt.md)，
   对照已确认的意图、规格和计划审查当前 diff 与验收证据，将结论和依据写入 PR。
   维护者根据验收与审查结果决定是否合并。

## 常用验证命令

- 代码变更使用 `pytest` 运行适用的测试。
- 涉及发布包构建时，运行 `python3 scripts/build_packages.py`。

## 指南维护

修改 `AGENTS.md` 或 `CLAUDE.md` 的 PR 须说明会改变 Agent 的哪项行为，
以及该变化在哪些场景生效。纯文字修订须注明行为无变化。
