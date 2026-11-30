# AT-SMM-008 最终自然用例的 CI 观察步骤

本文件根据已独立复审的 v3 自然设计定稿，为长程真实 CI 观察提供单一 manual source。保留原 TC/check 业务身份；登记与匹配不代表执行通过，派发 exit0 不代表业务通过。实际提交、任务路径和身份由本轮操作收据绑定。

## 通用前置与操作

1. 固定最终提交本轮操作收据绑定的最终提交，完成本版PLAN/自然设计/匹配/运行准备及独立候选复审。根在实际发起前填最终分支/HEAD、普通runner或服务实际身份、唯一任务档案/材料/输出目录和可恢复key引用；不把密钥/token原文写进本步骤。
2. C1=`document-formats-source.yml`三OS；MIN=`document-formats-minimum.yml`三OS3.11；E-content=`document-formats-installed-content.yml`三OS；E-lifecycle=`document-formats-installed-lifecycle.yml`三OS；H-posix=`document-formats-native-posix.yml`真Linux user-systemd/macOS launchd；H-win=`document-formats-native-scm.yml`真LocalService与标准client；X=`document-formats-cross-os.yml`三creator/六receiver；原具体9member probe保留时另`document-formats-evidence-probe.yml`一次+controller真实回收。7业务批24job，带probe8批25job。
3. 按已批准formal-carrier方法以实际已冻结分支派发所需workflow：`gh workflow run <workflow> --ref <最终固定分支>`。核返回API真实run/head_sha/job/attempt等于最终候选，不传不存在input；一次fresh carrier可给多个TC提供不同精确原件，无需每TC再派发同一CI。Windows保留原Admin/Std/服务身份wrapper，不能替换成前景管理员命令。
4. 每TC从本轮case-map/JUnit/原命令定位下面全部选定业务动作和参数化目标，独立核其前置条件、实际正常/故障输入、完整响应/DB/规范包/raw/控制与清理，必要时按本TC原action实做仍未执行的自然操作。仅查询CI状态、全job绿或作者bool不作业务判据；前置失败后的未到项如实未验证。
5. C1组件只认其真实scope；E每格按原入口表逐全部目标，H每格完整H1–H5且系统manager身份真实，X六方向base Hub无依赖且源端实际停后完整结果/全表/raw。每种资源不跨OS穷举；各E/H仍保实际监督建立与一项异常恢复。
6. 画面判定保存每个适用目标关键操作后实际PNG，核可见文档/来源/V/P/CID/AID/状态/文字/格坐标，并打开相应trace真实动作/请求响应；只看API不代实际Web。所有结果按独立源真值核全文/完整表/位置/原SHA，不能仅两响应相等。
7. 在runner销毁前持久保存可恢复私有key引用及full官方artifact；核官方metadata/digest、manifest逐memberSHA/type/size并实际打开本TC相关原件/PNG/trace。原生单attempt≤25MiB/64图：本TC有界原字节与完整可seek custody/member定位一起记录，不截断、不只hash、不伪zip!member普通路径。
8. 一个当前TC结果一次包含下面所列全部checks、样本/平台/状态/entry合集；同TC不逐variant局部覆写累加。逐项记录passed/failed/notreached/skip及原件定位，提交独立执行复审后才由root判原生当前状态。保留所有旧红/失败/旧意见，产品/测试有影响变更则按真实最终绑定重评。

以下每个TC为一段完整manual source。其实际业务action/expected沿原设计保留；新增39个原gap按唯一自然owner分配。尚未匹配或原件未到的动作如实保留未完成，不能因本步骤写有预期就当已覆盖。

## SC1 / TC-008-hub-cli-service-handoff — 同state Hub服务处理CLI明确采集的原件及缓存重处理

前置与数据：独立认证Hub真实前景服务与同state真实CLI；普通/全局各DOCX/XLSX/原生PDF各一份（六份）路径原件，服务禁止读取源路径，CLI与服务分别记录实际worker启动父身份。服务停止后另验明确CLI的前景回退。不冒充系统服务安装验收。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_hub_cli_handoff.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/hub-cli-service-handoff

操作与输入：CLI建项目/add/refresh，逐份核服务实际启动内容worker、CLI只采集未启动解析worker；按项目查到对应身份并逐字/逐格/原件读回。删除外部源路径，以当前CID/AID/V/P通过CLI重处理，仍仅服务启动worker，返回与服务同档案状态一致，所有原文/表格/原件保持。另一独立档案CLI不能交给该服务。停服务后同state新增原件明确refresh，核CLI前景worker确实执行并可搜读；保存两端原日志及进程身份/退出清理。

预期与完整观察：[SC1/hub-cli-service-handoff] 活跃同state服务负责解析与OCR，使用服务身份/配置；无服务才由明确CLI动作前景处理；接收/查询不启动处理、不回读源路径。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-managed-native-upload — 两端创建项目并分块上传原件后可检索读回

前置与数据：独立Local和Hub档案，均经公开API新建普通及全局项目，取得各自稳定项目键；Hub认证HID/epoch随请求绑定。各端每格式DOCX/XLSX/文字PDF均有alpha/beta两份独立原件，显示名相同但正文/表格/原SHA不同，分别属于普通及全局项目。两Word原件各以合法OOXML注释增大到超过1MiB，强制至少两块；不以重复文本虚增规范结果。已有格式解析用例覆盖完整解析精度，本项独立预期包括每份全部已知正文锚点、表结构/格值/跨度及实际下载原件。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_hub_cli_handoff.py`、`tests/test_document_formats_path_web_details.py`、`tests/test_document_formats_uploads.py`、`tests/test_document_formats_web_uploads.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/creator-native-upload

操作与输入：分别向本机/api/documents/uploads和认证Hub/v1/documents/uploads提交当前项目ID/键、唯一submission_id、name、原SHA/长度；依据返回分块大小上传原字节及块SHA，每块后确认该端项目检索无此资料。对大Word先漏最后块提交并核拒绝及不可见，再补齐；全部资料commit并按document_id轮询files/library至真实ready，逐份按各自普通或全局项目检索、text/table/original-info及真实original下载核独立真值、版本和原SHA；检查同名资料ID不合并且错项目不召回；本机默认未获同步许可且Hub文件全集仅六份Hub自有资料。

预期与完整观察：[SC1/creator-native-upload] 完整原件与可发布结果前无检索/原文/原件资格；提交返回自身document_id/capture_id/attempt_id及状态，最终首次V/P1、ready。两端两项目各三格式都能正确检索和整套读取，全部原件下载等于其输入；不得只处理首份/首表或把其他项目资料串到当前目标。同名保留独立身份，不把本机未授权资料发送Hub。仅验证HTTP开发入口，不冒称浏览器选择/拖入、OCR扫描上传、更新CAS、重启续传、全发布安全矩阵或E/H/X已过。

### SC1/creator-entry

操作与输入：复用两端普通/全局真实项目；在path refresh、真实网页选择/拖入及明确CLI/service handoff各既有主路径逐目标核真实状态、处理身份与完整保存结果。使用C1对应节点及最终E/H各自真实操作原件，不把只接受上传当处理成功。

预期与完整观察：[SC1/creator-entry] 两端支持新建普通/全局项目、明确纳入路径及网页选择/拖入，并显示真实处理状态，文档同步默认关闭。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-native-management-fence — 两端新格式资料只能成套更新且移除绑定当前候选

前置与数据：独立Local/Hub、普通/全局项目；三格式各两份独立ready原件、两份partial PDF、两份首次失败V/P0扫描PDF及两份替换失败但旧pub V/P1的PDF、两份合法空白DOCX。每份独立输入/文字与表格真值/原SHA冻结。用真实分块HTTP准备；配置0无OCR，资产字体真实预检。旧文本双份作兼容控制。只覆盖终态管理参数；active任务取消与5秒槽释放另归SC8生命周期，真实Web/E/H/X另验。 同一TC包含旧小文本入口隔离和新格式终态移除两个独立HTTP测试声明；前者普通CI不需OCR资产，后者缺明确字体资产时skip不可当通过。更新/移除使用当前资料显示的比较值；旧分块若幂等确认亦不得登记或复活任何资料。 两份首次失败放在同一普通项目，负例阶段先对全部目标执行完再逐份合法移除，使跨目标CID/AID和完整foreign pair可来自同项目同V/P且仍有授权的另一份资料；其余状态覆盖普通/全局。每项目额外保留一份原生Word非目标控制，移除目标后逐份读回全部剩余资料，旧文本双控制保持有效。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_management.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/native-text-update-fence

操作与输入：分别以仍合法的旧小文本更新载荷和具备当前P/CID/AID的载荷向旧library PUT提交合法UTF8文本；逐份新格式ready/partial/失败候选目标均拒绝，全文档DB/原件及传输状态不变，原pub整套仍精确可读。旧TXT双控制按原接口正常更新和读取，防止全局禁写误过。

预期与完整观察：[SC1/native-text-update-fence] 新格式不能通过小文本管理API把新文本配旧结构/原件，非法入口不能改正文/版本/最新候选；保留旧文本原行为。

### SC1/native-removal-compare

操作与输入：逐适用终态目标取得真实library/files所示P、V、来源revision、当前CID/AID和稳定项目键；每个字段单独变成另一合法目标或旧/未来/缺失/布尔比较值，其他值保持当前合法，Hub另逐HID/epoch，核拒绝与完整状态不变。再按当前有效值移除自身，V/P0首次失败可移除；旧ref全部视图、旧CID reprocess、旧上传commit/分块和旧页面均不能复活；其他目标/控制精确保留。

预期与完整观察：[SC1/native-removal-compare] ready/partial有pub、首次失败零版本、替换失败新候选与旧pub并存各状态分别处理；新格式必须核P，未发布候选须核CID/AID，不因pub版本没变就误删新候选。

### SC1/projection-deny

操作与输入：对接收投影和另一端资料的现有管理入口分别发起添加/更新/移除/来源配置/重处理负请求；逐完整正文、原件、published/latest/retry及来源状态比前后，复用management/ownership及E-lifecycle已定义目标状态。

预期与完整观察：[SC1/projection-deny] 另一端投影的添加、更新、删除、配置和重处理均拒绝，原件、正文和处理状态不变。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## TC-008-path-refresh-config-finalization — 共享完整自然业务，适用SC1,SC8

同一TC只有本完整步骤段。每次当前结果合在一起核以下全部scene检查/全部适用矩阵原件，不以两次局部结果覆写累加；同一真实CI原件可按精确定位给两个scene引用。

### SC1 / TC-008-path-refresh-config-finalization — 路径明确刷新在处理配置失效后可见失败并准确缓存重试

前置与数据：独立本机及Hub实际前景HTTP进程与明确同档案CLI；本机明确路径走已有HTTP，Hub纳入/refresh走已有CLI，不要求不存在的Hub API；记录实际HTTP或CLI处理控制进程，服务交接执行身份由独立用例负责，真实已准备OCR程序/语言；普通/全局各none/旧ready/旧partial，每种两份独立路径资料。旧ready/partial第二份另有一个持续有效的重叠来源，第一份仅该来源；所有目标与一个额外已发布控制内容各不相同。每次是用户明确路径refresh；真实worker完成结果后在发布前门等待，原件/结果/结构及冻结profile可核，不伪造attempt或结果。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_path_finalization.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/path-refresh-config-terminal

操作与输入：经现有公开入口创建项目/明确纳入路径（Local HTTP，Hub CLI），准备旧快照及独立原文/表格/原件/旧ref。先以源路径与只读DB核全部目标身份，完成时核13文档与17来源-文档独立全集/唯一性；逐目标改写成同格式新原件后刷新（none为首次），等真实结果完成门，CLI按当时status revision明确更新OCR配置，核来源未编辑/移除、新CID合法及config确已变，再释放结果。保存真实HTTP或CLI响应/错误与控制者身份并核单文件来源达到failed/partial且counts候选1/失败1/成功0，当前AID失败且有配置/发布原因，publication_pending=false，files显示该失败、最新CID/AID及准确retry_target；V/P和旧published_snapshot不因失败增加。新未发布原件/结果不能被检索/下载；只有失效单来源的旧引用拒绝，连续重叠来源的旧ref/全文全表/原件保持可读，独立控制及所有非目标资料保持。随后删除外部路径，在不refresh撤回的情况下以公开retry_target CLI重处理新CID，核新AID/当前profile、首次V/P1或更新V/P2、对应项目唯一命中、独立全部来源正文/全格定位跨度及原字节准确。成功成套发布新版本后，再逐份尝试先前旧ref的文字、表格、原件信息及原件下载，均须拒绝，包括此前由持续重叠来源保留读取的旧版本，不将旧ref重绑定新内容。重放失败前旧retry参数须拒绝且完整文档业务表不变，包括持久服务处理交接待办及接收元数据，不能失败返回后仍新增或改动并行处理任务。

预期与完整观察：[SC1/path-refresh-config-terminal] 两端所有目标真实发布拒绝有正确终态/诊断与合法缓存重试，旧快照和采集/检索资格按B5区分，不留永久refreshing/等待发布；不能只完成首文件/只核单端或给失败首次文件丢管理入口。路径失败按既有withdraw语义，持续重叠来源仍保留旧读取。只验证配置变化后的路径收尾及恢复，不认领源移除/取消、晚到旧refresh与新待办的完整并发或网页/OS服务/EHX。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

### SC8 / TC-008-path-refresh-config-finalization — 路径明确刷新在处理配置失效后可见失败并准确缓存重试

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_path_finalization.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/remaining-new-file-processing

操作与输入：保留路径refresh配置失败/新文件处理及source结果预算的独立源目标；核失败不留合法旧来源资格、状态终态与后续saved retry建立新资格；逐真实raw/canonical/来源指针。

预期与完整观察：[SC8/remaining-new-file-processing] 路径refresh新原件失败撤销该来源旧资格；合法缓存重处理成功可建立新资格且不复活旧引用。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-path-web-details — 本机路径文档在网页展示完整处理详情与重试比较值

前置与数据：独立本机实际HTTP和真实浏览器，普通/全局各独立目录来源；每来源ready DOCX、partial PDF、failed PDF各两份，原件合法、真值独立，明确refresh。无外部模型，无日常档案。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_path_web_details.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/creator-path-web-details

操作与输入：通过公开接口建项目、纳入路径并刷新；逐文件用独立源路径/SHA及文件身份核对持久状态；在真实网页逐来源打开文件状态、逐文件展开详情，核已发布快照、最新尝试CID/AID/配置/具体错误与retry_target及V/P逐字段精确匹配。failed无发布版且V/P0仍可管理；partial有覆盖原因；ready有发布版。核页面资料身份全集/唯一性，项目切换无串行、无脚本执行；原始文件字节和mtime保持。 逐文件核可见的文档ID与独立数据库文件身份一致，标明其用于CLI --document-id；结合已有三组保存比较值，用户无需额外查列表即可取得reprocess必填值。

预期与完整观察：[SC1/creator-path-web-details] 所有符合条件的路径资料可发现完整详情；不能只展示路径/status/version/error或只首目标正确。网页不触发额外采集和处理。 文档ID不能藏在DOM属性/不可见元素中，也不能把来源ID、CID或AID当文档ID。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-processing-config — 两端CLI配置CAS、持久化与组件状态

前置与数据：分别初始化独立Local档案与Hub state目录；两份真实的合成来源文件由读守卫监控。只用符合Tesseract命令响应接口的本地测试桩及合成语言文件验证配置逻辑，subprocess.run只替换该桩的version/list-langs探测，不声称真实OCR已成功。真实OCR另由TC-008-pdf-ocr及E/H实测。 两端均用合法原生来源入口准备已发布DOCX和未刷新的pending PDF；冻结来源、成员、文档、捕获、尝试及快照状态全集，配置/检查后逐字段不变，既能拦截重新打开路径，也能拦截悄悄重处理缓存。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_configuration.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/creator-config

操作与输入：对两端既有CLI主入口分别查看status初始revision0、显式check；用刚见revision配置绝对执行路径/语言目录及eng+chi_sim，再用全新CLI调用读回。核DB完整配置快照，使用旧revision试改另一引擎，移除一种语言后显式check，再尝试缺输入/坏路径配置。全部过程中不读取监控的原文件，不触发采集或重处理；完整出网/上传边界另由TC-008-scope-network与同步用例验证。 成功配置分别直接核数据库revision及三个独立输入字段，不把两次CLI响应相等当落盘证据。另以当前revision合法换另一执行路径及语言顺序，核revision2；旧/未来revision在其余输入均合法时拒绝。坏执行路径/坏数据目录在两语言均存在时单独验证；每个必填参数分别缺失、相对可访问路径分别拒绝；最后再删语言独立验证。

预期与完整观察：[SC1/creator-config] 初始及实际档案/执行身份、格式/接收能力和OCR状态可见；配置成功revision1，持久配置和语言次序完整。旧revision/不完整或无效路径请求拒绝且原配置字节和revision不变；语言失效check如实not-ready并标当前探测身份。普通status不重复启动引擎，保存配置不自动重做资料，源文件读取计数0。 数据库必须确实落入R1/R2及对应独立输入；仅内存缓存不能通过；坏路径负例不得依赖另一同时错误遮蔽。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-publication-visible-state — 真实提取完成而尚未发布时，两端网页区分提取终态与本次可用发布，发布后正确结束操作

前置与数据：本轮Mac普通账户独立Local及认证Hub实际HTTP服务、真实浏览器和格式worker；每端普通/全局项目各含ready DOCX及partial PDF各两份独立原件，PDF为原生页成功+实际像素预算失败页，并在本端先配置真实OCR组件及有效探测。原件和源真值先冻结。测试屏障仅在真实Snapshots.process返回、结果已保存但调用者尚未执行发布时暂停该次调用，不伪造结果/状态或改变业务预算；实际worker/结果和原始DB状态证明到达点，释放后沿原真实调用返回。正常无门目标及门释放需正控。浏览器操作和原响应/PNG/DOM trace保留，按实际端区分，本项不验证来源移除取消。 首次未发布访问负控使用测试自有档案现有签名材料，按本次目标结果和实际来源版本构造发布后应合法的引用；不改数据库、来源或处理状态，不保存签名密钥；同引用发布前拒绝而发布后完整读取成功作正控。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_publication_state.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/publication-first-state

操作与输入：逐目标通过实际网页文件选择器上传，持住其真实处理完成/未发布窗口；记录自身项目、文档ID/CID/AID、原件/结果SHA及真实队列状态。在两个分离的观察点核目标行、上传结果和通知明确表示本次尚未发布/正在处理，不提前宣称可检索成功；允许真实提取状态ready/partial与明确待发布提示并存；首次无发布时项目检索/读取/原件不可用。释放后等待其成套发布，逐自己的项目检索/支持全文/全表/原件核源真值，网页转自身ready或partial终态。

预期与完整观察：[SC1/publication-first-state] 物理结果已生成不等于用户可用成功；本次未发布时不宣称已可检索成功，实际发布后按本次目标转正确操作终态；不停止等待后丢掉最终结果。首次成功V/P1，CID/AID与上传回执一致，支持内容及失败原因正确。

### SC1/publication-same-capture-state

操作与输入：初次目标全发布后，通过创建端CLI用刚查看revision配置新profile；使用同CID合法retry_target启动真实CLI重处理并持住同一后处理/发布前窗口。实际新AID与旧AID不同、原件CID和SHA相同、结果profile采用新revision；网页重新加载资料时区分提取已完成与本次结果尚未发布，旧整套引用仍可读。释放后核相同内容V不变、新处理P递增、旧引用拒绝，新结果正确。

预期与完整观察：[SC1/publication-same-capture-state] 不能只比较相同CID就把旧发布当成新尝试已成功；新profile必须实际发布，等待过程不混正文/表格/原件。

### SC1/publication-replacement-state

操作与输入：通过实际网页更新控件逐份换同格式新原字节，核过期比较值未被替换；持住新CID结果已生成而尚未发布时的窗口，在两个分离的观察点后核网页仍未报本次更新成功、旧整套内容和引用可读。释放后核新CID/AID准确、内容V与P推进、旧引用拒绝以及完整原件/支持正文和全表一致。

预期与完整观察：[SC1/publication-replacement-state] 新候选结果就绪而旧快照仍发布时不提前停止更新状态跟踪，不把旧版本当作更新成功；最终成套切换后显示真实终态。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-upload-queue-archive-isolation — 同父目录独立档案不丢失彼此的上传处理启动

前置与数据：同父目录两个不同SQLite档案，均通过本机公开API创建普通/全局项目，每个档案两份有独立真值的DOCX/XLSX。交换持有方，分别观察处理中和查空释放锁前边界。任务自有，不改结果、不伪造成功状态。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_queue_archives.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/queue-archive-isolation

操作与输入：门控一个档案的真实处理或队尾释放前时刻；另一档案完整提交原件并独立核其DB中持久pending及原SHA/CID/AID。提交已落盘后有界自动释放门；随后不再上传、重启、重试或额外kick。逐档案逐目标核项目唯一命中、独立全文/全表/原件及版本身份，无pending遗留；同档案原有重复启动和空队尾回归继续通过。保存实际错误及线程清理。

预期与完整观察：[SC1/queue-archive-isolation] 不同DB的唯一启动不能被另一个档案的队列消费者吞掉；不改变公开CLI或额度。不将单档案通过推广为跨档案通过。

### SC1/queue-archive-isolation-retained

操作与输入：按queue_archives的holder0/1与processing/empty_handoff输入取证，两真实archive同父目录，各自DOCX/XLSX；保存真实pending和两档案全部终态，无第二次用户kick。

预期与完整观察：[SC1/queue-archive-isolation-retained] 两端支持新建普通/全局项目、明确纳入路径及网页选择/拖入，并显示真实处理状态，文档同步默认关闭。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-upload-queue-coalescing — 两端连续上传的后台合并启动与队尾交接

前置与数据：独立Local和Hub，实际API普通/全局项目。每端分别在慢处理在途、空队列锁释放前两种条件，各采集两份不同原件：普通项目DOCX和全局XLSX，独立正文/全表真值及原SHA。受控门只延迟真实worker前及真实OS队列锁释放前，不伪造解析、结果或HTTP响应。不执行保留的重启/来源取消/共享argv测试。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_upload_queue.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/creator-upload-queue

