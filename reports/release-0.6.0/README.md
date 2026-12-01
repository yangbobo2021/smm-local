# SMM 0.6.0 发行记录

日期：2026-12-01。上一正式版为0.5.0。本版功能基线为已合并PR #54的 `1903a46d3218c5007419c8aa6c06f08b824f337e`，纳入PR #50的009和PR #54的010。发行准备仅修改版本、包简介、搜索Skill安装pin、当前使用说明、本记录及验证runner选择；不改变对话获取、每日整理、云资料解析、检索、同步或服务业务实现。

## 本版新增

- **飞书聊天历史检索（009）**：明确选择群或人类单聊并手动更新，保存本机快照，按原消息引用读回正文与根/父上下文。全部飞书来源共用一个项目，可与其他项目关联。需要官方原生Lark CLI 1.0.58及同一已授权用户profile。
- **每日讨论（010）**：按北京时间零点，每会话每天一段；只整理本机已保存消息，不将自然日称为完整话题。后续明确更新会调整受影响日期，长日可分页并显示当前范围。
- **关联飞书资料（010）**：按会话统一明确允许，再明确更新Docx、普通表格Sheets、多维表格Bitable/Base；可解析其知识库链接，保存稳定块/工作表/记录字段定位与覆盖信息。默认不开启，不遍历云盘。Base读取全部可读表/字段/记录，不局限分享视图过滤行；Docx一层明确嵌入表格在选择范围内。
- 查询只读本机快照，不隐式上游获取；资料无外部模型/OCR调用，也不上传Hub。图片、普通二进制附件正文、旧版飞书文档不在本版处理范围，未知/部分读取如实显示。

## 安装与升级

