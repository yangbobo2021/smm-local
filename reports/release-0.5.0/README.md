# SMM 0.5.0 发行记录

日期：2026-11-30。功能基线为已合并 PR #43 的 `ea6205fe93b02b2d2ab8eb1f2abad06dad8902e8`；上一正式版为0.4.0。本次发行只调整版本/包元数据、搜索Skill安装pin、当前使用说明和发行设施；不改对话、文档处理、同步、检索或服务的业务实现。

## 本次新增的公开能力

- **按项目控制对话上传**：全部、仅选中、排除选中、全部停止；全局会话按同级项目管理。默认联合检索本机和Hub，两端候选去重后在本机重新排序；未上传内容不为排序而外发。
- **本机与Hub文档项目**：创建项目、网页上传文件，或明确纳入所在机器上的文件/目录。项目只在创建端管理；本机项目选择是否同步，Hub副本只读。文档项目与对话项目可直接关联。
- **Word、Excel、PDF**：.docx、.xlsx、PDF文字/表格，扫描PDF由创建端本地Tesseract OCR；Hub直接接收原件和处理结果建索引。图片、.doc/.xls、宏执行、公式重算、密码解密和外部模型不在首版范围。
- 修复PR #43最终审查中发现的恢复后原件身份、重叠合并主格、Word hMerge、JBIG2扫描PDF和本机重试帮助问题。

## 安装与升级

下载本版 `smm-search-0.5.0.zip` 后安装整个Skill目录，首次使用会安装 `smm-local==0.5.0`。已有用户按[本机升级](../../TRIAL_GUIDE.md#升级本机端)更新运行环境并新开Agent会话；更新Skill文件不等于已升级正在运行的组件。Hub先执行 `smm-hub hub upgrade --version 0.5.0`，再升级本机端。

创建端需要解析Word/Excel/PDF时，在实际运行环境安装 `smm-local[documents]==0.5.0` 或 `smm-hub[documents]==0.5.0`；只有扫描PDF需要另外部署和配置本地Tesseract及中英文语言数据。只接收处理结果的Hub安装基础包即可。配置与项目操作见[完整指南](../../TRIAL_GUIDE.md#wordexcelpdf008开发中尚未发布)。来源适配Skill附件为 `smm-source-adapter-0.5.0.zip`，协议保持兼容。

## 发行范围与验收边界

[PR #43累计审查](https://github.com/yangbobo2021/smm-local/pull/43#issuecomment-7275644667)已关闭最后五项问题，未发现具体剩余产品阻断或必补规格格。[记录与索引](../../changes/008-document-format-support/acceptance-incremental-20261130.md)保留四修复三平台各103项、新PDF三平台各44项及各自的真实版本和原件，普通全量CI run46385313491三平台成功。此发行沿用其适用业务事实，不把版本号变化写成重新完成全部系统服务、最低Python或跨机矩阵。

旧007的[独立交付判定](../../changes/007-hub-document-search/evidence/recovery-20261124/README.md)仍为blocked：部分正式证据/轨迹链、两服务补证、真实跨OS不同机器HTTPS验收未全部闭环。这些限制不能由008或本次发行清零；没有将其写成已证明的产品故障，也没有声称所有部署组合均已验证。008原生R008仍保留pending_delivery_review/历史Git资格状态，累计技术审查结论另行保留。普通CI跳过不是业务通过；旧Mac两项RSS因内存前置不足未执行，新JBIG2批次不冒称新MIN3.11/E/H/X或官方字典样本OCR。

## 本次发行验证与实施顺序

1. 将两个包、运行版本及Skill pin统一为0.5.0；更新README、指南和PyPI简介，保留旧文档fragment兼容入口。依赖约束不变。
2. 按项目要求运行 `python3 scripts/build_packages.py`，构建两个Skill ZIP。逐成员核两wheel和Skill字节、版本、可选documents依赖和RECORD；独立环境执行真实CLI导入/对话检索原文、两端创建项目和文本采集/项目检索/读回，以及stdio MCP检索/完整原文。
3. 修复实际发行阻断：当前wheel超过旧90000字节job-output传递上限，改用GitHub Actions官方产物传递，保持构建无OIDC、两个独立发布身份/环境。先用现有发布工作流的 `index=verify` 实测上传/下载与三平台独立安装；verify不请求发布身份、不上传包索引。
4. 干净上下文按PR Review Prompt审查发行diff、用户入口和实际证据；合并发行准备后，在固定tag执行 `index=pypi, package=both` 可信发布。沿用0.4.0的正式PyPI路径，本轮不新增TestPyPI发行。
5. 读回PyPI两个0.5.0版本并实际下载核注册表SHA及包内源码；发布GitHub正式版及两个Skill ZIP/各SHA侧车，未登录下载核字节与最新版本指向。仅发布，不升级本机日常SMM。

发行专用三平台CI只覆盖本次包传递、独立安装/启动、CLI/stdio实际对话原文和两端文本项目文档路径；不替代上面保留的格式/OCR、资源、服务身份或完整平台验收。可复跑脚本为 [包/Skill逐字检查](../../scripts/inspect_release_artifacts.py) 和 [独立安装烟测](../../scripts/verify_release_packages.py)。它们读取本checkout版本，不硬编码未来版本号。

本机预检已通过：Python3.14.2，2项上传接口/旧版提示回归通过；两wheel分别独立安装，21条CLI/元数据命令（包含显式隔离UTF8中文往返控制）及真实stdio MCP、Local/Hub项目文本检索与逐字读取成功。[包内完整成员及摘要](build-artifacts.json)、[安装烟测](smoke-result.json)、[业务源码复用依据](source-qualification.json)已保留。修订后三平台发布专用CI通过，最终独立意见在发行PR封存。发行后注册表/公开附件验证写入GitHub Release，不回写历史测试事实。

首轮发布专用CI [46408297635](https://github.com/yangbobo2021/smm-local/actions/runs/46408297635) 中构建、macOS、Linux成功，Windows包检查成功后，隔离Python的中文帮助输出因cp1252失败，后续Windows业务未到达。原失败日志/其他平台结果保留；检查入口改为显式 `-I -X utf8`、UTF8解码和文件编码，MCP子进程同样固定UTF8，并加实际中文往返控制。不改产品或预期，不声称验证Windows默认cp1252管道；原当时状态保留，修订后的最终结果见下节。

## 三平台发行验证结果

[run46408993168](https://github.com/yangbobo2021/smm-local/actions/runs/46408993168) 实际代码499326a：构建、macOS15、Ubuntu24.04、Windows Server2022全部成功；publish显式跳过，未使用发布身份。三平台各21条命令、真实stdio MCP及两端文本项目检索/原文成功，均执行了显式隔离UTF8中文往返控制。两个官方wheel与各平台检查结果的SHA一致；五份原ZIP外SHA/CRC及成员已核。[公开CI索引](ci-validation.json)保留真实版本、ID、SHA、检查项与范围；完整原件在本任务发行证据目录，不把仅job成功当完整业务证明。

此后的补交只更新发行记录；产品、Skill、检查脚本、workflow及锁定依赖与上述实测版本逐字一致，不因记录提交重跑业务。实际合并/标签及注册表和附件验证以GitHub Release最终记录为准。