操作与输入：分别按当前项目身份经真实上传begin/parts/commit启动首份，门确认真实任务或空队列锁仍在持有；第二份完整提交后触发重复后台启动，包装第二次真实commit返回，只读取其已持久化pending任务并核对应原SHA/CID，以这份提交事件启动独立计时器释放首门，不要求重复kick进入任何OS锁，也不依赖请求或后台先返回，不增加产品响应SLA；旧实现允许自然走完既有5秒超时以采集真实错误，不缩短产品超时。无论失败也释放门并回收本测试线程，保存原始错误/时序/队列行。在修复版重复触发不能将后台队列忙抛到请求。释放首任务后，不额外调用队列/重启/第三次上传；有界等待两份均真实发布，逐文档核ID/普通全局归属/CID/AID/ready/V=P1/原SHA、完整来源正文/表格及实际原件。两次不同门对应慢任务重入和最后空队列到释放之间的新工作；检查两份全部完成且无pending，不只核首份。另以队列已空的连接故障负控确认真正协调器RuntimeError向调用者传播，不吞掉其他故障。

预期与完整观察：[SC1/creator-upload-queue] 两种在途条件、两端两项目的完整采集都应可靠续办到真实可检索读回，不因重复启动的锁争用导致请求异常，也不丢失队尾提交；真实内部故障不能被伪装为成功。只验证Mac ASGI HTTP队列业务及相关Windows独立组件回归，不代完整SC1/平台E/H/X。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-web-failure-diagnostic — 两端网页显示每份失败资料的真实处理原因

前置与数据：独立Local及Hub实际HTTP进程和真实Chromium；普通与全局各有有效扫描PDF因未配置OCR失败、有效加密PDF因首版不解密失败，文件字节/身份不同。通过创建端真实HTTP分块上传接口准备已失败的管理资料，再在真实网页资料库观察，不执行浏览器上传，不复跑维护者保留缺口的SC1上传用例。冻结输入及对应后台latest_attempt原值，先独立核失败种类和CID/AID/零发布。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_web_failures.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/creator-web-failure-diagnostic

操作与输入：逐端逐项目选择资料库，逐资料按独立文档ID定位唯一可见行、展开处理详情。核真实failed/版本状态与当前CID/AID，核可见latest_attempt中的非空error逐字等于该资料后台记录；两类独立失败原因不混用。逐行保存展开状态和原因的业务区域截图、实际HTTP响应与浏览器轨迹，并确认没有请求越出任务端口。

预期与完整观察：[SC1/creator-web-failure-diagnostic] 用户在无正文命中的失败资料上可见当前具体失败原因及正确重试目标，而不是只看到failed或误用另一文档的原因。所有目标均核；错误/缺失/空白或串行错配原因不能通过。界面只显示诊断文本，不设置OCR程序或服务端路径。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-web-native-upload — 两端网页创建项目并选择或拖入三格式原件

前置与数据：Independent real Local and authenticated Hub foreground HTTP processes; empty agent roots, fresh ordinary/global projects created by browser clicks; frozen Chromium and Python Playwright; four independent files for each DOCX/XLSX/native PDF per creator, two per project, independent text/table truth and raw hashes. Same display filename across projects; no user files or daily services. 只覆盖初次上传ready状态；失败/替换/空白/投影/陈旧页分配后续独立用例，不以本项代替。 每个创建端普通与全局项目各有两轮同名、不同字节DOCX/XLSX/PDF，总计每端12份原件；第二轮动作前同一项目已发布同名资料，明确区别新上传与更新。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_web_uploads.py`、`tests/test_document_formats_upload_obsolete_ui.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/creator-web-native-upload

操作与输入：On each creator, actually create ordinary/global projects from empty state; ordinary uses real file chooser, global uses real DataTransfer drop. Upload every format, wait for actual source API terminal status and rendered document-specific UI. Capture selected/drop events, request/response bytes by SHA, complete truth and PNG/trace. Verify each distinct document belongs only to selected project, V/P1 ready and original hash matches frozen input; every rendered status/details corresponds to its actual ID/CID/AID. Files are captured/processing until ready, never claim searchable merely on upload receipt. Read every document by project via real HTTP and compare independent content/table/raw truth; browser search/table/download are separate TC. 在各项目第一轮三份发布后，以相同显示名再次选择或拖入三份不同原件；逐全部新旧目标检查独立身份、完整项目ID集合、旧正文/全表/原件/版本/捕获与处理状态保持。同项目列表全集必须恰为六份，另一个未关联项目搜索不得召回本份；不能仅筛选自身ID后忽略错误跨项目命中。所有原文/table/original-info等实际读取面分别核独立完整origin、V/P/格式/原SHA。失败分支在Playwright仍运行时保留截图/trace并记录清理是否完成。 对每份核实际uploads begin项目/身份/SHA/长度、全部原始分块序号/边界/摘要及commit；控制真实后台任务在合法捕获后暂候，逐全部目标核发布前V/P0、无published/原件ref、UI pending/processing且不声称ready，解除屏障后正常处理。后台调度屏障只影响合成测试的开始时机，不替换解析/结果或响应。检查失败取证与观察器正负自检；保留所有已存在目标的完整适用状态。 在普通/全局项目刚选中尚无资料时核网页列表ID全集为空；每轮处理屏障内与发布后从全部真实DOM行提取ID，要求完整集合、数量与唯一性严格等于该项目本轮累积的上传收据ID，不筛除外项目或重复行。第二轮新资料仍pending/processing时逐第一轮旧资料核完整状态/详情及独立全文、全表、原件仍可读取。两项目均完成后再次切换并分别核六份完整网页ID，禁止残留另一项目。 另在两端真实浏览器批传两个Word并持住真实后台处理；分别移除批次首项/第二项，随后放开其仍合法同批资料，再选择新文件上传；保留独立旧已发布对照。

预期与完整观察：[SC1/creator-web-native-upload] Both UI input paths successfully enter creator-native chunk upload and processing for all twelve targets per creator. Current file format, processing status and V/P, published snapshot and latest candidate/retry information are discoverable; previous targets remain unchanged. Same-name files retain separate identities; Local projects remain default-off for Hub document sync. Existing TXT behavior remains covered by compatibility tests. 每端分别保存普通/全局项目上传完成画面，应可见所选项目、各自三份文件名/格式、真实处理状态与版本；保存实际选择/拖入和分块请求轨迹，HTTP逐份核独立正文/表格/原件真值。 同项目第二轮同名上传保留第一轮全部三份原件及资格，不按项目/名称覆盖，也不因第一次新上传改变旧表、处理版本或来源身份。 列表不能漏非首份、重复某份或串入其他项目；待处理阶段不清除或改写已发布旧资料的真实状态和读取资格。 移除项显示等价终态或退出结果行；合法同批任务保持原CID/AID并可完成，上传控件重新可用且新上传成功，全部原文/表/原件及旧对照保持。观察器须反控pending/processing/publishing/成功搭配删除detail，接受等价移除文案与行消失。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC1 / TC-008-stale-management-context — 旧管理上下文不能修改新的候选或发布

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_management.py`、`tests/test_document_formats_replace.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC1/stale-page

操作与输入：保存真实管理页当前V/P、CID/AID/source/HID/epoch上下文；改变一个载体后在新状态重放旧begin/part/commit/source-config/reprocess/删除动作。按各实际合法状态逐独立目标核拒绝及完整状态不变，复用已审management/replacement/ownership节点与E-lifecycle，保留具体响应。

预期与完整观察：[SC1/stale-page] 过期页面的处理版本、Hub身份或epoch不能修改新状态

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC2 / TC-008-docx — Word全部部件与嵌套合并表格检索读取

前置与数据：独立空本机档案和项目；同一明确目录含两份独立生成的有效DOCX、各含正文段落、两个正文表和一嵌套表、横纵合并、页眉页脚、脚注尾注、插入与删除修订及绘图排除对象。生成器的独立真值列出完整部件和单元格集合；原件摘要与mtime冻结。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_parsers.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC2/docx-parts

操作与输入：经现有公开API添加来源并明确refresh；对全部独立部件锚点逐一按项目检索，逐份用其返回reference扩读正文，遍历定位；下载同一reference的原件。

预期与完整观察：[SC2/docx-parts] 两份均可独立命中，无另一文件误用；全部必须文字各出现一次且顺序正确，删除修订不出现；部件及段落/单元格定位准确，不伪造页码。实际下载字节及源SHA/mtime与独立原件相同。

### SC2/docx-structure

操作与输入：对两份返回的全部表格定位分别读取table视图，逐格比对独立真值及合并跨度，并核coverage。

预期与完整观察：[SC2/docx-structure] 每份表格全集和ID唯一性正确，非首表及嵌套表不遗漏，横纵合并不复制主值；表格/单元格正文与位置正确，修订及绘图排除对象明确，不把图片当已理解。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC3 / TC-008-xlsx — Excel全部工作表与单元格、公式缓存和日期

前置与数据：两份独立有效XLSX，各有visible/hidden/veryHidden三个表，实际非空/公式格涵盖共享与内联字符串、数值/布尔/错误、公式缓存有值/空字符串/缺失，日期分别用1900与1904日期制，隐藏行列、合并和只读编辑保护；独立真值定义完整坐标/类型集合。补齐五个已支持结果类型的公式完全缺少缓存节点：数值、布尔、错误、共享字符串、ISO日期，分别在两创建端普通/全局项目独立上传；每份同时保留合法现有缓存对照。另核已存在但无效的数值/布尔/共享索引/日期缓存、未知类型及布尔/共享索引/日期空缓存节点明确失败。数值空节点的既有兼容处理及真实空字符串缓存保持。 更新样本同时改变Main非首格的数值/布尔/错误/有缓存公式/无缓存公式/日期/内联文本，以及Hidden/VeryHidden中的文字和非首布尔/数值格；保留另一文件作旧ref与原件不变负控。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。 另为两实际创建端分别准备非公式共享字符串单元格和公式共享字符串缓存的独立样本，真实共享表有首项与末项；分别使用负索引、上界外索引、非整数与合法首末索引，独立字面真值不来自产品输出。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_xlsx.py`、`tests/test_document_formats_review_boundaries.py`、`tests/test_document_formats_empty_formula_cache.py`、`tests/test_document_formats_missing_typed_formula_cache.py`。 新共享索引补充节点：`tests/test_document_formats_shared_string_indices.py`；它和完整原XLSX/缓存/表格回归合并观察，不替代本TC其他三表/类型/更新等义务。 补充叶子与方法：`tests/test_document_formats_shared_formulas.py`、`tests/test_document_formats_formula_intersections.py`、`tests/document_formats_shared_formula_fixture.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC3/xlsx-cells

操作与输入：经公开来源API刷新两文件；对每类含有效检索词的字符串、数值、布尔、错误、日期、缓存/无缓存公式逐格查询，核各自文档及源sheet/A1定位。空字符串公式无有效检索词，只核结构/缓存不虚构可检索词。对更新样本真实改动全部三个表的非首格并重新refresh，重搜新ref再逐全部坐标/类型/新值核验，同时核另一资料旧ref及原件不变。 另用两份独立XLSX显式声明空白A1:C2合并、仅D5有独立锚点；无A1值节点，保留真实稀疏语义。 对两创建端的非公式普通共享格及公式缓存分别上传上述非法/合法索引样本；非法目标核failed、未发布及按项目检索无命中，合法首末项逐份按项目命中，读全文、精确源表/单元格及原件并核独立真值、身份和版本。 补核共享公式复制：两创建端以独立源定义覆盖单元格/绝对引用、整列和整行范围、Q1工作表名/三维sheet范围、带引号表名、Table1结构表头、字符串与Unicode标识符；从真实公共检索/表视图逐格核复制后的公式及已有缓存。合法交集表达式A1 (A1:A2)不得因函数识别而漏移左侧引用。

预期与完整观察：[SC3/xlsx-cells] 两份身份独立，全部三个表和实际单元格集合/唯一性、坐标、类型、隐藏状态、合并跨度逐项与独立真值相同；更新后无另一格或表混用，原字节与mtime保持。 仅索引string，或首次全量正确但后续仅刷新首表首格的错误实现必须失败；原件下载及源SHA/mtime分别按更新前和明确写入新源后的独立基准核对。 按独立源范围核空白合并仍可从表结构恢复，非空值恰一次且坐标唯一，不要求填满空白矩形或指定唯一编码。 非公式共享字符串值与公式缓存均须拒绝负数、越界及非整数索引，不得使用Python负索引发布其他位置文字；失败不得获得检索/原文发布资格。合法首末索引保持正确文字，公式/已有缓存、定位、来源版本和原字节一致，不能用只修公式缓存的实现通过本项。 复制只移动真正的相对引用；工作表名、结构表头、字符串/标识符保留，$绝对部分保留，整行/整列范围与合法交集均准确。

### SC3/xlsx-formulas

操作与输入：读取所有公式格的公式文本与缓存，保留URL公式但禁止执行或外链读取。逐五个已支持类型核完全缺缓存时的公式/缺失状态，核合法缓存及已存在的无效缓存对照，分别确认可检索读取或明确失败未发布。

预期与完整观察：[SC3/xlsx-formulas] 有缓存的数值/空字符串如实分开显示freshness=unknown，无缓存明确missing而非造值；公式没有执行或网络副作用。完全没有缓存节点的合法公式须保留且missing/value null，不能提前验证不存在的布尔/日期/共享索引而拒绝文件；已存在的无效缓存及未知类型须失败，不冒称缺失。

### SC3/xlsx-dates

操作与输入：分别读取两种日期制的日期单元格及原始序列、格式；核更新前后及其他单元格。

预期与完整观察：[SC3/xlsx-dates] alpha序列45292/1900制为2024-01-01，beta序列0/1904制为1904-01-01；保留原序列/格式及ISO表示，不依赖本机时区，不把其他日期制错误套用。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC4 / TC-008-pdf-mixed — 两份多页混合PDF局部OCR与分离网格

前置与数据：独立项目；两份独立冻结PDF，每份前两页为原生页眉叠加无文字层的清晰中文/英文扫描正文与闭合矩形网格，第一页一张3×2表、第二页两张同列但纵向分离的2×2表，第三页纯原生。真值由独立生成器冻结文字、阅读顺序、页号、正文区域和全部表/格框。实际本地OCR及语言/字体已准备，观察器以允许/拒绝控制绑定guard、输入图像、真实OCR输出与源SHA。 独立真值冻结每页240×216pt显示尺寸。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_pdf_mixed.py`、`tests/test_document_formats_review_boundaries.py`、`tests/test_document_formats_unreliable_pdf_grid.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC4/pdf-mixed-regions

操作与输入：通过实际配置CLI与公开来源API采集两份PDF；逐份按项目搜索、扩读完整内容；按独立真值核全文CER≤1%、每页原生页眉唯一、原生与OCR方法及页/区域、全部表格与格值/坐标/跨度/首内容行上下文，并逐格项目搜索核对应位置。实际下载保存原件核字节/SHA/mtime；查询阶段禁止源文件读取且观察器事件不增加。检查每份实际OCR输入/输出均来自已通过guard的该源，只发生在混合页且输入已遮住原生页眉，纯原生第三页没有OCR。 在read全部文字/表定位、table视图及全部单元格、每次search命中位置分别核对应页真实宽高；用仅后续页宽或高改错、两观察面同错的拒错自检验证。观察器在finally/测试teardown复制原events、每次实际输入PNG、stdout TSV及stderr到持久证据目录，即使业务断言失败也保存；同次自检日志/输入输出也保留。 另核两份单页2×2闭合原生网格，表头原生、下一行两格为清晰扫描值；独立冻结表头/值、整页原件和实际本地OCR。 另用两份嵌入清晰字形但ToUnicode映射为替换符的单页完整2×2表：一份全部格映射不可靠，另一份保可靠原生表头而值映射不可靠。分别在真实OCR配置可用和无配置时采集，按源生成器文字/行列/页尺寸/框与原件核对。

预期与完整观察：[SC4/pdf-mixed-regions] 两份均完整ready、无错误，页序与表内行优先顺序匹配独立源；原生页眉不重复且框位正确、扫描正文与两张分离表均保留，不将OCR平铺文字冒充结构；三张表ID唯一、行列/全部格值/框及读取/检索对应。CER≤1%，关键锚点和金额逐格精确；每个OCR正文非空白码点被正确页/区域定位覆盖；原件与mtime不变，查询读取零回源/新OCR，纯原生页无OCR。 每个返回位置的page_width/page_height均匹配独立源页面尺寸，不能仅比例框正确；早停也保留实际OCR调用和guard原件。 单一2×2结构保留全部四格，heading/表头native、扫描值ocr，各词恰一次且行优先次序正确；不以整表框抹掉扫描格或重OCR原生表头，原件不变。 有OCR时保可信原生片段、只用OCR补映射不可靠的格，单一完整表及全文按源准确，方法可区分；无OCR时只发布可信文字与原生格且状态partial、错误明确，坏映射格标未识别并有原因，不把乱码当native或伪称空白；原件与源指纹不变。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC4 / TC-008-pdf-native — 两份多页原生PDF文字与全部网格表

前置与数据：独立空项目/来源；两份独立冻结PDF，各两页，首页一表、第二页两张完整可见矩形网格表和唯一原生段落锚点。源数据明确全部页/表/格、原生文字顺序与归一化表/单元格框，原件及mtime冻结。独立子进程audit先以已知允许/拒绝调用验证，再阻止并记录任何OCR子进程启动。无OCR配置仍应可处理原生页。 两文档四页分别使用/Rotate=0、90、180、270；源内容逆变换使显示后仍为水平文字/强网格，按显示尺寸冻结位置，含独立原生中文Unicode段落。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_pdf_native.py`、`tests/test_document_formats_review_boundaries.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC4/pdf-native-pages

操作与输入：公开API add→明确refresh→逐份逐页独立锚点项目检索，使用各自reference扩读并核完整文字/页定位/尺寸/归一化框；下载实际原件核SHA/mtime。 对每个独立文件按冻结的页1→页2及每页标题→表格行优先单元格顺序，比较全部锚点在规范文本中的位置；不能只比较词集合、count或同步改过的定位。 对全部四种旋转的显示宽高、每段原生中英文字及每格的旋转归一页框逐项断言，并用忽略/Rotate所得原始轴坐标作拒错自检。

预期与完整观察：[SC4/pdf-native-pages] 两份及其所有页均可命中与读回，独立锚点各出现一次，页号/尺寸及其文本区域正确，非首页不遗漏且不同文件不串内容。 全部文字的相对次序与独立源几何/生成顺序一致；同时倒置两文件的页序或交换后续表格格值位置也必须被拒绝。 旋转非零时保留正常可检索的Unicode文字，全部页/格使用显示方向的左上原点[0,1]框；忽略旋转、错用原始媒体宽高/坐标必须失败。

### SC4/pdf-native-no-ocr

操作与输入：在子进程启动被独立audit禁止/记录且没有配置OCR的环境执行相同原生PDF采集、读取与检索。 另核两份带均匀装饰图且全部正文/表格原生的PDF，以及两份完整扫描底图加可靠完整原生文字层的PDF；不配置OCR且审计禁止其调用。

预期与完整观察：[SC4/pdf-native-no-ocr] 两份完整成功，全部页/表为native、无OCR覆盖或缺失；audit实际启动记录中OCR调用为0，不能吞错后伪报native。 均完整ready且原生正文/全部格值/次序和原件准确，无OCR启动/探测；不因无未覆盖文字的图片产生依赖缺失或partial。

### SC4/pdf-native-grid

操作与输入：从普通read给出的完整表定位取得每页table_id，逐全部单元格读取；按独立行列/单元格文字/页框及首内容行上下文核对。 对同页第二张表的全部单元格也逐格项目检索并核对应页/单元格框，不能只按页取第一张表。

预期与完整观察：[SC4/pdf-native-grid] 每文档完整三表（首页一表、第二页两表）且ID唯一，每表行列及所有格内容、坐标、跨度/区域均匹配冻结真值，普通正文与表格不重复索引；无显式表头时role=first_content_row，不臆定表头。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC4 / TC-008-complex-pdf-boundary — 复杂PDF保留可用内容并如实披露表格能力边界

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_complex_pdf.py`、`tests/test_document_formats_pdf_mixed.py`、`tests/test_document_formats_pdf_native.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC4/pdf-layout-boundary

操作与输入：用已冻结两key的真实borderless、两页含合并且另有独立完整grid、prose控制；逐native正文/原件和检测到的unsupported结构核源位置/partial，核未检测结构明确非穷尽能力声明；实际打开源页和关键画面，不按名称一律拒跨页。

预期与完整观察：[SC4/pdf-layout-boundary] 不支持或实际缺失的结构明确unsupported/partial，不伪造行列。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC5 / TC-008-pdf-ocr — 真实扫描正文、双页中英网格的完整质量与关键标识

前置与数据：显式真实Tesseract5/eng+chi_sim及冻结Noto字体；独立源生成器两PDF各2页，逐页段落、3×2网格、冻结金额和原件。配置前真实组件/读守卫各有已知正负自检；未具材料skip不算通过。 保留原双份双页网格和源真值控制，另由同一冻结材料绘制器生成LOCALSCANGAMMA与HUBSCANGAMMA两份无网格纯正文扫描；标签不是创建端角色，执行范围为共享Local公开入口C1。固定两行源真值、编号73428和金额12345.67、原字节/SHA/mtime与绘制区域在处理前冻结，不从识别输出构造期望；旧debug8原件/失败继续保留。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_ocr_body_quality.py`、`tests/test_document_formats_pdf_ocr.py`。 本轮补充：`tests/test_document_formats_single_column_ocr.py`、`tests/document_formats_single_column_fixture.py`、`tests/test_document_formats_scan_grid_boundaries.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC5/ocr-quality

操作与输入：公开CLI配置chi_sim+eng，然后公开API明确refresh；逐文件完整文本与独立源顺序真值算Levenshtein CER，仅去空白及CRLF；核全部页/表集合唯一性，逐页每格text/行列/页/区域和项目搜索精确定位。另下载每份原件逐字核对并持久化。 对两份无网格纯正文各自明确捕获、项目查询及全篇读取，按同一CER规则和预冻结关键编号/金额核对，再核逐行页码/来源区域及原件。原双页网格全部检查仍同次执行；纯正文不要求伪造网格。 增补两创建端普通/全局各两份3×1清晰扫描表及3×2正控；同一48px印刷字体/完整网格另放入较宽页面成为280px宽/2480px页宽的窄表，仍逐源全部文字/格/页尺寸/框/关键金额/原件核对。为修改布局筛选保留不完整内分隔线不能折成少列的图像控制，及框形汉字不冒表、含文字单格框的识别控制；不把这些纯几何回归冒充完整OCR或平台业务。

预期与完整观察：[SC5/ocr-quality] 每文件CER≤1%，全部预冻标题/格值与金额完全正确，两页两表每格齐全不重复不串档，OCR表格不是扁平正文，首内容行上下文明确。 两份纯正文的每一份同样CER≤1%，关键编号/金额逐字正确可被检索；标签中的LOCAL/HUB不被当作不同执行身份的证明。 完整清晰单列表和窄表不能因列数/页面占比被扁平化；布局识别保护普通文字，不将残缺内部边界猜成更少列。

