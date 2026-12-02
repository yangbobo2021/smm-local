# SMM 0.7.0 发行记录

日期：2026-12-03。上一正式版为0.6.0。本版功能基线为已合并PR #61的`d005b89390cb00557a93d88aa0818e89f50d078c`，发布已确认并验收的011，不新增采集、外部处理服务或Hub上传范围。

## 新功能与用户边界

- 飞书消息按可靠结构区分用户、应用/机器人、系统、未知，不使用模型或姓名猜测。新机器人消息最多保留300个Unicode字符；同账号、会话、明确话题和北京时间日期内，连续至少5条机器人消息只保留首尾正文。其他类型保留已取得的完整内容。
- **旧内容默认保持完整。**升级、查询和普通同步不会主动缩减旧机器人正文。CLI/Web可预览并执行无损优化；只有用户另外选择、查看影响并提交该次预览，才整理旧机器人内容。
- 正文和快照采用可校验分帧压缩及不可变版本，BM25继续索引实际保留文字。独立飞书Docx、Sheets和Bitable的资格、完整正文与表格不因机器人消息缩减而删除。
- 存储状态、绑定预览、后台任务、中止、断点恢复和同任务清理重试均提供CLI/Web入口；MCP只增加只读状态。失败或待清理占用如实显示，清理完成且新档案可用才报告成功。
- 被缩减的正文不能在本机离线恢复，受影响的旧完整引用明确失效，需重新检索。**新整理格式不支持交给0.6.0及更早版本读写**；维护前关闭其他版本服务/CLI/MCP，不手动挑选DB/WAL覆盖。
- 维护使用同卷候选与可恢复切换，要求额外可用空间`3×L+256MiB`，执行中继续检查。飞书原文及派生资料保持本机，不上传Hub，不调用外部模型或OCR。

## 安装与升级