从本版附件取 `smm-search-0.6.0.zip`，解压并安装整个Skill目录；首次使用安装 `smm-local==0.6.0`。已有用户按[本机升级](../../TRIAL_GUIDE.md#升级本机端)更新实际运行环境并重启服务，更新Skill文件不等于替换旧进程。Hub可用 `smm-hub hub upgrade --version 0.6.0`，跨版本升级先Hub后Local。来源适配Skill为 `smm-source-adapter-0.6.0.zip`，其协议不变。

飞书使用本机基础包即可；不需要documents依赖或OCR。按[飞书接入指南](../../TRIAL_GUIDE.md#飞书聊天检索009-开发中)先配置官方CLI应用及用户授权，核同账号/profile并保留已有scope全集，缺少读取权限时只补所需能力；不要向聊天或SMM网页粘贴令牌。进入Web“飞书”选择来源、明确更新，之后按[每日讨论与资料步骤](../../TRIAL_GUIDE.md#飞书每日讨论与关联资料010-候选)整理和选择资料。上游权限由飞书实际授权限制，SMM不代替用户新增授权。

Word/Excel/PDF文件项目沿用0.5.0能力：负责创建和处理文件的一端安装 `smm-local[documents]==0.6.0` 或 `smm-hub[documents]==0.6.0`；扫描PDF还需要预先部署和配置本地Tesseract及语言数据。仅接收处理结果的Hub安装基础包即可。

## 需求依据与复用边界

[PR #50最终记录](https://github.com/yangbobo2021/smm-local/pull/50)的009用户目标/统一项目/完整规格独立passed；本机真实授权、指定群11968条和人类单聊3460条、三入口及后台在途恢复/中止有独立原件。009原生跨定义版本关联未全部登记的限制保留，不把独立业务passed冒称原生看板全绿。

[010验收报告](../../changes/010-feishu-context-understanding/evidence/acceptance.md)及[独立判定摘要](../../changes/010-feishu-context-understanding/evidence/delivery-judgment.json)覆盖A1–A16/E-M/E-C/E-H，R010及四场景passed，无待补证。真实Docx/Sheets/Base只读逐格及三入口精确读回、本机普通用户服务恢复/中止、来源移出及009真实备份升级均有证据。Sheets来自已授权own-Drive搜索，采用本地受控关联，未伪称群内分享；真实上游故障/编辑等未在服务器制造，受控矩阵另验证。

010三OS/Python3.14及Ubuntu/Python3.11受控安装矩阵、完整回归与Mac两项局部补证按报告认领。Mac原完整CI失败历史保留，观察器初次登记故障修订后同一参数后半业务已补验；受源码路径污染的安装help不追认，由-I/仓库外的隔离安装另补。跳过和同版源码推论不计为新增实测。本次仅版本常量变化，不重新同步私人飞书或重跑上述业务。

真实飞书授权/内容在macOS验证，Windows/Ubuntu采用受控CLI、实际安装/子进程/API/stdio和时区/恢复路径，不声称这两平台私人真实授权已验证。0.5.0记录的007 blocked、008原生pending等历史登记/服务证据限制继续保留，见[上一发行记录](../release-0.5.0/README.md#发行范围与验收边界)；本次发布不将其清零，也不把证据限制写成已复现产品故障。

## 发行实施与验证

1. 统一两个包、Local运行版本及搜索Skill pin为0.6.0，更新README/指南/PyPI简介，保留旧fragment跳转。依赖约束与业务实现不变，见source-qualification.json。
2. 运行 `python3 scripts/build_packages.py` 和两个Skill ZIP构建；用 `inspect_release_artifacts.py`逐成员核源码、METADATA、依赖、RECORD和Skill pin。独立两个环境运行 `verify_release_packages.py`，检查真实CLI/stdio、原文、两端文本项目及UTF-8往返。
3. 既有发布工作流先执行 `index=verify, package=both`：实际三OS构建产物传递、安装、21条命令及stdio/文本项目；不使用发布身份或上传索引。版本/记录变化不重复已确认业务全仓回归。
4. 干净上下文按项目PR Review Prompt独立审查发行diff、用户入口和实际证据；合并发行准备PR，在固定tag执行 `index=pypi, package=both` Trusted Publishing。不新增TestPyPI轮次。
5. 读回两个PyPI版本，下载核索引SHA、版本/RECORD及源码；创建GitHub正式版与两个Skill ZIP/摘要侧车，实际公开下载核字节和latest指向。仅发布，不改变本机日常SMM安装。

本文件记录发行准备与验证；实际固定标签、PyPI及公开附件验证以正式GitHub Release中的最终执行记录为准。

本机预检已通过：两wheel与两个Skill ZIP逐成员/版本/依赖/RECORD核对（[构建清单](build-artifacts.json)）；两fresh环境独立安装、21条实际命令/UTF-8控制/stdio MCP及Local/Hub文本项目精确读回（[烟测摘要](smoke-result.json)）；安装器旧组件提示两项回归通过。三OS实际结果见下节，不以本机预检替代其余平台。


### 托管Mac容量故障的局部补验

首轮发行CI [46667042114](https://github.com/yangbobo2021/smm-local/actions/runs/46667042114) 构建、Windows及Ubuntu成功；Mac未分配runner，GitHub原始annotation为“The job was not acquired by Runner of type hosted even after multiple attempts”，并提示macOS arm64容量约束。runner_id=0，无测试执行或Mac业务失败，不把首轮run failure改绿。

只补缺失Mac：为既有发布工作流增加白名单`verify_platform`选择，默认`all`保持原三OS，显式`macos-15-intel`只跑同macOS15的Intel环境；验证命令、包构建、发布权限/环境及检查脚本不变。[官方运行器标签](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)支持该普通Intel池。本机ARM64/macOS15.3.1的0.6.0包内容与21命令预检已通过；本次保留其范围，不伪称首轮ARM CI已运行。Windows/Ubuntu原成功证据按同产品/依赖/验证代码保留，不重新执行。最终平台结论由首轮两端和独立Mac补验组合，架构及每轮状态分别记录。


## 三平台发行验证结果

首轮[46667042114](https://github.com/yangbobo2021/smm-local/actions/runs/46667042114)，代码bf11146：构建、Windows2022与Ubuntu24.04成功；Mac ARM因托管容量未取得runner，原run为failure。仅缺失项的补验[46670877705](https://github.com/yangbobo2021/smm-local/actions/runs/46670877705)，代码41df13f：构建及macOS15 Intel成功。两次publish均按verify模式skipped，不使用发布身份。

三OS各21条实际命令、UTF-8控制、CLI/真实stdio原文、Local/Hub文本项目检索与准确读取通过；两wheel和两个Skill完整成员/版本/metadata/依赖/RECORD均核对。七份原始artifact ZIP分别按GitHub API digest、CRC及成员SHA核验，[CI索引](ci-validation.json)记录各run、平台、架构和真实状态。本机ARM64/macOS15.3.1为另一次真实预检，不改称ARM CI通过。平台ZIP容器元数据可不同，成员与同一checkout一致；正式附件以后续公开下载的精确SHA认领。

bf11146→41df13f仅新增已说明的verify runner选择和发行记录，产品/依赖/Skill/检查脚本均逐字相同，Windows/Ubuntu原结果继续有效。本轮不会为追加CI或审查记录再重复业务。最终独立意见及固定标签/公开发布以实际后续记录为准。


最终干净上下文发行审查ready、0 findings，见[审查摘要](review-summary.json)。Reviewer独立核源码差异、用户入口/授权/升级、实际本机与三OS原件及7ZIP；允许合并发行准备、固定标签和可信发布，但未将未来公开下载预记通过。其后仅追加本记录及索引，产品/Skill/验证脚本/工作流/依赖与41df13f逐字相同，不重复业务。正式PyPI及公开附件验证记录发布在GitHub Release，不回写历史测试事实或移动已发布标签。