### SC5/ocr-provenance

操作与输入：核全部页定位方法/有效置信和归一化区域、原SHA/mtime；原件、真值和实际原件下载落入附件；查询期间父子源路径守卫记录空。

预期与完整观察：[SC5/ocr-provenance] OCR方法/区域/置信可复核，原字节/mtime不变且查询不重新打开来源。无出网/组件下载的完整观察另由scope-network与正式E/H承担。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC5 / TC-008-ocr-failure-boundaries — 真实OCR依赖、页预算与取消失败边界

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_active_source.py`、`tests/test_document_formats_configuration.py`、`tests/test_document_formats_ocr_page_limit.py`、`tests/test_document_formats_ocr_timeout.py`、`tests/test_document_formats_retry.py`、`tests/test_document_formats_watchdog_health.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC5/ocr-failure

操作与输入：从原retry/配置/active/watchdog与新增真实30s页/50页节点取完整错误族原件，结合E/H实际组件不可用/权限/服务身份和恢复。逐缺引擎/语言/真实权限/坏配置/超时/取消的适用状态核保留可用范围partial或整任务failed/null、旧全套不变及saved CID恢复；不得以validation stub或raw-open取消冒OCR在途。

预期与完整观察：[SC5/ocr-failure] 缺引擎、语言、权限、坏配置、超时或取消明确失败或partial；全任务预算或监督失败不得发布半成品。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC6 / TC-008-direct-index — 选择项目成套同步创建端结果并直接索引

前置与数据：独立本机/认证Hub公开HTTP TestClient夹具；允许项目有DOCX/XLSX/nativePDF/OCRPDF各2份真实创建端处理与已保存规范结果，私有项目有另一独立Docx。真实OCR/冻结字体明确准备；未准备则skip不作证据。创建端规范结果字节是本同步契约的权威值，原件语义解析另由已有对应TC按独立真值验证；本候选仍按独立raw/锚点绑定每个创建目标。 另加入两份实际创建端partial PDF：页1独立原生锚点，页2扫描图像的目标页面光栅超过16MP，创建端已知范围/错误和partial状态冻结。空内容成功的无正文命中/原件引用路径由既有计划TC-008-empty-original另验，不以本候选声称覆盖。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_remote_original.py`、`tests/test_document_formats_sync.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC6/selected-complete

操作与输入：冻结全部10份创建原件/结果SHA、完整metadata/版本和独立锚点；先默认关闭无Hub命中，再显式允许A/拒绝B。经真实公开API同步，并核认证Hub项目范围每个稳定origin唯一、内容/处理版本、结果/原SHA、完整text/location/coverage/profile和全部表/格、实际原件下载；重复同步仍各自唯一，私有正文/文件名/原件不进入出站请求。 首次和重复后均核两份partial的published_snapshot.status与创建端partial一致，coverage/errors、原件/结果SHA/正文/表保持，不拒收partial或冒报ready。

预期与完整观察：[SC6/selected-complete] 只同步允许项目，完整10目标/身份/表集合和每份权威规范结果逐字/结构一致，原件下载逐字且SHA匹配；不能双方一起用第一份或混原件/结果。没有选择的B不上传。 合法ready与partial两前状态分别可接收，partial标识不得改成ready。

### SC6/receiver-zero-processing

操作与输入：创建端处理已完成后，原路径读守卫、内容_scan/process、所有可选读取库导入、任何子进程和外部socket均设独立拒绝/记录；Hub合法协议通信仍由认证HTTP TestClient传输，核完整索引和精确读取成功且所有拒绝记录0。

预期与完整观察：[SC6/receiver-zero-processing] 接收、索引、检索、读表/原件期间不解析/渲染/OCR/模型请求/回源。该进程内C1夹具不是HTTPS、无依赖安装或独立设备进程证明，后者保留X/E/包门。

### SC6/offline-original

操作与输入：冻结创建结果后删除10份源文件，不再refresh；同步和后续Hub查询/读表/下载均不能打开这些旧路径。

预期与完整观察：[SC6/offline-original] 保存合法资格的完整缓存结果不依赖原路径，原件和正文可读；实际创建端进程离线/跨OS由E/X验证。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC6 / TC-008-base-hub-received-results — 基础Hub直接消费完整缓存且不依赖在线创建端

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_remote_original.py`、`tests/test_document_formats_sync.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC6/base-hub-and-offline-process

操作与输入：使用最终X每个方向真实独立base Hub接收环境，核未安装处理依赖/OCR/语言、禁止调用正负控；合法同步完整原raw/canonical后实际停创建端，从该接收档案逐全部来源结果text/table/info/raw核原SHA/结构与source产物相同。E/C1仅作各自直接索引旁证。

预期与完整观察：[SC6/base-hub-and-offline-process] 接收端不解析、渲染、OCR、模型分析或打开源路径，无处理依赖时仍精确保留原结果并可检索、读表及下载原件。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC6 / TC-008-distinct-device-origins — 同名同字节的两个真实设备保持独立资格

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_distinct_origins.py`、`tests/test_document_formats_sync.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC6/separate-origins

操作与输入：运行真实双Archive/device同项目数字ID/名称、文件名/raw/canonical/V/P全相同的G14路径；两端Local/federated仍两个origin，撤第一与同byte新source后第一旧ref不复活，第二旧ref全text/table/info/raw有效；核真实producer/store及cleanup。

预期与完整观察：[SC6/separate-origins] 仅获准的本机项目同步完整原件与规范结果；不同设备/档案身份同名同字节仍独立。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC7 / TC-008-hub-refresh-reads — Hub真实路径刷新处理期间旧有效档案仍可检索和逐份读取

前置与数据：独立source-backed Hub HTTP进程和真实Hub CLI指向同一专用smm-hub.sqlite3，使用macOS普通身份和合成来源，不操作日常服务。Hub自有普通/全局项目各有两份独立ready DOCX和两份partial PDF控制资料，均有独立全文/全表/原件及完整origin/V/P真值和已有引用；另每项目待刷新来源含DOCX/XLSX/原生PDF各两份独立目标。明确配置本机已准备组件。真实子进程audit只在document_worker带task-token读取对应已保存raw SHA时设置可释放屏障，保留PID/argv/身份和正负自检，不伪造状态或解析结果。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_hub_refresh_reads.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC7/hub-refresh-read-availability

操作与输入：对每个项目从真实CLI明确refresh新来源；逐每个目标等待实际内容worker在保存原件读取处进入屏障，在释放前通过真实认证HTTP检索并逐份读全部旧控制资料的全文、所有表格、原件信息及实际原字节，并读取来源/文件状态。为真实请求完成设置有界等待，保存是否在释放前完成；finally无论成败均释放所有屏障、回收CLI/HTTP进程后再作业务断言。继续到全部目标，最终逐目标核新内容/所有表及原件，并核所有源字节/mtime不变。

预期与完整观察：[SC7/hub-refresh-read-availability] 每个旧ready/partial控制资料在全部12个实际处理屏障期间均可正确检索、同引用读取全文/全表/原件并保持独立源身份、V/P与字节，来源/文件状态也可返回，不等待内容worker释放或完成；不得用保护冲突/临时不可用冒充通过。所有目标随后由真实处理完成并可检索、读回独立源结果和原件；不能只处理首个目标。测试屏障及服务/进程均完成明确清理。该项只验证处理期间读取/状态可用，不将现有服务任务队列、写控制取消/旧任务晚到、完整SC7/E/H/X认领通过。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC7 / TC-008-managed-update-replay — 两端更新提交丢回执后的同身份重开及过期拒绝

前置与数据：隔离的真实Local/认证Hub HTTP前景进程；普通/全局项目各两份独立DOCX，同项目两个适用目标，共四个目标，源定义全文、完整两格表及原件SHA固定。先发布V/P1，再以实际待处理队列屏障保持合法新原件已提交但尚未处理，屏障释放仍调用原处理器，不伪造结果。仅C1更新协议，不认领网页上传/E/H/X或其他格式/恶意输入完整组合。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_update_replay_c1.py`。 补充叶子与方法：`tests/test_document_formats_managed_capture.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC7/managed-update-replay

操作与输入：对每端每份分别提交同格式更新，以提交前显示的V/P/来源revision/CID/AID绑定唯一submission_id；保存200作为服务端已接收事实，模拟调用方未持有回执，从相同begin请求恢复，核相同upload_id、完整已收块/committed，重复当前同字节分块仍幂等、异字节同位置拒绝，再commit取得同文档/CID/AID及真实pending状态；原V/P1仍可查全文/表/原字节，控制资料不变。释放真实屏障，处理完成后再以原begin/commit重放，核仍同CID/AID，V/P2且ready；重复当前同字节分块仍幂等，无新文档/捕获/尝试/任务，逐字全文/全表和实际下载等于自身独立V2真值。另以同提交身份异SHA/长度拒绝。随后合法V3成功并保存完整状态，再发旧begin/part/commit均拒绝且不改V3或其他资料；移除后同请求仍不能复活。每份保留原请求响应、任务屏障事件/真实PID、独立输入及状态前后、清理。 逐目标以另一个未关联项目检索同一独有锚点须零命中，已成功换版后旧V1引用须拒绝。当前验证项沿用原ID，活动声明迁移到tests/test_document_formats_update_replay_c1.py；原test_document_formats_update_replay.py低层聚焦回归与material/state/settle函数保持不变，不删旧检查，新增C1文件包含原全部行为并扩充同项目目标与负控。 增补两端普通/全局各两份受管DOCX，在公开CLI明确纳入同一管理副本为第二来源且保持连续授权后，以不同submission及当前比较值再上传同原字节；分别保持profile或改变语言配置revision，核新CID/AID、真实worker及attempt/result/snapshot配置成套一致。同profile同结果不虚增P；新配置真实产生新P并拒旧版本引用；再以同一提交begin/commit恢复，核原回执与全部领域状态/worker数幂等。

预期与完整观察：[SC7/managed-update-replay] 同一合法已提交更新不因自己的新CID/AID或成功换版让自身原CAS过期而无法恢复；幂等回放只适用于当前仍合法的自身回执，不能借此越过后续更新、移除或异载荷，不能产生并行任务、重复保存/换版或混用两目标。 不同合法上传提交不能借另一来源授权复用旧采集或将旧结果标成新配置；路径无变化refresh例外不得扩展到显式上传。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC7 / TC-008-managed-upload-restart — 真实创建端进程重启续传并续办合法等待任务

前置与数据：当前Mac普通UID独立Local/Hub前景档案，真实创建端处理、真实OCR配置及固定font。普通/全局项目各有两个独立适用目标，不以skip当通过。原半传/等待捕获恢复四DOCX目标保留；新增每项目partial PDF/empty-success DOCX/旧ready DOCX加新候选pending三状态各两份，共12份每创建端，材料/真值先定义。只对真实managed run_pending入口持可释放的测试准备屏障，不伪造处理结果或业务状态；本项是共享C1，不代实际运行中worker恢复或E/H/X。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_upload_restart.py`、`tests/test_document_formats_upload_restart_c1.py`、`tests/test_document_formats_managed_acceptance.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC7/managed-restart

操作与输入：四份各先传一块，正常停止实际服务并确认进程/监听退出；重启同档案，按原submission/binding开始，核相同upload_id与准确已收块，再补剩余块。commit写入真实等待CID/AID，后台在屏障暂停，逐四份核V/P0、pending、published=null和无原件资格；停止实际服务并移除管理副本路径，保留已捕获raw。去掉屏障、重启同档案，逐四份等待真实处理完成，核原CID/AID不变、首次V/P1、独立正文及所有表/原件SHA，各自普通/全局项目准确。再次提交同upload恢复回执，核相同document_id/CID/AID与当前ready状态，且无重复资料；正常重启完成档案，旧有效refs仍可精确读回，查询不回源或重新处理。保存实际请求、stdout/stderr、启动PID/创建时间/清理以及原件下载。 每个项目两份不同正文/表格/原SHA但相同显示名，逐项目核全部ID集合恰为自己的两份；对每一目标核错项目不召回、实际原件逐字下载与完整独立表格行列跨度，防只首目标/同错。 逐每端两项目各两目标保留未commit半传续传、合法pending捕获恢复；每次列表核长度/唯一ID/项目全集，读独立完整源文字、规定正文顺序、全表全部单元并冻结重启前后完整结果，下载原SHA。另实际发布partial/empty-success/ready旧版本，停止后带真实等待屏障启动，给每个ready目标提交不同新CID；核旧发布+pending共存，真实再停启仍持屏障且删除/拒绝源路径，旧ref完整文本/表/原件保持。解除等待后仅合法新候选成套发布，旧ref拒绝，partial/empty仍保持；再次真实稳定重启逐份原ref内容不变且零解析、无源打开。旧text/table/original-info/download拒绝逐请求完整业务状态不变；最终稳定重启和读取启用真实禁止处理/子进程守卫，先核全程无事件再以独立正负控制确认守卫有效。空文档按已有original-info/原件契约及text_length=0验证，不制造无效的[0,0)正文请求。 所有前置状态在每次重启均核latest_attempt保留：未变partial/empty及初始ready整项与重启前逐字段相同；replacement在等待重启、恢复完成及稳定重启均核原提交回执的CID/AID、冻结config_revision、created_at保持，终态只允许原pending转ready并写finished_at，发布CID必须是同一原候选。DOCX正文source-defined全部12单元从首段title起顺序正确；移首段、交换、重复、遗漏或多字均拒绝。 原始四DOCX首次pending亦在屏障下冻结完整latest_attempt，独立核默认config_revision=0及非空created_at；恢复及稳定重启核CID/AID/config_revision/created_at逐字段保留，正文profile配置同为0；新增状态矩阵为配置1，不能代替默认配置0的核对。 另对两端真实HTTP进程在原字节commit后但领域登记前、领域事务落盘但accept记账前、accept后响应前分别按实际PID/ctime/argv核身份并hard kill；不启动内容处理伪造结果。

预期与完整观察：[SC7/managed-restart] 未commit传输可恢复确切块位置，不把重启当成功或重做新资料；已合法捕获且仍有授权的等待任务由创建端启动后从保存字节续办，不能永远pending或打开已删除副本/外部路径。丢失或重放提交回执不会增加资料、改CID/AID或把已ready报告为未处理；完成后普通重启不重解析已发布资料，旧有效ref和原件维持。只涵盖等待状态，不以本例认领正在运行任务终止/恢复、全部异常预算/资源/恶意输入、HTTP TLS、浏览器或E/H/X。 全部适用目标而非首个正确；partial/empty/旧发布加pending均能重启保留，同一原件文本与表格前后逐字逐结构相同，待办不丢且不得借源路径重扫。 领域未登记的原件可随pending身份TTL回收且不造资料；领域已落盘的CID/原件与队列独立保留，重启可发布并完整读取，过期pending nonce仍拒绝；已经accept的当前回执可幂等恢复，旧独立对照不丢。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC7 / TC-008-processed-bundle-validation — 原件与规范结果完整绑定后才成套发布

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_processed_acceptance.py`、`tests/test_document_formats_processed_binding.py`、`tests/test_document_formats_processed_boundaries.py`、`tests/test_document_formats_processed_capacity.py`、`tests/test_document_formats_processed_crash.py`、`tests/test_document_formats_processed_manifest.py`、`tests/test_document_formats_processed_transport.py`、`tests/test_document_formats_received_validation.py`、`tests/test_document_formats_transfer_recovery.py`、`tests/test_document_formats_transfer_recovery_controls.py`、`tests/test_document_formats_uploads.py`。 本轮补充：`tests/test_document_formats_received_headers.py`、`tests/test_document_formats_received_merges.py`、`tests/test_document_formats_received_merge_pointers.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC7/complete-bundle

操作与输入：在processed完整binding/body/chunk/manifest/received-validation各完整矩阵核raw+result同一捕获及V/P；未完整冷成员每view/raw均拒绝，完整后规范包、全文/全表/原件独立真值吻合，控制全部保持。

预期与完整观察：[SC7/complete-bundle] 成套原件/结果完整前不可检索、读取或下载；少块、坏摘要、伪造定位/单元格、异载荷重放明确拒绝。

### SC7/remaining-bundle-validation

操作与输入：联合processed binding、boundaries、manifest、received-validation已审矩阵，逐nonce/捕获、摘要、正文、定位、cellID/结构与同提交异payload实际请求及不可混用状态；以全部自然矩阵原件组成一次完整当前结果，非单variant覆写。 增补两份旧有效发布快照与合法下一版，对header_rows字符串/数值/bool/对象/null、非整数/零/越界行数组的成套包重算全部摘要后，逐认证ASGI begin/part/commit核结构拒绝、旧ref及全文/表/搜索/原件保持。缺省/[]/合法首行及后续行数组可成套提交发布并准确读取；保存全部baseline/next/恶意包原字节、canonical结果及声明，接收端不得解析原件。另对两份非空伪合并续格去除跨度、更新全部合法摘要，逐commit要求4xx且旧引用/全文/全表/原件完整保持；合法真实横跨主格的None/空串续格可省略跨度，均能接收发布并按主格原跨度检索。 另对非空格的空对象/空数组标记及非法续格指针（非对象/缺字段/非整数/越界/自指/无主格/主格不覆盖）更新全部传输摘要后，逐两独立目标要求4xx，并核旧两份完整状态/旧ref/全文/全部表/原件及合法下一版；普通无标记的缺省/null/空串/false/零，以及真正空主格和None/空串续格按原合法语义发布读取。保存每次实际raw/canonical/声明，接收只核结果内部结构而不解析原件。ASGI不冒真实socket/TLS。

预期与完整观察：[SC7/remaining-bundle-validation] 成套原件/结果完整前不可检索、读取或下载；少块、坏摘要、伪造定位/单元格、异载荷重放明确拒绝。 错误表头结构不能替掉可用快照或让后续表格/命中该表的搜索400；非空伪续格不能发布导致命中搜索HTTP500；正常元数据仍支持同一协议。 Python/JavaScript真假不同的空容器不能让已接收的非空格在网页消失；有效续格必须指向范围内存在且覆盖其坐标的真实主格，合法空主格及旧无标记表示继续可用。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## TC-008-completed-result-current-owner — 共享完整自然业务，适用SC7,SC8

同一TC只有本完整步骤段。每次当前结果合在一起核以下全部scene检查/全部适用矩阵原件，不以两次局部结果覆写累加；同一真实CI原件可按精确定位给两个scene引用。

### SC7 / TC-008-completed-result-current-owner — 真实结果晚到不能改变新的捕获、尝试或授权

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_concurrency.py`、`tests/test_document_formats_active_source.py`、`tests/test_document_formats_config_finalization.py`、`tests/test_document_formats_late_pause.py`、`tests/test_document_formats_late_refresh.py`、`tests/test_document_formats_late_removal.py`、`tests/test_document_formats_late_result.py`、`tests/test_document_formats_late_source.py`、`tests/test_document_formats_late_source_revocation.py`、`tests/test_document_formats_management.py`、`tests/test_document_formats_replace.py`、`tests/test_document_formats_same_profile.py`、`tests/test_document_formats_shared_qualification.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC7/remaining-late-actions

操作与输入：汇齐已完成真实result门的heirs、remove、continuous/last/source-revision/new-refresh/pause变体；逐CID/AID/当前授权、原queue payload及新待办完整核旧结果/旧请求不能覆盖或清票；控制与源guard独立。

预期与完整观察：[SC7/remaining-late-actions] 旧捕获、处理、配置、控制或回执晚到不能覆盖新状态或清新待办；处理和网络不长持数据库/控制锁。

### SC7/stale-atomic

操作与输入：用completed-result当前owner、processed绑定/回执恢复和原配置/管理CAS矩阵完整核同一当前快照；旧CID/AID/config/source/control/receipt晚到不改变发布/清新ticket，不靠事后补偿通过。

预期与完整观察：[SC7/stale-atomic] 旧捕获、处理、配置、控制或回执晚到不能覆盖新状态或清新待办；处理和网络不长持数据库/控制锁。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

### SC8 / TC-008-completed-result-current-owner — 真实结果晚到不能改变新的捕获、尝试或授权

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_concurrency.py`、`tests/test_document_formats_active_source.py`、`tests/test_document_formats_config_finalization.py`、`tests/test_document_formats_late_pause.py`、`tests/test_document_formats_late_refresh.py`、`tests/test_document_formats_late_removal.py`、`tests/test_document_formats_late_result.py`、`tests/test_document_formats_late_source.py`、`tests/test_document_formats_late_source_revocation.py`、`tests/test_document_formats_same_profile.py`、`tests/test_document_formats_shared_qualification.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/late-publish-after-result

操作与输入：复用真实已完成result门全部heir/remove/source/pause/refresh节点，释放旧结果前后逐旧全套/新heir、完整表/原件/queue与持续授权；按原语义允许旧job合法terminal done或failed且payload不变。

预期与完整观察：[SC8/late-publish-after-result] ready及partial前状态均遵守更新、同原件同profile幂等、处理版本变化、暂停、撤回、共享授权和同字节恢复规则。

### SC8/remaining-active-other

操作与输入：合取原active-source原有raw-open控制及新真实completed-result的newCID/newAID/source/refresh变体；两端逐全部独立目标/完整当前状态、槽位、源guard和下一合法任务，不把某一门的结果扩所有在途分支。

预期与完整观察：[SC8/remaining-active-other] ready及partial前状态均遵守更新、同原件同profile幂等、处理版本变化、暂停、撤回、共享授权和同字节恢复规则。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC7 / TC-008-processed-transfer-recovery — 已保存完整快照在传输中断与重启后合法恢复

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_concurrency.py`、`tests/test_document_formats_processed_acceptance.py`、`tests/test_document_formats_processed_binding.py`、`tests/test_document_formats_processed_boundaries.py`、`tests/test_document_formats_processed_capacity.py`、`tests/test_document_formats_processed_crash.py`、`tests/test_document_formats_processed_manifest.py`、`tests/test_document_formats_processed_transport.py`、`tests/test_document_formats_received_validation.py`、`tests/test_document_formats_transfer_recovery.py`、`tests/test_document_formats_transfer_recovery_controls.py`、`tests/test_document_formats_update_replay_c1.py`、`tests/test_document_formats_upload_restart.py`、`tests/test_document_formats_upload_restart_c1.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC7/remaining-receipt-restart

操作与输入：复用真实processed prefix/full/manifest中断、已接受丢ACK、进程重启、fresh sender TTL续传和domain前后hard-exit矩阵；逐原已保存raw/result、原提交资格、有限新nonce与收据pending/accepted及cold视图不可读→完整可读，旧过期nonce仍拒绝。

