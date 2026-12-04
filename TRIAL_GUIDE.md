# SMM Local 同事试用指南

SMM 在本机保存 Codex 与 Claude Code 的可见对话文本，提供项目范围 BM25 搜索。首次导入后，源 Agent 删除会话不会删除 SMM 档案。SMM 没有云端服务；Agent 读取的片段仍可能进入该 Agent 所配置的模型服务，请遵守公司的数据使用规则。

## 1. 安装

按 [README 的快速开始](README.md#单台电脑快速开始)安装 `smm-search`。首次使用需要网络和 Agent 的本机执行权限。Skill 会使用已有的 Python，或自动准备用户级 Python。

### 升级本机端

通过搜索 Skill 安装过旧版时，更新整个 `smm-search` Skill 文件夹，并在 `~/.local/share/smm-local/install.json` 中找到 `package_environment`。用该环境的 Python 执行下面三条命令。macOS 和 Linux 的解释器位于环境下的 `bin/python`，Windows 位于 `Scripts/python.exe`。

```text
<安装环境的 Python> -m smm_local.cli stop-on-demand
<安装环境的 Python> -m pip install --upgrade smm-local==0.8.0
<安装环境的 Python> -m smm_local.installation install
```

macOS 登录服务使用 KeepAlive：升级前先运行 `launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/ai.smm.local.plist` 停止登录服务，再执行上述命令；最后一条会重新注册并启动服务。升级前关闭其他SMM CLI/MCP写入和维护任务，完整备份同一档案及其受管状态，不混用不同时间的DB/WAL。

升级沿用安装清单中的档案路径。升级后新开 Agent 会话，查看 SMM 同步状态。从源码安装的用户可从新版本源码重新运行 `scripts/install.py`。

## 2. 在 Agent 中管理同步

安装完成后，在新的 Codex 或 Claude Code 会话中直接说：

- 「查看 SMM 同步状态」看来源计数、上次同步和导入错误。
- 「打开 SMM 状态页」打开本机页面。
- 「现在同步一次我的对话」立即导入；初次同步可能需要一段时间。
- 「暂停自动同步」或「恢复自动同步」管理后台导入。暂停后仍可查已有档案、查看状态页或明确同步一次；服务或电脑重启后暂停设置仍有效。

如果服务还没运行，Agent 会在需要时启动它。macOS 默认也会在登录后启动服务。

Codex 默认读取 `~/.codex/sessions`，Claude Code 默认读取 `~/.claude/projects`。若历史放在别处，到 Web「配置」设置实际目录，再点「立即同步」。同一个系统账户下，两个 Agent 共用一个同步服务和一个档案，默认位于 `~/.local/share/smm-local/smm.sqlite3`。在任一 Agent 中暂停或恢复，另一边会看到同一个状态。

## 3. 实际提问

在新的 Codex 或 Claude Code 会话中问一个**必须依靠旧对话**才能回答的问题，例如：“我以前对某项目的上线回滚提出过什么要求？请查原始对话并引用来源会话和消息位置。”Agent 应调用 `smm-local` 的检索及读取工具。本机档案的答案可在 Web「检索测试」中复核；汇总端结果由 Agent 保留搜索返回的汇总端和消息引用，通过同一读取工具打开原文。包含 005 的版本中，Web「检索测试」默认联合检索，可明确选择仅本机；0.4.0 的 Web 只查本机。首次尝试可明确说“请使用 SMM 搜索过去对话”，再试不点名工具的自然提问。

项目检索默认只包含当前项目及直接关联项目。跨项目提问时，让 Agent 使用全局范围。本机项目关联可在 Web「项目」中配置；连接 Hub 后，CLI/MCP 的在线检索使用 Hub 保存的关联，由汇总端维护者统一配置。[管理汇总端的项目关联](#管理汇总端的项目关联)

检索结果保留来源、时间和命中位置；每条命中消息默认只预览前 600 字，较长消息会标明省略。需要依据后半段内容作答时，让 Agent 调用 `read_conversation` 读取该轮完整原文。命中一段对话不等于其中每句都是事实，须读原文核对。

## 4. 遇到问题

- 两个来源都显示不可用：让 Agent 打开状态页，在「配置」中检查会话目录。
- 首次安装依赖下载失败：让 Agent 查看具体错误，恢复网络后在会话里重试原请求。
- Claude Code 报 401 或未登录：先检查 Claude Code 自己的模型登录。
- Agent 找不到 SMM：检查 Skill 文件夹是否完整放在所用 Agent 的技能目录，随后新开会话。
- 服务启动失败：让 Agent 检查返回的日志路径并说明实际原因。
- 搜不到预期对话：先确认导入计数和项目范围，再用显著的项目名、人物名或事件词重试。
- Agent 给出没有原文支持的回答：要求它提供来源会话和位置。本机结果可在 Web 读取原文；汇总端结果让 Agent 使用搜索返回的汇总端和消息引用读取原文。请把问题、实际结果与期望来源反馈给试用负责人。

## 5. 结束试用

先从各 Agent 的 Skill 目录移除自己放入的 `smm-search` 文件夹。若也要卸载本机组件，可请 Agent 读取 `~/.local/share/smm-local/install.json`，用其中 `package_environment` 指向的 Python 运行 `-m smm_local.installation uninstall`。从源码安装的旧版仍可从 `project_root` 运行 `scripts/uninstall.py`，以停用服务并移除 MCP 注册。卸载会保留数据库。

请在试用反馈中记录：安装是否独立完成、一次自己的历史问题是否找对原文、一次跨 Agent 搜索是否找对、哪一步费时或困惑。不要把私人对话原文发到公共 issue。

<a id="本机文档检索006尚未发布"></a>

## 本机文档检索

0.8.0 正式包和搜索 Skill 首次安装器已支持本机文档检索。先按上方安装/升级步骤取得0.8.0，以下 `smm` 表示实际安装环境的入口；仅本机文档不需要Hub或管理员权限。对独立试用档案，每条命令在子命令前加 `--db <同一个独立档案>`，MCP用同环境 `smm-mcp --db <同一档案>`。macOS/Linux入口在环境的bin目录，Windows在Scripts目录。

若只演示合成文档，可将 `SMM_CODEX_ROOT` 与 `SMM_CLAUDE_ROOT` 指向事先创建的空目录后再启动独立服务，以免导入日常对话。

1. 打开本机 Web 主导航“文档”。“创建普通本机项目”返回项目 #ID；已有项目也可在“项目”页或 `smm projects` 取得。全局项目通过“项目”页或 `smm project ensure-global` 创建，它与普通项目同级，不自动包含在 A 项目检索中。
2. 添加 **SMM 服务所在电脑**上当前账户可读的绝对文件或目录路径，不能填写浏览器另一台电脑的路径。来源支持 `.md`、`.markdown`、`.txt`（扩展名不区分大小写），严格 UTF-8，允许 BOM；006/007不含 Word、Excel、PDF；包含008的构建见下方新格式章节，图片仍不支持。来源可绑定零个、一或多个现有本机项目；零绑定只参加“全部文档”，共享资料不创建项目关联。CLI 可用 `smm documents add <绝对路径> --project-id ID --project-id ID`。
3. 保存后为 `pending`，尚未读取正文。点击该来源“刷新”或运行 `smm documents refresh --source-id <来源ID>`；省略 ID 逐来源刷新全部。来源 ID 从页面或 `smm documents sources` 取得。目录默认递归，`--no-recursive` 只看根直接文件。默认排除隐藏及 `.git/.hg/.svn/node_modules/.venv/venv/build/dist` 目录，不跟随链接/junction；可将实际文件或实际子目录另加为来源。
4. 自定义 `--exclude` 可重复，使用相对根的 POSIX 路径，大小写敏感：`*` 单段、`?` 单字符、`**` 零或多层目录，末尾 `/` 排目录及后代；例如 `--exclude '**/private.txt' --exclude 'cache/'`。禁止绝对路径、`..`、反斜杠。Web“编辑配置”与 `smm documents set <来源ID>` 都是**完整替换**：未选项目/未给名单即清空，未给 `--no-recursive` 即递归；根路径不变，配置版本递增，旧来源资格立即退出，刷新后按新配置生效。
5. 查看来源 `ready`、`partial`、`failed` 和“文件状态”，CLI 为 `smm documents files --source-id <ID>`。每文件原字节最多 2MiB，每来源最多 1000 个受支持候选及 16MiB 累计（过大文件不计累计，坏编码/NUL/后续不可读仍计）。逐文件错误只让该文件失败；来源枚举或总预算超限整轮失败且旧材料不可查。修正路径/权限/编码或缩小明确纳入范围，再刷新；不要将零命中当作全部已查。`refreshing` 在进程中断后也可通过下一次明确刷新恢复。
6. 在“检索采集文档”选择全部或本机项目；CLI 为 `smm documents search "查询词" --scope project --project-id ID --limit 5`，数量 1–50。只按正文召回。006独立版本及显式`--local`展开本机双向直接一层；包含007并连接Hub时按下一节共同范围执行。有效零命中与未刷新/部分失败分开展示覆盖状态。
7. 点“读取原文”，或原样将命中的 `reference` 传给 `smm documents read --reference <引用>`。默认读最多 2000 码点的命中窗口；`--start 0 --end 100` 按整个规范化文本的 Unicode 码点 `[0,100)` 扩读，一次最多 16000 字符，不是字节或 UTF-16。仅去 BOM 并将 CRLF/CR 转 LF，其他字符不改；原始字节 SHA-256、采集时间和版本均可核对。内容纯文本显示，不执行其中 Markdown/HTML/脚本。
8. 修改/删除文件后，刷新前仍读取明确标记的上次快照；再次刷新才发现变化。内容新版本、失败/缺失、来源配置或资格变化后，失效引用明确拒绝；重新搜索取得新引用。即使改回旧字节或修复后同配置重新纳入，旧失效引用不会复活。首版不提供历史版本读取。无变化刷新、同档案服务/CLI/MCP重启保留版本和连续有效引用，不自动扫描文档。
9. Web“移除来源”或 `smm documents remove <来源ID>` 不改原文件。独占材料立即退出检索/读取；其他有效重叠来源可保留唯一文件级当前快照及项目资格，移除最后采集来源也不回退旧正文。最后来源退出后清理可用正文/索引，不承诺物理介质安全擦除。

Agent 使用三个只读 MCP 工具 `list_document_sources` → `search_documents` → `read_document(reference=...)`；来源管理通过 CLI/Web。先核覆盖，正文需读回再引用规范路径、采集版本/时间、字符/行号。对话仍用原对话工具，不能将两种引用混用。仅本机文档不调用Hub；007联合查询与按项目明确允许的同步使用Hub，均不调用外部模型。Agent自己读取的片段会随其正常上下文流转。

维护者的源码回归、双包独立安装与三系统真实入口复跑前提见[验收探针](scripts/acceptance/README.md#006-本机文档可选实际包验证)。

<a id="项目文档库与-hub-同步007尚未发布"></a>

## 项目文档库与 Hub 同步

本节需要 Local 和 Hub 均为0.8.0。已有Hub先运行 `smm-hub hub upgrade --version 0.8.0`，再按上方升级本机端；以下独立环境示例适合先用合成资料试用，不覆盖日常实例。

下面示例从PyPI分别安装到两个全新试用环境。以下解释器路径为macOS/Linux，Windows替换为对应环境下的`Scripts/python.exe`。

```text
uv venv .preview-local
uv venv .preview-hub
uv pip install --python .preview-local/bin/python smm-local==0.8.0
uv pip install --python .preview-hub/bin/python smm-hub==0.8.0
```

下文`smm`、`smm-hub`指各独立环境的真实入口，不是已安装的日常命令。每条Local命令都可在子命令前加`--db <同一个独立数据库绝对路径>`；Hub所有管理命令都使用同一个`hub --state-dir <绝对目录>`。本机Web沿该独立档案启动`serve`；只演示文档时先将`SMM_CODEX_ROOT`、`SMM_CLAUDE_ROOT`指向任务空目录，避免导入日常对话。

**本机创建和管理。** 打开本机Web「文档」，先创建项目。文档项目与对话项目是同一种项目，允许同名、以ID及稳定键区分。选择“上传到本机项目文档库”中的项目，再选择或拖入`.md/.markdown/.txt`。保存即采集SMM专用副本，可立即按项目搜索并点击“读取原文”；外部原文件不会被改写。项目库各文档可选择新文件更新内容，保留ID/显示名/归属；移除退出搜索和读取，副本可以保留。目录/外部文件沿上一节`documents add/set/refresh`，只在明确refresh时读取。

**Hub创建和管理。** 维护者先按[汇总安装](#通过包管理器部署汇总端)准备HTTPS/TLS和连接凭据。独立预览也可用`serve-hub --state-dir <目录> --token-file <现有凭据文件> --tls-cert <证书> --tls-key <私钥> --host <地址> --port <端口>`；非回环必须TLS。直接在浏览器打开该Hub HTTPS根地址，选择维护者交付的纯文本`hub-token`文件认证。凭据仅放内存和同源认证头，不放URL、浏览器存储或Cookie；页面刷新后须重新选择。新建Hub项目后选择/拖入文件，可搜索、按原文引用读取、更新和移除。远程浏览器上传的是文件字节，无需在Hub机器预先准备同名路径。设备/VibeInsight项目为只读投影，没有普通管理资格；本机网页也不代理管理Hub项目。

Hub机器已有文件/目录则由维护者在Hub本机执行：

```text
smm-hub hub --state-dir <目录> project create "共享资料"
smm-hub hub --state-dir <目录> project list
smm-hub hub --state-dir <目录> documents add <Hub机器绝对路径> --project-id <Hub自有ID>
smm-hub hub --state-dir <目录> documents refresh --source-id <add返回的id>
smm-hub hub --state-dir <目录> documents sources
smm-hub hub --state-dir <目录> documents search "独特正文词" --scope project --project-id <Hub项目ID>
smm-hub hub --state-dir <目录> documents read --reference <本次reference>
```

`project ensure-global`创建/取得Hub自有全局项目。`documents set SOURCE --project-id ID [--exclude 模式] [--no-recursive]`完整替换为pending，随后明确refresh；省略列表清空，省略no-recursive恢复递归。`files [--source-id ID]`查看采集状态；`remove SOURCE`退出资格，不删除原文件。零绑定只参加all，多绑定不制造关联。设备来源拒绝Hub refresh/set/remove，不能尝试访问设备路径。网页库文件名只作显示，实际副本位于当前档案旁的隐藏`.documents/UUID/`目录，不允许客户端指定存储路径；相同名字/内容的不同上传是独立身份。

**选择本机项目同步。** 先沿既有`configure-hub`连接验证Hub，新旧项目的文档均默认不上传，允许对话上传、项目关联或来源新增都不代表授权。Web「项目文档同步选择」逐项目操作，或从刚显示的状态逐字取得以下三个值：

```text
smm documents sync-status
smm documents sync-policy <project_key> --enabled yes --expected-hub-id <hub_id> --expected-generation <generation>
smm documents sync
smm documents sources --hub
```

KEY是稳定本机项目键，HID是目标Hub身份，generation是本机保存代次，均不是项目数字ID；过期/错Hub/已删除KEY拒绝，重新查看后再决定。离线仍可保存已验证目标的选择，明确显示待确认；未知Hub不能授权正文。允许后同步该项目成功采集的当前及未来文档；新来源须明确采集。`sync --project-key KEY`只重试指定项目，手动不导入对话、不refresh、不修改全局暂停。正常重启沿用选择及任务。项目显示名修改保留选择；合并后目标保持自身选择，不继承原项目允许，新建/ID复用默认关闭。

`--enabled no`是暂停：停止新正文/新名单，保留Hub已有连续资格；源移除/配置变化、refresh发现删除/不可读/失败仍安排撤回。离线撤回未确认时Hub可能仍返回旧快照，不称远端已删除。后台周期会重试档案任务；全局自动暂停只停止后台正文，仍重试已知控制/撤回；手动documents sync仍可执行。重新允许补当前有效全量，旧失效资格不复活。共享文件只给允许项目新资格；曾允许后暂停的项目，若其资格仍连续，可随另一个获准来源推进到同一文件级新版本，暂停不建立冻结分支。

**按项目检索与原文。** 两端各正常返回limit（1–50）个、每份最多2000码点的片段，随后在本机对最多2limit片段做BM25，按稳定身份打破同分，最终返回limit。未上传本机结果参与排序，候选正文/摘要/文件名单不会为重排外发。相同设备/档案/文件/内容版本且双摘要一致才合并，保留两端精确引用；不同设备或版本分别保留。文档与对话共用Hub双向直接一层关联：A关联B、B关联C时从A只查A+B。

```text
smm projects --hub
smm documents search "正文词" --scope project --project-id <本机根ID>
smm documents search "正文词" --scope project --hub-project-id <Hub根ID>
smm documents search "正文词" --scope project --project-id <本机根ID> --local
smm documents read --reference <本次返回的reference> --start 0 --end 100
smm search "对话词" --scope project --hub-project-id <Hub根ID>
```

`project-id`与`hub-project-id`互斥。Web可选档案范围、项目端及对应项目。MCP `list_projects(include_hub=true)`返回local/hub和逐端coverage/失败原因，默认仍是本机数组；`list_document_sources(include_hub=true)`返回两端来源及coverage，Hub不可用仍返回本机及原因，默认本机。`search_documents(...,local=true)`明确仅本机；`hub_project_id`选择Hub根，读取仍用`read_document(reference=...)`。三个文档工具仍只读，管理需Web/CLI。

线上本机项目根只使用Hub的一层范围并映射自己稳定项目键；仅本机使用本机关联。范围无法确认时只查所请求本机根；Hub根不可得不猜同号/同名本机项目。已取得合法共同范围后仅查询断线，可保留该范围的本机结果；签名/身份被拒绝则不保留。覆盖区分已查完零条、部分、不可用与旧能力不支持。本机失败仍可返回可用Hub结果，并明确缺失端。引用绑定身份/内容版本/当次连续资格，不能把对话引用、另一端数字ID或新资格代替原引用；合并引用只可回退到当次同版本另一端。Unicode码点和LF行号规则沿006。

**保护冲突与恢复。** 文档保护记录是数据库旁的`<数据库名>.documents-guard.json`及锁文件，不是005的upload guard。备份数据库、已有管理原始副本`.documents`及`.document-snapshots`内的持久原件、处理结果和传输状态为一致集；按输出的`do_not_restore`排除快照目录内的`tasks`、`capacity.lock`和`upload-queue.lock`等运行状态，并保留当前`expired-transfers`过期上传身份保护目录，保留既有Hub连接/TLS/凭据；恢复时不能把旧保护文件覆盖当前保护边界。已有`upload prepare-restore`/`hub prepare-restore`输出包含适用文档保护排除项及副本目录，文档正文会停止；Hub还拒绝文档搜索/read。

Hub维护者查看`hub documents recovery-status`的冲突、影响及不透明state，再执行`hub documents recover --expected-state <刚查看state>`。过期state拒绝；成功建立新document_epoch，使全部旧Hub文档引用/资格永久失效并丢弃暂存，自有来源保留pending。随后自有来源明确refresh，本机项目从sync-status取得KEY/HID/generation重新明确允许。Local保护失配也须对需要的项目重新显式选择，其余旧选择不会自动恢复；若本机版本回退仍冲突，应由维护者明确处理Hub恢复，不能猜版本或覆写新正文。此流程不改变005对话恢复约定或日常对话数据。

维护者的[007复跑入口](scripts/acceptance/README.md#007-项目文档库与hub同步)和[已确认平台要求](changes/007-hub-document-search/plan.md)列明自动用例、实际Web/CLI/stdio、服务身份、证据及尚未覆盖项；普通单测通过不等于所有平台交付通过。


<a id="wordexcelpdf008开发中尚未发布"></a>

## Word、Excel、PDF

0.8.0支持本节格式。文档解析依赖是可选项，安装到负责创建项目和处理文件的一端；只接收本机已处理结果的Hub无需处理依赖或OCR。初次试用可使用独立环境、独立档案和Hub状态目录。

### 安装创建端处理依赖

在实际运行组件的环境安装documents依赖。Skill安装的Local环境从 `~/.local/share/smm-local/install.json` 的 `package_environment` 取得；uv安装的Hub环境在 `uv tool dir` 返回目录的 `smm-hub` 子目录。下面的Python路径均指该环境：

~~~text
uv pip install --python <Local环境Python> "smm-local[documents]==0.8.0"
uv pip install --python <Hub环境Python> "smm-hub[documents]==0.8.0"
~~~

macOS/Linux环境Python在bin/python，Windows在Scripts/python.exe。下面smm/smm-hub均指对应独立环境的入口；Local所有命令在子命令前加--db <独立档案>。Hub沿用实际服务状态目录，不能配置一个与服务无关的新默认档案。仅接收结果的Hub安装基础包，不加[documents]。安装依赖后重启对应服务；新建Hub时也可直接运行 `uv tool install "smm-hub[documents]==0.8.0"`。

DOCX、XLSX与有完整文字层的PDF可直接解析，不要求OCR。扫描页或原生页眉加扫描正文的PDF需要在创建端预先部署本地Tesseract 5及eng、chi_sim语言数据。部署好完整可执行程序及其运行依赖后，用绝对路径配置；SMM不会在处理或启动时联网下载组件。

维护者可从[008材料准备入口](scripts/acceptance/README.md)显式准备一套私有OCR及语言材料。该步骤需要联网，在指定的任务材料目录安装并校验锁定版本；不是SMM启动或查询时自动下载。准备成功后，从输出材料清单JSON取`ocr_executable`作为下方程序路径，取`ocr_data_dir`作为数据目录，不依赖终端PATH。自行部署时，程序须能运行`--version`；数据目录内须有`eng.traineddata`和`chi_sim.traineddata`，并能用该程序的`--tessdata-dir <该目录> --list-langs`列出两种语言。最后仍以所在档案、实际执行身份的`processing-status --check`确认就绪。

~~~text
smm --db <独立档案> documents processing-status
smm --db <独立档案> documents processing-configure --expected-revision <刚看到的revision> --ocr-executable <Tesseract可执行文件绝对路径> --ocr-data-dir <语言数据目录绝对路径> --languages eng+chi_sim
smm --db <独立档案> documents processing-status --check
~~~

Hub创建端把命令前缀换为smm-hub hub --state-dir <实际Hub状态目录> documents。对于新增的DOCX/XLSX/PDF，同一state-dir的Hub服务正在运行时，CLI的refresh/reprocess先保存采集原件，再由服务处理，CLI等待真实结果；服务未运行时，明确执行的命令在当前CLI账户下处理。运行中的服务报告处理故障时，CLI返回诊断，处理故障后再重试。配置持久保存，服务重启使用同一档案配置；状态中的最近探测身份应与实际运行任务的账户/服务身份分别核对。过期revision拒绝；配置变更不自动重做已有资料。OCR程序/数据路径只能在所在端CLI配置，网页/API不能指定处理命令。

### 按项目纳入、检索并核对原件

两端的文档与对话共用项目。外部路径沿用documents add/set后明确refresh；网页可在本端项目选择或拖入.docx/.xlsx/.pdf，也可保留旧文本格式。新建同名上传仍是独立资料；更新已有新格式资料须保持格式相同，跨格式改为新纳入。文件不会改写外部源；网页原件和处理结果保存到创建端。

在对应项目的资料行点击“更新文档”并选择同格式新文件；文档身份、原显示名、项目归属和管理存储位置保留，所选文件名可以不同。收到原件后仍须等待本端处理终态，成功换版后重新检索取得新引用；partial/failed按详情处理。“移除文档”撤回检索和原文资格，不作为文件系统擦除承诺。旧页面版本过期时，先重新查看资料库，不覆盖另一入口的新状态。

~~~text
smm --db <独立档案> project create "产品资料"
smm --db <独立档案> projects
smm --db <独立档案> documents add <所在机器文件或目录绝对路径> --project-id <本机项目ID>
smm --db <独立档案> documents refresh --source-id <add返回的来源ID>
smm --db <独立档案> documents files --source-id <来源ID>
smm --db <独立档案> documents search "文档中的独特词" --scope project --project-id <本机项目ID>
smm --db <独立档案> documents read --reference <本次reference>
smm --db <独立档案> documents read --reference <同一reference> --view original-info
smm --db <独立档案> documents read --reference <同一reference> --original-output <尚不存在的输出文件绝对路径>
~~~

Hub使用自己的项目ID及上述Hub前缀；本机检索Hub自有资料仍只有查询/读取权限。查询不重新打开源文件、不解析、不OCR。默认read是提取文本的命中窗口，Unicode码点范围与LF行号沿用旧行为；这不是DOCX/XLSX/PDF原字节。original-info给原SHA、字节数、来源及可用性，original-output下载准确原字节且拒绝覆盖，与start/end或表格参数互斥。无正文命中的合法空白文档可从files/library的original_reference读回原件。

表格命中包含table_context，全文读取列出tables。使用同一引用和返回的table_id：

~~~text
smm --db <独立档案> documents read --reference <reference> --view table --table-id <table_id> --row-start 1 --row-end 4 --column-start 1 --column-end 3
~~~

CLI/API 行列从1开始，终点不含；示例取前三行、前两列。返回表头上下文、单元格、合并跨度及原位置，不猜字段含义。正文/OCR/表格纯文本显示。Agent使用list_document_sources、search_documents、read_document，只能读取text/table/original-info；不通过MCP返回base64大原件，也不新增管理或OCR工具。原件交对应CLI或认证HTTP下载。

### 处理状态、失败重试与同步责任

网页中，在项目范围检索后点击“读取原文”，可查看内容版本、处理版本、格式、处理状态与原字节 SHA；展开“提取覆盖与当前文字位置”查看支持范围和当前文字对应的部件、工作表单元格或 PDF 页区域。选择命中表格并点击“读取命中默认窗口”，再按需指定行列；网页行列从 1 开始，结束行/列**包含在范围内**，与上述 CLI/API 的右端不含不同。点击单元格可看源位置及适用的隐藏表/行/列属性。窗口与必要表头合计超额时会报错，保留上一次已读取的表格。

点击“查看采集原件信息”核对保存字节，再用“下载采集原件”下载；合法空白文档没有正文命中，直接从对应项目的资料列表下载。旧 TXT/Markdown 若未保存原件，会显示未保存且不提供可用下载入口，仍可读取其已采集文本。Hub 原件下载沿用当前网页认证，请勿把凭据放到 URL。

已接收、正在处理、ready、partial、failed、空内容成功有不同含义。空内容成功只用于完成支持范围检查的真实空白。Word/Excel没有提取到支持文字、同时存在图片等未支持对象时显示failed；有可用文字时仍可检索该文字，并在coverage中列明排除项。partial保留支持范围内已完成的内容，同时列明具体缺页/区域/表格；failed不能解释成已完整搜索且没有内容。OCR文字明确标识识别结果可能有误，首版质量范围为清晰水平简体中文/英文印刷字。PDF优先直接解析已有可用文字，不为完整原生页重复OCR；强承诺表格为单页、水平文字、完整矩形网格且无跨行列合并的原生或清晰扫描表格。

files/library同时展示published_snapshot、latest_attempt、retry_target。首次失败时published为空，V/P均0；网页替换失败保留旧发布，同时显示新失败CID。恢复组件/配置后，从当前retry_target原样取得值，仅在创建端明确重处理：

~~~text
smm --db <独立档案> documents reprocess --document-id <ID> --capture-id <CID> --expected-attempt-id <AID> --expected-version <V> --expected-processing-version <P>
~~~

不从旧搜索结果猜CID或版本。新候选失败时只重试新CID；已失效CID/AID或采集授权拒绝。重试读取保存字节，不依赖重新打开源文件；来源被移除、后续刷新确认缺失等授权失效不能用旧缓存复活。成功才成套发布新原件、文本、表格、覆盖和定位；新版本发布后旧引用拒绝，重新检索取得新引用。不提供历史全文入口。

本机项目文档同步仍默认关闭，沿用007按项目选择。允许后上传准确原件及本机已处理结果，Hub直接建索引，不重解析、不OCR。Hub自有项目的处理在Hub完成。项目创建端始终负责添加、删除、更新和重新处理，关联项目不授予另一端管理权。原件上限20MiB，新增格式通过分块上传；资源超限或缺组件要按错误处理，不能把半成品显示为成功。

文件被合法新候选替代、移除或失去最后采集授权后，旧CID/AID不能再重试；接收新内容时会回收没有其他用途的未发布字节。仍被其他有效来源、其他已登记档案或在途任务使用的字节继续保留；已发布原件和结果也继续保留。无法确认历史归属或任务是否已清理时，保留字节和计费，不以文件年龄猜测删除。同一存储目录内的数据库副本若保留相同档案身份，也按归属有歧义保留；不会自动选择权威副本或修复历史退休记录。

同档案未发布暂存总量为256MiB。未提交的上传自创建满24小时后过期；再次接收新内容时释放其预约及没有活跃上传共用的分块。旧上传身份继续明确报过期，须用新的提交身份重新传输。已提交且仍有资格的失败候选、等待任务和已发布原件不按此期限删除，不能通过淘汰它们为新上传腾出容量。

首版不支持图片文件、.doc/.xls/.docm/.xlsm、宏执行、公式重算或密码文件解密，不调用外部模型。Excel含隐藏/veryHidden区域；公式和文件缓存值分别展示，无缓存标missing，已有缓存新鲜度unknown。DOCX不保证稳定排版页码；图片、图表、SmartArt等不做语义理解。具体支持/限制见[008规格](changes/008-document-format-support/spec.md)，验收范围见[实施计划](changes/008-document-format-support/plan.md)与[脱敏证据](changes/008-document-format-support/evidence/)。普通CI通过不等于各OS/原生服务全部验收完成。


## 多台电脑共用汇总档案

汇总端通过下面的包管理流程部署，也可在自行管理进程时运行 `smm-hub serve-hub`。汇总端使用独立数据库，远程连接使用 HTTPS。连接凭证允许上传和搜索汇总档案，应发给有权访问这些对话的使用者。

在每台电脑上安装新版 Skill。将管理员提供的凭证文件存到该账户的 `~/.local/share/smm-local/hub-token`，或在配置时告诉 Agent 文件路径。然后说「把这台电脑叫出差笔记本，汇总地址是 https://smm.example.net:8770」。汇总电脑若也要上传自己的本机对话，同样配置一次。

包含 005 的版本连不上汇总电脑时，Skill 会说明实际覆盖范围：按 A 项目查询只查本机 A；全项目查询才查本机全部。网络恢复后，后台会补传未确认的记录，搜索重新覆盖汇总档案。引用会注明来源电脑、Agent、原始会话 ID 和消息位置。

### 通过包管理器部署汇总端

管理员通过 uv 从 PyPI 安装独立的 `smm-hub` 包。

```sh
uv tool install smm-hub==0.8.0
smm-hub hub setup
```

向导询问客户端可访问的 HTTPS 地址、证书和私钥，例如 `https://hub.example.net:8770`。在 Linux 用户服务下使用 1024 以上的监听端口。它会复制 TLS 文件、生成连接凭证、准备数据库、注册系统服务并检查 HTTPS。私有 CA 可通过 `--ca-file` 提供，并应配置到客户端 Python 的信任链。指定全部参数可无交互部署。Windows 需要以管理员身份运行终端，并将 uv 工具环境和基础 Python 安装在 LocalService 可读取和执行的目录（例如管理员管理的 ProgramData 下），macOS 在注册系统级 launchd 服务时会请求 sudo，Linux 使用可在启动时运行的 systemd 用户服务。

```sh
smm-hub hub status
smm-hub hub disable
smm-hub hub enable
smm-hub hub upgrade
```

升级命令调用 uv 并保留地址、凭证和数据库，升级前保存 SQLite 备份。保留包索引中的旧版本，以便升级失败时恢复。启用中的服务在升级后会重新启动并检查 HTTPS。使用自定义 uv 安装环境时，从同一个账户和环境运行升级。使用 `--version` 可显式切换包索引中的发行版本。Windows 向导为监听端口配置仅限本地子网的入站防火墙规则。

已通过旧版 `smm-local` 部署汇总端时，先记下原来的数据目录和启停状态，安装 `smm-hub`，然后用旧命令停用旧服务。在原数据目录运行 `smm-hub hub --state-dir <原数据目录> enable` 接管原服务。原服务需要保持停用时，直接保留停用状态，日后再用新命令启用。两套命令使用同一份汇总端状态文件和数据库。

### 从 VibeInsight 同步对话

先用上一节的 `smm-hub hub setup` 配置汇总服务。在运行汇总服务的电脑上安装 PostgreSQL 客户端 `psql`，让运行汇总服务的系统账户可执行它。用 VibeInsight 数据库的只读账户配置连接。管理命令会验证读取权限，并提示输入密码。若服务环境找不到客户端，可用 `--psql` 指定绝对路径。

向 VibeInsight 数据库维护者取得 PostgreSQL 主机、端口、数据库名及只读账户，确认该账户可以读取的项目均获准归档到本 Hub。当前适配器读取 `fact_events` 的 `id`、`created_at`、`user_id`、`platform_code`、`session_id`、`trace_id`、`event_type`、`event_timestamp`、`message`、`repo_hostname`、`repo_port`、`repo_path` 字段。数据库维护者需确认部署使用这套事件结构，并授予所需读取权限。连接密码在命令提示中输入。

```sh
smm-hub hub vibeinsight configure --host db.example.net --port 5432 --database vibeinsight --user reader
smm-hub hub vibeinsight status
```

如果使用自定义状态目录，在 `hub` 后加 `--state-dir <状态目录>`，并与服务实际使用的目录保持一致。同步周期默认 300 秒，`--interval` 为不小于 1 的整数秒；它表示轮次调度间隔，不承诺整轮导入在该时间内完成。非法值或连接验证失败不会替换有效配置。

配置成功后，汇总服务自动拉取连接可读的全部项目，随后同步新会话及旧会话追加的轮次。服务重启会读取已保存的凭据和进度继续。状态命令显示最近成功时间和失败原因。每个项目从已提交位置向前回查 24 小时并去重；窗口外的迟到事件不保证发现。停服超过一天仍从持久位置继续，新发现项目会补齐更早的历史。源端原地改写历史消息而未产生新事件时，汇总档案保留已导入的原内容。

仅更换同一数据库目标的账号或密码会保留进度。数据库主机、端口或库名的配置组合变化时按不同来源导入，原归档保留；连接目标的别名不会自动合并。这与下文项目的仓库身份是两套标识。

终端配置成功后，还应在实际服务中检查 `vibeinsight status` 的最近成功时间，并通过检索和读取原文确认结果。macOS 的 launchd、Linux 的 systemd 用户服务以及 Windows 的 LocalService 可能有不同的 PATH 和文件访问权限。Windows 上 Python、psql 及其动态库需对 LocalService 可读可执行，专用凭据文件则限制为服务账户和管理员可读。出现依赖、权限或连接错误时，既有归档仍可检索；修复后服务自动重试。

### 自行管理 Hub 进程

自行管理进程时无需执行 `hub setup` 注册系统服务。准备独立状态目录、至少 32 字符的 ASCII Token 文件，以及客户端可访问的 HTTPS 地址、证书和私钥；Token 文件的原值由获授权客户端使用。按上一节取得数据库连接信息，然后在交互终端配置来源，密码由提示输入：

```sh
smm-hub hub --state-dir /path/to/hub-state vibeinsight configure --host db.example.net --database vibeinsight --user reader --psql /path/to/psql
smm-hub serve-hub --state-dir /path/to/hub-state --host 0.0.0.0 --port 8770 --token-file /path/to/hub-token --tls-cert /path/to/cert.pem --tls-key /path/to/key.pem
```

把示例路径换成运行账户可访问的本机路径；Windows 可使用带引号的绝对路径。`serve-hub --state-dir` 读取同目录的来源配置/凭据，并使用其中的 `smm-hub.sqlite3`。启动后自动同步，停止后用相同命令和目录重新启动，无需重输数据库密码。查看状态或管理项目时，仍使用 `hub --state-dir <同目录> ...`。

若同时提供顶层 `--db`，它必须指向该目录中的同一档案，否则启动被拒绝。使用不同服务管理方式时先停旧进程，避免两个进程并用同一档案和端口。旧的无 `--state-dir` 启动方式保留独立归档/检索行为；要读取保存的 VibeInsight 配置，需显式指定目录。

### 管理汇总端的项目关联

本机客户端至少完成一次与汇总端的项目登记后（005 不要求上传正文），运行 `smm-hub hub project list` 查看项目 ID、来源和设备名称。用以下命令管理关系，示例中的 `1` 和 `2` 换成汇总端给出的项目 ID。

```sh
smm-hub hub project links
smm-hub hub project link 1 2
smm-hub hub project unlink 1 2
```

在 Agent 中要求按当前项目搜索时，CLI 和 MCP 会查询汇总端保存的当前项目及直接关联项目。关系双向生效。命中 VibeInsight 对话时，可以用同一个读取入口取得原文和源事件位置。需扩大范围时，明确要求搜索所有项目。包含 005 的版本在汇总端断开时，项目查询只回退到本机所请求项目，并返回原因；全项目查询回退到本机全部。

### 项目改名与仓库身份变化

设备项目修改显示名后，Hub 沿用原项目身份及关联。VibeInsight 项目以仓库主机、端口和路径的组合标识身份，该标识变化时会发现一个新项目。旧项目的归档及关联继续保留，已同步的新项目对话可通过全局检索找到。

仓库身份变化后，维护者用 `smm-hub hub project list` 找到新仓库项目和相关设备项目，再用 `smm-hub hub project link <设备项目ID> <新仓库项目ID>` 建立关系，并按当前项目检索确认新对话已纳入。需要移除旧项目的关联时，用 `project unlink` 解除该关系，旧对话仍可全局检索。


<a id="项目上传与联合检索005尚未发布"></a>

## 项目上传与联合检索

本节需要 Local 和 Hub 均为0.8.0；0.4.0不支持上传规则和新引用。先升级Hub，再升级本机端并更新整个搜索Skill；只更新Skill不会替换正在运行的组件。按上方升级说明操作，或在独立环境从PyPI安装两个0.8.0包试用。macOS/Linux环境Python在bin/python，Windows在Scripts/python.exe；CLI同目录为smm/smm.exe或smm-hub/smm-hub.exe。对独立档案，`--db <档案绝对路径>` 放在子命令之前。

### 先取得项目，再选择上传范围

`configure-hub <地址> <本机名称> --token-file <文件路径>` 保存目标。新目标先只查询，自动登记设备与项目名称/类型/稳定键，不上传未允许会话的 ID、标题、路径、摘要或正文。查看 Web：`smm maintenance open`，进入「配置」的上传范围；命令行可运行：

```sh
smm projects
smm upload status
smm upload set --mode all
smm upload set --mode only --project-id 1 --project-id 2
smm upload set --mode except --project-id 2
smm upload set --mode none
```

这些是四个可替代的设置例子，请选择所需的一条。数字用 `smm projects` 返回的本机 ID 替换，可重复 `--project-id`；`only` 空名单不上传，`except` 空名单允许全部；`all/none` 不接受名单。每次保存完整替换规则。名称修改不改变稳定身份或名单。Hub 管理员运行 `smm-hub hub project list` 得到另一套 Hub ID，用于 Hub 关联命令。

`upload status` 显示当前地址/Hub 身份、设备、规则、本机序号、Hub 确认版本、已确认/未确认及在途消息。`needs_selection` 表示尚未选择；`pending` 表示本机已保存、Hub 尚未确认；`confirmed` 表示双方已确认；`conflict` 表示恢复或规则有差异，正文停止，需对账。传输进度由 `transfer_state` 单独显示暂停、待规则/对账、失败、在途待核实、正在补齐或已补齐；`allowed_pending_messages` 只统计当前允许范围内待确认的正文、项目归属或来源顺序，`transfer_problem` 保留最近同步失败，健康同步后清除。`last_transfer_attempt/last_transfer_success` 是最近传输轮次时间，不等同于规则确认时间。停止在本机立即阻止新派发，已派发的在途请求需等 Hub 确认，不能当成已撤回。Hub 已确认限制后拒绝旧版本或无版本正文。

停止不会删除 Hub 旧副本；其他电脑的副本与 VibeInsight 同步不受影响。重新允许后按消息身份和内容版本核对回执，补齐旧历史、停传新会话和追加轮次，重复同步不增加副本。全局暂停仍可保存/确认规则和最小项目资料，不会自动恢复正文导入或上传。来源插件仍只归档本机，上传规则当前覆盖 Codex/Claude Code。

### 明确全局会话与归属

缺失工作目录的会话保持待定，不能自动当成全局项目。Web「项目」可建立唯一全局项目、查看归属预览并确认；CLI：

```sh
smm project ensure-global
smm search "该会话的关键词" --local
smm project assign-conversation <本机会话ID> --project-id <目标本机项目ID>
smm project assign-conversation <同一会话ID> --project-id <同一项目ID> --confirm <刚返回的confirmation>
```

会话 ID 来自仅本机搜索；目标 ID 来自 `projects` 或 `ensure-global`。先检查预览中实际会话和新增允许范围再提交；规则或归属变化后需重新预览。全局项目与普通项目不能合并，按 A 检索不会自动包含全局项目。人工归属在源文件重放后保留。Web 路径映射、项目合并若扩大上传范围，同样须确认绑定的预览；Hub 已有副本不会随本机改归属而撤回。已上传会话从 A 改归属到 B 后，只有 B 获准上传，后续同步才为 Hub 已保存的同版本消息增加 B 归属；A 归属和旧引用保留，正文不重复保存。B 禁止上传时不发送这段会话的新归属或指纹。归属确认丢失会保持待确认并重试。

### 搜索与读取

```sh
smm search "关键词" --scope project --project-id <本机项目ID> --limit 5
smm search "关键词" --local --scope project --project-id <本机项目ID>
smm read --reference <某条结果的reference>
```

MCP 使用 `search_conversations`、`read_conversation(reference=...)`；Web 在「检索测试」选择默认联合或仅本机，沿具体结果的原文按钮读取。三者共用同一逻辑。配置 Hub 后，默认两端各按同一个 N 正常返回候选（1–50），在本机按完整命中消息重新计算 BM25，先归并可证明同源同版本的副本，再排序，最终最多 N 条。不同版本/轮次保留。不为排序发送本机候选正文；预览长度不影响得分或完整原文。

在线按 A 项目查 Hub 的直接一层 A/B/V，同时查询本机属于该共同集合的内容，包括未上传内容；本机自己的 A/D 关联只在显式仅本机时使用。Hub 范围解析失败只查本机 A；已有合法快照后 Hub 查询失败可保留该快照内的本机结果，说明缺失端点。全项目失败回退本机全部；本机失败而 Hub 可用则返回 Hub 并说明本机缺失；双方都失败报错。零命中不表示连接失败。

顶层 `archive_scope=combined` 不决定单条档案。每条引用绑定实际档案、消息及版本，只读检索时允许的消息集合；可用 `--start/--end` 进一步缩小，不能扩大到范围外内容。多来源组合引用可整体读取，指定区间时先选择其 `origin_references` 中一个来源。远端不可用不会读本机同号 ID。旧 `read ID`、`--hub-id`、`--hub-message-id` 继续可用；不要把联合结果的本机 ID 与顶层 Hub ID 拼接。原文改变或引用损坏时重新检索。

### 升级兼容与恢复备份

有可验证同 Hub 已上传状态的旧设备升级时保留全部允许；新接入或实际 Hub 身份变化需重新选择。只换地址/凭据且仍是同一个 Hub，不重置规则。新 Local 连接旧 Hub 可查询可核验的全项目候选，但不上传正文；按项目只回退本机所请求项目，明确提示能力不足。旧 Local 对尚未迁移设备仍可写；该设备一旦采用新策略，旧写被拒绝，旧读仍可用。

恢复前先运行该 Hub 原服务配置下的 `smm-hub hub status`（自定义状态目录时沿用原 `--state-dir`），从输出 `database` 的父目录确认实际 Hub 状态目录，并核对与待恢复服务相同。再用实际档案/状态目录输出清单并写入恢复保护：

```sh
smm --db <本机档案> upload prepare-restore
smm-hub hub --state-dir <实际Hub状态目录> prepare-restore
```

随后停止相应服务及采集、上传、同步任务，恢复一致性备份集。`do_not_restore`列出的当前保护记录不得用旧备份覆盖；其中任务临时目录和运行锁也不从备份恢复。文档持久目录包括已有`.documents`和`.document-snapshots`，不能只恢复数据库或只复制管理原件。数据库包括引用签名材料，配套 Hub 配置/凭据按输出的 `restore_files`/保留清单处理。自管 `serve-hub` 使用同一个实际状态目录。不能把运行中的 SQLite 主文件单独复制当成一致性备份；应停服务或使用 SQLite backup。

重启后先查看差异，查看本身不改变规则：

```sh
smm upload reconcile
smm upload reconcile --use hub
smm upload reconcile --use local --expected-hub-revision <刚查看的hub.revision> --expected-local-generation <刚查看的local.generation>
```

`--use local` 明确重新提交刚显示的本机规则，必须同时带刚查看差异输出中的 `hub.revision` 与 `local.generation`；少一个、任一已过期或调用期间本机规则又有修改，都拒绝且不覆盖当前规则，需重新查看。不能自动改用另一入口后来保存的本机规则。`--use hub` 明确采用调用时 Hub 当前规则，仍保护调用期间的本机新保存；也可提供 `--expected-local-generation` 绑定刚查看的本机代次。Web 两种对账按钮均绑定页面所显示的两端版本，过期需重新查看。恢复期间正文关闭；Hub 回到旧库会更换控制代次，原回执失效，明确对账后只补当前允许的缺失消息。手工连保护标记一起回滚不属于受支持恢复方式。


<a id="飞书聊天检索009-开发中"></a>

## 飞书聊天检索（009）

本节从0.6.0正式版可用，0.5.0正式包不含飞书功能。已有安装先按上方步骤升级并重启同一服务；首次试用也可选用独立环境与档案。macOS/Linux独立安装示例：

```sh
uv venv .feishu-preview
uv pip install --python .feishu-preview/bin/python smm-local==0.8.0
.feishu-preview/bin/smm feishu --help
```

Windows对应入口为`.feishu-preview\Scripts\python.exe`和`smm.exe`。以下`smm`均指所选安装环境的入口，`<档案>`是同一个SQLite档案的绝对路径；已有用户使用当前服务的实际档案，独立试用则选择新路径。运行`feishu --help`核对实际组件已支持飞书，而非只更新了Skill文件。原始验收及范围说明见[009验收说明](changes/009-feishu-history-search/evidence/README.md)。

### 在终端接入，网页选择会话

已装其他版本时，不覆盖全局CLI，可独立安装已验证版本（需要Node.js/npm和安装时网络）：

```text
npm install --prefix <独立CLI目录> @larksuite/cli@1.0.58
```

原生可执行文件在该目录的`node_modules/@larksuite/cli/bin/lark-cli`；Windows为`node_modules\@larksuite\cli\bin\lark-cli.exe`。在终端用此绝对路径加`--version`核对；SMM的`--cli`填写这份原生文件，不填写npm命令或`.cmd`包装入口。应用配置、授权与下面命令均使用这份CLI。安装其他平台版本不等于已验证该系统的真实授权路径。

1. 使用已部署的**官方飞书CLI 1.0.58**及其已授权的用户profile。该版本的安装方式见[官方CLI仓库](https://github.com/larksuite/cli)，运行所安装的原生`lark-cli --version`核对；不要用其他版本替代已验证版本。Windows引用其原生`lark-cli.exe`，不能填写cmd/bat包装脚本。用`lark-cli profile list`取得profile名称，`lark-cli --profile <名称> auth status --json`检查**用户**身份；不以机器人授权代替。需要的只读权限为`im:chat:read`、`im:message:readonly`、`im:message.group_msg:get_as_user`、`im:message.p2p_msg:get_as_user`及`offline_access`。缺权限/授权时按CLI管理员流程处理；不要把令牌或密码粘到SMM网页或Agent聊天。
首次授权或重新授权前，先在终端设置所引用的配置目录：macOS/Linux使用`export LARKSUITE_CLI_CONFIG_DIR="<既有配置目录>"`，Windows PowerShell使用`$env:LARKSUITE_CLI_CONFIG_DIR="<既有配置目录>"`。运行同profile的`auth status --json`，仅在本机保留`appId`、`identities.user.openId`和`identities.user.scope`。把原scope完整保留，与本次实际缺少、已由应用维护者启用的读取权限取并集；新账号确实没有原授权时，原集合才为空。下方占位符必须换成这个完整并集，不能直接用一组消息权限覆盖已有授权：

```text
lark-cli --profile <名称> auth login --scope "<原scope与本次缺少读取权限的完整并集>"
lark-cli --profile <名称> auth status --json
```

授权后再次核对同一appId、openId及全部原scope仍在，未确认之前不要改动SMM接入配置。`im:chat:read`用于列目录，三个消息权限用于读取消息、群和人类单聊，`offline_access`供CLI正常刷新。应用需要由有权限的维护者配置这些只读权限并对当前用户可用；浏览器授权不能突破企业或会话的限制。原CLI尚未配置应用时按上述官方仓库的首次配置流程完成，再从`profile list`取得名称。Windows可把命令入口替换为原生exe绝对路径。

2. 在运行SMM服务的同一系统账户下接入：

```text
smm --db <档案> feishu configure --cli <官方原生CLI绝对路径> --config-dir <既有CLI配置目录绝对路径> --profile <profile名称>
smm --db <档案> feishu status --check
smm --db <档案> maintenance open
```

`--config-dir`省略时使用`LARKSUITE_CLI_CONFIG_DIR`或`~/.lark-cli`；`--profile`省略时固定当前有效应用，而不是以后跟随默认切换。SMM只保存CLI路径、配置目录和身份引用；令牌仍由原CLI保存和刷新，勿复制轮转凭据到另一个目录。服务账户必须能读取原配置并执行该CLI。更换账号须重新configure，旧账号快照保留，同一飞书项目不变。

3. 本机Web主导航进入“飞书”。先检查账号，再点击刷新会话目录，选择要纳入的群/人类单聊；需要更多会话时点目录下一页。相同显示名按会话ID区分，机器人单聊不提供选择。添加只登记选择，点击“更新”才获取消息。也可在终端用`feishu chats [--page-token <上一页page_token>]`取得`chat_id`，再`feishu add --chat-id <chat_id>`。
4. 运行`feishu sync`或网页更新，保存返回的任务ID。终端退出任务仍由同一用户后台服务运行；用`feishu status`或网页观察状态、消息数、线程覆盖和最近完整核对。没有配置时网页会显示接入指引，不影响原有Agent或文档检索。

### 搜索与读原文

从`feishu status`取得自动创建的`project.id`，在Web“检索测试”按该项目搜索，或：

```text
smm --db <档案> search "显著原词" --local --scope project --project-id <飞书项目ID>
smm --db <档案> read --reference <matched_messages中该消息的reference>
smm --db <档案> feishu context --reference <同一单条消息reference> --limit 20
```

默认联合检索也包含本机飞书候选；项目检索依现有项目关联规则限定范围，不会自动包含飞书项目。可以在“项目”页重命名/关联统一项目，但不能把单个来源搬出、清空归属或合并掉该项目。根/父消息单列；上下文每页1–50条，按返回的`previous_page_token/next_page_token`翻页并保持相同reference和limit，不额外访问飞书。普通群/单聊显示主消息序列，话题消息显示该话题已保存的回复。

Agent使用所选运行环境的`smm-mcp --db <档案>`：`list_feishu_sources`查看本地覆盖，再用现有`search_conversations`/`read_conversation(reference=...)`查找和读回；`read_feishu_context(reference=..., page_token=..., limit=20)`展开本地上下文。MCP只提供读取，接入/选会话/更新在终端或Web操作。搜索返回的单条引用直接传回，不手造档案ID。Web原文卡有“展开飞书上下文”。

### 更新、停止和已有历史

- 首次更新为所选会话建立可访问历史基线，可能耗时；之后`feishu sync`默认增量更新，历史完整核对需明确使用`--full`。获取截至本轮显示的上界，上游不是事务快照；保留分页进度，不能把部分成功当完整历史。012候选支持明确开启后台自动增量更新，默认关闭，详见[自动更新与会话策略](#飞书自动增量与持久策略012)。
- `feishu stop <消息任务ID>`或网页停止飞书拉取会持久关闭当前账号自动更新，并在60秒内停止消息获取，服务重启不恢复已停止任务。正常服务中断会恢复获准的在途工作；明确开启自动更新后也会安排后续轮次。日整理、资料或存储任务的停止只影响各自任务。
- `feishu remove <status中的来源ID>`将来源设为排除，退出其专属历史的检索和原文读取、保留归档、不改动飞书。重新从目录添加不会解除排除；须按[会话策略步骤](#飞书自动增量与持久策略012)取得当前PR并明确设为sync或paused。设为paused可查尚存缓存但不拉取，设为sync允许获取；旧引用不会复活，统一项目不变。
- 已捕获的编辑覆盖当前文字版本，旧引用提示重新检索；明确撤回保留旧本地正文并标注快照。无法核验会标明“未核验”，不当作撤回或完整成功。离线仍可读取有效的已存快照。
- 009消息路径仅支持文字和富文本中可识别的文字，其他类型显示覆盖限制；不会从消息搜索隐式下载图片/附件、打开云文档或调用外部模型。010可按下节明确纳入关联云资料；在成功采集前，链接文字命中不代表目标正文已取得。资料过旧、权限不足、授权失败或部分历史缺失，应先看飞书页状态，再决定是否更新或重新授权。

009按2026-12-01确认仅以本机macOS做真实飞书接入验收，不额外要求Windows/Ubuntu实机账号或数据；现有跨平台CI保留，未做的真实授权不宣称已验证。实际覆盖及本机剩余限制见验收说明。独立试用结束后可用同一环境`smm --db <档案> stop-on-demand`，不会注销官方CLI凭据，也不删除飞书服务器内容。


<a id="飞书每日讨论与关联资料010-候选"></a>

## 飞书每日讨论与关联资料（010）

本节包含在0.8.0正式版和新版搜索Skill首次安装器中；已有安装先升级实际组件并重启服务。沿用上节同一个档案、已绑定官方CLI 1.0.58用户账号和统一“飞书”项目。本机基础包即可处理这些飞书云资料，不需要安装Word/Excel/PDF解析器、OCR或外部模型。

### 先整理已有消息，再明确读取关联资料

在Web主导航“飞书”的“每日讨论与关联资料”中，对已选会话点击“整理已有对话”。只整理本机已保存消息；每会话按北京时间零点每天一个逻辑片段，大日可翻页，不把它称为完整话题。后续明确更新消息后，已启用整理的会话会更新受影响日期；普通查询不会新建上游获取轮次；012中服务重启仅恢复已明确开启的自动更新及获准的持久工作。

资料读取默认关闭。查看会话及关联资料范围后，点击“允许关联资料读取”，再点击“更新关联资料”。这是按会话统一选择：包括本会话已有及后续新发现的受支持直接引用，以及文档内明确嵌入的一层表格；不是逐份勾选，也不会遍历整个云盘、知识库或任意外链。多维表格读取该Base可读的全部数据表、字段和记录，不只读取分享视图筛选出的几行。选择范围与飞书实际权限共同限制能取得的内容。

终端等价操作如下，来源ID从同档案的`feishu status`取得：

```sh
smm --db <档案> feishu status
smm --db <档案> feishu organize --source-id <来源ID>
smm --db <档案> feishu materials list --source-id <来源ID>
smm --db <档案> feishu materials set <来源ID> --enabled yes
smm --db <档案> feishu materials refresh --source-id <来源ID>
smm --db <档案> feishu status
```

整理/更新返回的是任务ID，不是成功收据。用状态页或`status`查看独立的每日整理、资料更新任务，并核对逐份资料的ready、failed、unsupported及覆盖缺口；中止沿用`feishu stop <任务ID>`。CLI保存选择前会读取当前控制版本，遇到并发变化会拒绝，不自动重提旧选择；网页提交所展示的版本。

文档/表格可能需要消息读取之外的只读权限。缺权限时消息功能仍可用，先核相同用户/profile的`auth status --json`及接口返回的缺少权限。Docx需文档只读能力，Sheets需表格只读能力，Bitable需Base本体、表、字段和记录的只读能力，知识库解析需Wiki只读能力。只补实际缺少的读取权限；发起授权时保留原scope集合并取并集，完成后核对同一应用/用户。不要仅用一组新最小权限覆盖共享CLI原有授权，也不切换机器人身份或新增写权限来绕过拒绝。凭据始终由原CLI保管。具体scope以官方只读接口的拒绝信息为准：同profile可用`api GET /open-apis/docx/v1/documents/<Docx资源标识> --as user`、`sheets +workbook-info --url <表格链接> --as user --format json`、`api GET /open-apis/bitable/v1/apps/<Base资源标识>/tables --as user`核对；Base字段用`api GET /open-apis/bitable/v1/apps/<Base资源标识>/tables/<表ID>/fields --as user`，记录用`base +record-list --base-token <Base资源标识> --table-id <表ID> --limit 1 --as user --format json`。这些命令均以`lark-cli --profile <名称>`开头；表ID来自Base目录的table_id，资源标识来自对应链接的/docx/或/base/之后。把错误列出的缺失读取scope交应用维护者启用，再与原集合取并集；不依据能力名称猜授权，不用写权限绕过拒绝。知识库链接另需节点读取能力，也可请资料维护者提供解析后的实际文档/表格链接诊断。网页“接入、重新授权与资料权限说明”包含同样的本机操作路径。

### 搜索内容并核对原文

Web“飞书”页的“检索飞书资料”可以共同搜索每日片段、Docx、Sheets与Bitable；项目选择使用统一飞书项目或与它直接关联的根项目。普通“文档”检索也包含已保存的云资料。无结果时先看资料是否已成功取得，而不是据此断言上游没有内容。

```sh
smm --db <档案> feishu search "资料内部的原词" --local
smm --db <档案> feishu read --reference <该次搜索返回的reference>
smm --db <档案> feishu read --reference <同一reference> --page-token <返回的next_page_token>
smm --db <档案> feishu read --reference <资料reference> --associations-page-token <返回的next_associations_page_token>
smm --db <档案> feishu read --reference <资料reference> --view table --table-id <命中位置或表格目录ID>
```

每日片段默认20条消息，续页保持同一reference和limit（1–50）；资料文字默认最多10000字符，可用`--start/--end`读取最多20000字符窗口。表格参数为`--row-start/--row-end/--column-start/--column-end`，从1开始，结束不包含；默认20行×10列。Sheets显示源行列；Bitable的行列是保存时的记录/字段序列，另给稳定record/field ID，不是飞书网格坐标。不能手造引用或将整数ID当成另一档案的目标。

资料的关联消息单独分页，保留同一reference和limit，使用`next_associations_page_token`或`previous_associations_page_token`；每条给出会话、日期、原消息引用及历史关联标识。网页可点击查看引用消息及跨日根/父上下文。日搜索列出全部实际命中的消息锚点；旧日整理快照会注明等待更新、已停止或失败。

Agent可使用只读MCP工具`search_feishu_knowledge`、`read_feishu_knowledge`及`list_feishu_materials`；已有`search_documents/read_document`也可读云资料。接入、读取选择、整理和更新仍由Web/CLI明确操作，MCP查询不会触发上游读取或授权。云资料保存的是可读正文/表格快照，不是可下载的DOCX/XLSX原文件。

### 更新、保留与已知范围

- `materials set <来源ID> --enabled no`停止后续资料读取，已有资格有效的快照仍可查；它与`feishu remove <来源ID>`不同，后者撤回该来源的检索/读取资格，其他仍有效的关联来源不受影响。
- 离线、授权失效或更新失败时，旧有效快照保留，并显示采集时间和失败状态。不能把当前文档说成聊天发送时的历史版本；重新纳入来源也不会恢复已失效的旧引用。
- 支持Docx文字、列表和普通表格；Sheets各工作表的可读值、公式与定位；Bitable各数据表、字段和记录。公式仅保存实际返回信息，不计算或重算。隐藏、权限限制、未知块、未支持字段及无法证明一致版本时如实显示覆盖限制。
- 图片、画板及普通附件正文不处理；Bitable附件字段只列元信息，不下载文件，不沿关系字段递归读取其他Base。旧版飞书文档等不支持项仍在资料状态中显示。
- 本次按天整理和文本检索均在本机完成，不向外部处理服务发送内容，也不向Hub上传飞书正文、来源或派生资料。查询只读本机快照；Hub只参与已有项目范围协商。

0.8.0保留010已通过的本机真实流程、三平台受控安装和Hub边界证据；新增011及发行包的验证见[011验收报告](changes/011-feishu-storage-optimization/evidence/REPORT.md)和本版发行说明。详见[010验收报告](changes/010-feishu-context-understanding/evidence/acceptance.md)及[本版发行说明](reports/release-0.8.0/README.md)。真实飞书授权与内容在macOS验证，Windows/Ubuntu由受控CLI与实际安装路径覆盖，不声称私人真实授权也已验证。

<a id="飞书存储管理011候选"></a>
<a id="飞书存储管理"></a>

## 飞书存储管理（011，0.7.0）

此功能包含在0.7.0正式版和新版搜索Skill首次安装器中；已有安装先升级并重启实际本机组件，再运行 `smm feishu storage --help` 确认。0.6.0不包含本节功能。以下 `<档案>` 必须始终是同一档案的绝对路径。更新Skill不能使旧服务支持这些命令。

新获取的消息按结构化身份分为用户、应用／机器人、系统消息、未知。用户、系统、未知保留已取得的完整文字；机器人保留前300个Unicode字符。同一个账号、会话、主聊天或明确独立话题、北京时间自然日内，连续至少5条机器人消息仅保留第一条与最后一条正文，中间保留身份、顺序及“已省略”标记。其他类别会打断连续段，不根据名字、语气或消息长短猜作者。原卡片可读文字与覆盖缺口分别显示；未处理节点不代表已取得全文。合法引用的飞书文档、普通表格和多维表格仍按010的独立权限和选择处理，不因消息正文省略而删掉资料。

**旧内容默认完整保留。**普通升级、重新同步和无损优化不会自动缩减已有机器人。想释放空间时先看状态，再看预览：

```sh
smm --db <档案> feishu storage status
smm --db <档案> feishu storage preview
```

默认预览为“仅无损优化”，只改变正文/快照的去重和压缩编码，原有有效引用、消息身份和可读文字保持。希望同时缩减历史机器人时，须另外明确运行：

```sh
smm --db <档案> feishu storage preview --apply-retention
```

先阅读影响数量、预计节省范围、当前实际占用、所需余量与警告，再从**该次预览**复制完整 `preview_token`：

```sh
smm --db <档案> feishu storage optimize --preview-token <完整preview_token>
smm --db <档案> feishu storage task <返回的任务ID>
smm --db <档案> feishu stop <返回的任务ID>
```

预览10分钟有效，绑定档案、输入、规则与模式；过期、其他档案或数据/来源/配置已改变时需重新预览。不能用另一次预览的模式替换刚看到的内容。已接受的token重复提交只返回原任务；终端退出不等于完成，后台任务仍由本机普通用户服务执行。MCP仅增加只读 `get_feishu_storage_status()`，没有整理或删除工具。网页“飞书→存储”提供相同状态、默认无损/明确缩减、预览、执行、任务与停止操作。

**缩减不保留永久完整副本。**被截去的机器人尾部和省略的中间正文将不再可从本机读取；相关旧完整引用会提示内容按保留规则调整，请重新检索。用户等未改变的引用继续可用。迟到消息改变分组时，只有明确更新才尝试补取需要恢复的正文，失败如实显示缺口；搜索和离线整理不会自行读取飞书。新格式不支持回退到0.6.0读写，维护前请关闭其他版本服务、CLI及MCP；用户自有外部备份由自己管理。

任务先在同卷独立副本中转换、校验和回收，再短时切换。可用空间要求 `3×L+256MiB`，其中L取已提交SQLite页字节与DB/WAL/SHM实际字节两者较大值；执行中继续检查，空间不足不会先删唯一原件。`archive_busy`表示本档案正在维护，请稍后重试，不表示没有资料；存储任务状态仍可查询。停止在可中止阶段撤销候选，短切换阶段先完成可判定状态；原件/候选均按持久提交记录恢复，不凭修改时间猜测。

`cleanup_pending`表示新档案已校验但仍有受管原件/候选待清理，或失败任务有残留；这些字节仍占空间，不能称已释放。先按任务卡中的失败/待清理原因恢复该目录的可写、可删除条件。网页在原任务卡点击“重试清理”，刷新页面或服务重启后也能按同一任务继续，无需找回预览token；CLI可重复提交**同一已接受token**，再从原任务ID查结果。两种方式都只清理已授权任务，不新建整理、不再次缩减；未提交的失败任务清理后仍显示失败，原件保持。不要手动挑选DB、WAL或候选文件覆盖，也不要删除阶段记录。只有可用性校验与受管清理都完成才显示 `succeeded`，按维护前后实际受管总字节报告净变化；分表归因和预计压缩收益为估算，共享页、空闲页另列，不能把整个混合档案都算成飞书占用。


## 飞书自动增量与持久策略（012）

本节包含在0.8.0正式版及同版搜索Skill首次安装器中；已有安装先按[升级步骤](#升级本机端)更新实际组件与整个Skill，升级不会自动开启飞书获取。先运行 `smm feishu auto --help` 确认实际服务版本。沿用上文官方原生CLI 1.0.58及既有配置目录/profile，不建立机器人身份，不复制凭据。Web仍在本机“飞书”导航。以下命令统一使用 `smm --db <档案>`；使用默认档案时可省略该部分。

### 接入与授权

先看 `smm --db <档案> feishu auth status`（只读缓存）。首次接入可运行 `smm --db <档案> feishu auth authorize --cli <官方原生CLI绝对路径> --config-dir <原配置目录绝对路径> --profile <原profile>`，在终端返回的官方页面自行授权。随后按上文configure引用该配置。已有绑定时从auth status取得`binding_revision_token`（BR），执行 `smm --db <档案> feishu auth authorize --expected-binding-revision <BR>`；不能同时覆盖路径/profile。补权保留原scope并集，原授权范围未知时先在原CLI检查，不覆盖已有授权。

`auth status --check`才在线核验身份/授权；默认status、搜索和读取均不刷新云端。缺应用权限需维护者先启用相应读取权限，不能靠反复授权解决。`auth disconnect --expected-binding-revision <BR>`只停止并解除SMM接入，保留缓存/策略，不退出共享CLI。授权修复或重新接入后仍需明确继续，不自动重启消息获取。Web提供授权状态、步骤及断开，不接收令牌、不执行任意程序。

如需在飞书端撤销应用授权，请按[飞书官方账号安全中心指引](https://www.feishu.cn/hc/zh-CN/articles/381170146224-快速了解账号安全中心)进入“应用授权管理”。撤销会影响复用同一应用授权的CLI及其他工具；只停止SMM时使用断开功能。

### 启动、停止与一次更新

```sh
smm --db <档案> feishu auto status
smm --db <档案> feishu auto start --expected-revision <AR> --interval-seconds 300 --thread-check-seconds 86400 --min-free-mib 3072
smm --db <档案> feishu auto stop
smm --db <档案> feishu sync
smm --db <档案> feishu sync --source-id <SOURCE_ID> --retry-failed
smm --db <档案> feishu sync --source-id <SOURCE_ID> --full
```

AR是刚查看的auto status.revision_token，原样传递；过期、其他档案或账号标记会被拒绝，重新查看并核对后再操作，不能自动重提。开启后依赖本机服务运行，关网页/终端不停止；登录启动按既有本机服务安装说明配置。`auto stop`持久关闭并取消当前账号的消息任务，最多60秒收尾；`feishu stop <消息TASK_ID>`影响相同账号全部消息获取。停止资料、日片段、存储任务只影响该类型。普通Agent导入暂停与飞书开关独立。

主消息间隔60–86400秒，旧话题目标300–86400秒，最低可用空间至少3072MiB且小于档案卷总容量。省略参数保留已有值。空间不足停止新增获取及派生写入，释放后须明确继续；不会自动删档案或运行存储整理。一次sync不改变自动开关，默认增量；full与retry-failed互斥，全量可能较慢。启动返回任务ID/排队状态不是完成；全部来源禁止时返回no_work。新目录会话不会自动纳入。

主列表默认回看已完成边界前600秒；已知旧话题独立倒序读取新尾部。主消息覆盖、话题巡检、历史完整核对和本地每日整理分别显示，未知总量不显示虚假完成百分比。回看之外的历史消息原地改写不能保证被增量发现，需要明确full。旧话题24小时是调度目标，实际滞后会显示。

### 会话禁止同步与私有迁移

```sh
smm --db <档案> feishu policy list
smm --db <档案> feishu policy list --state paused
smm --db <档案> feishu policy set <SOURCE_ID> --state paused --expected-revision <PR>
smm --db <档案> feishu policy set <SOURCE_ID> --state excluded --expected-revision <PR>
smm --db <档案> feishu policy set <SOURCE_ID> --state sync --expected-revision <PR>
```

SOURCE_ID与每来源PR来自policy list；CHAT_ID来自明确刷新后的chats，不能混用。暂停保留消息/日片段/资料查询，阻止后续正文和关联资料获取；排除撤回专属检索与原文资格而保留磁盘副本。恢复排除来源会给尚存缓存新资格，旧引用不会复活；恢复到paused不拉取。add不会偷偷恢复已有排除选择。共享资料若还有其他有效来源可继续读，不代表禁用来源仍在获取。

旧库完整工作按固定读取上界迁移，不用任务完成时间冒充覆盖；旧停止含义不明时保守暂停并标记待确认。对旧私有清单或备份导入，先预览，再确认：

旧排除清单、旧暂停清单都必须是UTF-8 JSON数组，不能只填写聊天名称或普通文本名单。每条记录必填`source_id`和`chat_id`，从同一账号的`feishu policy list`取得对应字段；可选字段仅为`name`、`reason`、`at`。例如下面是格式示例，提交前替换为该来源的真实ID；两份文件均需提供，没有对应规则的文件填写`[]`：

```json
[{"source_id":"<policy list中的source_id>","chat_id":"<同一条记录的chat_id>"}]
```

已有规范策略备份直接使用`--file`，不转换成旧格式。无旧清单时可逐项`policy set`，不要根据名称猜测或混用其他账号ID。

```sh
smm --db <档案> feishu policy export --output <私有策略文件>
smm --db <档案> feishu policy import --file <私有策略文件>
smm --db <档案> feishu policy import --excluded-file <旧排除清单> --paused-file <旧暂停清单>
smm --db <档案> feishu policy import --preview-token <PREVIEW_TOKEN>
```

导出仅当前账户可读、拒绝覆盖已有文件，含账号/会话标识，应私存。导入只更改许可，不拉取、不删历史；账号/身份/策略或原文件变化整批拒绝。规范文件与两份旧清单不能混用；Web支持明确选择文件、预览与确认，不接受服务器任意路径。

### 排查错误及只读状态

```sh
smm --db <档案> feishu errors list --unresolved
smm --db <档案> feishu errors list --source-id <SOURCE_ID> --task-id <TASK_ID> --limit 20
smm --db <档案> feishu errors show <ERROR_ID>
smm --db <档案> feishu errors export --output <新的诊断文件>
```

TASK_ID来自启动响应/status；ERROR_ID来自errors list。错误包含安全代码、来源/任务关联、阶段、退出/信号及可取得的平台数值码；未知输出只保存长度和摘要，不保存原始CLI正文或令牌。网络/限流先请求内退避，再有界来源恢复；重启不重置次数。检查auto status和错误详情的阻塞/下次计划，修复后明确retry-failed或继续。诊断按50MiB、7天、1000条先到者轮转；诊断导出只带允许字段和临时来源别名，不是私有策略备份。

MCP新增只读 `get_feishu_sync_status`，可选SOURCE_ID；原有list/search/read继续只用本机缓存，不代替用户开启自动更新。Web支持同样的自动参数、会话选择、错误筛选/详情/脱敏导出及私有迁移。所有飞书正文、日片段与关联资料只在本机，不上传Hub或外部模型。