从本版附件取得`smm-search-0.7.0.zip`并安装整个Skill目录，首次使用安装`smm-local==0.7.0`。已有用户按[本机升级步骤](../../TRIAL_GUIDE.md#升级本机端)升级实际运行环境并重启服务；更新Skill文件不等于升级旧服务。来源适配Skill附件为`smm-source-adapter-0.7.0.zip`。

Hub包同步发布0.7.0，使用`smm-hub hub upgrade --version 0.7.0`；有Local/Hub组合时按现有顺序先Hub后Local。本次请求仅合并和发布，不升级维护者本机日常SMM。

从README的[飞书存储管理入口](../../TRIAL_GUIDE.md#飞书存储管理)查看完整命令和网页操作。先用`smm feishu storage --help`确认运行组件支持，再对同一个档案执行`status`、`preview`。默认无损；需要缩减旧内容才另选`preview --apply-retention`。执行token取本次预览，任务ID取真实响应；网页清理失败可在原任务点击“重试清理”，页面刷新后仍可继续。

## 需求与证据复用

011的A1–A14及R011需求级独立判断均为passed，见[完整验收报告](../../changes/011-feishu-storage-optimization/evidence/REPORT.md)。两份真实档案无损减少30.8016%/37.4507%；新保留规则另用独立同语料参考，不能把删除正文收益算成无损。

011原主安装/九组合交换/完整回归、实际授权卡片和保存资料、普通用户LaunchAgent、Hub正负控制，以及最终四组合各13项恢复补证按原版本和范围保留。完整回归为先前v8，最终v9三文件变化另有四平台定向验证；性能测量为v6，累计四文件外围变化经独立依赖复核，不冒称当前候选重新计时。HTTP多一次不匹配路由判断的推论、旧20份小握手文件遗漏、历史LaunchAgent未保存进程内显式守卫加载断言、浏览器顶层命令未单独持久化等限制不因发行而消失。

本次发行准备仅改变版本常量、包简介、安装pin、当前文档及发行验证脚本；业务源码相对#61只有`src/smm_local/__init__.py`版本字符串变化。依赖、消息/资料保留、检索排名、维护恢复和上传逻辑均未变，详见`source-qualification.json`。不为版本常量和文档重复私人飞书采集或整套业务矩阵。

0.6.0记录的009原生关联、007/008历史登记及服务证据限制继续按[上一版发行记录](../release-0.6.0/README.md)认领；本版不将其清零或写成新的产品故障。

## 发行步骤与通过条件

1. 统一两个wheel、Local版本与搜索Skill首次安装pin为0.7.0；依赖不升级。更新当前README/指南/PyPI简介，保留已有fragment链接。
2. 按项目要求执行`python3 scripts/build_packages.py`，构建两份Skill ZIP；逐成员检查Local/Hub源码、vendoring、版本、METADATA依赖、RECORD、Skill目录与pin。预检曾因旧检查脚本缺少011两个共享模块而拒绝正确包；修订只补与实际构建一致的`archive_codec.py`/`archive_access.py`，不忽略额外成员。
3. 两个独立新环境实际安装，运行CLI/真实stdio原文读取与Local/Hub项目文本检索；增加011 CLI帮助、无飞书配置时的存储状态和只读MCP状态检查。仅使用合成资料。然后在既有发布工作流以`index=verify, package=both`完成三OS实际发行验证。
4. 干净上下文按项目PR Review Prompt独立审查发行diff、用户入口及实际证据，补入发行准备PR；合并后固定`v0.7.0`标签，再从该标签通过Trusted Publishing发布两个PyPI包。
5. 读回PyPI元数据、下载并核SHA/成员/RECORD/版本，核同一标签源码；创建GitHub正式Release、两份Skill ZIP与摘要侧车。实际公开下载校验字节及latest指向后才宣布发布成功。失败如实保留，不移动已发布标签或覆盖同版本包。

本记录为发行准备，验证结果将在实际执行后追加。正式PyPI与公开附件的最终回执随GitHub Release发布；尚未执行的步骤不预记通过。

本机发行预检通过：Local63/Hub54实际包成员、metadata/依赖/RECORD及两Skill逐件核对；两个独立新环境24条实际命令、UTF-8控制、CLI/stdio原文、Local/Hub文本项目与011只读存储状态通过。启动器旧组件提示回归1项通过。原始输出/命令受限保存在本次发行目录，公开构建与烟测摘要见同目录JSON；三OS实际结果见下节。

## 三平台发行验证结果

首轮[46987986654](https://github.com/yangbobo2021/smm-local/actions/runs/46987986654)的构建、Windows2022与Ubuntu24.04均成功；macOS15 ARM排队且runner_id为null，未开始业务，取消首轮以停止空队列，原run状态保留cancelled。不臆断确切队列原因，也不将其计为Mac业务失败或通过。用现有白名单入口只补Mac：[46988313597](https://github.com/yangbobo2021/smm-local/actions/runs/46988313597)，macOS15 Intel实际通过。两次使用同一4200ee3源码、相同工作流和检查脚本，publish均skipped。

三OS各24条命令及真实stdio完成，双包源码/版本/metadata/RECORD、两个Skill与pin、原文/两端项目文档、011只读状态均通过。7份原始artifact ZIP已按GitHub API digest、CRC与逐成员SHA完整核验；产品成员与metadata分别等于本机已核候选。记录和真实平台/架构见[CI索引](ci-validation.json)。本机macOS ARM64预检另有原件，不伪称未执行的ARM CI通过。补齐后不重复两端或R011整批业务。

最终干净上下文发行PR审查ready、无未关闭发现，见[审查摘要](review-summary.json)。Reviewer独立核对源码差异、用户入口/升级/授权、两fresh安装及三OS的7份原始ZIP与24命令/stdio结果；原状态文字冲突已修正。允许合并发行准备、固定标签与Trusted Publishing，正式PyPI/Release字节及latest必须随后真实核验，未预记通过。本次追加CI/审查记录不改变4200ee3的产品、metadata、Skill、依赖、验证脚本或工作流，不重复业务。