预期与完整观察：[SC7/remaining-receipt-restart] 丢回执、重启及重传幂等，不增加资料，不混用新旧包。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-active-source-removal — 真实在途缓存重处理保留连续来源，移除最后授权取消且旧任务不能恢复

前置与数据：本轮macOS普通账户的独立Local和认证Hub前景HTTP服务及真实创建端CLI；每端普通/全局各含ready DOCX和partial PDF各两份独立目标，另有无关控制资料。每份目标有文件来源及独占子目录重叠来源，已发布同一CID及有资格原引用；partial用原生文字页+实际像素超限第二页获得。明确重处理保存CID，测试自有sitecustomize仅在真实document_worker首次打开该raw SHA时持有可释放屏障，不改解析结果、业务返回或监督预算。原路径删除且源读拒绝探针启用；屏障及源读拒绝须实际正负自检。不是新原件替换、配置变更或完整平台服务矩阵。 测试先在两端明确配置真实OCR并核ready，保留像素超限partial语义；本轮所有缺口已获继续修订/执行/独审授权。Hub worker归属已验证的同档案服务PID/创建时间，Local归属真实CLI；同令牌独立watchdog一并严格登记并等待退出，五秒预算不变。旧重试与每一条旧text/table/original请求分别核完整文档/Hub接收/处理ticket业务表前后不变，不只比较HTTP拒绝状态。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_active_source.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/active-overlap-retained

操作与输入：逐目标启动真实CLI保存字节重处理；从原始屏障记录核实际worker PID/创建时间/所属任务令牌、raw SHA及processing尝试CID/AID，核实际监督租约。移除该目标第一个来源；在屏障未释放时核同一worker仍活、原CID仍获另一连续来源授权、旧全文/所有表和原件逐字正确且无源打开。

预期与完整观察：[SC8/active-overlap-retained] 移除单个来源不取消仍有原授权连续有效的处理，不新开源文件或更换CID；其他目标及无关资料保持可读。

### SC8/active-last-auth-cancel

操作与输入：在同一真实worker继续持屏障时移除该目标最后来源，记单调时钟。独立观察实际树全部退出、原尝试终态及活跃租约释放；以同一原文真值核其余合法资料仍可查询/完整读取。

预期与完整观察：[SC8/active-last-auth-cancel] 失去最后授权后5秒内取消原树、记录非processing终态且释放槽；目标旧全文/表及原件引用退出读取，旧发布物理保留不等于读权；不能仅从父CLI结束推断worker树退出。

### SC8/active-stale-replay-slot

操作与输入：移除后释放原屏障，提交移除前CID/AID/V/P重试及读取旧所有引用，核业务表不新增尝试/版本，不恢复被删来源。随后明确重处理仍合法控制资料，核新实际worker成功、保存原件/支持正文与全表正确。逐每个适用目标重复。

预期与完整观察：[SC8/active-stale-replay-slot] 已取消任务及旧请求不能复活移除资料或覆盖新状态；槽可继续处理合法任务；失败finally保留实际stdout/stderr/监督/门身份及清理，只处理本任务核实的进程。真实结果已生成后的晚到发布竞态另列缺口，不由释放已退出worker的屏障证明。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-cached-inflight — 合法缓存重处理在途仍可读旧发布快照

前置与数据：独立本机项目/来源包含两份ready Word及两份有明确已知缺页的partial PDF，各自原件/真值/已发布V/P=1完整冻结；另有未重处理Word控制资料。明确配置真实本地OCR，首次采集配置R1；外部原文件在合法采集后删除，不再refresh撤销资格，随后明确配置R2但不自动处理资料。每次从公开files当前retry_target通过实际CLI子进程发起一份明确缓存reprocess；仅在该进程真实监督器调用前以私有信号文件屏障暂停，并安装跨进程原来源路径读取审计，不替换处理输出。余下真实任务在查询守卫退出并释放屏障后执行。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_inflight.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/cached-inflight

操作与输入：对两份ready和两份partial逐份经SPEC B4规定的真实CLI reprocess命令进入屏障，核当前合法CID保持、独立新AID在途且旧published V/P仍1。查询阶段禁止回源/解析/进程/外联，逐份用自身旧ref进行搜索、text/table/original-info/原件读取；对照独立全部源锚点和冻结完整旧规范结果/表字段/原件SHA，核请求目标、同状态另一份及控制资料均仍正确可读，完整业务状态在查询前后不变。退出只读守卫后释放屏障，实际处理R2完成；核同原件V1、P递增为2，ready/partial与覆盖仍准确、新AID完成、旧ref拒绝而新ref可精确读新profile/结果及同原件，未处理其他资料的旧ref/V/P/正文不变。

预期与完整观察：[SC8/cached-inflight] 合法缓存reprocess的在途阶段不撤掉仍有资格的旧整套快照，其他资料不阻塞/串版本；查询无来源/处理副作用。原配置变化不自动改已有发布，明确任务成功后才原子换处理版本，缓存重试不要求重新打开已离线源。四个适用目标分别验证，不用首次失败或网页替换/路径refresh失败代替。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-first-failure — 真实OCR失败后按各自保存CID重试

前置与数据：明确准备真实本地Tesseract5/eng+chi_sim/冻结字体；无OCR配置的独立Local项目/目录有两份无文字层清晰扫描PDF（ALPHA/BETA独立原件）和一份已可发布DOCX负控。真实OCR资产及跨进程原路径读守卫各有已知正负自检，原件/实际下载持久化到本轮附件。未配置真实组件的普通回归明确skip，不能用skip作E/H或本用例通过。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_retry.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/first-capture-failure

操作与输入：明确refresh后逐两份失败PDF核published=null、V/P0、failed尝试及独立CID/AID/原SHA。配置真实OCR后核两份尝试未自动重做，删除外部源路径并启用父子进程原路径读守卫；逐份提交各自retry_target，经项目搜索及真实原件下载核独立文字/原SHA。同时核另一失败目标仍独立和DOCX负控原引用/文本/版本仍有效。

预期与完整观察：[SC8/first-capture-failure] 两个失败目标均可独立管理、恢复后分别只从各自保存字节成功，初次成功V/P1、原CID不变、尝试AID更新，完整文件集合不被单文件重试截断；另一文档不得串原件/正文或失效。源路径读取/启动参数传源路径均为0，两个输入及实际下载字节均可回收。

### SC8/stale-authorization-budget

操作与输入：在两失败目标均仍合法时，用另一目标合法CID配当前文档/AID；成功后再以原AID及当前V/P提交旧请求，逐一核完整管理状态不变。

预期与完整观察：[SC8/stale-authorization-budget] 交叉文档CID和过期AID均拒绝、不新增尝试或修改资料。其他授权撤销、生命周期及来源预算边界由后续各自TC补齐，不在本用例声称通过。

### SC8/remaining-first-capture

操作与输入：保留原first-failure目标和E-lifecycle真实首次OCR依赖失败，核published=null/V=P0、当前files/library/retry CID/AID及保存raw；恢复配置后只处理合法同CID，不新开原路径。

预期与完整观察：[SC8/remaining-first-capture] 首次合法捕获处理失败时published为空、内容/处理版本均0，files/library提供当前合法CID/AID和重试目标；恢复配置后仅使用保存字节重试。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-gc-read-sharing — 并发查询读取回收元信息不使合法更新失败

前置与数据：独立档案的既有回收元信息；真实文件系统和实际Snapshots._gc_read读取者。普通并发读取短暂持有真实句柄，独立写者沿现有atomic_json替换完整新一代；门控只观察读调用，不改文件共享标志、不伪造PermissionError。Windows专属互斥共享语义控制以实际NTFS句柄验证；其他OS同组件路径另跑。此项是共享组件回归，不认E/H完整业务。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_gc_read_sharing.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/metadata-read-publication

操作与输入：对archives/owners/retired三类实际元信息逐一门控真实产品读句柄，写者并发替换；在原有有界时间内自动释放读门，允许实现短暂等待。核本次读返回完整旧代、随后读返回完整新代，写者无产品自有读取引发的访问拒绝，身份/原JSON完整集合及非目标文件不变。Windows另用第三方不共享delete的真实文件句柄验证OS确实能拒绝替换，拒绝不被吞掉或误改成成功。

预期与完整观察：[SC8/metadata-read-publication] 合法查询与更新不互相造成失败或混合JSON；不要求写入必须在门释放前完成，允许有界串行策略。真实外部访问拒绝仍明确失败且保留旧值。公开网页更新原件及失败新CID/旧发布版的集成行为由已有web-ready-management和后续真实Windows回归承接，不以本组件红灯代替整条用户链。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-managed-replace-retry — 两端网页原件替换失败保留旧发布并准确重试最新候选

前置与数据：独立Local/Hub档案，分别配置合成Hub连接/认证但不授权文档同步。每端普通/全局项目中准备两份ready原生PDF及两份有明确缺页的partial PDF，另有非更新Word控制资料；四PDF各原字节/独立正文表格及规范结果全套冻结。两端OCR配置初始revision0未配置；新替换均为同格式完整合法扫描PDF，含各自独立清晰英文锚点及价格，预期因缺OCR处理条件失败而可缓存重试。真实Tesseract5/eng+chi_sim及冻结字体已部署、运行条件先检查，不造真实服务器数据。每份的当前稳定项目/文档、V/P、source_revision、CID/AID取公开列表；仅走本端uploads分块管理入口。 本新增TC只覆盖PDF管理替换；DOCX/XLSX更新、真实网页、全部源资格/取消/资源/平台仍独立验收。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_replace.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/replacement-preserve

操作与输入：逐端逐四个目标以当前document_id、expected_version、expected_processing_version、expected_revision及当前capture_id/expected_attempt_id提交同格式替换。分块阶段核旧成套仍可读；commit后同document_id、各自新CID/AID，latest failed而published旧capture/V/P及ready/partial仍不变，retry_target指新SHA/CID/AID和旧V/P。逐份old reference查读完整文本/表/原件、对照独立旧真值与原SHA；控制资料整套不变。重复当前替换commit不得新建候选或重做失败尝试。随后只经创建端实际CLI按刚见revision配置已部署OCR，核配置不自动改变任何资料。删除各管理副本、启用父子进程原路径读守卫，再从每份公开retry_target调用本端实际CLI reprocess，核只处理同一新CID并新建独立AID，成功后V/P各2、原SHA为新扫描输入、OCR文字按独立完整输入（仅去空白比较）准确，旧引用text/info/table/原件均拒绝、新ref可精确读新原件。每次均核其他目标状态、旧/新已发布版本及控制资料不被串改。

预期与完整观察：[SC8/replacement-preserve] 旧ready和partial两类动作前发布状态各两个目标在两端独立成立；失败不占新发布版本、不让新原件配旧结果，也不能回退重试旧CID。成功前旧整套有资格，成功后新整套原子换版且旧ref不转新内容。新任务只用保存新原件，不打开已删除路径；各目标CID/AID唯一并保持正确归属。非目标的旧/新快照和控制资料保持。

### SC8/managed-replace-compare

操作与输入：在新候选失败且Pub V/P仍1时，以当前数据为基线分别改变单项：旧或其他有效CID、旧或其他有效AID、未来内容/处理/来源版本、另一稳定项目键、另一同项目合法PDF document_id，以及Hub错误HID/epoch；每次使用新submission_id，其他字段保持当前合法，期望begin拒绝且完整文档业务状态与传输预约/已收内容不变。同格式约束另以不同扩展名拒绝，不登记新candidate。过期页面的旧完整比较值和旧initial upload回执也不能替代最新候选。

预期与完整观察：[SC8/managed-replace-compare] 创建端所有当前身份/版本绑定均实际验证，不能只校验首目标或依靠另一同时无效参数掩盖缺失；拒绝不创建新候选/清理新待办或复活旧资料，Hub投影与跨格式管理边界仍由各自后续TC补齐。

### SC8/remaining-web-replace

操作与输入：使用原managed replace/retry与E-lifecycle真实网页替换失败，保存旧published与新失败CID并存；从真实retry_target只恢复新原件，成功前旧全套稳定、成功后旧ref拒绝，另资料控制不变。

预期与完整观察：[SC8/remaining-web-replace] 网页替换失败保留旧发布与最新失败候选，重试只处理新候选，成功前旧资格仍可读、成功后旧引用拒绝。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-refresh-missing-auth — 明确刷新缺失文件后撤销该来源捕获授权，重叠来源保留及最后授权失效

前置与数据：每个创建端独立档案；本轮为macOS普通用户的真实Local/Hub CLI与HTTP。每端普通/全局各一项目，每项目ready DOCX与partial PDF各两份独立文档，全部用真实来源刷新采集，并由第二重叠目录来源采集同字节；另有无关项目控制资料及跨项目空搜索。partial由多页PDF原生页成功、第二页实际超过位图预算获得，不伪造解析输出。两个来源原目录持续存在；删掉测试文件后只明确刷新其中一来源，稍后再刷新另一来源。只验证明确未发现文件，不将不可读/来源配置变更或其它生命周期条件认领通过。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_missing_auth.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/overlap-auth

操作与输入：先逐全部目标核源真值、完整origin/版本、全文/所有表及原件；删除其合成源文件，只刷新主来源。保留重叠来源尚未刷新这一动作前状态。逐目标从files取合法retry_target，通过真实创建端CLI重处理保存字节。

预期与完整观察：[SC8/overlap-auth] 主来源对应资料保持missing且该来源的采集授权撤销；重叠连续有效来源保留其读取/重试资格，原件不变。重处理不能将已确认缺失的主来源成员改回ready；每个目标原状态ready或partial的支持内容/覆盖保持。查询/重试不得重新打开已删源。

### SC8/missing-last-auth

操作与输入：再明确刷新重叠来源，逐全部目标检查files并提交此前最后合法CID/AID/V/P，使用真实CLI尝试重处理。对每次拒绝保存业务表/快照目录前后摘要及源打开观察。

预期与完整观察：[SC8/missing-last-auth] 失去最后有效授权的目标retry_target为空，查询与全部旧引用(text/table/original)拒绝；CLI明确拒绝旧请求，不新建任务/版本或修改业务/保存字节，不重新打开源。无关项目资料仍可完整读取。

### SC8/same-bytes-new-qualification

操作与输入：把逐份保存的相同原字节恢复到原路径，并明确刷新主来源；逐目标重新检索并读取全文/所有表及原件，再尝试历史引用。

预期与完整观察：[SC8/same-bytes-new-qualification] 新合法采集恢复ready/partial的本次支持内容并可读，来源/项目/原字节身份正确；所有在最后授权丢失前取得的旧引用继续拒绝，不能因相同字节恢复而复活。每个适用目标均核，不只首条。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-refresh-unreadable-auth — 明确刷新确认单文件不可读后撤销该来源捕获授权

前置与数据：每个创建端独立档案；本轮为macOS非root普通用户，真实POSIX文件权限拒绝的真实Local/Hub CLI与HTTP。每端普通/全局各一项目，每项目ready DOCX与partial PDF各两份独立文档，全部用真实来源刷新采集，并由第二重叠目录来源采集同字节；另有无关项目控制资料及跨项目空搜索。partial由多页PDF原生页成功、第二页实际超过位图预算获得，不伪造解析输出。两个来源原目录持续存在；将真实文件权限设为000并实际确认read_bytes抛PermissionError后只明确刷新其中一来源，稍后再刷新另一来源。只验证目录仍可枚举而单文件读取真实拒绝；不是删除/配置变更/移除或处理器失败。恢复原mode且核SHA/mtime不变。Windows权限模型与系统服务不由此项代表。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_unreadable_auth.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/unreadable-overlap-auth

操作与输入：先逐全部目标核源真值、完整origin/版本、全文/所有表及原件；将各目标原权限保存后设为000，实际读取确认PermissionError，只刷新主来源。保留重叠来源尚未刷新这一动作前状态。逐目标从files取合法retry_target，通过真实创建端CLI重处理保存字节。

预期与完整观察：[SC8/unreadable-overlap-auth] 主来源对应资料保持failed且该来源的采集授权撤销；重叠连续有效来源保留其读取/重试资格，原件不变。重处理不能将已确认不可读的主来源成员改回ready；每个目标原状态ready或partial的支持内容/覆盖保持。查询/重试不得重新打开已删源。

### SC8/unreadable-missing-last-auth

操作与输入：再明确刷新重叠来源，逐全部目标检查files并提交此前最后合法CID/AID/V/P，使用真实CLI尝试重处理。对每次拒绝保存业务表/快照目录前后摘要及源打开观察。

预期与完整观察：[SC8/unreadable-missing-last-auth] 失去最后有效授权的目标retry_target为空，查询与全部旧引用(text/table/original)拒绝；CLI明确拒绝旧请求，不新建任务/版本或修改业务/保存字节，不重新打开源。无关项目资料仍可完整读取。

### SC8/unreadable-same-bytes-new-qualification

操作与输入：恢复每份原文件原来的权限（字节/mtime不变），并明确刷新主来源；逐目标重新检索并读取全文/所有表及原件，再尝试历史引用。

预期与完整观察：[SC8/unreadable-same-bytes-new-qualification] 新合法采集恢复ready/partial的本次支持内容并可读，来源/项目/原字节身份正确；所有在最后授权丢失前取得的旧引用继续拒绝，不能因相同字节恢复而复活。每个适用目标均核，不只首条。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-web-ready-management — 两端网页逐份更新并移除已ready的新格式资料

前置与数据：隔离的真实Local/认证Hub HTTP前景服务和Chromium，API在浏览器打开前各准备普通/全局项目，项目各含DOCX/XLSX/native-PDF三份独立ready资料，同项目至少两个适用目标；每份独立v1/v2原字节、全部源词/排除项/全表真值冻结，两项目同名文件保留不同文档身份。浏览器仅执行已存在资料的更新和移除，不执行初始上传创建，不关闭维护者明确保留的SC1上传pending旧资料/列表ID全集缺口。只核ready成功更新/合法终态移除，partial/失败替换/处理中取消/陈旧页面/跨端投影及E/H/X另留验收。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_web_management.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/web-ready-update

操作与输入：逐每端每项目每资料，从自己可见ID行的更新文件入口明确选择名称不同但格式相同的v2原件，实际网页必须使用分块原件入口并携带该行所展示的当前项目/稳定键、文档、V/P、来源revision和适用CID/AID；不得走旧小文本base64 PUT。核提交HTTP200同document_id及新CID/AID，等待真实ready后核网页上实际可见的状态行V/P2/格式/ready，不以折叠JSON满足可见字段；原显示名、项目归属与存储path须与更新前一致，上传新文件名不重命名资料。成功发布后，之前保存的v1文本/原件ref立即拒绝，不等到移除才失效。逐目标从实际网页以独有v2锚点检索/读回对应版本文字和下载原件，原件逐字对独立v2；完整表格/源词和另一资料保持值由归档HTTP读回逐项核，不以两个产品输出相等代真值。另项目检索同锚点须零命中。全部文档ID集合维持原6个，不能静默新建另一份资料。截图/轨迹/原始请求绑定每目标更新后ready和实际下载。

预期与完整观察：[SC8/web-ready-update] 所有新格式在创建端现有资料上真实更新，版本/原件/结果成套，旧小文本路径不用于二进制；另一资料不被误覆盖，搜索能找到相应更新文档，完整前不把回执当最终成功。

### SC8/web-ready-remove

操作与输入：全部更新后逐每端每项目每资料，从其网页行确认移除，实际DELETE携带刚展示的项目键、文档及V/P/来源revision、适用CID/AID；核200并且该行消失，精确归档剩余ID集合仅去掉该目标。用保存的v2引用尝试文本/原件读取须拒绝，按项目检索独有锚点无结果；拒绝前后业务状态与处理进程事件不变，未移除资料仍可逐项读回自身原件/全表/源词。按007 B8允许管理副本保留或回收，不把磁盘存在/mtime当作移除通过条件，也不承诺擦除；未移除资料仍按其独立内容/版本/原件核不变。保留每份移除前后图、真实请求及正常进程退出/端口清理。

预期与完整观察：[SC8/web-ready-remove] 当前合法比较值能从实际网页移除本端新格式资料，不能因缺处理版本/最新候选比较值而一律失败；只能去掉该目标的资格，旧引用不再可读，其他资料保持。仅观测本项分配的状态/进程拒绝效果，完整查询回源/联网守卫由SC9另验。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-saved-snapshot-lifecycle — ready与partial快照保持幂等、共享与重新取得资格

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_inflight.py`、`tests/test_document_formats_late_pause.py`、`tests/test_document_formats_late_refresh.py`、`tests/test_document_formats_late_source.py`、`tests/test_document_formats_late_source_revocation.py`、`tests/test_document_formats_missing_auth.py`、`tests/test_document_formats_path_finalization.py`、`tests/test_document_formats_same_profile.py`、`tests/test_document_formats_shared_qualification.py`、`tests/test_document_formats_unreadable_auth.py`、`tests/test_document_formats_version_isolation.py`。 补充叶子与方法：`tests/test_document_formats_config_refresh.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/lifecycle-states

操作与输入：从same-profile、shared-qualification、version-isolation及E-lifecycle完整矩阵核ready/partial既存两前态的更新、明确retry/newP、幂等、暂停/shared推进、撤回/离线重连/samebyte新资格；逐保存旧refs及control全views/raw，不能用后来才partial当原partial前态。 增补两端ready/partial普通/全局各两份及每份两重叠来源：只改OCR语言顺序的配置revision，逐来源无变化refresh必须保持原CID/AID/V/P/result/profile/原ref且零新worker；随后显式retry同CID新AID使用新配置及真实worker，新P成套发布、旧处理引用拒绝。

预期与完整观察：[SC8/lifecycle-states] ready及partial前状态均遵守更新、同原件同profile幂等、处理版本变化、暂停、撤回、共享授权和同字节恢复规则。 配置编辑不隐式重做已发布结果，无变化刷新保留原处理身份；明确retry/新上传才冻结新处理配置。

### SC8/remaining-other-lifecycle

操作与输入：汇齐same-profile/shared-qualification及E-lifecycle相应ready/partial原前态，核同原件同profile不新建attempt、newprofile/P隔离、暂停不取消本机处理、共享允许者推进、离线撤回/重连及samebyte资格，所有控制完整读回。

预期与完整观察：[SC8/remaining-other-lifecycle] ready及partial前状态均遵守更新、同原件同profile幂等、处理版本变化、暂停、撤回、共享授权和同字节恢复规则。

### SC8/source-requalification

操作与输入：联合路径finalization、missing/unreadable与shared-qualification同byte恢复，核原授权失效→新合法采集/重试建立新source/CID/AID资格；旧first refs全部不复活且独立控制全文/表/raw保持。

