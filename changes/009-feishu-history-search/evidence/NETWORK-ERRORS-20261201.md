# CLI错误协议补修

逐需求复核在既定SPEC B6/D2发现一处产品遗漏：官方CLI已报告暂时网络失败时，SMM可能立即将来源标为通用上游失败，用户需要再次手动更新；没有按要求识别临时错误并有限重试。没有数字码的授权或配置错误，也可能给出不准确类别。已提交页仍会保留，不能将此遗漏描述成对话丢失。

## 依据与修复

核对锁定[官方CLI 1.0.58错误契约](https://github.com/larksuite/cli/blob/v1.0.58/errs/ERROR_CONTRACT.md)：`type/subtype`是稳定错误标识，`code`仅承载已知上游数字码，可以省略；`retryable`是明确的布尔标志。已验证tag→commit `40a09c8957b25c66e160dbfdde330c7c74373273`→tree及相关blob；未拿main文档代替锁定版本。

旧版本17项受控回归实际为11 failed、6 passed，确认typed错误被归为upstream；失败点之后未到达的检查不算通过。旧代码、测试、日志及实际退出码保留，没有在飞书服务器制造故障。

修复仅扩展`feishu_cli.py`的非零返回错误分支，既有数字码优先保留，再识别官方type/subtype。临时network须明确`retryable is True`，已知rate_limit继续有界重试；authentication、authorization、config给出安全类别。未知类型或错误标志不自动扩大重试，原始message/hint不传播到SMM错误中。原最多三次重试、可中止等待及来源进度逻辑不改。

## 新候选实际验证

- [22项受控回归通过](logs/network-errors-local.txt)：包括网络/限流/TimeoutExpired前三次失败第四次成功；限流省略code及retryable；耗尽后第一页ID及第二页cursor保留、无last_full，其他来源仍完成；恢复同任务/固定上界后全文及身份全集准确；60秒取消边界；旧数字码、未知/畸形标志和敏感原文保护。测试不要求精确退避秒数。
- [本机快速套件59 passed](logs/network-errors-fast.txt)，包含已有飞书、进程回归与新错误矩阵。
- 两个新wheel已构建到任务独立目录，未覆盖旧验收wheel。全新锁定依赖环境安装Local包，包内50份源码与当前源逐字一致。
- 用复制的既有真实档案，将CLI引用故意设为不可执行，实际从新包CLI及stdio分别检索、精确读取群/单聊/回复的新旧引用和上下文。没有新上游同步。新包内错误解码器另用受控返回验证。
- 独立设计Reviewer核对红灯、补齐无flag限流及恢复路径后，确认22项设计与修复有效；命令、退出码及原件摘要均已核验。另一个新上下文正式执行Reviewer已核原件，TC-009-CLI-FAILURES两项检查passed并登记；新三平台CI仍待验证，不据本机绿灯提前判整体通过。

## 旧证据复用及状态

源码AST核对表明，除了`if p.returncode`异常体，整个模块其余语义相同，成功返回、身份、profile、参数及配置stamp检查均未改变；其余49份产品源码也未变。因此旧a688be8的四项真实成功执行及独立意见，按它们实际版本和未变分支保留。新包离线读回是新的实测，不能冒称新版本又执行了一次真实授权、上游GET或LaunchAgent重启。

新旧文件、包、执行和等价性依据见[candidate-manifest-v2](candidate-manifest-v2.json)。公开日志只将本机环境路径前缀归一化，原字节及SHA保留。完整源码、原件、实际命令/退出码及原17/新22版本边界集中在`.acceptance-local/009/ci-process-20261201/`及同AT原生目录；私人正文不公开。

此源提交阶段的新候选三平台快速/全仓CI尚待运行。最终精确head、实际测试/构建/独立安装结果、独立执行与R1/R2/R3判定在[PR #50](https://github.com/yangbobo2021/smm-local/pull/50)更新。旧c8c8d0f的通过不外推到新异常分支，不合并或发布。
