# SMM Local

在 Codex 或 Claude Code 里搜索以前的对话，并找到原始会话和消息位置。SMM 在本机保存独立的对话档案。删除 Agent 中的原始会话后，已经导入的记录仍可搜索。

## 单台电脑快速开始

你需要已登录的 Codex 或 Claude Code，以及首次安装时的网络连接。

1. 从 [GitHub 最新正式版](https://github.com/yangbobo2021/smm-local/releases/latest) 下载 `smm-search-0.8.0.zip`，解压得到 `smm-search` 文件夹。也可以下载源码 ZIP，从 `skills/` 取出这个文件夹。
2. 将整个 `smm-search` 文件夹放到下表对应的位置。目录不存在时可自行创建。两个 Agent 都要使用时，各放一份。

   | Agent | 安装后应能看到的文件 |
   | --- | --- |
   | Codex | `~/.agents/skills/smm-search/SKILL.md` |
   | Claude Code | `~/.claude/skills/smm-search/SKILL.md` |

   Windows 上的 `~` 是当前用户的个人文件夹，例如 `C:\Users\你的用户名`。请同时保留 Skill 文件夹中的 `scripts/`。

3. 新开一个 Agent 会话，问一个你确实在旧对话里讨论过的问题。比如可以说：

   > 请用 SMM 搜索以前的对话。我当时对发布回滚提了哪些要求？请引用原始会话和消息位置。

   第一次使用时，Skill 会从 PyPI 自动安装本机端、启动同步服务并继续处理原请求。如果 Agent 提示需要运行 Skill 的安装脚本或访问网络，允许后即可继续。安装会报告进度；网络较慢时耐心等候，下载中断后会自动恢复或重试，无需手动运行安装命令。如果首次导入仍在进行，可以让 Agent 查看同步状态。Codex 和 Claude Code 在同一个系统账户下共用一份档案和一个服务。

已安装 Node.js 22.20 或更新版本的用户，也可以在终端运行以下命令，并在安装器中选择使用的 Agent。

```sh
npx skills add https://github.com/yangbobo2021/smm-local/tree/main/skills/smm-search -g
```

日常可以直接对 Agent 说「查看 SMM 同步状态」「打开 SMM 状态页」「立即同步一次」「暂停自动同步」或「恢复自动同步」。暂停时仍可搜索已有记录，服务重启后也会记住暂停状态。

<a id="飞书聊天检索009-开发中"></a>

## 飞书聊天、每日讨论与关联资料（0.8.0）

0.7.0 起支持[飞书存储管理](TRIAL_GUIDE.md#飞书存储管理)：新机器人消息最多保留前300字符，同一天、同一聊天或独立话题内连续至少5条机器人消息只留首尾正文；其他消息保持完整。升级前已有内容默认受保护，可先预览无损优化；缩减旧机器人内容需要另行明确选择。本版正式包及新版搜索Skill首次安装器包含此能力；已有安装先升级实际组件，再用 `smm feishu storage --help` 确认支持。

0.8.0 可将明确选择的飞书群聊和人类单聊保存到本机，在现有对话搜索中找到消息、读回原文并展开基本上下文。所有飞书来源共用一个“飞书”项目，可以与普通项目关联。0.8.0 新增可明确开启的[后台增量更新与持久会话策略](TRIAL_GUIDE.md#飞书自动增量与持久策略012)，默认关闭。可管理授权、启动/停止更新、设置会话暂停/排除并查看同步错误；旧私有清单可预览导入，重启后继续保持。搜索只读本机快照，已有快照可离线读取。飞书正文和来源资料不上传Hub。

0.8.0 正式包与新版搜索Skill首次安装器均包含此能力；已有安装请先升级本机端，更新Skill文件不等于升级正在运行的服务。官方CLI依赖、用户授权及网页/CLI/Agent使用步骤见[飞书接入指南](TRIAL_GUIDE.md#飞书聊天检索009-开发中)。009提供消息检索；010增加按北京时间每天一段的讨论，以及聊天关联的飞书文档、普通表格和多维表格正文检索。关联资料按会话统一允许，随后明确更新；不向外部模型发送资料，图片及普通附件正文尚不支持。详见[每日讨论与资料使用步骤](TRIAL_GUIDE.md#飞书每日讨论与关联资料010-候选)。

## 飞书自动增量与会话策略（012）

先升级实际本机组件，并检查 `smm feishu auto --help`；只更新Skill不会替换旧服务。Web“飞书→自动更新与会话策略”可开启、停止、查看覆盖和错误。自动默认关闭，开启后关闭页面仍会运行；主消息默认每300秒检查，旧话题公平轮转巡检目标24小时。

终端先从 `smm feishu auto status` 取得 `revision_token`，再运行 `smm feishu auto start --expected-revision <AR>`；停止用 `smm feishu auto stop`。会话三态、授权、错误与迁移的完整步骤见[增量使用指南](TRIAL_GUIDE.md#飞书自动增量与持久策略012)。暂停保留已有查询，排除撤回专属检索与读取资格，所有入口（包括全量、重试和关联资料刷新）都遵守选择。私有策略文件不可公开；脱敏诊断是另一类导出。

<a id="本机文档检索006尚未发布"></a>

## 本机文档检索

除对话外，可以明确纳入本机 Markdown 和 UTF-8 文本，在 Web 主导航“文档”页或 CLI 添加文件/目录、绑定本机项目，然后手动刷新。MCP 的 `list_document_sources`、`search_documents`、`read_document` 供 Agent 只读检索和读原文；包含 007 时，文档可按项目独立选择同步到 Hub；默认联合检索，`--local` 保留仅本机。两端网页都能新建项目并上传文档，文档始终在创建端管理。

0.8.0 正式包及搜索 Skill 首次安装器已支持本机文档检索；已有安装先按[升级步骤](TRIAL_GUIDE.md#升级本机端)升级。按[文档使用指南](TRIAL_GUIDE.md#本机文档检索006尚未发布)创建项目、添加来源并刷新。Windows 使用环境下的 `Scripts\smm.exe`，macOS/Linux 使用 `bin/smm`。

```text
smm project create "产品资料"
smm projects
smm documents add <本机文件或目录的绝对路径> --project-id <上一步的本机ID>
smm documents refresh
smm documents search "验收约定" --scope project --project-id <本机ID>
smm documents read --reference <搜索结果的reference>
```

保存来源为 `pending`，只有明确刷新才读取文件；查询显示上次采集版本，修改后需再次刷新。内容变更或来源资格失效后旧引用会拒绝，需重新搜索；移除来源不会删除原文件，独占快照退出检索/读取。006/007 支持 `.md`、`.markdown`、`.txt`；Word、Excel、PDF 的创建端处理见下方 008，图片仍不支持。项目关联、排除、状态、范围读取与恢复步骤见[完整指南](TRIAL_GUIDE.md#本机文档检索006尚未发布)。

<a id="项目文档库与-hub-同步007尚未发布"></a>

### 项目文档库与 Hub 同步

Local 和 Hub 均升级到 0.8.0 后，可在所在端新建项目、网页上传文件，或明确纳入本机路径。安装、管理和同步步骤见[使用指南](TRIAL_GUIDE.md#项目文档库与-hub-同步007尚未发布)。

- 本机 Web「文档」可选择文件或拖入文档，保存到本机项目文档库；也可继续明确纳入本机目录并刷新。
- Hub 维护者提供 HTTPS 地址及 `hub-token` 文件。浏览器直接打开 Hub 地址，选择凭据文件后，可新建 Hub 项目并上传、更新、移除文档。凭据只在该页内存，刷新后重新选择。
- 本机项目默认不传文档。在本机 Web 按项目允许，或用 `documents sync-status` 取得稳定 KEY、HID、generation 后执行 `documents sync-policy`。文档选择独立于对话上传；暂停保留旧快照，发现失效仍撤回。
- 默认同时检索本机（含未上传资料）和 Hub，在本机重排两端片段；文档和对话共享项目关系。`projects --hub` 可发现 Hub 根，`--hub-project-id` 与本机 `--project-id` 互斥。

本机创建项目的文档只在本机管理，Hub 副本只读；Hub 创建项目只在 Hub 管理，本机只能搜索/读取。关联不改变创建端权限。同步、搜索和读取不会打开外部源文件。具体操作、离线状态、保护恢复及原文引用见[完整指南](TRIAL_GUIDE.md#项目文档库与-hub-同步007尚未发布)，当前验证状态见[007 验收入口](scripts/acceptance/README.md#007-项目文档库与hub同步)。

<a id="wordexcelpdf008开发中尚未发布"></a>

## Word、Excel、PDF

0.8.0 支持 .docx、.xlsx 和 .pdf。创建文档的那一端安装可选的[documents]依赖并负责解析，PDF优先直接读取文字/表格，需要时使用预先部署的本地Tesseract 5（简体中文/英文）。本机允许项目同步后，Hub直接使用同步的原件及处理结果建索引，不重新解析、OCR或调用模型；只接收结果的Hub无需处理依赖。

按[008使用指南](TRIAL_GUIDE.md#wordexcelpdf008开发中尚未发布)安装 0.8.0 的 documents 可选依赖，配置所在端OCR并检查真实执行身份。状态、表格窗口、准确原件下载，以及失败后从最新保存候选重试的命令都有完整示例。网页检索后可读取提取文本、按命中或指定行列查看表格，并核对/下载采集原件；合法空白文档从项目资料列表下载。网页上传不是已可检索，需区分处理中、ready、partial、failed和空内容成功；引用绑定成套快照及资格，新版成功后重新检索取得新引用。

文档同步中断后，可以继续运行 `smm documents sync`，从已保存的原件和处理结果恢复；过期暂存会自动重新传输。无需重新刷新来源或修改项目同步选择，Hub 仍只接收结果并建索引。权限、规则或文档版本冲突会保留为错误，需先查看 `smm documents sync-status`。

首版不支持图片、.doc/.xls、宏、公式重算或密码文件解密。Excel公式与文件中缓存值分别展示；PDF表格的强承诺范围为单页水平完整矩形网格、无跨行列合并。具体格式/覆盖边界及累计验收记录见[008规格](changes/008-document-format-support/spec.md)、[实施计划](changes/008-document-format-support/plan.md)和[脱敏证据目录](changes/008-document-format-support/evidence/)，不把普通CI成功当作完整平台交付结论。

本次发布内容、升级说明及已知验收边界见 [0.8.0 发行说明](reports/release-0.8.0/README.md)。

## 多台电脑共用档案

先在每台电脑按上面的步骤安装 Skill。再由管理员选择一台可通过 HTTPS 访问的电脑安装汇总端。准备好客户端可访问的 HTTPS 地址、证书和私钥，并先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)。

```sh
uv tool install smm-hub==0.8.0
```

如果终端找不到 `smm-hub`，运行 `uv tool update-shell` 后重新打开终端。然后完成向导并检查服务状态。

```sh
smm-hub hub setup
smm-hub hub status
```

确认状态中的 `enabled` 和 `running` 都为 `true`，地址与向导中填写的 HTTPS 地址一致。向导会生成连接凭证文件。把文件交给获授权的用户，再在每台客户端对 Agent 说「把这台电脑叫办公室电脑，汇总地址是 https://hub.example.net:8770，凭证文件在这里」，并提供本机文件路径。接入后仍用同一句自然语言搜索。汇总端断开时会退回本机搜索，恢复连接后继续同步。

证书信任、各平台服务配置、升级和卸载见[安装与使用指南](TRIAL_GUIDE.md)。

<a id="选择上传项目与联合检索005尚未发布"></a>

### 选择上传项目与联合检索

本机端和 Hub 均升级到 0.8.0 后，支持以下上传控制及联合检索。先升级 Hub，再升级本机端；旧版兼容和升级后的默认规则见[使用指南](TRIAL_GUIDE.md#项目上传与联合检索005尚未发布)。

连接新 Hub 后，先保持只查询：登记设备和项目名称，正文须明确选择才上传。在本机 Web「配置」选择全部、仅选中、除选中外或全部停止，或用 CLI：

```sh
smm projects
smm upload set --mode only --project-id 1 --project-id 2
smm upload status
```

这里的 ID 来自**本机** `projects`，不是 Hub 项目 ID。停止上传后，Hub 已收到的旧副本继续保留；重新允许会补齐停止期间的新会话及追加轮次。全局对话可明确归入唯一「全局项目」，它与普通项目同级。

CLI、MCP 和 Web 默认同时查本机与 Hub，两端正常候选合并去重后重新排序；未上传的本机内容同样可命中，且不会为排序而外发。项目查询只使用 Hub 的一层关联；Hub 无法解析范围时只查本机所请求项目。显式仅本机仍使用本机关联。每条结果有自己的 `reference`，读取时沿该引用选择准确档案。

四种规则、全局归属、状态解释、新旧版本兼容及备份恢复见[项目上传与联合检索](TRIAL_GUIDE.md#项目上传与联合检索005尚未发布)。

### 搜索 VibeInsight 和关联项目

汇总端可以自动归档 VibeInsight 的对话，并将其他电脑上传的项目和 VibeInsight 项目纳入当前项目的关联检索。由汇总端维护者配置来源和项目关系，日常使用者继续在 Agent 中搜索并读取原文。

按当前项目搜索会包含 Hub 保存的直接关联项目，需要扩大范围时可要求搜索所有项目。维护者的连接准备、同步配置和关联操作见[从 VibeInsight 同步对话](TRIAL_GUIDE.md#从-vibeinsight-同步对话)和[管理汇总端的项目关联](TRIAL_GUIDE.md#管理汇总端的项目关联)。

## 从源码开发

需要 Python 3.11+。

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/smm sync
.venv/bin/smm serve
```

Web UI 默认地址为 `http://127.0.0.1:8766`。首次同步会扫描 `~/.codex/sessions` 与 `~/.claude/projects`；可用 `SMM_CODEX_ROOT`、`SMM_CLAUDE_ROOT` 或 Web 配置覆盖。同一个系统账户安装的 Agent 和服务共享安装清单中的数据库，默认位于 `~/.local/share/smm-local/smm.sqlite3`。开发时可用 `--db` 指定独立测试数据库。服务运行时定期同步，也可在 Web UI 手动同步。

macOS 上可将本地服务设为登录后自动启动：

```bash
python3 scripts/manage_service.py install
python3 scripts/manage_service.py status
```

`uninstall` 只停用服务，不删除已保存的知识库。

## 检索

```bash
.venv/bin/smm projects
.venv/bin/smm resolve-project --cwd "$PWD"
.venv/bin/smm search "KeySync 同步问题" --scope project --project-id 1 --limit 5
.venv/bin/smm search "KeySync 同步问题" --scope all
.venv/bin/smm read 1
```

包含 005 的版本中，项目检索按上文的共同范围执行；仅本机检索包含本机直接关联项目。CLI/MCP 在 Agent 提供当前会话 ID 时排除当前对话；手动 Web 检索默认包含全部对话。

## Agent 接入

同一个 [`skills/smm-search/SKILL.md`](skills/smm-search/SKILL.md) 可安装到 Claude Code 和 Codex 的用户技能目录：

```bash
python3 scripts/install_skill.py
```

更新本仓库的 Skill 后，运行 `python3 scripts/install_skill.py --update` 同步到两个 Agent。

MCP 服务使用 stdio，命令是本仓库 `.venv/bin/smm-mcp`。安装器自动注册到本机已有的 Agent。CLI 可作为没有 MCP 时的后备入口。来源导入器相互独立，后续可增加其他 Agent。

MCP 搜索默认返回每条命中消息最多 600 字的预览，保留原始位置；`read_conversation` 可读取完整原文。若要恢复完整搜索展示，在 MCP 服务环境设置 `SMM_SEARCH_PREVIEW_CHARS=0`。预览效果与限制见[验证报告](reports/search-preview-001.md)。

## 接入其他本机 Agent

先按上面的步骤安装 SMM 0.8.0。已有旧版的用户按[本机端升级步骤](TRIAL_GUIDE.md#升级本机端)更新。再从 [GitHub 正式版](https://github.com/yangbobo2021/smm-local/releases/tag/v0.8.0)下载 `smm-source-adapter-0.8.0.zip`，解压后把整个 `smm-source-adapter` 文件夹放进目标 Agent 的技能目录。也可以从源码取出 [适配 Skill 目录](skills/smm-source-adapter)。从源码安装时，`python3 scripts/install_skill.py --update` 会把整个适配 Skill 安装到 Codex 和 Claude Code。用该 Skill 接入能持续读取的本机对话来源。对 Agent 说「把 X Agent 在这台电脑的对话接进 SMM，以后自动同步」。Skill 生成标准库 Python 适配器，用本机样本通过验收后注册。脚本使用 SMM 已安装的 Python，适配 Skill 在各平台使用同一份。

在导入页或用 `smm source list` 查看来源状态。用 `smm maintenance sync --source <ID>` 单独同步，用 `smm source disable <ID>` 停用。已导入内容可用 `smm search "关键词" --local` 检索，即使配置了多机汇总。现场插件使用本机用户的文件和网络权限，请只验收和注册受信任的脚本。现场适配器导入的记录保留在本机档案。

## Python 包发布

`python3 scripts/build_packages.py` 使用 uv 构建 `smm-local` 和 `smm-hub`，产物位于 `dist/packages/`。本机端版本在根目录的 `pyproject.toml`，汇总端版本在 `packaging/hub/pyproject.toml`。更新 Skill 支持的本机端版本时，同时更新 `skills/smm-search/scripts/first_use.py`。

维护者运行 [Publish SMM packages](.github/workflows/publish-packages.yml)，先选择 `verify`：构建两个独立包，并在macOS、Linux、Windows验证安装、CLI/stdio原文及项目文档检索，不上传包索引。通过后按目标选择 TestPyPI 或 PyPI；发布时可分别选择任一包。首次使用前，在目标包索引为两个项目配置 GitHub Actions Trusted Publisher。两者均使用此仓库和 `publish-packages.yml`，环境按包区分。

| 包 | TestPyPI 环境 | PyPI 环境 |
| --- | --- | --- |
| `smm-local` | `testpypi` | `pypi` |
| `smm-hub` | `testpypi-hub` | `pypi-hub` |

公开安装需要对应版本已上传。TestPyPI 验证时可为 Skill 启动器设置 `SMM_PACKAGE_INDEX=https://test.pypi.org/simple`，本机端从 TestPyPI 取得，依赖从 PyPI 安装。汇总端可用 `uv tool install --index https://test.pypi.org/simple --prerelease allow smm-hub` 验证。

## 规约与验收

开发和验收流程见 [项目指南](AGENTS.md)。[整体交付报告](reports/delivery-report.md)逐项记录执行结果；[隔离端到端验收](reports/first-version-e2e.md)保留可重复执行的步骤；[新 Codex 会话实测](reports/codex-skill-live-test.md)验证 Skill 自动激活与实际回答；[效用对照报告](reports/utility-comparison-results-001.md)比较公开数据与真实项目历史中的回答效果；[长对话证据定位复验](reports/long-conversation-evidence-002.md)记录这次修复与独立题验证；[30 题历史材料对照](reports/natural-30-001.md)固定下一阶段优化前的版本。[搜索预览收缩验证](reports/search-preview-001.md)记录输出量与回答质量的权衡；[7 道新题三组对照](reports/natural-7-followup-002.md)检查默认短预览下的实际回答；[rc2 试用执行报告](reports/rc2-trial-report.md)核对发行安装与当前工作的历史问题。运行 `pytest` 可复核本地实现。