预期与完整观察：[SC8/source-requalification] 路径refresh新原件失败撤销该来源旧资格；合法缓存重处理成功可建立新资格且不复活旧引用。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC8 / TC-008-new-format-source-budgets — 新格式来源raw与result整源额度和saved retry分域

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_active_source.py`、`tests/test_document_formats_management.py`、`tests/test_document_formats_missing_auth.py`、`tests/test_document_formats_retry.py`、`tests/test_document_formats_source_budget.py`、`tests/test_document_formats_source_result_budget.py`、`tests/test_document_formats_unreadable_auth.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC8/remaining-stale-and-budget

操作与输入：使用真实raw源128MiB/+1及result源128MiB/+1与144MiB节点；先冻结合法目标，再增来源另一成员超额但只saved retry原CID应合法，fresh whole-source refresh必须整源拒绝不发布枚举前缀；完整旧ref/控制/新tail实际canonical核齐。

预期与完整观察：[SC8/remaining-stale-and-budget] 失效CID/AID、已移除或失去最后采集授权的请求不能修改状态或重开源文件；单文件合法重处理不重算旧来源累计预算，新refresh仍核整源预算。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-empty-original — 三格式空白来源文档的原件引用与读取

前置与数据：独立本机项目A和未关联控制项目B。A来源含两份合法空白DOCX（只有空正文和正常文档属性）、两份全空XLSX（全部工作表无单元格值/公式，其中一份含后续隐藏空表）、两份双页空白PDF；各自原字节/metadata唯一且冻结，预期正文为空而支持范围已检查。另有损坏DOCX和无文字层但有可见文字的扫描PDF，OCR配置缺失；不能把这两份处理失败伪装空白成功。B保留独立非空Word正控和旧文本未保存原件的分支。公开来源add/refresh后，全部外部路径删除；后续读取只用归档，处理/进程/外部通信探针在查询阶段拒绝并记录。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_empty.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/empty-original

操作与输入：通过公开files核A完整8个目标，六份合法空白逐份empty-success且无正文；按源独立部件/工作表/两页清单检查保存结果覆盖成功。六份均不因metadata或文件名参与正文命中，B非空正控能命中。每份只从files取其original_reference，调用公开original-info及现有本机原件HTTP读取并保存真实字节，不手工拼引用、不借正文搜索取得引用。两个失败负控无已发布原件引用。

预期与完整观察：[SC9/empty-original] 六份空白保留独立文档身份/内容与处理版本及原件SHA/长度，原件可从列表引用准确取回；no-hit仍能读原件，空成功不与failed混同，结构覆盖全部已知范围不漏后表/后页。

### SC9/empty-original-bytes

操作与输入：逐份以自身files原件引用核稳定文档/格式/内容及处理版本、可用性、完整本机origin和来源资格，HTTP原字节/SHA匹配冻结输入。移除A来源后逐份重试旧info/ref/原件读取均拒绝、不返回原字节；B原有非空Word查询、旧原件引用及版本继续有效。

预期与完整观察：[SC9/empty-original-bytes] 不串首目标、另一格式或旧资格；移除后的物理保留不是读取资格，另一连续有效来源不受影响。

### SC9/legacy-original

操作与输入：用B旧文本的实际正文命中引用读original-info，核not_captured与不可用；尝试下载拒绝，既有正文仍可读。

预期与完整观察：[SC9/legacy-original] 未保存的原件不从规范文本伪造；本检查只验证当前旧文本分支，旧版本档案迁移仍另验。

### SC9/empty-query-readonly

操作与输入：外部原文件真实删除后运行上述查询、info及原件读取；使用已知控制验证过的禁止处理/导入/进程/网络探针，并保存实际原件、规范结果、状态和观察事件。来源移除在查询守卫之外执行，之后引用拒绝和B正控再次在守卫下核。

预期与完整观察：[SC9/empty-query-readonly] 查询/下载只读已保存快照，不重新解析、OCR、模型、外部通信或源路径读取。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-managed-empty-original — 两端空白管理文档从files和library准确读取采集原件

前置与数据：独立Local/Hub档案，各在自身普通/全局项目创建管理上传资料；每端每种DOCX/XLSX/原生PDF各alpha/beta两份真正空白、合法结构文件，无正文/公式/表格值，原件以非文本元数据区分，独立原字节与SHA冻结。使用已通过的实际分块新上传入口，不依赖搜索产生引用；状态必须为既有API的真实空内容成功empty-success且规范文本长度为0。不是加密/坏容器/OCR失败造成的空结果。 Local沿用测试基线已配置合成Hub，原件origin.device_id取其持久设备身份（与archive_id不同）；Hub自有文档取实际HubID，档案身份均从各自持久设置独立核对，不从被测读取响应反推。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_managed_empty.py`、`tests/test_document_formats_web_views.py`。 新增实际声明：`tests/test_document_formats_configured_scope_entries.py::test_configured_scope_bridges_and_blank_stdio_original_references`（27–130行）；test/helper/installed wrapper以本请求inspected摘要绑定，独立实际意见由root追加。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/managed-empty-refs

操作与输入：逐端上传并等待本端六份空白合法文件达到empty-success终态，核首次V/P1与长度0、独立ID/原SHA以及正确普通/全局项目。删除其管理副本路径但不refresh撤销连续资格；安装已知正负的禁止回源/处理/外联守卫。分别从files和按项目library取得每份绑定当前快照的original_reference，对照当前文档ID、原SHA/长度、V/P1、可用性及本端真实origin，用同一端original-info和实际original API读回并保存下载，与每份独立输入逐字节比。两列表分别检查完整身份集合与唯一性，跨项目不混；两端全文检索均无正文结果但空白资料仍在原件列表可核对；查询前后完整documents/document_*/hub_document_*状态不变、源读/处理/外联计数0。

预期与完整观察：[SC9/managed-empty-refs] files与library两入口都为十二份合法空白资料提供当前本端可用原件引用，不能只给第一文件/只给files，Hub引用需绑定Hub上下文且能被Hub读回，不错误透传本机签名。不能把原件资格或引用与FTS文字命中绑定；真实保存原字节可用且不回源、不重新解析。仅覆盖管理上传空白资料的列表/原件读取，旧未捕获原件、来源路径完整矩阵、撤回/失败/重启/所有格式细分及E/H/X仍独立验收。

### SC9/empty-library-other-entries

操作与输入：复用API六空/真实Web/真实CLI已有正控，使用已实现的两独立Local空白DOCX/XLSX：从files/library取原样original_reference、无正文命中且删源，经真实stdio original-info核origin/V/P/格式/sha/bytes/资格，再用同一未修改字符串交CLI/API准确下载，零回源/处理且领域状态不变；不私造Hub wrapper。

预期与完整观察：[SC9/empty-library-other-entries] 空白合法文件虽无正文命中仍可由列表原件引用下载

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-merged-column-header — 后列窗口带回跨入所选列的真实合并表头并守住额度

前置与数据：经两个独立档案的实际FastAPI TestClient HTTP管理分块上传合成DOCX/XLSX（真实处理子进程；此项不宣称TCP/TLS或隔离服务身份），普通/全局各两份，表250行16列；A1:N1真实合并，O1/P1独立相邻上下文，M243唯一目标。每组合有64/2001/16000码点的真实源头，含中文/非BMP；DOCX显式header_rows，XLSX首实际内容行。每端24目标，共48，冻结原件/源真值/规范文本及准确源格身份。原件完整采集处理成功后删除源路径，查询只用保存结果；测试不降低产品额度、不伪造处理结果。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_merged_header.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/merged-column-header

操作与输入：逐所有目标经真实各端HTTP search/read。主命中M243、原Unicode文本区间/LF行号、表ID/总行列及原件SHA对应独立输入；默认窗口仍含M243且最多20行10列。64/2001头的建议/默认窗口必须把从第1列跨入后列的A1主格放进header_context，保持源坐标/跨度/角色/类型/位置，选中列的O/P上下文与续格按源表示核完整集合，不把主格文字复制到续格。显式只选O/P的非相交窗口必须排除A1:N1。逐两端/项目/格式/文档核原件逐字、源规范全文按合法分块精确读回，查询前后文档业务表/版本/结果不变；源、处理、子进程、外联守卫实际正负控及最终基线检查。 XLSX源未记录的空续格不要求凭空新增；如有续格返回，不可复制主格值。创建端保存结果在查询前逐全表源格/规范文本核验，后续每响应的身份/V/P/结果SHA/profile与该明确快照绑定。

预期与完整观察：[SC9/merged-column-header] 不能只首份、首入口或窗口内锚点正确；所选列确被合并表头覆盖时需返回主格真实信息，非相交列不泄入无关头；两产品输出同错不能通过独立源预期。只核真实HTTP保存结果，不宣称Web画面/CLI/MCP/系统服务/平台完整分工。

### SC9/merged-header-budgets

操作与输入：对2001码点头核search片段+上下文合计≤2000，真实表头前缀截短明确需扩读；默认table仍给完整源头。对16000码点头+非空目标，最小命中窗口也放不下时必须无伪建议窗口、保留准确主命中与真实头摘要/超额原件指引，默认table明确拒绝不能丢头换第一行。对同一目标显式只读头行第1至14列，窗口及上下文重叠主格只能计一次，恰16000码点可读；显式目标行第13列与必要头合计超额须拒绝。读O/P非相交窗口仍可成功；所有返回格保持原锚点/跨度/null状态且唯一格合计≤1000，预算按Unicode码点。

预期与完整观察：[SC9/merged-header-budgets] 合并主格虽在窗口左侧也计入必要上下文预算，不能漏计/双计/按UTF8或UTF16错计。正常长头完整扩读和最小窗口真实拒绝分别验证，不能为让用例过而降低额度或修改正文。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-processing-version-isolation — 同内容不同处理版本不混合并拒绝旧混合引用

前置与数据：用相同真实两端协议准备普通/全局各两份已同步DOCX。发送端显式配置新revision并只从保存CID重处理，不再同步，使本机与Hub原身份/内容版本/原SHA/规范文本SHA相同、P和结果SHA不同；完整源真值独立。实际CLI配置的本地OCR材料就绪但Word不需OCR识别。另有同版本/处理结果的镜像控制。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_version_isolation.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/processing-version-isolation

操作与输入：逐四个目标按真实联合搜索；预先核造成分支的相同内容V/raw/textSHA和不同P/resultSHA，核结果有两个明确版本且无跨P bundle。逐每个ref由CLI/API读全文、表/原件信息和实际原件，元信息与该命中对应并符合各自冻结源结果；不能仅两产品输出相等。镜像同V/P/result仍正常去重。另以明确畸形协议输入的负控验证相同V/P但结果SHA冲突不能合并或被静默替代，检查已签Hub引用与命中P/结果字段一致。

预期与完整观察：[SC9/processing-version-isolation] 同来源不同P分别保留并可读自己的精确快照；同P异结果标冲突/拒绝，正常同快照仍去重。本机/Hub元信息与实际读取不能来自不同处理版本，原字节导出仍按对应原件绑定。

### SC9/mixed-bundle-reject

操作与输入：用两端各自有效、不同P的真实refs，通过既有bundle构造器复现旧版本会颁发的混合引用；逐text/table/original-info/original拒绝并提示重新检索，不能按Local-first次序任取一个版本。保留同P合法bundle及旧文本兼容读取。

预期与完整观察：[SC9/mixed-bundle-reject] 既有旧混合引用升级后也不能悄悄改变处理版本；拒绝不撤销或改写仍合法的单端快照，不新增历史读取能力。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-reference-hub-cli — Hub CLI读取三类视图与准确原件

前置与数据：独立Hub state/普通项目，两份Hub创建端明确路径采集的DOCX含Unicode/非BMP、正文及三张合并/嵌套表和文件既有表头；源字节/结构真值冻结。一份以普通前后正文使实际Hub CLI搜索命中窗口满足0<start<end<全文长度，另一份保留短全文。公开Hub HTTP读取建立按独立真值核验的规范结果/完整表基线，采集后删除源。真实smm-hub hub --state-dir STATE documents子进程查询/只读，禁止回源/解析器导入/新进程/网络，使用已验证CLI observer并执行正负自检。以实际HubID和档案archive:identity核origin，不使用另一端身份或默认state目录。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_hub_cli.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/hub-cli-text

操作与输入：每份通过真实CLI search得到它自己的reference；默认read及明确text视图/完整Unicode范围读回，对照独立全部正文锚点及已冻结规范结果精确文本/metadata，另逐份读含非BMP的准确切片并核start/end/行号。

预期与完整观察：[SC9/hub-cli-text] 所有CLI读回保持同一文档/内容与处理版本、规范结果字段及准确文本区间，不串第二文件，不按UTF-16截断、不改LF或正文偏移。

### SC9/hub-cli-table

操作与输入：每份使用其普通read全部table_id，逐表经CLI table视图读回并用独立源全部格坐标/值/跨度核验，同时核完整规范表元数据、定位及该列的真实明确表头或首内容行上下文；指定第二列的小窗口并比完整原规范结果选择出的相同窗口。 复用同一批三表：除原row_start=1,row_end=2,column_start=2,column_end=3窗口（非默认row_end与column_start）外，逐表再取column_start=1,column_end=2排除第二列；对实际至少两行的前两表取row_start=2,row_end=3、全两列，排除首行。四个参数各自至少有一处非默认且改变独立预期集合；每个窗口核准确范围、筛选单元格完整集合、原表行列/定位/表ID/同快照身份及所选列真实表头，不能只回显参数或把CLI与API两个同错窗口互比。

预期与完整观察：[SC9/hub-cli-table] 全部三张表及每个可见格保留，不只首表；无参数默认窗口覆盖这批小表并含当前命中，显式小窗口没有其他列且上下文来自源原行，CLI不改变结构、定位或版本。深行列/额度故障另由TC-table-context，不以本小表判其通过。 单独忽略任一行列参数或只处理首表均不能通过，既有合并跨度保持而不补造被窗口排除的锚格。

### SC9/hub-cli-original

操作与输入：逐份经CLI original-info核格式、原SHA/长度、稳定身份/内容及处理版本和可用性；original-output写新路径，逐字节对原件与SHA。原目标存在时重复输出、与文本范围或表格参数混用均拒绝，原目标及档案不变，不创建其他输出。

预期与完整观察：[SC9/hub-cli-original] 输出准确保存的该份原件并返回同一版本及原SHA/长度/实际Hub来源，不覆盖文件、无base64或源文件重开。

### SC9/hub-cli-query-readonly

操作与输入：全部search/read/text/table/original-info/original-output及拒绝路径在子进程守卫下运行；结束核实际source/parser/process/network尝试记录为空、源路径仍不存在、完整档案业务状态和已保存规范结果摘要/版本未变。

预期与完整观察：[SC9/hub-cli-query-readonly] 只读归档并写明确下载路径，不触发采集/解析/OCR/模型/外部通信；错误输入不会改快照或输出。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-reference-local-cli — Local CLI读取三类视图和准确原件

前置与数据：独立Local档案/项目及两份独立Word合成资料；各含Unicode/非BMP、正文、三张表（包含合并/嵌套与明确/无明确表头），源真值与原字节冻结。公开来源API先明确采集成已由独立DOCX用例验证的规范结果，当前CLI无Hub；随后删去外部源路径并在每个真实CLI子进程禁止源路径打开、可选解析库导入、任何新子进程/网络，探针先做已知允许与拒绝控制。 同一批两份现有文档中，alpha仅增加普通前后正文，实际CLI搜索必须0<start<end<全文长度且窗口不超过2000；beta保留短全文窗口，全文均小于16000。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_cli.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/read-window

操作与输入：每份通过真实CLI search得到它自己的reference；默认read及明确text视图/完整Unicode范围读回，对照独立全部正文锚点及已冻结规范结果精确文本/metadata，另逐份读含非BMP的准确切片并核start/end/行号。

预期与完整观察：[SC9/read-window] 所有CLI读回保持同一文档/内容与处理版本、规范结果字段及准确文本区间，不串第二文件，不按UTF-16截断、不改LF或正文偏移。

### SC9/table-context

操作与输入：每份使用其普通read全部table_id，逐表经CLI table视图读回并用独立源全部格坐标/值/跨度核验，同时核完整规范表元数据、定位及该列的真实明确表头或首内容行上下文；指定第二列的小窗口并比完整原规范结果选择出的相同窗口。

预期与完整观察：[SC9/table-context] 全部三张表及每个可见格保留，不只首表；无参数默认窗口覆盖这批小表并含当前命中，显式小窗口没有其他列且上下文来自源原行，CLI不改变结构、定位或版本。深行列/额度故障另由TC-table-context，不以本小表判其通过。

### SC9/original-bytes

操作与输入：逐份经CLI original-info核格式、原SHA/长度、稳定身份/内容及处理版本和可用性；original-output写新路径，逐字节对原件与SHA。原目标存在时重复输出、与文本范围或表格参数混用均拒绝，原目标及档案不变，不创建其他输出。

预期与完整观察：[SC9/original-bytes] 输出准确保存的该份原件并返回同一版本及原SHA/长度/实际本机来源，不覆盖文件、无base64或源文件重开。

### SC9/query-readonly

操作与输入：全部search/read/text/table/original-info/original-output及拒绝路径在子进程守卫下运行；结束核实际source/parser/process/network尝试记录为空、源路径仍不存在、完整档案业务状态和已保存规范结果摘要/版本未变。

预期与完整观察：[SC9/query-readonly] 只读归档并写明确下载路径，不触发采集/解析/OCR/模型/外部通信；错误输入不会改快照或输出。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-reference-local-mcp — 真实stdio MCP传递文本表格与原件信息

前置与数据：独立本机档案/项目和两份合法Word资料，包含非BMP、合并/内嵌/多表和明确/首内容行表头；一份前后有足够普通正文使真实命中范围非零且不含全文。先由公开来源API明确采集，按独立源全部锚点/表路径冻结规范结果；删除外部源路径。新建真实stdio MCP子进程，用经过已知正负控制的守卫禁止该子进程回源、解析库导入、子进程和外部连接。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_mcp.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/mcp-text-view

操作与输入：每份通过该真实stdio会话search_documents取得自身reference；默认read以及显式text全文/非BMP窄范围，分别核独立全部锚点和冻结规范结果字段、真实引用范围及精确Unicode/LF行号。

预期与完整观察：[SC9/mcp-text-view] MCP不改变文档/来源/内容与处理版本、字符范围或正文；非零默认窗口不能变成从0读。

### SC9/mcp-table-view

操作与输入：每份遍历所有自身table_id；stdio read_document选择table并按独立源全部格坐标/文字/跨度/真实表头定位核对，同时精确比较规范表字段；再取指定第二列小窗口及另一文件table_id拒绝。 对每份所有至少两行的表，分别改变行起点（从第二行起）与行终点（不含最后一行），保留指定列窗口；用独立源行列选择和完整集合/唯一性核实际返回，并逐响应核稳定身份、V/P及table_id。 在同一两列表中另指定column_start=1、column_end=2，令列终点与省略时默认值不同，独立核实际行列窗口/集合与对应源表头；不增加文档。

预期与完整观察：[SC9/mcp-table-view] 全部表及内嵌父子身份正确，默认与指定表窗口按源结构返回，不串第一张表/文件。深行列和额度另由既有用例与E/H验。

### SC9/mcp-original-info

操作与输入：从真实stdio read_document选择original-info，逐份核原件SHA/长度、格式、内容及处理版本、来源和可用性；list_tools检查read_document公开三视图及五个表格参数，并且没有original_output或文档管理/写盘工具。

预期与完整观察：[SC9/mcp-original-info] MCP只提供text/table/original-info，不返回原字节base64、写盘或添加文档管理能力；保持只读工具注解。

### SC9/mcp-query-readonly

操作与输入：全部成功和跨文件拒绝路径在守卫下经真实stdio完成；核处理/源读取/外联事件为空、完整归档业务状态与规范快照摘要未变，保存stdio请求响应、原件/真值和状态。

预期与完整观察：[SC9/mcp-query-readonly] 只查已保存快照，不依赖仍存在的源文件、不重新解析/OCR或启动外部动作。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-reference-web — 两端网页逐份检索并读正文深表及下载真实原件

前置与数据：真实隔离Local/认证Hub前景服务与Chromium；通过现有HTTP准备当前端普通/全局项目，每端每新格式两份独立非空资料，总计各6份，另有不关联项目作负控。Word非首表第243行第11列命中、XLSX隐藏非首表同坐标和合并格、PDF第二页非首表命中；复用独立deep_word/deep_xlsx/deep_pdf真值，Word含Ω/emoji及LF。网页上传创建行为由SC1独立TC验证，不通过HTTP准备冒称已过。 SC1上传用例的pending旧资料及完整列表集合缺口由维护者明确保留；本项数据在浏览器打开前经HTTP准备完成，不执行或关闭该上传用例，不以这里的范围检查替代被保留的上传阶段断言。 原件数量不变；Word第二表采用短而互异的源锚点，合法大窗口独立超过1000格而总字数不超16000；同份Word第一概览表含超过16000码点长格，格数低于1000且不影响第二表正常命中。分别验证两种合法超额窗口，不用越界代替额度。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_web_views.py`。 补充叶子与方法：`tests/test_document_formats_web_feedback.py`。 本轮补充：`tests/test_document_formats_sparse_merge_web.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/web-text-view

操作与输入：从实际网页选择本机/Hub项目范围，以冻结独有query逐份检索；每份从自身结果点击原文，按独立origin/ID/V/P/原SHA/格式/覆盖和文字位置核画面与原始请求。默认窗口与显式Unicode范围逐字等于独立全文切片，非关联项目不得召回。前后文字/表格当作文本，不执行HTML，具体安全探针在测试实现时冻结为独立输入。 在默认与显式文本范围分别核可见内容V、处理P、真实状态、“提取文本”标识、覆盖与当前范围位置；相关位置保留原部件/工作表单元格/PDF页及区域/方法，覆盖与位置详情可展开读取。

预期与完整观察：[SC9/web-text-view] 实际读到对应资料且Unicode/LF及范围正确，元信息可见且与独立身份/原件对应。每目标保留搜索/正文关键图、轨迹与真实响应。

### SC9/web-table-view

操作与输入：逐份从命中表格上下文进入对应表，默认窗口实际含命中，不误选第一表；核真实表头/首内容行、隐藏/合并/方法/位置及完整窗口格值，改变明确行列范围后核新窗口与额度拒绝，不把两个产品输出相等代独立预期。 对当前目标格实际点击位置详情，核可见工作表/A1或部件路径/PDF页区域、提取方法及适用隐藏表/行/列标记；表格当前可见行列输入与返回窗口一致。 另在实际Chromium中对两创建端普通/全局XLSX逐点击cached/missing/empty-string公式格，以原OOXML独立真值核详情中的formula/formula_kind/formula_source/cache；可见说明必须讲清不执行或重算公式、已有缓存可能过期、缺缓存标missing，以及隐藏内容提取和标注。 增补稀疏A1:A3纵向合并、完全空第2行及第3/4行后续实际值，与B2有值的密集正控；原XML分别省略/保存空续格，两端普通/全局各两独立资料。按源XML和实际DOM几何核同源列/行对齐、后续格不被rowspan挤错，点击详情保源跨度；允许紧凑省略空行，不生成巨大空白矩阵。Web3–4行/1–2列按inclusive输入，对应API[3,5)×[1,3)。采证分Local/Hub两组，每组四节点/全部目标，联合保全完整trace及相关表格原viewport PNG，原v2超25MiB的完整失败采证保留。

预期与完整观察：[SC9/web-table-view] 第243行/第10列后、非首表及隐藏表均能在实际网页读回对应格值、定位和表头上下文，明确窗口与参数生效。每目标保存命中窗口/改窗画面及请求与完整响应。 公式及缓存状态从真实可见格详情可发现，用户能够分清文件已有值和重算结果；不执行公式。 空源行或合法空续格表示不能使合并之外的真实格错列，元数据/原件不变；同一源跨度可按实际已显示源行映射到DOM跨度，不能把紧凑显示的物理行数误当源行数。

### SC9/web-original-download

操作与输入：逐份在实际网页点采集原件下载，核真实browser download字节、长度和SHA等于各自冻结输入；当前请求只用认证头和有效引用，不以token或任意服务端路径放URL。查阅源文件守卫与处理观察，确认查询下载不重新开源或解析。

预期与完整观察：[SC9/web-original-download] 每份下载都是自身原件，与正文/表格同身份同处理快照。保存每次下载事实、原字节按SHA去重及轨迹，不把original-info代实际下载。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-remote-original-routing — 本机真实CLI/API可下载纯Hub原件并接续MCP引用

前置与数据：Mac当前普通身份，三个任务自有真实HTTP前景创建端：Hub、本机读取端、另一设备发送端；不使用日常档案。Hub自有与设备投影各有普通/全局项目，每项目每格式DOCX/XLSX/nativePDF各两份独立输入和身份，合24目标，原件/支持文字/全表源真值冻结。发送端按真实项目KEY/HID/generation授权同步原件和已处理结果后停止；已采集管理副本路径删除，只保留档案缓存。读取端无本机文档副本，只配置该Hub。查询阶段服务禁处理/启动子进程，客户端禁回源/解析与外部网络但允许当前Hub通信，并有真实正负控制。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_remote_original.py`、`tests/test_document_formats_web_views.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/remote-original-route

操作与输入：逐全部24目标，从本机实际CLI/HTTP搜索取得Hub路由ref；原件信息核源身份、V/P、格式、SHA和长度，真实CLI --original-output与Local HTTP original逐字读回独立输入。真实stdio MCP只读search/read original-info获得ref，交相同CLI/API下载；直接Hub原件作为正确绑定/缓存正控，不以其代本机成功。改变读取端所配置的实际Hub后，旧ref CLI/API拒绝且不落输出，普通本机原件仍由既有回归验证。

预期与完整观察：[SC9/remote-original-route] 纯Hub命中不会报未实现能力；Hub自有与其他设备资料经相同本机路径能得到正确采集原字节及准确元信息，不能串项目/同名/目标或把提取文字当原件。错误Hub/绑定拒绝，不猜路径或回源。

### SC9/remote-original-readonly

操作与输入：发送端停止且采集管理路径已删除；实际读取端、Hub服务及CLI/MCP子进程受正负校准的只读/来源/处理守卫，逐查询/信息/下载保留请求响应、原件字节/摘要、实际stdio/CLI退出码和进程端口清理。

预期与完整观察：[SC9/remote-original-readonly] 只读链条只用保存字节，不能启动解析/OCR/外部模型或读取原路径；仅允许已配置Hub通信。此TC不执行Web画面、系统服务、真实HTTPS跨机或完整E/H/X，不以纯HTTP前景代替那些格。

### SC9/remote-route-other-entries

操作与输入：复用remote_original及最终installed extended/lifecycle的真实Local Web远程Hub自有/设备投影路径，按每目标独立origin/V/P/raw/result/SHA核text/table/info及真实下载；错Hub拒绝不能当正常网络故障，读回引用原样路由。

预期与完整观察：[SC9/remote-route-other-entries] 原件信息与真实下载字节身份、版本和SHA一致

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-table-context — 三格式后表命中与默认窗口中的真实上下文

前置与数据：每种格式独立两份固定文档并按项目明确采集。DOCX第二张完整表、XLSX第二张隐藏工作表均有第243行第11列以后的唯一命中及合并跨度，Word由文件显式标记表头，Excel只取实际首内容行；PDF使用已冻结旋转原生样本的第二页第二张网格表唯一后格。源真值独立定义全文次序/文本、目标表定位、行列/合并范围及全部首行单元格，文件/版本不混；源路径在查询前删去，guard已知控制拒绝处理/进程/外部通信/回源。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_cli.py`、`tests/test_document_formats_hub_cli.py`、`tests/test_document_formats_mcp.py`、`tests/test_document_formats_table_context.py`、`tests/test_document_formats_web_views.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/deep-table-anchor

操作与输入：分别真实search取得每份自身reference；核table_context表ID、主命中行列/合并范围与独立源对应，相关列为源真实表头或首内容行而非第一张表/猜字段。用原reference选择该table_id，不传任何行列范围，默认read窗口必须含实际命中、最多20行10列、window_origin说明命中依据；逐格对窗口及其必要上下文核独立源值/跨度/定位/隐藏标记，完整总行列正确。另取第二份合法表ID用于第一份引用须拒绝，再按自己目标读回。比较search/default text的start/end/LF行号及text与独立规范全文切片，附加context不改变字符偏移。

预期与完整观察：[SC9/deep-table-anchor] 两份及三种格式均可定位到后表/后页/隐藏表的实际目标，默认窗口不回到无关首行/首列；真实表头角色/对应列坐标与值及合并范围保留，旧普通文本切片语义不变。不触发来源扫描/解析/OCR/模型或外部连接。

### SC9/table-other-entries

操作与输入：组合C1两个独立三格式deep源真值与最终E extended的CLI/stdio/Web真实默认table读取：243行/11列、非首表/隐藏表/无显式头按各材料定位，exact suggested_window/header_context/额度/全部原件绑定。复用已审API和真实Web深表，不要求每入口重复每解析细分。

预期与完整观察：[SC9/table-other-entries] 表格默认窗口含实际命中

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-table-context-bounds — 表格窗口与上下文的实际合计额度

前置与数据：两份独立41×25实际有值网格工作簿，单元格值逐行列/文件区分；另对两份不同Unicode头部/唯一目标的工作簿，独立构造头部+目标恰16000与16001码点，含非BMP且不按UTF8字节/UTF16计；全部合法结果低于单份原件/结果限额。各自search引用及普通read取得真实表ID，源路径删除后仅读保存结果。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_table_context.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/table-budgets

操作与输入：每份分别读取：窗口含首内容行的1000格、窗口975格加窗口外25格首行共1000格应成功；窗口1000格再加窗口外25格共1025格应拒绝。逐格核独立坐标/值，头行已在窗口时不能重复计。另分别在头部也在窗口与只选目标、头部在窗口外两种范围读取：头部+目标合计16000码点成功、16001拒绝；成功不截断头部/目标，拒绝明确额度及原件核对指引，不能丢表头/目标来伪造通过。

预期与完整观察：[SC9/table-budgets] 1000格和16000码点边界均按实际不同单元格/码点合计，通过/拒绝与窗口是否含同一头行无关；不同文件和后续目标分别执行，不因多字节/非BMP误计，不静默截断或移至首行。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-table-multiple-hits — 远距多命中与内嵌表的实际默认读取范围

前置与数据：DOCX/XLSX/PDF各两份独立来源文档。Word/Excel包含同表相距200余行的两处真实命中，以及首表/后表或不同工作表的两处命中；PDF为不同页或同页不同完整网格表中的两处命中。另两份Word将子表嵌在有正文的外层单元格中，唯一次级目标在子表。独立源真值给出全部表/格位置、文字、跨度、头部角色及规范全文。采集完成后删除全部外部源路径，禁止查询解析/进程/网络及回源探针已自检。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_multiple_hits.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/multi-match-window

操作与输入：对每份分别以两个真实目标词检索，按自己的reference读普通text与table_context选定table_id；选定命中须确来自该文档源中实际查询词所在格。默认table窗口须包含所选主命中且至多20行/10列，逐返回格、头部与独立源窗口核对，不把窗口外另一格/另一表也冒作此窗口读取的内容；若响应明确声明全部命中已覆盖，则必须与独立全部查询目标及实际窗口一致。用同一reference读另一张没有所选锚点的本文件表，默认只用该表前20行/10列，并用window_origin区别，不能套用前一表锚点。内嵌表查询必须定位到子表真实行列/父子路径而非外层包含单元格，默认窗口和真实首行与对应子表一致。每份默认text保留独立全文准确Unicode范围/LF行号，查询只读且业务状态与源路径保持不变。

预期与完整观察：[SC9/multi-match-window] 允许检索只选择最相关主命中；不强迫把全部远处命中塞进一张默认窗口，不串表/页/工作表/父单元格；结构范围、源值及可见覆盖说明准确，其他入口/平台仍单列验收。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-table-preview — 检索片段与真实表头摘要的合计额度

前置与数据：两份独立工作簿各含无显式表头的第二工作表，第243行第11列唯一命中；各自再分别有短表头、2001码点长表头、16001码点超table读取额度表头的合法版本。头部含非BMP/中文且不含命中词；独立定义真实头格、命中行列及规范全文。明确采集后删除源路径，仅查询保存结果。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_table_preview.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/preview-summary-limits

操作与输入：逐份search取得自己reference，规范text精确对独立全文的start/end与LF行号，片段含真实命中。table_context核自身表ID/主命中行列跨度、真实首内容行角色/坐标及所选列的源真实文字摘要；所有上下文返回文字与片段合计不超过2000码点，源真值能完整展示则精确，摘要截短只可取真实前缀并明确需扩读，不能改正文/拼接偏移。短/2001码点表头按建议窗口read完整头与命中并与独立格比较；16001码点头导致最小窗口也超额时，search仍给准确主命中、真实首行摘要与明确需扩读/额度及原件核对指引，默认table读取须拒绝而非偷偷省略头/改指第一行。全部在禁止处理/回源/进程/网络守卫下进行，核业务状态未变。

预期与完整观察：[SC9/preview-summary-limits] 摘要预算按Unicode码点合计，不用UTF8/UTF16错计，不通过删除真实上下文来伪装合格；不可完整table读取不抹掉检索的定位和真实头部摘要。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-unsupported-object-empty — 仅含未支持对象的Word和Excel不伪报空白成功

前置与数据：固定独立SDK生成并校验的合成DOCX/XLSX字节及真值清单。普通/全局各有DOCX正文仅图片、页眉仅图片、页脚仅图片、XLSX仅图片，以及对应格式真正空白与普通文字加图片对照。Local及独立Hub CLI分别创建项目、明确纳入并刷新；无系统服务、网络模型或OCR依赖。生成SDK仅在独立材料环境使用，产品/CI测试直接读取冻结原件，不新增生产依赖。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_object_empty.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/unsupported-object-empty

操作与输入：先核每份冻结输入和PNG/OPC关系、支持文字真值、原SHA。通过两端真实CLI处理，逐项目核完整文件ID集合与独立原件身份。仅有未支持对象的目标须failed且无发布、保留实际合法捕获和诊断；真空白仍empty-success并由列表引用实际下载原件；文字加图片仍可准确检索/读回支持文字、coverage列明真实排除项并下载原字节。逐目标核源字节/mtime未变。另对纯结果校验入口输入自认含未支持对象却声明空白成功的规范结果，须拒绝；真空白结果仍接受。

预期与完整观察：[SC9/unsupported-object-empty] 不能把未理解对象等同于确实空白，也不能为了修复而拒绝真正空白或丢失已支持文字/合法原件。各部件/格式/端和每份目标分别核对；只首份或只正文正确不能全过。只认领DOCX/XLSX对象排除与结果一致性，不代未识别扫描PDF/完整格式安全及平台服务验收。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-web-empty-original — 两端网页空白文档由资料列表下载原件

前置与数据：独立创建端项目，每端DOCX/XLSX/PDF合法空白原件各两份，普通及全局分别一份，独立输入/原SHA冻结；另准备旧TXT未捕获原件控制。既有SC9空白HTTP/CLI用例保留，本项只补真实浏览器。 SC1上传用例的pending旧资料及完整列表集合缺口由维护者明确保留；本项数据在浏览器打开前经HTTP准备完成，不执行或关闭该上传用例，不以这里的范围检查替代被保留的上传阶段断言。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_web_views.py`。 补充叶子与方法：`tests/test_document_formats_web_feedback.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/web-empty-original

操作与输入：逐全部空白目标在网页资料列表核空内容成功状态、身份/V/P和原件资格，不依赖正文搜索命中；实际点击列表原件下载并逐字核输入。切到旧TXT控制时原文仍可读，原件明确未捕获/不可下载，不用文本伪造原件。 逐列表空白行直接核所示内容V/处理P均1；在列表中原地核旧TXT没有可用原件下载入口（禁用或不显示均可），再保留reader/info负控，不只检查reader。 增补真实文件选择器上传全空DOCX/XLSX/PDF批次，核完成提示不计失败；另空成功加确实损坏Word混合批分别核成功/空/失败数及对应提示，不误导空文档可正文检索；资料列表和实际原件下载仍逐份准确。

预期与完整观察：[SC9/web-empty-original] 空白原件逐份实际下载成功且SHA/长度正确；旧未捕获项不会获得假下载。每目标保留列表及下载画面/轨迹/原始响应与真实字节。 空内容成功是成功，批次只计真实失败，提示指向资料列表和原件而非不存在的正文命中。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## TC-008-legacy-archive-upgrade — 共享完整自然业务，适用SC9,SC11

同一TC只有本完整步骤段。每次当前结果合在一起核以下全部scene检查/全部适用矩阵原件，不以两次局部结果覆写累加；同一真实CI原件可按精确定位给两个scene引用。

### SC9 / TC-008-legacy-archive-upgrade — 真实006/007档案升级及显式受保护恢复

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_empty.py`、`tests/test_document_formats_legacy_migration.py`、`tests/test_document_formats_upload_restart_c1.py`、`tests/test_document_formats_web_views.py`、`tests/test_document_search.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/legacy-migration-other-entries

操作与输入：以不可变006/007真实历史src runtime生成真实旧库/旧refs/源与005/Vibe控制；当前升级/重启/FTS重建后旧原文/Unicode/资格按既有支持入口保持，old original not_captured且下载拒绝，不从文本造raw；读原正常/故障保护恢复四run完整原件。

预期与完整观察：[SC9/legacy-migration-other-entries] 旧未捕获原件明确not_captured

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

### SC11 / TC-008-legacy-archive-upgrade — 真实006/007档案升级及显式受保护恢复

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_compatibility.py`、`tests/test_document_formats_empty.py`、`tests/test_document_formats_legacy_migration.py`、`tests/test_document_formats_restore_set.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC11/legacy-compat

操作与输入：使用与SC9 legacy同一真实历史006/007四run证据，核旧会话/Vibe/005/来源/有效ref和升级/故障/显式prepare_restore/fence保留，明确恢复需新epoch与显式refresh新ref，不恢复旧do_not_restore guard、不承诺自动rollback。

预期与完整观察：[SC11/legacy-compat] 旧档案、对话/VibeInsight、005控制、006/007文本及有效旧引用迁移后保持，不自动扫描或授权。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-index-rebuild-reference-stability — 正常索引重建保持新格式旧引用全视图

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_legacy_migration.py`、`tests/test_document_formats_table_context.py`、`tests/test_document_formats_upload_restart_c1.py`、`tests/test_document_formats_version_isolation.py`、`tests/test_document_search.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/reject-and-restart

操作与输入：复用既有错误端/P/result/table/资格/范围负控与E正常restart；新增真实Local P2/Hub P1/private P1冻结三旧ref、两DB四领域表完整before，原FTS SQL提交后领域行不变、独立候选全集/分数相同且三原ref全text/table/info/raw仍正确。不把opaque新字符串不变扩大成SPEC。

预期与完整观察：[SC9/reject-and-restart] 错误端、摘要、处理版本、表格/定位、资格和越界拒绝；正常重启/重建索引保留有效旧引用。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC9 / TC-008-configured-document-scope — 已配置Hub时三个本机入口保持不同范围的精确集合

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_federated_ranking.py`、`tests/test_document_formats_version_isolation.py`、`tests/test_document_projects.py`、`tests/test_hub_documents_contracts.py`、`tests/test_unconfigured_hub_documents.py`。 新增实际声明：`tests/test_document_formats_configured_scope_entries.py::test_configured_scope_bridges_and_blank_stdio_original_references`（27–130行）；test/helper/installed wrapper以本请求inspected摘要绑定，独立实际意见由root追加。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC9/scope

操作与输入：采用独立G15最小拓扑的两份独立新格式目标+既有真会话/直连/反向/第二层/同名/global负控；Local CLI、真实stdio、真实Web分别核default combined/显式local、Local root/Hub root不同完整origin+V/P/hash集合及实际请求/选择值；复用既有CLI双向及007范围。另合取已审processed private union BM25/P1P2+parent wire证明，不重复所有解析器。

预期与完整观察：[SC9/scope] 各入口保持默认/本机/Hub根和双向一层项目范围，私有文档参与本机重排且不外发，同源同处理版本去重、不同处理版本不混。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-budgets — PDF图像安全接入与实际解码额度

前置与数据：冻结真实OCR/字体，独立手写PDF对象/xref生成器；DCT/JPX/CCITT/内联Flate各两份独立清晰文字原件，有实际编解码roundtrip与Tesseract资产自检；所有临时/输出均任务自有。 真实worker内观察器绑定成功guard输出路径/实际SHA/原件SHA，已知允许与原件路径/内存及替换中间文件拒绝均自检。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_resources.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/pdf-decoded-pixels

操作与输入：在实际guard中测试单页32MiB整流与分流、同对象跨3页以及4个独立流全局128MiB；各+1拒绝。另小原件内联Flate展开128MiB+1必须在guard拒绝；声明图像像素超限、PDF尺寸正常但真实JPEG头超限分别拒绝，原件SHA保留。 另验证4000×4000单色图像恰好1600万像素被guard接纳，作为超限负例的合法正控。 共享同一32MiB对象时，页1恰好上限、页2加1字节且全局未超限，必须按页拒绝。

预期与完整观察：[SC10/pdf-decoded-pixels] 边界允许且返回实际全局/逐页计数独立匹配，共享对象不重复全局收费；超量与隐藏尺寸不允许绕过。大展开不得交PDFium/未受控图像解码；实际RSS/时限/终止另由任务监督TC补齐。

### SC10/pdf-guard-all-paths

操作与输入：通过公开API纳入DCT/JPX/CCITT/内联Flate各两份PDF，创建端真实OCR，逐文件独立全文/锚点、方法、原SHA与下载匹配。 独立子进程观察实际pdfplumber/PDFium调用：每个输入均绑定本次成功guard及原件SHA，禁止直接原件路径、内存原件或被改过的中间文件。 每份read须有非空OCR定位/方法、合法页/归一化区域/可用置信及文本区间，联合覆盖其全部非空白正文字符；两个独立行锚点的search定位非空且属于该份read。允许合法段落/行/词分段，不另规定一行必须一个fragment。

预期与完整观察：[SC10/pdf-guard-all-paths] 合法清晰PDF不能因安全中间路径遗漏常见编码而全部拒绝，也不允许直接用用户原件绕过guard。两份身份/全文/原件各自核，源mtime不变。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-candidate-last-use-recovery — 共享副本及异常退出保护标记按最后合法用途回收

前置与数据：独立Local/Hub档案、任务自有合法PDF原件；同档案两个文件身份和同父目录两个独立DB的同内容副本，普通/全局分别保有采集授权。另真实独立子进程持有pin后退出，未伪造成功处理。 另SQLite合法backup复制到同父目录，保留同archive身份；分别在副本尚未登记owner和已登记owner时执行移除。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_candidate_recovery.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/canonical-shared-last-use

操作与输入：公开采集两份相同内容且失败可重试的合法候选，逐个移除来源；移除第一用途后触发真实字节准入，其他当前候选及其原SHA/字节/重试仍在；最后用途移除后再次准入，只有无用的未发布字节物理消失，退休CID/AID不复活。分别覆盖一个DB和两个DB，未知或路径复用的其他owner保守保护。已发布对照仍能按项目检索并全文/全表/原件读回。 复制身份无法区分时不得从另一库移除推断原库当前候选已失效；原库授权/重试CID/AID、保存字节和实际计费继续保留，原请求可取得新尝试；不自动修复历史已退休身份。

预期与完整观察：[SC10/canonical-shared-last-use] 共享不是永久占用的理由，也不能因另一文档移除而误删。物理删除成功才减账，失败保留额度。

### SC10/canonical-crash-pin

操作与输入：真实子进程对任务自有副本持pin并通过握手确认，父端触发准入时不得删除；子进程确实退出且已等待回收后，下一次准入自动去除已无在途用途的孤儿pin及未发布字节。旧无身份pin保守保留。带内容任务的保护只在任务树确已停止并完成清理证明后解除；持续存活或不可验证的工作继续保留。

预期与完整观察：[SC10/canonical-crash-pin] 不能只看PID或年龄，也不能以主进程退出推断全部解析子进程已结束；普通崩溃遗留标记不会永久占额度。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-canonical-candidate-capacity — 合法替代及最后用途移除后回收旧候选，不耗尽真实暂存额度

前置与数据：Local/认证Hub分别在明确独占的全新自有档案执行，真实创建端HTTP，普通/全局各none/旧ready/旧partial各两个独立PDF目标共12；旧ready/partial先合法发布且按独立全文/表/页/原SHA核对。每目标有合法18MiB失败新候选，另有20MiB失败填充候选，未发布原字节合计236MiB；失败须是已准备条件下的缺OCR诊断，不冒用任务超时/权限错误。源/输入gzip保留原字节/SHA，固定256MiB额度。另一未关联项目及旧/错误CID/AID作负控。partial使用独立冻结双页PDF：原生文字/表格页及须OCR的扫描页；本档案明确无OCR配置，扫描页准确报缺组件、原生页完整，实际发布partial。只核此真实partial及其独立真值，不伪造状态、不要求像素超限原因，不借外部OCR资产或直写成功快照。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_candidate_gc.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/canonical-capacity-replacement

操作与输入：按12目标逐个用同格式18MiB完整合法新原件替代当前失败候选（236+18=254MiB，准入应合法），再提交独立20MiB探针候选；须因旧18MiB已失去最后用途并安全回收，使新探针可接纳而合计准确256MiB。满额再以有效独立小PDF的真实正长度必须在写盘前拒绝；精确超1数值继续由既有TC-008-staging-plus-one相关回归证明，本TC不把1字节无效文件当合法格式。随后只移除探针的最后用途，以后续合法采集触发回收到236MiB并继续下一独立目标；重复回收不重复减计。每步逐物理canonical raw/results与活跃预约核总量/唯一性，不能降低额度、只改逻辑计数或碰当前候选以通过。

预期与完整观察：[SC10/canonical-capacity-replacement] 合法候选替代/最后用途移除后，旧无用字节不永久占额度；真实256MiB界内可用、越界拒绝，重复回收幂等。每个同项目目标均执行，不能只首文件成功。

### SC10/canonical-protect-current

操作与输入：每步逐份核所有非目标及目标当前候选CID/AID、原件SHA/完整字节/重试目标；旧ready/partial有资格快照的独立全文、全表/位置/覆盖/原件与原先保存的旧ref继续正确。仅有被替代或已失去最后用途的未发布raw可消失；其他当前合法候选不静默TTL/淘汰，已发布raw/results不混计暂存。普通/全局、none/ready/partial每组两个独立目标全部明确检查。

预期与完整观察：[SC10/canonical-protect-current] 容量回收不牺牲当前合法候选、旧已发布整套或其他项目；保护值来自独立源和先前合法快照。此首用例不覆盖共享SHA/重叠来源等另列必要用例，不能关闭完整GC。

### SC10/canonical-qualification-replay

操作与输入：替代/移除后用保存的旧CID/AID/上传身份实际调用旧retry与begin/part/commit回执入口，核旧资格拒绝，业务表及新快照/新待办/物理字节不变；控制新合法请求仍能接收。对无关联项目搜索零命中；全部原来源输入字节/mtime保持，仅显式管理副本允许更新。

预期与完整观察：[SC10/canonical-qualification-replay] 先拒绝失效资格再回收，旧缓存/回执不能复活资料或覆盖新目标；不能以成功后再补偿掩盖旧请求改变新状态。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-literal-numeric-limits — 按真实成员和字节核容器与结果的六项字面边界

前置与数据：当前Mac独立合成材料；原阈值不变，不调用模型或网络，不代替普通账户安装/服务。源字节及结果无损压缩保留。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_numeric_limits.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/literal-numeric

操作与输入：实际创建10000与10001成员OPC、实际展开100MiB及加1、规范Unicode UTF8文本8MiB及加1、完整规范JSON结果16MiB及加1、64与65个非空工作表、实际PDF页树200与201页。逐项核允许结果的独立成员/字节/文本/表值/实际页数，超限实际报错；原始阈值及+1不能替换成缩小样本。

预期与完整观察：[SC10/literal-numeric] 每个列明组件界内允许、超界拒绝；只认领六项组件边界，不将padding结果假称用户文件全链路成功，不认100000单元/来源总量/任务RSS时间等其他预算。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-live-temporary-observation — 临时目录正常删除时监督继续，持续不可读时拒绝漏计

前置与数据：Windows自有任务目录；真实Win32句柄及FileDispositionInfo，不伪造PermissionError或返回值。两独立临时目录含13/19字节，保留文件37字节；真实walk根枚举后安排删除待定，第一次真实异常退出时关闭本测试持有句柄，让下一完整扫描可观察。新加入11字节文件不在第一次枚举清单中，独立用于识别沿用部分计数的错误。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_live_temporary.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/live-temp-observation

操作与输入：先核完整空目录0，普通树69字节；真实独占目录句柄使子目录、任务根分别不能scandir，采样必须失败，最多完整采样两次，不无限重试；句柄释放后全部字节仍正确。根缺失明确失败；真实普通文件按未改额度计256MiB及+1。对两个临时目录在根真实枚举后删除内容并标记删除待定，逐目录直接scandir均真实WinError5；创建该轮根清单外的11字节文件。记录真实walk第一次PermissionError，然后在异常传播前释放这两句柄；立即完整重扫必须得到48字节，而非第一次37字节部分计数；普通完整成功后没有第三次重扫。核所有临时目录消失、保留原字节不变、句柄与调度清理。保存实际OS错误、完整扫描次数、结果与原SHA。

预期与完整观察：[SC10/live-temp-observation] 按维护者确认的SPEC B9/A10，首次子路径PermissionError允许一次立即完整重采样；完整成功时返回48字节，持续不可读/根异常仍失败，不能跳过拒绝成员/复用旧计数/返回伪0，正常空目录可计0。最多两次、不增加sleep或任务重跑、不改预算。本项只验真实Windows采样子域，原CI根因和整SC10/E/H/X仍未证明。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-managed-update-paths — 新格式管理更新拒绝文件或祖先路径链接

前置与数据：各以独立本机/认证Hub档案和真实HTTP TestClient执行C1（不冒充真实服务/普通账户E/H）；普通/全局项目各两份独立合法DOCX，同项目两份分别明确操作并互为控制，共四个目标，按当前版本顺序准备后续原件，各源XML全文/全表及原SHA独立定义。攻击路径只在本用例私有目录中创建，外部控制文件/目录也是合成临时材料。POSIX使用真实符号链接；Windows目录位置用真实junction并记录reparse属性，文件位置用实际文件符号链接；环境不能建立对应链接时明确未验证，不给该平台pass。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_update_paths.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/managed-update-paths

操作与输入：对每端每个目标，分别在开始上传前及已分块暂存后/commit前，把实际管理文件、其直接父目录或整个管理库根替换为指向私有外部控制材料的链接（Windows祖先目录为junction）。允许入口提早拒绝；若begin和parts已成功，commit必须拒绝，不能通过处理失败后的补偿来掩盖先写外部文件。保存被拒请求后业务DB/发布状态、当前目标及控制资料的原引用全文/全表/原字节，均与独立预期和操作前一致；检查链接本身未替换、外部文件字节/mtime与目录内容未变，没有新增合法CID/AID或任务。未commit暂存字节允许保留，不把它当合法候选或强制GC。实际移除本次测试链接并还原原目录/文件后，以同一合法已分块请求（若此前begin被拒则原payload重开）完成更新，核当前目标新版本、全文/全表/原字节正确且另一资料不变，证明非错误CAS或格式导致的假拒绝。每种位置/时机分别在四个目标执行；逐目标查询同端未关联的另一个项目须零命中，正常更新成功后旧版本引用须拒绝，使跨项目和另一版本负控实际到达，保存真实链接目标/类型与原始HTTP和清理，不修改用户文件。

预期与完整观察：[SC10/managed-update-paths] 路径或父路径变为链接/junction时在管理写盘前拒绝，不改原件、其他资料、外部目标、发布资格或建立可重试候选；恢复普通真实路径后合法更新仍成功。仅核明确操作边界已存在的链接；请求内文件系统替换竞态仍单列未验证，不从本项认领通过或降低SPEC。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-process-identity-observation — 任务进程身份观察区分已退出与持续拒绝

前置与数据：只在本任务私有目录启动两个有明确握手的真实自有Python进程，独立保存Popen PID、真实创建时间、完整token参数及解释器身份，不用产品identity生成预期。活进程先阻塞于明确退出握手；POSIX随后让同两进程实际退出但暂不wait回收，独立确认真实zombie状态。Windows执行适用的live/拒绝/身份比较及真实退出后检查，不声称有POSIX zombie。注入只针对已核PID的cmdline/status读取失败类别，采用现场实际psutil.AccessDenied；以真实live对象已知应触发与非目标原调用作正负控制，不伪造PID/创建时间/退出状态。本轮Mac C1 helper子域，不是完整内容任务/Windows Job或服务E/H验收。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_exit_observer.py`、`tests/test_document_formats_process_observation.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/process-identity-observation

操作与输入：先逐进程确认正确PID/创建时间/token可匹配，独立错误创建时间和另一合法token均拒绝，不误选另一进程。对仍存活的每个目标，cmdline持续AccessDenied且状态可读，及cmdline/status均拒绝两类分别明确失败，不返回可操作对象、不猜作已退出；保存注入自检与真实存活。POSIX再逐进程握手退出为实际zombie，cmdline读取可抛上述实际错误类别；matching应以可验证退出判为不再存活，允许在cmdline前或出错后核退出，不强制实现调用顺序或吞任意异常。两目标均检查，控制一直返回None/只首目标正确/忽略live拒绝不能全过。最后本任务Popen句柄wait回收，核原完整身份不再匹配，并保存所有退出码/握手/状态和清理；创建时间错误仅模拟陈旧记录，不冒称强制发生真实PID复用。

预期与完整观察：[SC10/process-identity-observation] 已验证不再存活者返回不匹配，不把普通退出附成解析失败；身份未明或仍活却不可观察者明确报原错误，不blanket忽略AccessDenied、不杀陌生PID、不改预算/任务重跑或引入无界重试。异常退出根因仍以原现场证据为准，本helper用例不能反推当时就是zombie，也不关闭独立watchdog健康与真实五秒收尾。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-real-pdf-streams — 真实PDF预测器、过滤器及嵌套对象保持原像素和文字

前置与数据：实际独立手写PDF对象/xref与固定源像素/源词，不从被测结果生成真值。每条件两份独立源；原件先由原生reader验证有效。原生纯文字公开路径禁需求外强迫渲染；实际观察私有guard SHA与原件绑定。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_pdf_safety_complete.py`、`tests/test_document_formats_resource_termination.py`、`tests/test_document_formats_resources.py`、`tests/test_document_formats_total_time.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/real-pdf-streams

操作与输入：TIFF2与PNG10至15每个两份三列两行Gray输入，核全部解码字节与真实PDFium渲染6点；嵌套Form与压缩对象流各两份先由源PDFium/pdfplumber核所有文字，再公开Local纳入、项目检索、完整原文顺序及原字节下载。观察所有实际pdfplumber入口只接同次成功guard且原SHA匹配的私有路径，纯原生文字不要求PDFium渲染；观察器独立正负自检拒绝原件路径、内存原件及被改私有副本。五通用过滤器及两级组合各两份原件源reader与两个私有reader完整词相同；保留原件/中间字节、真实调用和SHA。

预期与完整观察：[SC10/real-pdf-streams] 各样本原像素、文字顺序及原件不变，普通解析只读本次检查后副本；只认列明8bit小样预测器、短LZW及过滤器/两种对象结构，不宣称所有位深、LZW宽度变化、JBIG2或完整PDF安全/资源平台通过。

### SC10/other-pdf-streams

操作与输入：复用现有实际私有reader安全副本/codec/filter/共享对象增量预算、完整解码额度与资源监督；最终E/H真实每OS树/Job监督及至少一异常终止。长LZW任意链不因无具体需求依据而无限扩充；实际scope和未覆盖编码原样注明。

预期与完整观察：[SC10/other-pdf-streams] PDF解码在分配大展开数据前受限，普通解析、布局、渲染及OCR全路径受监督；Windows实际Job Object与POSIX实际进程树回收有效。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-reservation-lengths — 不可信同SHA异长度声明不能降低已承诺容量

前置与数据：隔离真实Local/认证Hub HTTP TestClient，各有普通/全局项目。只测试未完整上传的字节预约，不commit、不解析，不认领不完整原件格式可接纳。先以真实有效小DOCX元数据预约成功作正控，再用13个独立SHA声明填满剩余容量（20MiB×12及最后余量）；另有独立有效小DOCX用于满额拒绝检查。原始大字节声明以无损gzip/原SHA保存，全部14个当前预约总计恰256MiB；每项目至少两个适用目标。使用真实状态目录成员的两种合法枚举次序控制，成员集合/原字节不改，不伪造容量或业务结果。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_reservation_lengths.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/reservation-lengths

操作与输入：先接受完整256MiB未收到正文的预约，核没有资料/CID/AID/处理任务，新增独立有效小DOCX声明拒绝且业务表和全部传输状态文件不变。满额时同SHA同长度新提交仍可复用，不重复计费且旧upload_id仍准确续传。在每项目至少两份20MiB目标上，以新submission声明同一SHA但上述有效小DOCX的长度（正常格式范围），容许明确拒绝或安全接收；拒绝必须不留下状态/预约，接收也不能降低仍可恢复的原20MiB承诺。对每个动作及两种合法目录枚举顺序，再申请上述有效小DOCX均必须拒绝、存储不变；原所有合法绑定/已收进度仍可用，不创建正文/CID/AID或处理。输入/原始请求响应、合法枚举成员与顺序、完整状态前后及源字节摘要留存。

预期与完整观察：[SC10/reservation-lengths] 同一实际字节可去重，但不同不可信长度声明不能使当前合法大预约缩水；达到256MiB后独立有效小原件仍拒绝，容量不能依赖文件系统枚举次序。拒绝的元数据声明不能毒化其他合法传输或改变原预约；不得借丢弃另一项目的有效大声明通过测试。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-staging-dedup — 实际未发布原件达256MiB时相同字节不重复计

前置与数据：独立档案有已发布且可读的Word控制资料；分别明确纳入合法图像PDF文件来源，无OCR配置，首次处理失败但保留有资格的候选。12份原件各20MiB另1份16MiB，原件SHA独立、实际总量恰256MiB；每来源只有一文件，避免来源128MiB预算先触发。原件均合法且页面/图像/解码和任务规模低于其他预算。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_staging.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/staging-capacity-dedup

操作与输入：按真实默认额度逐份采集，核13份失败是缺OCR而非暂存，均有自己的CID/AID重试目标、无已发布版本；独立检查保存原字节/长度/SHA及实际256MiB未发布存储，已发布控制原件/结果不计暂存。再以不同路径、不同来源纳入一份与已保留候选完全相同原字节的合法PDF，核其新文档候选及缺OCR失败可见；其余13份候选、原件与重试目标保持，物理原字节没有再增长或被挤掉，控制资料旧引用/原件继续可读。保存原件无损压缩附件及实际存储/所有ID和状态。

预期与完整观察：[SC10/staging-capacity-dedup] 等于256MiB不因该额度拒绝，后续重复相同实际字节仍可保留独立候选，不累计两次实际字节、不淘汰已有可重试候选。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-staging-plus-one — 实际未发布暂存新增到256MiB加1前拒绝

前置与数据：另一独立档案及已发布Word控制；相同类型合法缺OCR失败候选，逐份填充到256MiB减去待测小PDF长度再加1；该待测PDF为未出现过的合法原件，加入后恰比总上限多1字节。每文件/来源及PDF其他预算均合法，原始字节长度/SHA及总和独立冻结。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_staging.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/staging-capacity-plus-one

操作与输入：纳入待测小PDF前核全部原件/候选/重试目标与实际未发布总量；明确refresh后必须报告256MiB额度拒绝，不发布/处理新的原件。逐文件核已有全部候选/重试目标和保存字节未变，新增原件与其临时块没有被先写入快照存储再遗留，实际未发布字节仍为原总量且不超256MiB；已发布控制资料/旧ref/原件继续可读。

预期与完整观察：[SC10/staging-capacity-plus-one] 接受前预留容量，超1拒绝且不留下超额原件、不挤掉旧候选；不能只看逻辑CID总量而忽略已写物理字节。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-transfer-expiry-raw — 过期未提交原件释放预约与独占字节，保留共享和已提交内容

前置与数据：Local/Hub各独立合成档案的真实管理上传HTTP接口（进程内TestClient），普通/全局项目。先保存一份可检索DOCX及一份完整但仅图片而处理失败的合法DOCX候选，两者真实raw/结果/资格作保护对照。按不变256MiB总量和20MiB单份上限建立未commit预约，含两个独占部分接收、两个独占完整接收、一个由新活跃提交共享的incoming；另含两个未收正文的故意虚报长度预约，其SHA对应有效小Office原件。仅在测试自有状态中将这些未commit created_at回拨25小时来构造TTL输入，活跃共享别名不回拨；已commit对照也回拨该传输字段以验证不受TTL删除，不伪称真实等候25小时。大预约仅为资源承诺，不作为格式成功；原始承诺字节按原SHA/大小无损gzip留证，不缩阈值。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_transfer_expiry.py`、`tests/test_document_formats_managed_acceptance.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/raw-expiry-admission

操作与输入：先在独立字节/声明真值等于256MiB时请求另一有效原件，确认超量拒绝；构造过期输入后，以新提交身份按真实准入入口触发回收并接收两个原本被旧错误长度承诺约束的有效小原件预约。 另在两端两个项目中真实完成原件字节校验后，公开移除更新目标使第二次领域校验拒绝，核无新CID/提交回执；真实新准入触发回收。

预期与完整观察：[SC10/raw-expiry-admission] 过期未commit承诺及无其它用途的字节可释放，不再永久堵死容量或让旧错误长度阻断新合法提交；已有内容/任务版本没有被改写。 字节commit不等于永久领域接受；被拒绝的独占原件不永久占容量；合法已发布/失败候选/共享活跃提交仍受各自授权保护。

### SC10/raw-expiry-shared-current

操作与输入：逐份核独占过期incoming已回收，仍由新活跃提交引用的同SHA前缀逐字保留且可继续下一真实块；逐当前失败候选核CID/AID/重试目标及实际原件不变，已发布对照全文/表格/原件仍准确。

预期与完整观察：[SC10/raw-expiry-shared-current] 共享字节不误删；已commit合法候选和已发布快照不因24小时规则失效或丢失，不用仅元信息相等代替实际保存字节。

### SC10/raw-expiry-replay

操作与输入：用原过期upload_id/提交身份尝试继续旧开始/块/commit，并从新独立Python进程再次读取相同传输状态；核明确过期/重新传输拒绝及无新增CID/AID/资料。

预期与完整观察：[SC10/raw-expiry-replay] 回收与普通进程重开后仍明确要求重新传输，旧过期进度不会被静默当成新上传成功或复活资料。只组件进程，不代表平台服务重启。

### SC10/raw-expiry-refill

操作与输入：按独立剩余容量真值，以新唯一承诺补回实际/预约总量恰256MiB，再请求另一正长度有效小原件；重复核合法共享与已提交对照及未发生内容处理的新资料计数。

预期与完整观察：[SC10/raw-expiry-refill] 界内允许、超界拒绝；不能只释放首个过期槽或漏计残留/共享字节；没有为未commit资料创建CID或启动解析。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-watchdog-health — 内容任务仍活跃时独立监督失效，五秒终态和回收后仍可明确处理

前置与数据：Local及认证Hub分别使用全新独立档案的真实前景HTTP服务，在POSIX实际有独立watchdog的平台执行。普通/全局各none、旧ready、旧partial各两份独立PDF目标，共每创建端12目标；旧发布逐份先核独立源全文/全表及原件。另有未关联项目的已发布资料和旧引用作保护对照。用任务自有启动hook在真实worker中建立有握手的真实后代和有界待释放门，原件已合法捕获、任务实际processing、watchdog实际工作；不伪造PID/时间/状态、不降低生产预算、不复用或修订保留的取消/C1/字符串argv用例。独立保存完整ctime/argv/exe/cwd和实际父子关系，诊断与门记录留在任务外的自有证据目录。Windows没有此POSIX watchdog，不从本例认Windows Job或服务/普通用户/安装通过。 本轮修订的仅是测试观察器：真实正常退出时命令行已空/额外元信息消失不能自行制造产品异常；异常注入仍只对已独立登记的当前活任务启用。另回归相同进程观察设施及真实来源屏障，Windows门内Python须为登记启动器或其已验证后代，不要求它等于venv启动器PID。Ubuntu22.04调查原包保留，不替代必需24.04格。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_watchdog_health.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/watchdog-health

操作与输入：先以未触发的相同观察器核正常任务/非目标不受影响；逐个适用目标核真实worker、后代、watchdog仍活且已属于当前CID/AID/本任务根，其他资料能查询读取。分别让独立watchdog在真实worker仍被门保持活跃时发生现场错误类别AccessDenied的未处理异常，以及非任务完成原因的实际exit0；每动作前状态/项目两目标分别覆盖两种退出。注入仅在独立核验的当前worker命令行观察处启用，非目标调用保持原样，明确这不是内核权限故障重现。独立观察watchdog实际消失/退出，之后五秒内逐任务核failed/finished/明确监督原因、无新发布、原CID/AID当前合法候选及完整原字节仍保留、活跃槽位释放、worker及已登记后代不再存在。旧ready/partial整套发布与旧引用全文/全表/原件及未关联项目全部不变，无旧状态者仍V/P0。保留诊断和原件，实际临时处理payload须释放。解除测试门后，以同一保存候选的明确CLI重试及服务中下一合法上传分别证明可处理和正确发布/检索/读取；不把交互CLI当服务身份交接已验。所有清理仅按独立核验的本任务身份，失败时也有界释放本测试门并核全部成员，不用全局pkill。

预期与完整观察：[SC10/watchdog-health] 必要监督缺失不能继续产生成功结果或把监督traceback冒充原生OCR错误；实际监督失败有界终止、五秒终态/树与槽位/临时payload释放，合法候选及旧快照不丢，明确后续处理可用，其他查询无需等任务结束。两种真实退出和全部适用目标逐一断言，不能只第一份正确、只处理非零退出或伪造None通过。本子域不认完整RSS/temp/time边界、原现场内核根因、父服务停止恢复或E/H/X。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-complete-resource-boundaries — 完整资源额度、暂存生命周期及任务监督隔离

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_candidate_gc.py`、`tests/test_document_formats_candidate_recovery.py`、`tests/test_document_formats_cell_limit.py`、`tests/test_document_formats_guard_channels.py`、`tests/test_document_formats_numeric_limits.py`、`tests/test_document_formats_ocr_page_limit.py`、`tests/test_document_formats_ocr_timeout.py`、`tests/test_document_formats_platform.py`、`tests/test_document_formats_processed_acceptance.py`、`tests/test_document_formats_processed_binding.py`、`tests/test_document_formats_processed_boundaries.py`、`tests/test_document_formats_processed_capacity.py`、`tests/test_document_formats_processed_crash.py`、`tests/test_document_formats_processed_manifest.py`、`tests/test_document_formats_processed_transport.py`、`tests/test_document_formats_received_validation.py`、`tests/test_document_formats_reservation_lengths.py`、`tests/test_document_formats_resource_termination.py`、`tests/test_document_formats_resources.py`、`tests/test_document_formats_source_budget.py`、`tests/test_document_formats_source_result_budget.py`、`tests/test_document_formats_staging.py`、`tests/test_document_formats_total_time.py`、`tests/test_document_formats_transfer_expiry.py`、`tests/test_document_formats_transfer_recovery.py`、`tests/test_document_formats_transfer_recovery_controls.py`、`tests/test_document_formats_watchdog_health.py`、`tests/test_document_limits.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/canonical-other-paths

操作与输入：一次完整资源结果汇齐numeric、cell100k、OCR50/30、total300/RSS/temp/slot、source raw/result128、HTTP/块/文件原预算、processed raw+result容量/预约/保护与TTL/hard-exit及PDF guard；逐列原B9等于/+1独立见证，不能只以processed小子域关闭本宽check。

预期与完整观察：[SC10/canonical-other-paths] B2/B9全部文件、容器、结果、来源、HTTP、暂存、任务及PDF解码/像素预算在边界允许、超额拒绝，来源总预算不得按枚举前缀伪成功。

### SC10/expiry-other-paths

操作与输入：作为同一完整资源结果核上述全部原B2/B9域；特别加入processed pending/accepted/raw-only及共享result/孤立容量/过期提交拒绝的真实TTL/GC与恢复矩阵，保留committed合法候选，不改变本宽原expected或丢源预算等其他域。

预期与完整观察：[SC10/expiry-other-paths] B2/B9全部文件、容器、结果、来源、HTTP、暂存、任务及PDF解码/像素预算在边界允许、超额拒绝，来源总预算不得按枚举前缀伪成功。

### SC10/other-budgets

操作与输入：按完整资源矩阵逐原额度实际equals/+1核文件/ZIP/全文/结果/sheets/pages/OCRpages/source raw/result/HTTP/block/staging/tasks/PDFpixeldecode；用真实原parse/OCR/时钟/OS RSS/完整inventory而非下调阈值，合法预算竞争按原优先级判定。

预期与完整观察：[SC10/other-budgets] B2/B9全部文件、容器、结果、来源、HTTP、暂存、任务及PDF解码/像素预算在边界允许、超额拒绝，来源总预算不得按枚举前缀伪成功。

### SC10/task-supervision

操作与输入：真实300s原任务预算、全树合RSS>1GiB且单process<1GiB、任务总st_size256MiB等于3sample/+1终止，以及同archive两controller单槽自动前进；逐stop开始至监督成员/active/cleanup≤5s、旧全套/另一资料查询/原件与saved同CID新AID恢复；安全线程阈值不降低产品额度，稀疏不冒物理ENOSPC。

预期与完整观察：[SC10/task-supervision] 每档案跨进程只有一个内容处理任务，实际树RSS、临时空间和总时间受到监督，停止/异常后5秒内终态及槽位回收，其他资料可查询读取。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC10 / TC-008-finite-office-security — 有限恶意文档与读取竞态不得产生外部副作用

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_raw_read_races.py`、`tests/test_document_formats_security_packages.py`、`tests/test_document_formats_update_paths.py`、`tests/test_document_formats_web_failures.py`、`tests/test_document_scanning.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC10/hostile-input

操作与输入：合取有限安全包Local/Hub公开creator、root真密码夹具/独立decrypt、读取首块后inplace/replace/link竞态、原managed父/root/link/junction/权限路径和PDF安全样本。逐独立源raw+mtime/外部canary/file+network+Popen阳性/阴性与业务零额外、失败不发布/controls/恢复/cleanup；不是任意攻击穷举。

预期与完整观察：[SC10/hostile-input] 改后缀、畸形、加密、宏、ZIP路径/实体、外链、链接/junction、权限拒绝及越界读写均拒绝，原件/其他资料/外部路径保持不变。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC11 / TC-008-minimum-installed-mac — macOS最低Python独立wheel的四类文档真实业务

前置与数据：macOS普通账户，独立Python3.11 Local/Hub环境各只安装本轮对应wheel[documents]；绑定wheel实际SHA及包内模块/静态文件，基础Hub无smm_local依赖。测试驱动在源码环境生成独立输入，但所有产品CLI从非源码cwd以安装环境Python -I运行，实际模块路径须在对应site-packages，逐文件SHA与wheel一致且不含源码路径。普通及全局项目各Word/Excel/nativePDF/OCRPDF四个独立目标，同格式在两项目原件/锚点不同，另有无关联项目负控。该项仅最低版本本机安装业务，不代其他OS/浏览器/受管服务/六方向或完整E1。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_installed_minimum.py`。

既有载体线索：`document-formats-minimum.yml`；本TC完整业务边界以下列逐check预期为准。

### SC11/minimum-installed-mac

操作与输入：先核两套解释器真实3.11/OS/UID/prefix和安装模块文件与wheel原字节，Hub隔离环境不能find_spec(smm_local)。分别通过真实CLI创建普通/全局及独立负控项目，配置绝对本地OCR路径与语言，明确add/refresh合成资料目录。逐两项目核来源/文件ID全集与ready/V/P1；逐份按自己的独特锚点项目搜索，核正确唯一ID/来源/版本/原SHA，另一项目与无关联项目零结果；沿该CLI返回引用读取全文和全部表格，每表按独立源维度/全部格/跨度唯一映射，OCR逐行独立源词可见且方法标识OCR。逐份从同引用核original-info并实际导出原件，与冻结输入逐字及SHA比较，不能以元信息相等替代。捕获后移走测试自有源文件，再用相同旧引用从实际新CLI进程逐份读全文/全表/原件，V/P及字节不变。原始输入/真值、模块清单、请求argv/退出/stdout/stderr及下载持久留存。

预期与完整观察：[SC11/minimum-installed-mac] 最低3.11可在两个真正独立安装包中完成创建端解析/本地OCR、按项目准确检索、完整表格及准确原件读取；产品不能借源码或另一包补依赖，不能只首份/首表正确、两项目混用或源文件离线后失去已发布快照。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC11 / TC-008-minimum-installed-platform — 真实普通身份独立安装最低Python并完成所有格式的检索读回

前置与数据：测试资料和所有预期先定义；Local与Hub各只有自己的准确wheel及含hash锁定documents依赖，最低3.11实际解释器。普通身份独立观测，POSIX非0 UID，Windows无Administrators组的真实独立账户。当前native批仅Mac；其他OS必须各自执行证据，不凭同一源码推广。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_minimum_custody.py`、`tests/test_document_formats_minimum_platform.py`、`tests/test_hub_documents_contracts.py`。

既有载体线索：`document-formats-minimum.yml`、`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC11/minimum-installed-platform

操作与输入：先核wheel/CRC及安装所有本包文件/METADATA逐SHA，-I且非源码cwd，错误SHA及源码导入负控均拒绝，Hub不能import Local。独立实测Python3.11、系统与普通UID/SID；两端普通/全局每端8份DOCX/XLSX/原生PDF/真实扫描PDF共16份，配置revision1及OCR实际就绪。每次真实新CLI进程按项目完整搜索，其他项目零命中；逐份全文独立源单元/顺序、全表所有单元跨度/定位、信息与实际原件下载逐字核对。删除源后逐份旧ref及搜索仍保持同版本、完整结果与原字节。保留原命令、输入、独立真值、全部返回及原下载。 另实际执行采证器两个故障控制：材料准备尚无manifest/target时原stderr二进制及上下文仍保留；有业务失败/原件下载时连同准备logs一起逐字保留。不把collected当业务passed。 Windows/其他OS的隔离产品CLI统一显式-X utf8（-I会忽略PYTHONUTF8环境），与既有通用Probe一致。故障采证控制中的不透明字节明确用.bin后缀，不将它冒称有效Word；真实16份支持格式原件和断言不改。

预期与完整观察：[SC11/minimum-installed-platform] 最低Python真实安装可完成列明业务，不能从安装成功或模块import代替内容检索；不读源码产品、不以管理员冒普通用户、不跳过实际OCR，不从本项认完整Web/MCP/E/H/X或其他平台已通过。

### SC11/package-platforms

操作与输入：使用最终MIN三OS Python3.11与source/package+E/X独立双wheel安装原件，核完整模块/资产/锁/optional创建依赖及base receiver无处理依赖实际环境；普通身份最小格式/OCR业务逐份有效，不拿单Mac/历史包替本轮三OS。

预期与完整观察：[SC11/package-platforms] Local/Hub基础包独立安装，Hub不依赖Local；documents可选依赖与基础接收能力分离，最低Python3.11及当前CI三平台完成所需实际业务。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC11 / TC-008-snapshot-restore-set — 两端恢复清单包含持久原件与处理结果并保留当前保护边界

前置与数据：独立临时档案及实际随机回环端口Hub、任务自有令牌，无系统服务。三分支：本机已初始化文档同步、本机连接Hub但只通过CLI导入且文档同步从未初始化、Hub自有文档。各普通/全局项目有不同原件和锚点，至少DOCX/XLSX成功及有效扫描PDF因未配置OCR失败的真实捕获；后两端已有同步/接收架构仅用于恢复清单，不代表跨平台或六方向验收。另验旧布局无快照目录。 补充真实前景Hub保持运行及持有processing-service lease的独立分支，真实Mac普通UID与Windows原生文件锁组件；后者管理员SSH身份只认共享恢复清单组件，不冒称E/H标准用户。原三分支、两项目六资料及旧布局保持执行。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_restore_runtime_leases.py`、`tests/test_document_formats_restore_set.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC11/snapshot-restore-set

操作与输入：使用真实CLI配置独立Hub、创建项目、纳入并刷新资料；核独立原件SHA、成功与失败捕获及结果图。记录SQLite一致备份，公开prepare-restore后逐路径核数据库、已有管理副本及快照持久目录均在恢复清单内，tasks和运行锁及当前保护文件在排除清单。按清单复制到任务目录，保留当前post-prepare保护文件不覆盖；逐份核全部持久blob字节、结果摘要及SQLite完整性/元数据，保护记录保持且正文处于冲突停止状态。旧布局不新增不存在的快照目录。 另读取真实运行中Hub services目录的registration/status和锁，以公开prepare-restore取得清单并按该清单复制；运行租约整个services目录必须排除，不尝试复制Windows正在持有的强制锁，也不把旧running登记写入新档案。保留每个未排除复制路径/真实OSError；现存数据原件/结果/传输仍完整复制并核字节。

预期与完整观察：[SC11/snapshot-restore-set] 已发布和失败候选的原件、处理结果及已有持久传输状态不因目录清单遗漏丢失；从未开启文档同步的私人文档也被纳入。任务临时目录和进程锁不作为可恢复状态；恢复不复用旧保护文件或悄悄重开正文授权。此项只清单和按清单一致复制，不宣称整条兼容/真实系统服务恢复验收通过。 services运行锁与登记不是持久档案数据，原生Windows不得因复制当前持有租约失败；不能只在测试中跳过lock掩盖产品清单遗漏，必须由公开清单明确排除。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC11 / TC-008-help-document-discovery — 真实帮助与文档旅程可发现且无业务副作用

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_cli_help.py`、`tests/test_document_formats_help_discovery.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC11/discoverability

操作与输入：真实Local/Hub顶层与documents/status/configure/reprocess/read各help在new/既有档案核完整UTF8原输出；冻结README/TRIAL/Skill/acceptance文档字节与链接、逐文件/DB/settings/guards前后同；合取最终E实际业务输入值来源/身份/OCR准备旅程，不创造table子命令/MCP管理写功能。

预期与完整观察：[SC11/discoverability] 用户与Agent可从README和各层CLI帮助完成安装、OCR状态/配置、项目纳入/上传、检索、表格/原件及失败目标重试，默认关闭和限制可达。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC12 / TC-008-evidence-recovery — 加密CI原件的完整回收及故障门控

前置与数据：控制端在真实CI前持久保存私钥并用重新加载的私钥验证小样解密，runner只得到对应公钥。真实CI产生独立Word、双页PDF、两份实际浏览器下载和真实Playwright轨迹/截图，完成前景小样HTTP服务器实际清理，公钥加密后上传GitHub artifact。控制端保存实际run/job/artifact元数据、下载原ZIP和预期run/commit/job/name；不把该前景服务器清理当原生SMM服务H5。另用独立本地封装和可控provider注入故障，不声称在GitHub造实际失败或过期。 当前控制端私钥在真实run46093625422之前持久化并自检，runner只得公钥。真实CI head6811238688674fbf156c0b0b7ee4af5ab58609ca官方artifact15242560065已下载核官方长度/摘要/CRC并解密；实际9文件小样的Word/PDF原件及下载、PNG、浏览器trace和清理均保留。不把它当完整E/H/X。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_evidence.py`。

既有载体线索：`document-formats-evidence-probe.yml`、`local explicit fresh-artifact recovery test`；本TC完整业务边界以下列逐check预期为准。

### SC12/evidence-recovery

操作与输入：对实际artifact按ID、run/commit/name/长度/SHA下载并核验，使用持久私钥解密、逐文件SHA核完整集合并实际打开所有文件；独立核Word全部预期锚点、PDF两页文字、两份下载字节/SHA、真实trace的goto/两次点击和截图格式及实际清理前后。核私钥验证时间早于artifact创建。再分别注入上传失败、未生成artifact、控制端离线后恢复、错误密钥、坏归档摘要、密文破坏、另一job上下文、缺清理/清理失败、过期不可取；失败原错误与尝试保留，恢复新增收据不覆盖。 不跳过真实回收分支：显式提供当前官方原ZIP/元数据/context及控制端持久钥路径；核事前keyreceipt时间与公钥SHA、实际归档与逐成员hash、九成员全集、Word独立源单元、两页PDF固定源词、两次实际浏览器click trace与PNG及真实HTTP线程/端口关闭前后。原错误key/digest/cipher/context/清理/上传、离线恢复及过期控制同次全回归，错误不出现verified、修正后另次恢复且失败原件不改。

预期与完整观察：[SC12/evidence-recovery] 真实成功分支生成recovered_verified，artifact/run/commit/job/name、manifest/逐文件摘要和全部原件/轨迹均实际匹配且可读，原件与两次下载成套。各故障分支保留incomplete且没有发布回收目录或通过回执，上传失败不触发后续provider下载；离线失败记录保留，恢复实际得到原字节并可打开；私钥/原artifact不删除。仅完成业务job/上传/加密不能判回收成功。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC12 / TC-008-evidence-text-portability — 同一证据密钥及JSON不因系统换行格式被误判

前置与数据：任务自有随机生成密钥与独立固定原字节、原JSON；分别以真实LF及CRLF公钥文件生产信封。只测试采证工具，不改变产品，不把单元控制当真实三OS交付。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_evidence.py`、`tests/test_document_formats_evidence_key_format.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC12/evidence-text-portability

操作与输入：LF与CRLF公钥加载为同一精确密钥，分别实际加密、用持久私钥解密，核源字节/长度/manifest及规范公钥指纹；UTF8-BOM JSON正文和清理记录实际读取且原字节不改，中间/尾部多余BOM仍按坏JSON拒绝且不出现回收通过。原错误密钥、坏摘要、密文破坏、context、缺清理/失败清理/上传失败、离线恢复与过期控制全部回归。两准备失败采证控制真实运行，保留原stderr二进制/context及下载字节。真实CI可选用例没有显式原包/私钥时只能skip，不作live proof。

预期与完整观察：[SC12/evidence-text-portability] 等价文本封装不误拒绝正确密钥或合法JSON；真正错误仍拒绝、不会发布recovered_verified。保留历史Windows原包、原错误与仍因错误测试扩展名不能完整打开的事实，不宣称该历史格通过。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC12 / TC-008-platform-runtime-controls — 跨平台运行设施保留身份、禁外发和真实退出证据

前置与数据：任务自有合成Local/Hub前景进程及独立外来进程控制，均随机回环端口和nonce；使用实际解释器/启动器而非伪造平台。parent和独立Python子进程安装同一有界观察器；Windows检查实际venv launcher/serving父子链，POSIX通常同PID。仅准备阶段安装锁定依赖，不连接业务Hub或真实文件。每次保留实际PID/创建时间/exe/argv、原stdout/stderr、源文件SHA、HTTP身份与清理。ESXi SSH管理员只作C1设施诊断，不冒充标准用户或系统服务。 本轮最终carrier在固定提交上实际运行，按本任务独立档案与冻结输入取证；Agent为派发/观察者，业务操作者是实际runner/token/服务。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_guard_channels.py`、`tests/test_document_formats_platform.py`、`tests/test_document_formats_live_json.py`。

既有载体线索：`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC12/platform-runtime-controls

操作与输入：分别对parent/独立子进程执行原生和标准库fallback socketpair收发与asyncio启动，随后尝试业务socket.connect和create_connection（包括loopback）并要求阻断；保留实际非ASCII stdout/stderr字节。真实Local/Hub进程经任务nonce/档案/owner/命令/允许解释器与实际父子链登记身份，拒绝另一档案/nonce/非后代PID及变更身份；正常停止验证自己的服务进程、启动进程和端口退出，外来控制进程仍活着。对POSIX区分大小写和Windows normcase/可适用命名空间作独立已知控制，不用解析实际来源来补结果。失败时finally收集诊断和清理，不掩盖原异常。 Windows对状态快照用实际普通持有reader/共享删除reader/持续deny-read控制；真实初次创建、同路径原子替换及旧handle/新路径各字节独立核。状态读前后仍核原PID/ctime与原截止时间。

预期与完整观察：[SC12/platform-runtime-controls] 合法标准库内部通信及实际服务可用；业务联网仍被拦截，源/处理观察限制不减弱；真实服务允许合法平台启动器差异但不接纳外来PID，停止仅针对本任务已核身份，源文件不改且外来控制不被杀；UTF-8日志完整可读。缺环境明确未验证，不据此认领SMM文档业务、普通用户、服务或完整E/H/X。 新lease写入与共享reader重叠时不制造监督失败；不共享删除的reader与持续拒读仍失败，不降ACL、不吞未知Winerror或重置任务预算；完整LocalService服务另由H4/H5实测。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC12 / TC-008-final-platform-matrix — 最终同版C1、安装版、原生服务与跨OS矩阵完整

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：该项以所列真实平台/原件操作为主，无单一pytest替代。。 补充叶子与方法：`scripts/acceptance/document_formats_browser_session.py`、`tests/test_document_formats_browser_session.py`、`tests/test_document_formats_browser_session_integration.py`。 本轮补充：`tests/test_document_formats_browser_session_production.py`。 补充停止组件及清理状态控制：`tests/test_document_formats_hub_shutdown.py`、`tests/document_formats_hub_shutdown.py`、`tests/test_document_formats_scm_stop_retry.py`。

既有载体线索：`document-formats-cross-os.yml`、`document-formats-installed-content.yml`、`document-formats-installed-lifecycle.yml`、`document-formats-minimum.yml`、`document-formats-native-posix.yml`、`document-formats-native-scm.yml`、`document-formats-source.yml`；本TC完整业务边界以下列逐check预期为准。

### SC12/platform-matrix

操作与输入：读取本轮最终冻结C1三OS、MIN三OS、E-content/E-lifecycle各三格、H真launchd/systemd/SCM三类和X六方向全部完整结果/身份/原件/独审；creator三份仅为真实来源准备，逐receiver方向独立，未到/skip/失证格明确未完成。 H3三平台必须在同一已认证Hub浏览器页/context跨实际服务停止/启动，允许原凭据输入按生产行为清空FileList；用window标记、同一输入节点和后续change事件确认无重选；前后分别发生该同页的认证search/read/original成功，无reload、goto重建页、重新选择凭据或借另一页请求充数。前置校准须在真实生产Hub页面认证后FileList为空时成功，再次选择后重新清空仍应拒绝；保留reload/reselect/替身页及真实replay的stdio/Local浏览器驱动控制。 共享36项源校准先在每个实际OS执行：真实Hub.server的两独立档案以已完成的HTTPS池连接保留/关闭对照验证原CLI25秒停止预算，清理方法直接走真实父类清空PID后的失败重试状态；只有完整登记可继承，未知/拒读失效，不能采样维护者自身，原8秒后代观察不变，失败保存与重试文件名分开。短ASCII证据目录仍保完整case标识/预期，不能降低授权或业务断言。校准不能代替真实服务同页重启、每份原文/全表/原件和最终账户/ACL/seclogon恢复回执。 Windows受管Hub源TLS两节点只由管理员初始化独立测试根并实际执行；普通账户C1的明确角色skip不算通过，须核SCM同测试源36项零skip原件，所有H1–H5仍单独满足。

预期与完整观察：[SC12/platform-matrix] C1与E1三OS、H三类真实原生服务、X1六个方向均取得本版实际完整结果与独立复审，身份/入口/逐份材料/重启/清理符合SPEC矩阵。 重启后无需重新选择凭据这一行为由真实同页前后业务原件证明，单纯旧ref可用或新页重选认证不代替本项。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。

## SC12 / TC-008-final-business-originals — 所有最终业务格原件与关键轨迹可真实回收打开

前置与数据：固定最终候选SHA；本任务新建独立档案/项目及预冻源材料、完整raw/canonical真值/合法来源资格/对照；需处理者已准备原预算组件与OCR资产，接收者按该格基础包环境；身份/CID/AID/V/P从实际公开状态取值。

完整执行方法：先执行本文件通用步骤1–8；本TC每个检查的所有实际目标/前状态/格式入口/平台原件合在一次当前结果中。原business action由真实测试/runner/服务执行，Agent逐原件观察，不冒手点业务。

既有直接节点文件（定位依本轮case-map到真实item，不能按文件名假定全达）：`tests/test_document_formats_evidence.py`。

既有载体线索：`all selected business carriers`、`document-formats-evidence-probe.yml`；本TC完整业务边界以下列逐check预期为准。

### SC12/readable-originals

操作与输入：在有可恢复私有key custody且官方artifact/run/head/job/attempt/digest匹配后，实际认证回收各最终业务格完整payload，按manifest核每memberSHA/type/size并打开对应raw/canonical/table/HTTP/stdio/关键PNG与trace操作定位；25MiB原生包只取本TC完整相关原附件和full custody指针，不仅hash/bool、不截断原件。

预期与完整观察：[SC12/readable-originals] 实际原件与关键浏览器轨迹可打开，证据含准确版本、独立真值、真实身份、原始和脱敏摘要及回收核验收据；缺必要格或原件不能判通过。

记录及复审：每check给真实run/job/item/member/trace-action定位和原预期逐字段观察；没有所需原件或实际未到则保留未完成，另一case通过不补本TC。相关业务原件必须可打开；提交后由独立Reviewer复审，本文作者不自审本候选。
