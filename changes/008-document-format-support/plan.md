# 实施计划：008 文档格式处理、结果同步与检索

状态：维护者于2026-11-24确认修订版PLAN，授权提交、创建及合并本阶段PR，并在实际合并后直接进入实现与验证。本阶段提交计划与组件研究记录，不代表产品已实现或通过正式验收。依据[已确认意图](intent.md)与[已确认SPEC](spec.md)；SPEC由[PR #41](https://github.com/yangbobo2021/smm-local/pull/41)合并，基线9d9faeed52d388f15a1d3fff92073d34c0156262。目录进度见[导航](../004-project-knowledge/README.md)。

## 阶段边界与进入条件

维护者确认PLAN后，经独立阶段PR提交、合并并读回MERGED，才进入测试实现、产品实施和正式验收。实现阶段的代码、说明、验收证据和干净上下文PR Review通过后再交维护者决定合并；本次不预先授权合并后续实现PR，不发布或升级日常安装。涉及已确认行为或必要验收变化，先回SPEC确认；模块/方案/方法调整在相应实现提交中更新本PLAN并说明原因。

使用独立008工作树、测试档案、证书、身份与服务；不改原始脏工作区，不连接日常Hub/VibeInsight、不读取用户文档、不使用家庭ESXi。006/007可复用代码和方法，旧执行不能作008通过证据；007未完成项继续单列，不因本次提交关闭。

## 确认前可行性门G0-P与当前事实

G0-P属于PLAN阶段：锁定方案、关键依赖和材料来源，以最小原型验证关键风险并如实记录环境能力。当前已完成本机原生PDF/OCR/离线材料、Flate边界及Linux/Windows能力观察；它们不等于R008通过。维护者确认本轮不做macOS系统服务权限预检；其他平台组件的最小安装/启动探测在G0-I中先于依赖该组件的业务步骤完成。完整PDF安全路径按实现阶段TDD落实，不要求PLAN阶段预先实现；研究CI原件回收单列证据待办，不作为需求/设计失败或本PLAN合并阻塞。正式E/H/X、额度和质量要求保持，改变已确认行为仍先回SPEC确认。

| 探测对象 | 本轮实际结果 | 仍缺什么/进入条件 |
|---|---|---|
| Python与原生PDF | macOS15.3.1 arm64/Python3.11.11安装固定候选依赖，完成两页原生文字、网格提取、渲染、XML实体拒绝与RSS读取，见[依赖记录](planning/dependency-feasibility.json) | 3.14及其他OS的依赖安装小样尚未执行，不能从PyPI元数据推定全部就绪 |
| 本地OCR/扫描网格 | 独立前缀Tesseract5.5.4/Leptonica1.87.0；两份无文字层的合成扫描PDF，经网格定位→OCR词框归格，chi_sim+eng/PSM3候选下逐格匹配、CER=0，见[含失败历史的记录](planning/ocr-feasibility.json) | 仅两份单页清晰小样，不替代多页/混合/复杂布局、其他OS或服务执行；字体仅用于研究，不作为产品/正式CI的默认分发材料 |
| 语言与运行材料 | eng/chi_sim实际文件与tessdata_fast4.1.0冻结提交的Git blob身份一致，记录各自SHA256；本机34个运行依赖包均按SHA256核对并完成离线重装/程序启动，见[离线材料记录](planning/offline-runtime-feasibility.json) | 其他OS完整闭包、可重新安装的材料及组件小样仍须取得，不能只冻结顶层版本号 |
| Linux/Windows身份与服务能力 | [临时CI预检](https://github.com/yangbobo2021/smm-local/actions/runs/45415550540)：Ubuntu普通UID1001的user-systemd可用；Windows独立标准用户凭据进程非管理员、session2，SCM创建配置成功，删除已尝试但无删除后查询，见[能力摘要](planning/platform-preflight.json) | Windows原生LocalService启动/OCR、普通浏览器以及3.11依赖尚未证明。Limited runneradmin任务实际仍是管理员，不能作E1客户端；普通任务路径失败、凭据进程路径成功须分别保留 |
| macOS系统服务 | 读取system domain成功，sudo -n不可用；本轮未注册服务 | 维护者明确本轮不做系统服务权限预检，不阻塞PLAN合并。后续正式H-mac仍须实际系统launchd证据，不能以foreground替代 |
| PDF增量预算 | PDFStream有界Flate原型证明单流/同页多流累计32MiB边界及+1拒绝、全文件128MiB边界及+1拒绝，见[原型记录](planning/pdf-budget-feasibility.json) | 非Flate/预测器、跨页共享对象归属及PDFium安全中间路径进入实现阶段测试/实现；在相应功能交付前完成，不能将未覆盖路径判通过 |
| 研究证据回收 | 原脚本/安装日志/样本/原JSON留在持久忽略目录.acceptance-local/008-plan-probe；公开probes与摘要可复核 | 本次CI artifact下载遇到网络失败，保留原件回收/校验待办；不因此改需求或阻塞PLAN合并，未回收前不将对应证据标完整或正式通过 |

后续分别追踪：①G0-I补对应OS的解释器/依赖/OCR最小安装和启动、正式字体/材料及身份权限；发现不兼容再调整方法，未就绪不能执行或判定相应平台业务通过；②完整PDF安全路径在实现中补齐，关键Flate风险已作最小原型；③研究原件回收只影响该份证据状态。无依赖的用例设计/共享实现可继续，不删必测格、不把未知写成成功，也不把完整业务验收前移到PLAN。

## 合并后执行准备G0-I

PLAN经确认、PR合并并读回MERGED后，才创建/续接AT-SMM-008和R008，登记确认版SPEC/PLAN及SHA，实施测试和产品。G0-I负责各平台组件最小安装/导入/OCR启动探测和候选专用部署，冻结材料/实际安装/观察器版本，建立TC设计、运行收据、独立Reviewer与证据索引。组件不兼容先修方案并更新PLAN，涉及SPEC行为变化先重新确认；正式业务验收留在实现后。

按本任务身份/目录重新确认TLS、浏览器、普通token/session和原生服务；注册临时unit/launchd/SCM、账户、任务或规则时保存前后查询，恢复准备改动。聊天不收密码，认证仅用于当次明确系统操作。正式执行前确认可接收独立Reviewer；缺少独立复审能力时保存记录并交接，不自签passed。处理、查询和服务启动均不下载OCR/data，材料从已核对离线包安装。

## 依赖与实现方案

### 固定候选依赖

| 用途 | 计划版本/方法 | 安装及验证约定 |
|---|---|---|
| DOCX/XLSX | Python zipfile + defusedxml 0.7.1；自行实现本稿明确的OOXML结构读取 | 有界流式读取真实成员、关系和内容类型，拒绝实体/宏/外部关系跟随；直接保留公式与缓存两份数据，不调用Office或公式引擎 |
| 原生PDF | pdfplumber 0.11.11、pdfminer.six 20260107 | 创建端worker取字符/几何和网格，不把库默认extract_text等同于全SPEC覆盖 |
| 页面渲染 | pypdfium2 5.15.2、Pillow 13.0.0 | 非V8/XFA构建；只在受监督worker处理，先查尺寸/展开预算，实际动态库和轮子SHA纳入材料 |
| 进程监督 | psutil 7.2.2 + Python标准库；Windows Job Object用ctypes | 统计任务树RSS/临时空间与单调时钟，不能只监控Tesseract PID；各OS实际终止/回收另验 |
| 合成样本生成 | reportlab 5.1.0，仅测试/验收依赖 | OOXML由独立ZIP/XML生成器构造；冻结中英字体、真值与生成器，不从待测解析结果生成预期 |
| OCR运行时 | Tesseract5.5.4/Leptonica1.87.0；本轮实际采用conda-forge的独立前缀发行 | 本机包/完整依赖闭包及SHA作为已实测候选；其他OS须分别冻结并实测。vcpkg基线2f8bf7a5bad48aaef99d80b221fca712f016ab8f仅保留替代构建研究，不把端口元数据当已安装结果；切换发行/构建必须更新PLAN并重做组件核对 |
| OCR数据 | tessdata_fast 4.1.0，提交65727574dfcd264acbb0c3e07860e4e9e9b22185，仅eng/chi_sim | 验证发布归档及实际两个文件SHA，解包到任务目录，处理尊重配置的语言顺序，数据不随查询/启动下载 |

直接依赖固定上述版本；实现时将本轮可行性环境解析到的cffi2.1.1、charset-normalizer3.5.3、cryptography50.0.2、pycparser3.12等传递依赖一并锁入按Python/平台校验的含hash安装清单，不只写宽松下限。macOS3.11安装成功不替代其他平台。两独立包各增加documents可选组，基础包不得强制装处理依赖；测试生成器不进入运行组。语言顺序比较保留全部失败记录：eng+chi_sim下第二份小样CER约8.33%，候选chi_sim+eng/PSM3在两份小样均为0；PLAN提出后者作为受控中英验收profile，仍需随PLAN确认。SPEC示例eng+chi_sim仍是合法输入，产品不能暗中换序；不同配置必须记录真实profile。无需引入NumPy/OpenCV或外部模型；扫描网格布局以Pillow二值化、线段/交点和闭合单元格检测实现，若达不到SPEC质量则修实现或回SPEC，不隐式加模型或缩小支持。

运行材料包含发行来源、实际架构、所有包/程序/DLL/dylib/so的版本/SHA、语言文件及许可。conda仅是本轮研究和验收材料准备工具，不进入SMM基础包依赖，也不由产品在处理时调用；普通用户仍可配置兼容本地OCR的绝对路径。若采用源码替代，另冻结编译器/CMake/vcpkg基线、triplet与源档。G0-P先完成离线安装小样，G0-I复用已验证材料，不在运行时访问包管理器。研究来源：[PDF库](https://github.com/jsvine/pdfplumber)、[PDFium接口](https://pypdfium2.readthedocs.io/en/stable/)、[公式缓存](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-formulas)、[OCR构建](https://tesseract-ocr.github.io/tessdoc/Compiling.html)、[冻结OCR端口](https://github.com/microsoft/vcpkg/blob/2f8bf7a5bad48aaef99d80b221fca712f016ab8f/ports/tesseract/vcpkg.json)、[语言数据](https://github.com/tesseract-ocr/tessdata_fast/releases/tag/4.1.0)。上游资料不是本项目验收证据。

### 实现阶段的方法调整记录

2026-11-25：实际冻结的双份双页Noto中英扫描样本暴露两类本地OCR错误：直接使用整页PSM3将“关”误识别为“天”，单一块分割又遗漏另一份资料的中文段落。保留原样本与失败结果，采用统一180阈值二值化、完整网格一次PSM3、剩余正文区域PSM11；仍使用配置的语言顺序和同一Tesseract，不逐格启动、不接外部模型。每页全部布局/渲染/OCR仍共用30秒，强承诺质量/逐格真值和所有SPEC验收条件保持。实际组件/语言文件摘要、预处理和分割模式写入结果profile/coverage，以最终同版测试与平台验收确认；研究或开发调试通过不等于整体验收。

2026-11-25：将原TC-008-pdf-native和TC-008-pdf-ocr中预留的混合页检查独立为TC-008-pdf-mixed，保留两个原用例的纯原生/扫描检查和ID。新用例覆盖两份多页资料的原生页眉遮罩、扫描正文补全、同页两张纵向分离的完整网格及后续纯原生页不调用OCR；复杂布局负例仍独立待验，不以本用例替代。该拆分只调整测试组织，不改变SPEC范围或质量。

2026-11-25：CI原始证据使用控制端持久私钥与runner公钥的X25519/HKDF/AES-256-GCM封装。新增独立下载及核验脚本：先核GitHub artifact的run/commit/name/ID/长度/摘要，再解密、核逐文件清单并用实际格式读取器打开，清理证据不完整不能形成回收通过回执。先以真实浏览器下载/轨迹小样和故障控制演练，不把小样的前景HTTP清理当H5原生服务验收；正式E/H/X仍逐格复用同一证据链。

2026-11-25：TC-008-empty-original先取得Local路径来源/files/HTTP的独立子路径证据：空白成功不依赖FTS命中，列表按已发布的原件/结果处理版本及当前连续有效来源资格签发原件引用，不打开外部源路径；失败候选不获得已发布原件资格，旧文本未捕获原件保持not_captured。网页资料库、CLI/MCP/Hub、真实重启和完整档案迁移仍按原矩阵后续逐项验收，不用本子路径替代。另以TC-008-reference-local-cli单列CLI传输/写出验证，原件信息与输出按各自SPEC契约核字段，不要求下载JSON复制全文视图的附带元数据。

2026-11-25：混合PDF的真实双网格红灯暴露同宽分离网格被合并的问题；按连续外侧竖边拆分连通网格组件，单行网格同样可识别，profile记录connected-v2。保留原生文字遮罩、同页OCR预算与全部逐格/覆盖/位置要求；两份混合资料的开发证据不替代复杂布局或平台矩阵。CLI读取独立验证真实非零命中范围，再接入text/table/original-info及原件新路径写出，未给start/end时保持引用范围；原件只从已验证快照写出，使用排他创建拒绝覆盖。

2026-11-25：成套同步将纯字节分块/容量预约独立到document_transfers.py，将Hub的纯结果验证/快照安装独立到processed_documents.py；stage/publish仍承担设备来源投影完整发布，网页自有资料管理不借此授权。原件与结果分别冻结SHA/长度并按1MiB分块发送，首份同步前已删除源路径并安装零处理探针；已完成的十份资料、重复读回与独立包证据仅证明分配子路径，不替代坏包/并发/回滚保护/TTL及平台矩阵。Hub基础包增加该标准库共享模块，包验证器同步登记后仍检查完整文件集合与逐文件SHA。整批相关回归工具时限由180秒调至300秒，产品内容任务300秒限制不变；旧超时/失败保留。

2026-11-25：MCP的text/table/original-info以真实stdio独立验证，保留三只读文档工具并转发完整行列参数。原件信息不提供写盘或大段base64。Windows普通CI的12项共享探针误拦已独立定位为标准库socketpair自管道；维护者明确决定保留该缺口、继续其他工作，故未应用候选探针补丁，也不把受影响业务或Windows整格标通过。SPEC平台要求不变，最终按实际失败/未验证状态交付。

### 修改位置与数据流

| 位置（新文件为拟名） | 修改职责及约束 |
|---|---|
| src/smm_local/documents.py、managed_documents.py、core.py | 保留旧文本/项目/来源语义；新增受控原件采集和来源授权、失败项管理、candidate/published分离、CID/AID及版本事务。明确refresh才开外部路径，快照读取不回源 |
| 新增document_snapshots.py、document_results.py | 不可变原件/规范结果存储、完整清单与schema、SHA/尺寸/定位校验、短事务原子发布；失败候选与已发布资料分离，额度预留和孤立文件回收不撤掉合法引用 |
| 新增document_processing.py、document_worker.py、document_formats/ | 配置CAS、单任务调度、所有格式读取/布局/OCR在worker内；标准库纯结果接收不导入这些可选处理库。DOCX部件/嵌套/修订、XLSX所有实际单元格/缓存/日期、PDF原生/混合/扫描分别实现 |
| 新增document_supervisor.py及平台实现 | 每档案跨进程唯一处理槽位，任务树1GiB、临时256MiB、总300秒及PDF各子预算；独立监督、心跳/租约/终态恢复；Win Job Object纳入worker后才允许其加载解析器，POSIX独立进程组含OCR子进程，监督退出/父进程停止也回收任务树 |
| src/smm_local/service.py、api.py及Hub lifespan | Web明确提交后后台执行，重启仅续办本端合法已捕获任务；CLI refresh/reprocess可同步等待并报告真实终态。Hub服务已运行时，CLI仍独自采集外部路径、将合法原件交同state服务worker处理并等待；无服务的明确CLI动作才使用前景调度。按需服务有活跃任务时保持生命周期；已运行创建端服务负责其队列，CLI可入队并同步等结果，独立CLI无服务时才启动自己的受监督执行器，跨进程槽位防重；MCP、纯查询及接收投影不得创建处理任务。处理不持DB/控制锁 |
| document_protocol.py、document_transfers.py、document_sync.py、src/smm_hub/processed_documents.py、documents.py、document_api.py | processed_documents_v1能力与接收schema协商、成套原件/结果分块及原子来源发布、幂等/代次/回执；旧TXT协议独立兼容，禁止接收分支进入原件处理器 |
| document_search.py、references.py、Hub读逻辑 | 扩展processing_version与双摘要去重/精确路由；旧引用验证分支保留，新增文档定位/table_context/header_context、表格命中默认窗口、原件信息/附件流；所有读取核当次连续资格 |
| Local cli.py/api.py/mcp_server.py、Hub document_cli.py/document_api.py | 完成SPEC全部新参数/输入取得、状态/配置/reprocess、分块上传和流式原件。MCP只text/table/original-info，无Hub独立MCP，无写盘/管理工具 |
| 两端static/index.html | 新格式选择/拖入、阶段与失败候选详情、当前比较值、只在创建端管理；表格定位/上下文/窗口、原件下载、依赖配置指引；文本安全渲染，凭据仍仅内存同源头 |
| src/smm_hub/_archive.py、scripts/build_packages.py、两份pyproject与锁文件 | 新增共享模块/vendor目录全部进入Hub自身命名空间，轮子不能靠源码smm_local泄漏导入；基础包接收、完整创建端分别安装验证 |
| tests/test_document_formats_*.py及fixtures | 下述稳定TC分组，独立原件/结构/状态预期、红灯、真实并发屏障和原始HTTP；保留既有006/007、对话/VibeInsight兼容测试 |
| scripts/acceptance/document_formats_*.py、.github/workflows/document-formats-acceptance.yml | 新增008专用准备、E/H/X及证据核对入口，继承已有方法但不用007状态/记录；共享生成器与观察器不能兼任独立预期 |
| README.md、TRIAL_GUIDE.md、skills/smm-search/SKILL.md、scripts/acceptance/README.md | 从安装/配置到项目纳入、同步、检索、表格/原件及失败重试的完整说明；旧层级CLI帮助同步修改，不只补叶子命令 |

迁移只补字段和表，不处理/上传资料；旧文本的version、资格及引用保持。新格式首次成功发布V/P=1，失败尝试只占CID/AID，不预先推进版本；source授权与检索资格分开，重试成功不能复活旧引用。路径refresh另用source_batch_id冻结枚举全集、source revision及顺序。先核候选/原字节预算，再在监督任务中取得各结果；完整核来源结果累计预算后才原子发布该来源的新成员/资格清单，不让前几个文件先冒称来源完成。单文件处理失败可形成partial；枚举/来源总量失败则整源失败，其他连续来源仍独立有效，不能因枚举顺序不同保留不同子集。单文件reprocess只核该CID的连续采集授权、当前AID/已发布版本、单文件结果及任务/暂存预算，不重新核算整来源历史累计量，也不要求额外refresh；已因非法/超预算采集而无授权的候选，不能借reprocess取得授权。其他来源推进的共享文件版本不按旧来源计费截断。

路径refresh另以source_batch_id冻结完整候选集合及配置/请求顺序：先核原字节累计量，处理后核完整结果累计量，再原子发布该来源的成员/资格/计数。单文件失败可形成如实partial；枚举或整源累计预算失败不发布前N份伪完整清单，按006撤销该来源旧资格，保留其他连续来源。来源批次结果未完成时仍按批次规则发布；对已经合法采集的单文件显式重处理，不把来源级refresh预算变成新的限制。文件/结果先写私有暂存并fsync，发布事务只核当前CID/AID/config/授权/顺序及绑定，提交后回收无引用文件；硬杀/回滚可恢复，不让FTS或清单先于整套原件/结果可用。

扫描PDF先找网格/闭合单元格，再对适当页/区域OCR并用词框归属单元格，不逐格无界起进程。原生文字/表格区与扫描区建立覆盖掩码，原生页OCR零调用，混合页只补缺失区。规范文本按确定顺序生成一次，正文与表格结构共享定位映射，不重复拼接同一段；search附加表头上下文不能改变text的Unicode区间。检测不到可支持网格就明确不完整，不把TSV行名当表格结构。

POSIX监督至少每100ms检查任务树/单调时间及任务目录实际字节，以进程组和已登记后代处理退出/重父化；任何持久PID记录都须同时核创建时间、任务身份及租约，不能只凭复用PID杀其他进程；执行终止前核PID、创建时间、任务token/租约及程序身份，不按过期PID记录误杀重用PID的其他进程；Windows Job Object禁止breakaway，配合RSS观察和整Job终止。临时空间采样的子路径首次PermissionError后，立即从任务根完整重扫一次，不等待、不复用前次部分计数；完整重扫成功且根仍可观察才继续，否则停止该尝试并报实际监督错误。任务根缺失/不可读直接失败，持续访问拒绝/观察盲区不继续处理；不改任务预算或重跑内容任务。完整OOM/预算实验在隔离档案串行运行，保存实际树与终止证据，不通过调低生产预算冒充1GiB实测。按SPEC实证5秒终态/槽位恢复及主服务查询存活；各OS不宣称同种内核硬限制。[Windows进程组约束](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)。

### PDF有界解码的接入位置与确认门

不能直接调用库默认PDFStream.decode后再量结果。创建端worker在创建PDFParser/PDFDocument之前安装本任务受控stream工厂/解码器，覆盖普通、对象、xref及页资源中的get_data路径；只在该worker命名空间内生效，版本/接入点不匹配则报告guard_unavailable，不退回库默认批量解压。接入覆盖的调用轨迹、组件SHA与反例归入确认前原型和后续TC-008-budgets。

- Flate使用decompressobj和有上限输出块；输出块最多64KiB，最多请求剩余额度+1字节用于识别超额，超额字节不加入保存结果。原型已实际核32MiB相等/+1、同页多个流合计及128MiB全局合计，见[原型记录](planning/pdf-budget-feasibility.json)；这不是对其他滤镜或SMM路径的通过证明。
- ASCII85/Hex、LZW、RunLength、滤镜链和预测器须经相同有界sink，不调用无上限辅助函数；对象/代次、压缩链层级、循环引用及跨页共享资源有明确计数。文档元结构先计全局；页树确定后，在读取页内容/Form资源前建立页归属并增量累计，不能用“每流32MiB”冒充“每页32MiB”。缓存不重解码，实际重复解码不能逃过总量。
- PDFium是独立原生解码路径，不能因pdfminer有guard便直接加载用户原件。拟由guard取得完整校验对象图后，生成仅用于处理的私有中间PDF：通用流为有界解码结果，去除相应Filter并重算Length/交叉引用；光栅图像先核宽高/像素及已预留的解码字节，再转为受控图像流。原件不改写，始终按原SHA下载。只允许PDFium加载已验证中间材料；材料超过任务临时额度则失败，不回退加载原件。
- 实现阶段先以独立用例验证普通内容流/对象流、滤镜链/预测器、同页多流/跨页共享、图像尺寸与中间材料的文本/表格/定位保真及超限前拒绝，再接入对应产品路径。PLAN阶段已完成Flate关键风险原型；其他部分是待实施范围，不是要求提前交付的完整安全实现。中间序列化/编码支持不足时补方法并重做探测，不能在PLAN自行新增对SPEC目标文件的排除项；必须改变支持面时先回SPEC确认。

2026-11-25：将已commit路径候选的暂存容量另拆为TC-008-staging-dedup与TC-008-staging-plus-one，与既有PDF解码/像素子域分别取证。用真实256MiB、20MiB合法PDF和独立原SHA/字节总和验边界，不降低产品限额；批次需约70秒，原生工具外层改为180秒，单个产品任务300秒不变。仅证据原件无损gzip保存并核双摘要，实际输入/快照不压缩。字节准入采用专用跨进程锁，按实际raw/results及未完成临时文件统计、验证已有相同摘要后复用，容量检查先于原件/结果打开写入；数据库读取在字节I/O之前结束，解析/OCR、网络及查询不持有该锁。成功发布在同一发布事务记录永久快照摘要，历史发布字节不转回未发布计费；不再按逻辑捕获行数重复计原件。传输暂存、并发预约/回收及其余预算仍按原SPEC/PLAN单独验收，本子域不替代完整B9、E/H/X或归档恢复保护。

## 实施顺序与通过门

1. 前置门与需求登记：确认G0-P的方案/最小风险证据与未完成项归属后提交PLAN PR；实际合并后立即执行G0-I、创建/续接AT-SMM-008，登记R008的确认版SPEC原文及SHA，按A1–A12建立TC设计并独立复审，然后进入相应测试/产品改动。
2. 先测试与红灯：按下表将TC落到现有公共入口，新增行为缺失应产生业务断言失败，不能以import不存在的新模块冒充红灯；旧文本/对话测试先取兼容基线。测试或预期有错先修测试并重新跑旧产品红灯；由独立Reviewer核自然语言设计、实际断言与原产品红灯，确认确属业务缺失后才改产品，绿灯再独立核同版结果。按实际需修订意见再追加返修/复审，不预先登记通过或循环次数。
3. 先实现无解析依赖的骨架：结果schema、原件/候选/尝试/授权表、配置、版本/资格/引用、迁移及原子发布；再实现任务调度/监督。先验首次失败和旧发布/失败新CID并存的状态机，避免后续解析与上传各自发明版本。
4. 实现创建端格式处理：先DOCX/XLSX，再原生PDF文字/网格，再扫描网格/本地OCR/混合页；每步取得固定真值绿灯与对应错误/预算分支。质量未达标不把ready改成“看起来成功”。
5. 实现原件/结果同步：独立基础Hub只验证/保存/建索引，完成协商/分块/来源完整发布、暂停撤回/幂等回执/重启。用禁止处理入口探针及真实无依赖环境证明零解析；随后加入重叠来源和控制并发屏障。
6. 接入检索和所有入口：先准确text/table/original-info/原件路由，再CLI、HTTP、Web、Local MCP及后台恢复；完成表格后半命中默认窗口/上下文，旧引用、新CID/AID比较值和失败管理。并行意义上的独立资料可共用同一轮包，但不省任何入口。
7. 文档、回归和独立包：按用户路径更新说明/各层帮助/Skill；执行适用及全量pytest、双轮子构建、单独安装/元数据/全模块与静态资产摘要验证。创建可追溯实现候选提交与草稿PR后做正式验收。
8. 同版E/H/X正式执行与复审：固定候选与探针，逐下表执行，记录每轮独立正式意见和失败历史；不同阶段的独立Reviewer核设计与执行，当前主Agent不能自签通过。若改产品/观察器，确定受影响格、重新构建同版证据，不沿用不相容旧包。
9. 收尾：逐A1–A12形成R008判定、逐环境完整结果与可打开原件；干净上下文按当前PR Review Prompt审查最终diff、用户使用入口与证据，结论写入实现PR。必需格未完成则交付未完成及阻塞，不自降验收。维护者确认实现PR后才合并，未获后续发布授权不发布。

## TC与SPEC验收对应

以下是用例设计目标，不是已实现/已通过清单；具体原始数据、动作前状态、断言、执行记录分别归入同一稳定TC。每个TC的多文件/多单元必须先核独立全集/唯一性，再逐项核对，不以两个产品输出相等代替真值。

| SPEC / 稳定TC | 操作与通过条件 | 必需执行范围 |
|---|---|---|
| A1；TC-008-ownership | 两端空档案创建普通/全局项目，路径add pending→refresh及网页选/拖入。另一端/投影管理、旧项目键/HID/epoch/P/CID/AID逐项拒绝，配当前正控，完整状态不变 | C1；E1各格两端；H1/H2各格 |
| B4/A1/A5；TC-008-processing-config | status取得revision，绝对程序/数据路径配置持久化；旧revision/坏路径/缺语言失败不改好配置，交互check不假称服务ready；新配置使旧任务不能发布 | C1；E1配置/重启；H1/H4真实身份 |
| A2；TC-008-docx | 两份以上DOCX：多段落/表格/嵌套/合并、页眉页脚脚注尾注/修订与排除对象。全部部件/格值/跨度/文本区间与独立清单一致，不虚造页码，不重复嵌套文字 | C1完整；E1每格；H1/H3每格一种 |
| A3；TC-008-xlsx | 多文件/多sheet，hidden/veryHidden/行列隐藏、合并、shared/inline文字、类型/日期制、公式有/无缓存；按真实稀疏坐标逐一核值/公式/缓存状态，巨大空维度不扫描，外链不执行 | C1完整；E1每格；H1/H3每格一种 |
| A4；TC-008-pdf-native | 多页/两表/两文件；非首页锚点、旋转归一框、原生页禁OCR仍成功；原生页眉+扫描正文必须识别缺失区、不重复。无边框/合并/跨页负例明确不完整 | C1含负例；E1每格；H1/H3原生路径 |
| A5；TC-008-pdf-ocr | 两份以上中英清晰印刷扫描、多页网格及混合；先冻结独立真值，按SPEC白名单归一计算CER≤1%，关键锚点/金额逐项精确、结构逐格正确。原SHA不变，方法/框/覆盖真实；模糊/复杂负例不冒称完整 | C1质量；E1三OS真实OCR；H1/H4每格真实OCR |
| A6；TC-008-direct-index | 两本机身份，同名同字节独立；允许者成套同步，禁止者正文/原件/清单不外发。禁止所有解析/渲染/OCR/模型入口仍搜索/读表/下载，源端离线及路径不可见仍正确；partial不被改ready | C1；E1/H2每格；X1全部方向无处理依赖 |
| A7；TC-008-bundle-retry | 真实HTTP分块：边界、断开、少/多块、坏SHA、交叉绑定、同提交异载荷、丢回执、重启/重复commit/清单。完整前不可查询或下载，补齐一次发布，不增文档；旧回执不清新任务 | C1全组合；E1/H3/X1指定重启重试 |
| A7；TC-008-concurrency | 真实事务/线程/多进程屏障使旧CID/AID/config/来源顺序/授权代次晚到；旧发布不覆盖新版本、不复活已移除资格，网络/解析期间其他控制与数据库事务能完成 | C1完整；三OS适用回归 |
| A8；TC-008-first-failure | 首次缺OCR，published=null且V/P=0，失败项可管理、retry_target正确；配置恢复后只读保存CID字节成功。旧CID/AID、删来源、换候选、同请求重放均不能误重试或并行 | C1；E1与H4每格 |
| A8；TC-008-replacement | v1已发布→v2捕获失败，两份独立资料/负控不变；展示两状态，重试只处理v2，成功前v1原资格可用，成功后旧ref拒绝。路径变更处理失败撤销旧来源资格，恢复后新资格不复活旧ref | C1；E1每格，H4对应恢复 |
| A8；TC-008-lifecycle | ready/partial两前状态各验新原件/同字节/新profile、暂停/删除/失败/离线待确认/重连/恢复；共享另一个连续来源可保留，最后授权失效才取消。另一允许项目可推进共享当前版本，不形成暂停分支 | C1完整；E1三格式生命周期；H3持久 |
| B5/B9/A8；TC-008-budget-domains | S1合法refresh结果累计127MiB，合法CID的单文件重处理新增2MiB但仍在单文件/任务限额内：操作成功，不要求refresh，其他成员资格/ref保持；F仅处理版本变化。随后明确整源refresh累计129MiB则按来源预算失败。另由S2推进共享版本，不能以S1旧计费截掉合法成员；无采集授权的超预算候选不能借reprocess取得资格 | C1独立定长结果/真值与来源资格检查，不引入额外三OS全量重复 |
| B5/B9；TC-008-budget-domains | 来源最近合法refresh结果127MiB，重处理其中一份、结果增加2MiB且单份/任务预算仍合法时成功，不要求refresh、不撤销其他文件资格；对新一次refresh的129MiB结果则整来源失败。再由S2推进共享文件，S1不能因旧计费累计量截掉有效成员；无合法采集授权的候选重试拒绝 | C1独立累计预期及共享来源，不能只比较结果数量 |
| A9；TC-008-table-context | 第243行及第10列之后、非首表/隐藏表命中，默认窗口含命中且表头/首内容行角色正确；多段命中不伪装全覆盖。上下文与窗口合计额度、超大单格/表头明确错误，text偏移不因附加上下文改变 | C1完整；E1每格；H/X逐份正确读表 |
| A9；TC-008-reference-read | Local/Hub/合并ref逐字段篡改与合法另一文档/表ID、Unicode/LF/非BMP、过期P及资格；真实text/table/原件信息和流逐字/SHA核对，查询不回源；重建索引/正常重启保留有效ref | C1完整；E1/H3/X1按入口逐份 |
| B7/A9；TC-008-empty-original | 合法空白DOCX、全空XLSX、空白PDF分别得到empty-success、完整覆盖和保存原件；正文查询无命中仍从files/library取得original_reference，经CLI/Web/API下载核原SHA，Local MCP核信息后交同一ref下载。重启旧原件ref可读；配坏文件、OCR缺失/无识别文字负控，不能冒充空白成功，不能只按零命中判成功 | C1三格式完整；E1每格至少空白PDF的列表→原件主路径，其他纯状态分支复用C1 |
| A9；TC-008-scope-network | 普通/全局、对话C关联文档D、D关联E的一层与负控，两端同范围及本机重排；Hub离线/无新能力明确覆盖。允许既有Hub通信，私有正文/候选/文件清单及外部识别/下载调用为0 | C1；E1完整主路径 |
| A10；TC-008-budgets | 每项规模等于上限/+1与混合来源顺序无关；小PDF大解压流/巨大图像尺寸、原生解析/OCR超时、任务树RSS/临时空间/队列预留/并发唯一槽位实际测。失败/partial符合B3/B9，5秒终态回收、其他资料检索/原件可用 | C1所有预算；E1/H4每格三种监督已建立及一项真实异常恢复 |
| A10；TC-008-hostile-input | 真实改后缀/损坏/加密/宏、ZIP路径/外部实体/畸形关系、链接/junction、更新中变化、权限拒绝/越界下载；原字节/mtime、其他资料和外部路径不变 | C1完整；E1三OS路径权限；H真实身份 |
| A11；TC-008-legacy | 旧档案迁移后对话/VibeInsight/005及006/007文本/旧ref/同步保护不变，不自动扫描或授权；旧原件not_captured不假造字节；迁移中断回滚可诊断恢复 | C1既有兼容基线与回归；三OS普通CI |
| A11；TC-008-packages | 两基础包分别安装，Hub无smm_local；创建端documents组/最低Python三OS最小DOCX/XLSX/nativePDF/真实OCR；无额外依赖接收端通过X1，全部新模块/资产源码→wheel→安装摘要一致 | C1构建；最低Python三格；E1/X1 |
| A11；TC-008-discovery（人工） | 普通用户/Agent/Hub维护者从README→安装→OCR配置/状态→创建项目/纳入→检索→表格/原件→失败目标重试。逐跳真实CLI/Web/stdio回放，保存画面/输入来源/完成状态；各层帮助、同步默认关闭/共享暂停边界可见 | E1各平台适用入口；复杂导航/陈旧页面反例可集中一真实浏览器 |
| B7/A1；TC-008-stale-web | 两端真实浏览器各打开v1/P1页面并冻结其所见比较值；另一CLI/页面重处理成P2，或创建失败新候选CID2/AID2。旧页不刷新而实际更新/删除，捕获真实请求仍带所见旧P/CID/AID（未显示候选时不得提交前补抓新候选）。后端拒绝、页面显示过期，独立读取完整新状态/原件不变；刷新后以新值提交为正控。保存前后DOM/画面及请求/响应，不用手工API负控代替网页路径 | 一套实际浏览器集中完整验证Local/Hub两端；E1其余OS复用正常用户路径，不机械重复故障组合 |
| A12；TC-008-e1-{mac,linux,win}（人工主路径） | 按下节E流程完成，不只启动；实际身份/组件/所有文件集合/各入口/更新与旧引用/重启后的文本表格原件一并复核 | 三格全部 |
| A12；TC-008-h-{mac,linux,win}（人工服务） | 下节H1–H5全部，当前服务真实身份+OCR子进程、缺依赖恢复、旧ref精确读取及清理后查询 | 三格全部 |
| A12；TC-008-x-{origin}-{target} | 下节六方向，实际源OS产物在无处理依赖目标Hub通过认证协议接收、保真、故障和重启；不造platform字段或直写DB | 六方向全部 |

## 平台执行步骤及证据

### C1与包门

源码阶段运行pytest适用组及全量回归；安装依赖组的测试不得靠skip变绿。分别运行python3 scripts/build_packages.py，在两个新venv中各只安装对应wheel，并核所有模块/资源和METADATA；另建仅基础Hub环境供X1。新增document-formats-acceptance.yml，将3.11最小业务、3.14完整E1、三OS服务、三个producer及六个receiver作为独立可读job/阶段，不混在旧007模式。

预备新增document_formats_fixture.py（独立真值与负控）、document_formats_prepare.py（环境/包/身份/任务状态）、document_formats_platform.py（E1）、document_formats_service.py（H）、document_formats_exchange.py（X）、document_formats_verify_evidence.py（逐SPEC核完整性）。命令契约由这些脚本的--help暴露，统一接收--target-config、--work、--output及明确阶段；这些是待实现探针，不冒称当前已有命令。CI使用固定uv版本0.13.8及固定浏览器/编译器材料，源码cwd外运行产品，不借PYTHONPATH源码。

最小Python门在macOS/Linux/Windows各用3.11安装全部创建依赖，实际采集一个DOCX、XLSX、原生PDF及一页扫描PDF，再查询/读回，保存业务和组件/身份，不只有pip/import。共享恶意输入、完整并发及全部预算在一个隔离开发平台穷举；各OS进程监督/路径/身份风险仍在E/H实际证明，不用平台字符串模拟。

### 实施后采用的复跑命令

以下新探针/测试文件是本PLAN要求实现的命令契约，当前不能当作已有可执行入口。prepare根据本次wheel、实际OCR材料、身份与专用目录生成target.json；该文件包含私有连接位置，不公开。E/H/X每轮都用新输出目录，不复用旧passed。

```text
uv sync --extra test --extra documents --extra acceptance
uv run python -m pytest -q tests/test_document_formats_contracts.py tests/test_document_formats_parsers.py tests/test_document_formats_resources.py
uv run python -m pytest -q
uv run python scripts/build_packages.py
uv run python scripts/acceptance/document_formats_prepare.py probe --work <任务根> --output <准备收据>
uv run python scripts/acceptance/document_formats_prepare.py prepare --local-wheel <Local轮子> --hub-wheel <Hub轮子> --ocr-manifest <G0-P材料清单> --work <任务根> --output <准备收据>
uv run python scripts/acceptance/document_formats_platform.py --target-config <任务根/target.json> --work <E任务根> --output <E原始证据>
uv run python scripts/acceptance/document_formats_service.py --target-config <任务根/target.json> --work <H任务根> --output <H原始证据>
uv run python scripts/acceptance/document_formats_exchange.py produce --target-config <任务根/target.json> --work <源任务根> --output <源产物>
uv run python scripts/acceptance/document_formats_exchange.py receive --target-config <无处理依赖Hub配置> --input <真实源OS产物> --work <目标任务根> --output <X原始证据>
uv run python scripts/acceptance/document_formats_verify_evidence.py --manifest <本轮证据索引> --output <逐A与平台覆盖报告>
```

上述占位值由prepare输出或操作者明确指定，脚本负责跨OS路径，不依赖shell通配符。配置冻结后，实际创建端CLI回放至少包括documents processing-status --check、processing-configure、明确refresh、search→read，以及reprocess --document-id ID --capture-id CID --expected-attempt-id AID --expected-version V --expected-processing-version P；R来自status，ID/CID/AID/V/P来自失败详情retry_target，不按发布版猜新原件。产品命令前缀按SPEC分别使用smm --db <档案>或smm-hub hub --state-dir <既有任务服务目录>；不使用日常默认档案。

### E1三平台共同流程

每格以两份独立Local身份及独立foreground Hub、普通账户和合成库执行SPEC E1；Local CLI/Web/stdio与Hub CLI/Web/HTTP严格按SPEC入口表分工。Mac用当前普通UID或托管普通UID，Linux用非root UID，Windows用另建标准账户的实际交互token/session。保存真实PID/父PID/token/session、argv/cwd及安装模块，不只取管理员控制器whoami。

1. 从README准备独立包、冻结OCR/data，创建普通/全局及同名负控；status→CAS configure→add pending→明确refresh。两端各含至少两DOCX、两XLSX及原生/扫描/混合多页PDF。
2. 每种格式分别真实选择与拖入，不以设置input.files一项冒充两种交互；从返回的当前项目/文档状态取得版本、CID/AID。逐资料按项目命中、读text/table、核定位/隐藏/公式缓存；表格后半/后列命中默认窗口及header_context正确。
3. CLI、Web、Local真实stdio分别用自己搜索返回的ref读取。MCP只核text/table/original-info，并将同一ref交Local CLI/认证API下载；Hub无独立stdio。原件每份实际下载核原SHA，不以metadata SHA一致冒充字节正确。
4. 设置文档D与只含对话C一层关联及第二层负控；一项目默认不允许、一项目允许。允许者成套同步，接收阶段禁处理入口并观测0；源文件路径不可见/源端停止后Hub仍可查表/读原件。恢复创建端处理条件后继续更新，不在同一Hub卸依赖又要求它处理自有新文件。
5. 合法空白PDF在零正文命中下，仍通过列表original_reference读原件；再验证三格式分别更新/旧ref拒绝/第二份资料不变；首次无OCR失败V/P=0、旧发布/失败新CID并存后重试，partial与暂停/撤回/离线待确认及重连准确。捕获后使外部路径不可用，再重试仍只用缓存，失去最后采集授权时明确拒绝。
6. 实际停止Local和Hub，在无待处理任务时以固定state、OCR绝对路径、非交互PATH/非源码cwd重启；逐份网页资料及CLI来源重新项目检索、用各入口原有有效ref读text/table/信息/原件。查询/启动不打开外部源或OCR；新引用验证不能替代旧引用持久性。
7. 每OS核三种监督已建立，实际触发一次任务超限或worker异常，记录树终止/5秒槽位恢复、另一资料查询/原件及后续合法任务成功。最后实际核PID/子进程/端口退出，保留失败记录及原件，不操作日常进程。

### H三类原生服务

| 环境 | 实际部署与身份步骤 | 必须补的证据 |
|---|---|---|
| H-mac | 优先独立macos-15 CI runner；使用现有系统级launchd安装路径、安装者UserName及专用state/label。实际bootstrap/bootout/停启，普通浏览器与Local访问 | 系统domain/label/ProgramArguments、服务PID/UID及OCR子进程UID；不是同UIDforeground替代。CI不可用才安排本机认证，不复用007例外 |
| H-linux | Ubuntu24.04实际user-systemd；必要linger/user manager准备只作用临时runner/身份，独立unit/state。使用实际unit环境停启 | unit/MainPID/UID、user manager、运行环境与OCR子进程；容器后台普通进程不算。清理原linger等准备改动 |
| H-win | Windows2022 SCM/LocalService，独立标准账户Local/浏览器；管理员仅部署/配置私有state、程序/语言目录ACL | SCM配置/StartName、PID、SID S-1-5-19/session0及OCR树；标准客户端真实非管理员token/session，直接读Hub state/raw实际拒绝；程序/data可执行/可读、任务tmp可写 |

每格H1–H5步骤都执行：H1服务所在state配置；Hub CLI采一份路径资料，普通网页在服务新建项目上传DOCX/XLSX/nativePDF/scanPDF，服务实际完成处理并逐份查询/读表/下载。H2再由普通Local同步已处理扫描PDF，服务调用数0且只能由创建端管理。H3真实停启后查回H1全部网页四类、CLI资料和H2投影，所有旧text/table/信息ref与原件字节正确；OCR进行中另停启，按同CID/AID缓存恢复，移除/换版旧任务不复活且无游离进程。H4在任务私有组件目录构造缺语言/不可执行，记录服务真实错误，其他原生与接收资料仍可读；恢复后按retry_target完成首次失败及替换失败的正确原件重试，再验一项真实worker超限/异常及后续任务恢复。H5保存移除前后真实注册/配置/防火墙规则、进程树和端口查询，服务不再注册或可启动，不能只看exit0。客户端MCP分工仍遵守E1表。

### X1六方向与CI产物流

macOS→Linux、macOS→Windows、Linux→macOS、Linux→Windows、Windows→macOS、Windows→Linux全部执行。producer在实际源OS用本候选创建端组件取得DOCX/XLSX/nativePDF/OCRPDF的合法原件/结果，输出不含token的manifest、版本/profile、原SHA/结果SHA和完整结构清单；OCR结果允许因OS不同而不同，冻结实际源结果作保真期望。

每个target新建只安装基础Hub的隔离环境，确认处理库不可import、OCR/data不可用，阻断处理入口并记录调用0；通过实际认证HTTPS、项目授权、原件/结果stage/publish输入接收，不直写DB。逐文件核独立源集合、文本字节、全部表/页/单元格/覆盖及原件下载SHA，再做丢回执重传、接收进程重启、少原件块不可读→补齐可读及源创建端停止后读取。授权/签名上下文按新目标合法建立，不改原件/结果内容或绕过校验。

CI用上传/下载artifact传实际producer产物，再在目标OS本机HTTPS调用合法协议；这证明跨OS结果可消费，不宣称两台物理机器已联网。008不另新增物理跨机强制格的依据沿SPEC D2；若实施改变TLS/认证/绑定/网络相关OS行为，先回SPEC重评，不能在PLAN自我豁免。所有receive格下载实际raw/结果，只有文本摘要对比不够。

## 证据、复跑与交付判定

每次执行输出独立run目录，保存候选提交、SPEC/PLAN/探针SHA、wheel及所有安装模块/资产SHA、实际OS/Python/身份/session/服务、OCR程序/依赖/语言/font摘要、真值与样本原SHA、源字节/mtime前后、请求响应/退出码、CID/AID/config/版本/资格、完整文件/单元集合、真实下载字节、监督记录、重启前后旧ref读回和清理查询。原始浏览器trace、PNG及对应真实请求都须实际可打开；不能只存测试截图或step名字。

本地原件保存在持久工作树.acceptance-local/008下；公开脱敏件进changes/008-document-format-support/evidence/，记录原SHA/公开SHA及删改规则。证据状态独立记录generated、uploaded、recovered_verified、reviewed；业务job success不推进后续状态。

- 控制端在启动正式CI前持久保存私钥并用小样验证解密；runner只得到公钥。业务job的always收尾先完成H5清理并留结果，再加密/上传包括失败记录的原始证据和manifest，保留run/job/artifact ID、实际摘要及保留期限。上传失败/取消导致证据不完整则该格证据未完成，后续无法复原的正式步骤须重跑，不重造passed。
- 区分托管runner自动销毁与持久artifact/中转证据删除。runner可以在上传结果已记录且持久artifact可回收、私钥已事先验证的条件下结束，不要求它等待尚不存在的外部人工确认协议。控制端随后按artifact ID下载、校验归档与逐文件SHA、解密并实际打开关键trace/原件，写recovered_verified回执；本地run清单必须收到该回执后才可给Reviewer和形成通过结论。
- 持久artifact、中转副本和私钥不得在收到回收核验回执前主动删除；正式复审前检查剩余保留期，不足则先完成持久复制。失败下载可在保留期内重试；缺钥/坏hash/解密失败保留原错误、暂停passed，不假称业务失败也不拿摘要代替原件。回收脚本/证据核对脚本分别拥有下载与校验职责，二者以run/job/artifact与manifest摘要匹配，不凭文件名配对。
- 在TC-008-evidence-recovery中演练上传失败、控制端离线后恢复、错误密钥、损坏包/摘要、缺清理记录和过期不可回收，预期分别为证据未完成/需重跑；成功分支实际得到持久回执并可打开原件。先做不依赖产品的小样演练，再接正式E/H/X材料；公开件不含私钥或凭据。

独立设计意见、红灯/绿灯、正式执行意见与逐A判定分别保留原件及版本；结论逐项引用证据。某格测试环境故障与产品失败分别记，修订用例/观察器后须重新检查独立断言，不为“两个端内部ID不同”等预期错误改产品。原生场景/用例关联完整后再给R008结论；缺任一E三格、H三格、X六方向、最低Python门或关键原件不可读，整008未通过，旧007缺口仍单列。

最终PR列出通过、失败、未验证、阻塞及实际包/命令入口，附README使用路径和干净上下文Review结论。CI全绿只能作为回归，不能替代本PLAN的实际用户/服务/原件验收。提交PLAN不表示后续实现或测试已经完成。

## 确认记录与剩余工作归属

维护者确认本修订版PLAN、提交创建合并PR，并要求实际合并后直接开始实现与验证。chi_sim+eng/PSM3作为已探测的候选验收profile，按实际配置记录语言顺序，不自动改用户配置；SPEC示例eng+chi_sim仍是合法配置，不能把不同配置的质量冒称等同。

本轮免macOS系统服务权限预检；正式H-mac保持。其他平台组件安装/启动由G0-I先完成，完整PDF安全路径由实现/TDD完成，CI原件回收为证据待办；这些状态不再被混称为PLAN不能确认。对应平台/功能/原件未实际验证前仍不判交付通过，不降低SPEC范围、质量、预算或平台要求。实现PR仍需完成独立验收与PR Review后交维护者决定是否合并；本轮授权不包含发布或升级日常服务。

2026-11-25：新增缓存重处理在途开发验证：真实 CLI 在调用原监督器前以测试屏障暂停，查询进程分别核两份 ready Word、两份 partial PDF 与独立控制资料的旧整套快照；来源文件采集后删除，完成后逐份核新尝试终态、同原件新处理版本及旧引用退出。测试专用屏障不替换处理输出，源路径审计和元信息/终态拒错自检单独执行；独立复审通过仅覆盖 cached-inflight，不替代网页更新、刷新新原件、重启或平台验收。

2026-11-25：创建端新格式HTTP上传开发路径新增 raw-only 暂存模式（设备同步仍要求原件＋结果），共享已有分块容量预约与快照字节路径。完整原件提交后，以短事务登记本端资料、CID/AID和持久等待任务；响应后由后台调用既有受监督处理器，处理不持DB或Hub控制锁，成功才成套发布。library补充现有快照详情，旧文本API不变。两端普通/全局项目共12份独立原件、32个源定义表格及24份实际下载通过独立复审，相关100项回归通过；首次整组超时及隔离复核保留。持久记录不等同于已验证服务启动续办，重启续传、更新CAS、真实网页及平台矩阵继续按原SPEC补齐。

2026-11-25：创建端服务启动时以独立队列线程续办仍合法的本端已捕获等待任务；Local接入现有lifespan，Hub保留调用者原lifespan。提交回执重放返回原CID/AID对应的实际当前终态，已换项目或候选/尝试时拒绝。实际HTTP前景进程在两端各验证两份DOCX的半传续传、等待任务恢复、原件离线读取、回执幂等及完成后正常重启；主项2条与104项回归通过独立复审。测试屏障阶段两端均在优雅超时后按真实PID/创建时间/命令校验并强制结束；其余三个生命周期正常退出，不把该项当作正在处理任务的优雅停止或受管服务证明。外层MCP调用300秒超时后从原生已完整写入的green结果恢复，核main/regression exit0及settled，不复跑、不抹去工具超时。

2026-11-25：Hub CLI补齐text/table/original-info、四个行列窗口参数及original-output，读取和导出均复用现有Hub资格/引用核验与共用独占写盘函数；不改变旧默认text读取。真实Hub CLI两份DOCX、完整六表/表头、非零窗口及非默认四参数、原件与所有互斥/拒覆盖经主项和38项相关包/007/CLI/MCP/上传/重启/兼容回归并独立复审通过。后者为两处纯CLI/导出函数暴露改动选择相关回归，不以本次再跑未受影响OCR全套替代最终C1。原生验收CLI现可用原请求stdin和业务argv独立落盘执行，已先做runtime/settled自检；保留启动PID/参数/请求SHA/stdout/stderr，再从原生完成记录判定，避免交互MCP300秒时限导致重复执行。Windows常规CI回收显示390通过/23跳过/13失败：12项共享探针误拦仍保留，另一MCP初始化断连缺内层stderr，原因未判定；不对其假定同因或改判通过，新增上传主项在三OS均通过。

2026-11-25：空白管理资料两端列表原件引用补齐：Local files/library在同一DB快照中复用原件引用签发；Hub files/library复用原search的Hub上下文外层签名，仍由原read验证HID/epoch、身份/版本及连续资格。Hub内部_files在既有控制锁内供两入口共用，避免嵌套控制锁；不通过放宽read校验接纳裸内部引用。12份合法空白DOCX/XLSX/PDF的两列表24份真实下载、完整状态与零回源/处理/网络，以及62项相关回归经独立复审通过。空内容终态沿用empty-success，连接合成Hub的Local设备身份与档案身份分别核验；准备时两处错误预期与证据量阻止记录均保留，不算产品失败或通过。

2026-11-25：创建端原件分块入口增加同格式更新及当前文档/V/P/来源版本、适用CID/AID比较；替换捕获授权与旧发布资格分开，失败保留旧整套，新候选可仅由创建端CLI使用保存字节重试。重复commit先核自身当前回执，任务完成按原payload比较，不能清掉新等待项；Hub自有reprocess将实际处理放在控制锁之外，最终复用短发布事务。两端ready/partial各双目标PDF及控制资料共18个原件版本、1225次HTTP和12次真实CLI的主项与69项相关回归经独立复审通过。先前请求时限错误、主项超时/诊断、回归入口错误及70项整组超时均保留；仅把已通过的重型旧同步边界项留在同字节前次记录，剩余69项独立完成，不宣称70项曾合批全过。新增格式旧小文本入口隔离、移除P/CID/AID/零版本、路径链接、完整任务/GC及实际网页仍待各自测试。README、使用指南与检索Skill补008使用入口和未发布边界；新普通CI原件核验后记录Mac/Linux各412通过24跳过，Windows394通过23跳过19失败，新增重启身份探针问题与原网络探针/MCP缺口分别保留，不算平台通过。


2026-11-25：新格式终态管理单列TC-008-native-management-fence：旧小文本PUT在幂等回执/写盘前拒绝DOCX/XLSX/PDF；移除核稳定项目、V/P、来源revision及适用未发布候选CID/AID，允许首次失败V/P0移除。共享资料库增加创建端项目校验回调，Hub保留已验证source_key，不误用Local项目键规则。实际PDF任务清理暴露临时文件枚举/stat竞态，监督器改成单次stat，容忍工作进程正常清理导致的ENOENT，仍对权限异常/任务根消失报错，不放宽资源上限。主项5通过及71项相关回归已同版独立复审通过；28次合法移除、568次拒绝和逐份读取见[验收记录](evidence/native-management-development.json)及[脱敏实际观测](evidence/native-management-observations.json)。用户批准的证据修订只按SHA去重完整files/library响应，每次请求/状态/原字节摘要仍保留；6077份证据共13,191,179字节，1650次列表响应对应170份完整原响应，未删断言。早期正确Hub删除被拒、证据超限及PDF竞态的失败记录保留。构建首次因非交互PATH无uv失败，使用既有--uv绝对路径后两包构建成功；不据此认领安装/最低Python或E/H/X。实际网页、active取消、完整生命周期/GC与跨平台缺口继续单列，不以本项关闭。

2026-11-25：实际浏览器上传TC-008-web-native-upload的额外修订已按维护者决定停止，保留第二轮处理期间旧资料状态/详情、项目切换及处理中/完成后的网页资料ID全集两项证据缺口；未应用retained-and-project-ui补丁，不登记该上传用例passed。正文/表格/原件浏览器用例独立准备数据，只覆盖SC9读取，不代替SC1上传阶段断言。Windows共享socketpair观察器的补丁同样按维护者决定不应用，19项常规CI失败分别保留原因及未判定项，Mac/Linux常规CI通过也不等于E/H/X矩阵通过。

2026-11-25：SC9空白资料网页读取单列TC-008-web-empty-original：两端真实浏览器逐普通/全局项目DOCX/XLSX/PDF共12份合法空白原件，从资料列表实际下载并核身份、V/P、长度/SHA及逐字输入；4份旧TXT仍可查全文，列表/reader无可用原件下载且明确not_captured。Local列表并发刷新曾重复追加同4项为8项，现以请求次序和项目双重检查只接纳最新响应。主项2通过、14项相关回归及322份证据经新上下文独立复审通过，见evidence/web-empty-original-development.json。正文/深表读取的39项相关回归通过，但主项遇到本机嵌套section被全局CSS隐藏及Hub测试误用Playwright响应status_code；前者已改可见div，后者单行补丁待维护者决定，未宣称该主项通过。纯HTML修改的两包已隔离构建并逐ZIP/静态网页摘要核对，未安装到日常环境。保留SC1上传两项缺口、完整scope/query-network及E/H/X，不能把空白列表项当作完整SC9或008交付。

2026-11-25：SC7新增TC-008-managed-update-replay，真实创建端HTTP确认更新已接收后丢弃调用方回执，从同一begin恢复；先前两端均因该提交自身新CID/AID而被误判过期。begin/part现先复用commit已有的同指纹、当前候选且仍有采集授权的回执检查，否则继续原目标CAS。独立两端普通/全局DOCX目标在pending及ready各重开/重复同块/提交，异块与异SHA拒绝，后续V3及移除后旧begin/part/commit拒绝且完整业务/保存状态不变；28组实际全文/全表/原件逐字核独立源。主项2通过、30项相关回归和333份原始证据经新上下文独立复审通过，见evidence/managed-update-replay-development.json。两包构建exit0并核当前回执模块及网页静态字节。这里只模拟调用方不持有已保存的200回执，不冒称实际网络中断或本项重启；完整SC7/E/H/X、Windows及网页保留缺口不变。

2026-11-25：路径用例复审核对C1原文后，进一步盘点发现此前SC7 managed-update-replay与managed-upload-restart各用普通/全局一份DOCX，未满足同项目至少两个适用目标的数据要求。历史真实红灯/绿灯/独立意见保留，但不据其认领完整C1；最终C1前须将这两项扩为同项目双目标及明确负控，再核当前版本。SC10管理路径用例已按此修订为每端普通/全局各两份DOCX，并保留跨项目空结果、成功换版后旧ref拒绝。

2026-11-26：SC10新增TC-008-managed-update-paths，原新格式更新缺少旧文本入口已有的完整管理路径检查，文件链接被替换、父目录链接曾让两端实际写到私有外部控制文件。_target现复用管理库根检查并逐路径/父项调用原_link（含Windows reparse判定），在替换和登记CID前拒绝现存链接；仅容忍缺失普通项以保留明确上传恢复既有普通路径行为，不放宽已提交旧回执、项目或CAS保护。先后保留tree漏空目录/悬空链接、同项目数据不足两份的两轮测试修订意见；最终每普通/全局各两份DOCX，完整lstat树自检、跨项目零命中、成功更新后旧ref拒绝。主项6通过、39项相关回归及3102份证据经新上下文独立复审通过：48拒绝/48还原后同payload成功更新、408组全文/全表/实际原件、72份输入和72份去重下载；见evidence/managed-update-paths-development.json及managed-update-paths-observations.json。原生JSON保存为无损gzip，公开件保留存储SHA与解压原JSON SHA并脱敏link目标绝对路径。两包构建exit0且模块/网页字节匹配当前候选。仅当前macOS C1 HTTP TestClient，Windows junction、请求内系统调用竞态及完整恶意输入/E/H/X继续未验；不据此关闭SC1/SC9保留缺口。

2026-11-26：更新回执TC沿用原ID，活动声明迁移至test_document_formats_update_replay_c1.py，保留原聚焦回归及material/state/settle原函数字节不变，避免改其它用例的共享辅助代码。每端普通/全局各两份Word，原全部检查保留，新增完整项目ID集合/跨项目零命中和24份源真值自检；未新增产品行为。全SC7尚有缺口，原生purpose=tdd-baseline登记因要求全场景完整匹配而被拒且未执行，改走限定检查的候选debug→独立设计复审→正式execute→独立执行复审，不伪称整场景基线。正式主项2通过8.59秒，916份证据逐摘要核验，16当前回放、16旧请求组、104组完整读回/跨项目负控及24输入/下载均独立通过，见evidence/managed-update-replay-c1.json。managed-upload-restart准备阶段已用完两轮测试修订，其同项目扩充和按实际SHA去重下载的具体补丁另待维护者授权；未应用，不从本项关闭。

2026-11-26：SC8实际网页管理单列TC-008-web-ready-management：既有ready资料每端普通/全局各DOCX/XLSX/PDF共6份，真实选择不同名同格式原件更新并保留原显示名/path/归属；全部逐目标核旧v1引用退出、源定义全文/所有表及实际下载，随后从网页移除并核旧v2引用拒绝及其余资料准确。初次红灯为PDF同页表匹配测试错误，下一红灯只停accept字符串；独立意见合并修正六项设计/断言后，真实chooser两端均以旧文本PUT收到400 binary NUL，红灯复审有效。产品网页改走已有分块原件协议，冻结所示V/P/revision/CID/AID及Hub上下文，移除补P/适用候选比较；更新轮询核自身CID/AID，不把接收当成功。原始主测试报告2通过35.55秒，但36张整页PNG与两轨迹使本轮1494份证据达54,253,080字节，原生工具因25MiB上限blocked，未保存命令退出码、未启动回归，未送绿灯复审或判该TC通过。另行执行原拟相关回归24通过169.12秒、exit0，两包隔离构建exit0并核字节；见evidence/web-ready-management-development.json。只截业务区域、保留全部断言/原件/网络/完整轨迹的具体补丁待维护者授权，未应用；SC1上传与Windows保留缺口不变，完整生命周期/E/H/X继续待验。

2026-11-26：已验回执与路径保护独立提交并推送5126cd1（网页WIP及待授权测试未纳入），普通三平台CI45661390239原件逐ZIP/官方SHA及JUnit XML实际回收：Mac/Ubuntu各432通过28跳过0失败，Windows409通过27跳过24失败；新增17项中Windows六项实际产品路径隔离均通过，4项回执业务仍停在原Server启动器PID与实际HTTP进程PID比较，1项悬空链接自检把Windows\\?\命名空间表示误作不同目标。对比f3e6f90全部19旧失败保留、仅新增上述5项：13个stdlib socketpair观察器误拦、8个启动PID探针、1个normcase审计预期、1个命名空间自检，另1个MCP initialize Connection closed原因未判，不合并为同因或改判通过。网络观察器补丁继续按维护者决定不应用，新增路径自检具体单行补丁另待授权；无ESXi使用，源码CI不代E/H/X。见evidence/ci-regression-5126cd1.json。

2026-11-26：SC11最低版本安装业务单列TC-008-minimum-installed-mac：两个全新3.11环境各离线安装对应本轮wheel[documents]，产品命令始终由安装环境Python -I、非源码cwd执行；按wheel核安装本包全部资产/METADATA，Hub不能import smm_local，UID501及错误SHA/源码导入实际负控。普通/全局每端各四类资料共16原件，246次真实CLI、32全文、64全表304格、32信息与32实际原件下载；捕获后移除测试源仍用旧ref读回。首次字段误读与第二版原生全文序列化过严分别保留；两轮测试修订后按独立源单元/明示顺序与合法排版自检，正式主项2通过17.24秒、352份原件2,236,903字节，经新的候选及正式执行Reviewer分别通过。见evidence/minimum-installed-macos-development.json。安装命令补存来自真实宿主调用及原日志SHA，缺原逐进程PID/起止，未重造计时收据。该wheel含尚未提交网页资产，本用例尚为WIP，按精确wheel/test/source摘要认领此快照，最终cleanHEAD重建须再核；其他OS最低门、基础接收/迁移/完整发现性及E/H/X仍缺，不称整个SC11/008通过。

2026-11-26：SC10新增TC-008-reservation-lengths，实际两端原256MiB未提交预约曾被同SHA较短声明覆盖计费，随后新有效小DOCX预约得到200。受影响模块document_transfers现按(kind,SHA)保守合并承诺，再减实际incoming一次；新begin写状态前拒已知SHA/长度冲突，状态创建后任意失败清理自身新文件/目录，旧绑定及同长复用保持。首个1byte元数据探针红灯保留，测试仅修订一轮加入有效DOCX正控/探针，防止格式提前拒绝掩盖计费；14种原字节每端恰256MiB，只预约、0正文/0CID/AID/任务，26份大输入无损gzip和4份有效DOCX完整保留。目录控制只对真实同一成员集合换合法次序，不模拟计费。冻结v2主项2通过3.71秒、物理暂存/精确+1/成套接收/上传/重启/回执19项相关回归通过173.91秒，571份证据经全新独立绿灯复审通过；296HTTP、136合法目录次序、28拒绝状态对、原14绑定逐次恢复见evidence/reservation-lengths-development.json。两包构建exit0并核新增transfers及原模块/网页实字节。新构建未执行最低安装门，先前3.11证明仅对应其原wheel；最终cleanHEAD须重建重核。只认领本计费子项，已commit/部分字节/24h回收/共享GC/并发及E/H/X继续缺口，未降低SPEC或抹去Windows失败。


2026-11-26：实施草稿PR #43已创建，cleanHEAD366931e独立审查按当前PR Review Prompt核Intent角色入口、PLAN、逐A1–A12和原件。结论需修订，未认领交付完成：确认缺失成员的授权缓存可复活、Hub路径refresh长持guard、过期/失效暂存无回收、新快照目录未纳入恢复清单、网页过滤实际处理错误、仅未支持对象被误作空内容成功，以及CLI旧格式帮助冲突；详见evidence/pr43-review-v1.md。guard新增表覆盖风险另待实际回退反例，不写成已复现损害。优先按当前已确认行为补来源授权红灯/修复、并行可用性和恢复清单；其余及完整C1/E/H/X仍待验，用户保留的SC1/Windows缺口不变。

2026-11-26：对cleanHEAD366931e重建两包并在两个全新环境离线安装各自[documents]，保存四个安装进程原argv/PID/起止/exit收据；复用同一冻结最低版本测试，无新测试修订。候选2通过26.40秒并经独立设计复审，正式2通过18.80秒及352份原件2,238,129字节经另一新Reviewer正式passed且登记；246实际CLI、16独立原件、32全文/64全表304格/32信息及32下载、删除源后旧ref均核。精确wheel及记录见evidence/minimum-installed-macos-clean-366931e.json。该证据补当前提交macOS普通UID安装子项；Linux/Windows最低业务、旧档案/完整发现性、服务/协议矩阵与E/H/X未据此关闭。


2026-11-26：PR #43 F1的两个已复现路径分别补独立TC：正常目录枚举确认missing、目录可枚举但单文件真实非root POSIX PermissionError。每端普通/全局各2ready DOCX+2partial PDF，另2无关控制；只有该来源失效时撤对应捕获授权，保留连续重叠来源。新格式采集完成后在process前记录captured_id，单项错误只保留确实完成捕获的失败新候选，避免将正常OCR/解析失败误作无授权。主missing红灯2失败、同版绿灯2+12回归通过；第一轮身份预期错误保留。其绿灯独立passed但因先推进SC8设计导致原生登记blocked，未篡改记录或补假通过。不可读红灯2失败、绿灯2+15回归通过并独立登记。随后两冻结TC合并到同一设计、其它生命周期显式列5项缺口，最终共同产品普通debug各2通过并独立候选passed，再正式各2通过19.77/20.21秒、1713份原件16,111,197字节，经另一新Reviewer正式passed并成功登记，见evidence/refresh-authorization-combined-development.json。每TC56全文/96全表/56信息/56实际下载、16合法与16拒绝重试及288旧ref拒绝逐份核；相同字节重新明确refresh不复活旧ref。统一复验采用独立--basetemp保留合成源，避免pytest滚动清理；原测试内容未改，missing控制输入2槽覆盖和20份独立SHA下载的对应如实保留。只关闭上述授权复活子域，不据此关闭在途取消、完整SC8/C1、其它PR发现或E/H/X；新源码后需最终重建/安装复验。


2026-11-26：修复PR #43 F7已确认的Local CLI局部帮助冲突，只改refresh/read说明：旧文本2MiB/来源16MiB与新格式原件20MiB、原件/结果各来源128MiB分清，保持1000候选及现有命令/参数/实际限额不变；指出创建端依赖、OCR configure/check、提取文本与准确原字节导出。第一版实际输出会在命令名称中折行，补ASCII命令前后空格后4级真实help均exit0，未创建虚设DB；现有help及文档CLI回归10通过3.02秒，见evidence/cli-format-help-development.json含实际无敏感help原输出及摘要。低影响文案修订未新增镜像测试；未据此认领完整发现性、Hub帮助建议或平台安装门。


2026-11-26：PR #43 F2先关闭已复现的Hub路径refresh跨内容worker持全局guard子域。新增可选内部mutation_context，由Hub冻结来源集合，并在刷新开始、capture_metadata事务、最终_publish各短持经HID/epoch/own-source复核的锁；原文件读取、raw/results不可变写盘及worker锁外，Local无上下文调用和Hub原返回结构保留。没有把全部refresh无保护移出锁。真实HTTP Hub与真实CLI共用专用档案，普通/全局各2ready DOCX+2partial PDF旧控制、各2DOCX/2XLSX/2nativePDF新目标；12实际worker raw-open屏障逐PID/PPID/模块/UID/AID/rawSHA核验，每屏障46条HTTP逐旧ref检索/全文/全表/信息/实际原件及状态在释放前正确返回。初始阻塞红灯1失败13.47秒、释放后同请求恢复，经独立expected_failure；冻结主项1通过18.65秒、48项相关Hub/Local来源/项目/生命周期/重试/在途/两类资格/HubCLI回归通过277.48秒，890原件6,655,575字节经新独立Reviewer passed并登记，见evidence/hub-refresh-availability-development.json。20源/原件逐字及mtime、15进程和端口清理已核，无测试修订。5秒仅屏障观测上限，不新增产品SLA。该子项不代表已实现活跃服务的CLI任务交接；该队列方案、写控制/取消/晚到、完整大批量发布锁时延和E/H/X仍未完成，不把本项称完整F2/SC7交付。

2026-11-26：按草稿独立审查F4补恢复一致集：共用DocumentGuard.prepare_restore纳入已有.document-snapshots持久原件/结果/传输目录，排除tasks与capacity/upload-queue运行锁；LocalUpload除同步表也检查实际存储目录，避免先采集私人文档后连接Hub时遗漏。TRIAL_GUIDE补一致集与当前保护文件排除说明，不改变既有恢复后正文停止/重新确认约定。新增TC-008-snapshot-restore-set；公开configure_hub函数只连任务随机回环Hub，不启动日常服务，三分支为未初始化同步本机、已初始化同步本机、Hub自有，普通/全局各DOCX/XLSX成功及未配OCR的有效扫描PDF失败，共18原件12结果。前两轮参数/准备错误保留，冻结v3真实清单遗漏红灯经独立expected_failure；同版5主项通过25.98秒、67项既有上传恢复/独立Hub/文档生命周期回归通过156.58秒、141原件证据全SHA核验并获独立绿灯passed登记。按清单实复制数据库及30blob、保留当前guard并核元数据/SQLite及冲突状态；未测试真实传输块/接收投影/已有.documents管理载荷、活跃任务/损坏保护/实际正文拒绝或平台系统服务恢复，不以此关闭完整A11/E/H/X。见evidence/snapshot-restore-set-development.json。

2026-11-26：F5补两端nativeDetails明文展示后台latest_attempt.error；新真实浏览器TC准备时另外复现此前F1集成遗漏：ManagedDocumentUploads.run_pending已完整捕获却未在失败item传captured_id，共用_publish误撤本次合法授权。按B5补CID传递，不执行active=1或重开失效授权。两次准备/断言故障保留，冻结v3两端在retry_target=null处业务红灯经独立expected_failure，浏览器尚未到达，不冒称UI红灯。三处产品改动后同版主项3通过12.44秒、管理绕过/移除/失败替换/重试、缺失/不可读授权、空白原件及实际网页下载21回归通过260.95秒；209证据4897529字节全SHA核验，独立绿灯passed已登记。8份合成扫描/加密PDF在普通/全局两端实际管理上传，8图/2trace逐文档详情与原始后台错误核对；加密诊断尾部超pre截图滚动视窗但完整DOM/trace可读。只自动核retry CID及可见latest_attempt五字段，不声称全部可见retry/published值或这8份首次失败后CLI重试成功已验；不关闭原SC1上传/ready管理及平台缺口。见evidence/web-failure-diagnostic-development.json。c13de61常规CI已结束：Mac/Ubuntu439通过56跳过0失败，Windows416通过55跳过24失败；三份官方ZIP/CRC/XML已回收核验，失败测试身份集合与5126cd1一致，MCP断连原因仍未定，均不改passed。

2026-11-26：F6按B2/B7第103行修复Office严格无支持文字但coverage已有排除对象的空白误判：在共享pure document_results.validate拒绝这类结果，创建端Builder也经该校验转failed；接收端仍仅校结果、不解析原件，PDF分支未改。复核更正原审查附带的扫描时序推测：Package已预解析全部XML，页眉/footer drawing此前已发现，真实问题是终态分类及结果一致性。新增16份独立SDK生成并只读重开的冻结Office原件（186内部关系、12非白PNG），普通/全局的body/header/footer仅图、XLSX仅图与真空白/文字加图对照；CI只消费冻结字节，生成SDK不入产品或测试依赖。0次测试修订，冻结红灯4失败1正控通过、同版绿灯5通过32.59秒，解析/空白原件/同步直接索引/HubCLI/恢复18回归通过64.88秒，210证据全SHA核验及独立passed登记。两端32实际文档/CID逐原件核，16对象失败保留合法捕获，16正控检索/正文/原件准确。新增特定.gitattributes锁生成脚本LF与这组原件binary，实测core.autocrlf=true的17文件filter回读原字节/SHA一致；不代Windows运行。TRIAL_GUIDE补状态说明。仅认领严格无文本图片对象与纯校验，HTTP拒绝、未识别扫描PDF、其他对象/空白字符变体、完整B2/B7/生命周期及平台E/H/X仍待验。见evidence/unsupported-object-empty-development.json。

2026-11-26：补 scripts/acceptance/README.md 的008实际复跑入口，分别说明普通pytest/构建、真实OCR材料准备、组件CI、独立安装及E/H/X边界和原件回收。回收db798ea同版本两条常规CI的全部六份官方ZIP并核SHA/CRC/JUnit：Mac两次447通过61跳过0失败；Windows两次424通过60跳过24失败，失败测试身份集合与c13de61一致；Ubuntu push为446通过61跳过1失败（Hub重启恢复应发布V/P=1，实见V=0），pull_request为447通过61跳过0失败。保留两条原始结果，缺worker诊断，尚不判断失败原因或认领重启正确；五个新增Office对象分类用例在六格均通过，只是普通组件证据。pytest失败的job跳过后续构建和独立安装，不能以其JUnit代替包验收。见evidence/ci-regression-db798ea.json；网页上传/Windows保留缺口及未批准修订不变。

2026-11-26：维护者恢复关键验收、测试证据与最终检查，并允许使用家庭ESXi。VM76 Windows11与VM75 Ubuntu22.04连接/身份已核，后者仅补充诊断，不替代SPEC Ubuntu24.04；Windows SSH管理员不作为普通身份通过。原已保留/待定补证按本轮继续指示恢复，保留旧记录并逐项独立复审，不无限增加修订轮。跨平台调查与生命周期补齐按原SPEC开展，不改验收条件。

2026-11-26：修复未commit过期预约和独占incoming长期占用。document_transfers在现有容量锁内先写永久过期身份，再释放无活跃共享的预约/分块；保留state供重复清理，不按TTL删canonical原件/结果。begin及Snapshots.put准入触发回收，binding取同锁保证到期标记与commit串行；prepare_restore排除当前expired-transfers保护，指南补规则。获准9行满额后保护检查后冻结v4业务红灯2失败并独立expected_failure；同版主项2通过10.11秒、23回归208.40秒通过，487证据全SHA核验，独立passed已登记。首次组合回归300秒超时blocked保留，recover inspect确认settled且无残留worker；另拆真实容量两业务及四自检，6通过187.83秒，247证据及绑定经独立补充审阅通过，仅普通回归。见evidence/transfer-expiry-raw-development.json。raw+results/直接put的TTL、故障并发/保护恢复、失效已commit与在途分配GC仍未据此通过。

2026-11-26：按真实跨平台失败补共用测试设施document_formats_platform：显式UTF8与本机换行、词法/物理路径身份、只许可真实stdlib内部socketpair、鉴别venv启动器与实际服务后代，按创建时间/完整命令/物理解释器校验清理，并保留主体失败及原日志。获准combined-v2追加轮修复正常退出竞态与重启完成谓词，新增同项目双目标C1候选；设施Mac11、Windows15、Ubuntu22.04补充15项实际通过，独立复审逐份记录（Ubuntu本轮仍待登记时不先称通过复审）。该设施只减少观察器误判，不代替不同OS原生运行、普通身份、系统服务或E/H/X；Windows最新已推CI仍是a505的24失败，待新提交实际复跑。

2026-11-26：实际网页屏障复现两端“提取ready但尚未发布即显示成功”。Snapshots.detail补publication_pending比较CID与结果SHA；两页以等待发布继续轮询，不改真实attempt状态或数据库结构。按维护者批准的额外采证轮，改为有界等待刷新目标行，并按创建端拆同一TC的完整执行，保留每端24流程/48原PNG和全部DOM/原件，不裁删以绕限额。两端新版各先在原产品重取红灯并独立expected_failure登记，恢复同一产品补丁后各主项通过；共享及两端回归按原10项拆8+2，不减少检查。两份绿灯passed分别登记，联合独审核48流程/96PNG/1649证据及全部源绑定一致，见evidence/publication-state-development.json；联合意见不是虚构的第三次执行。只关闭发布状态子域，不关闭用户保留的在途来源取消、配置变化/发布失败终态、原网页上传列表等缺口或完整SC1/E/H/X。

2026-11-26：获准combined-v2的同项目双目标重启候选首次实跑为Local字段KeyError、Hub及三个设施控制通过（1失败4通过12.88秒）。独立复审合并提出五项设计/实现/绑定遗漏，已登记needs_revision，不冒称五项通过。相同最终overlay的Windows旧9补充回归为7过2失败161.06秒，两端已完成恢复检索/全表/原件，但worker审计0!=2中断，最终稳定重启未到达；真实原生audit探针及同安装stdlib源码确认Windows argv=str、旧hook只接list/tuple导致漏记。维护者对统一修订草稿（SHA3a01af4368e00edc7058c6cb8fd651b1f7f3973ba8058d85255fcd5aca32118b）选择保留缺口，不再修订/专门复跑这组C1与共享审计用例；不改产品或验收预期，不将未就绪新C1草稿作为可执行测试提交，其他独立工作继续。已有常规CI规则不被关闭或改成预期失败。

2026-11-26：6c65bc9两条常规CI的全部六份官方artifact已实际回收核SHA/ZIP CRC/JUnit。Mac/Ubuntu各两次458过63skip无失败，Windows各两次457过62skip2失败；逐身份核旧24失败中的22项这次确实passed而非遗漏/skip，余2仍worker计数0!=2，属于维护者保留的Windows argv审计缺口，不改xfail/跳过。该CI早于下述失败收尾修复，不能覆盖新产品版本。见evidence/ci-regression-6c65bc9.json。

2026-11-26：新TC-008-postprocess-config-finalization只验证真实结果完成/发布前的配置变化，明确不执行已保留取消/C1/argv用例。首版2个真实终态红灯但候选独审需修订，统一一次修订补同步入口、错误含义、所有已发布非目标保持、旧请求全表/任务无副作用；L3新待办重叠明确另列。v2按上传队列/同步缓存、Local/Hub拆4份同字节红灯：前三在配置失效后仍ready，Hub缓存第四份是在processing-status被admin.lock拒绝，未到终态断言，四份分别expected_failure登记，不混称同一原因。

2026-11-26：五文件实现调整：Snapshots.fail_current以document/currentCID/latestAID/frozenrevision的事务CAS收尾，旧任务不改新尝试且保留已有解析错误；managed上传在有效Hub/项目上下文内收尾，Local与Hub同步reprocess捕获发布失败并暴露当前失败。HubAdmin将documents分派移出跨内容worker持有的OS admin.lock，改依已有短DocumentGuard、SQLite CAS和内容槽协调；OS部署等命令仍串行。此为B4/B5/B9要求，不新增schema/CLI参数；服务CLI的执行身份/队列交接仍不据此认领。四份绿灯各12主目标（普通/全局每none/ready/partial各2），合48；56真实门含8个缓存首次合法捕获准备，四档案52文档；27项相关回归、15884证据73609553字节全SHA核及四份独立passed登记/联合意见均完成。删除原管理路径后显式retry同CID新AID、oldpub及所有非目标保持、独立正文全表/原件、旧ref退出和过期请求业务拒绝前后完整文档表/library不变均实跑。见evidence/config-finalization-development.json。仍只Mac前景子域，路径refresh发布失败资格/终态、旧payload与新待办重叠、在途/恢复/GC/资源全矩阵及E/H/X不关闭。

2026-11-26：同一批准publication用例未再修订，针对以上新产品重验两端原正常发布：各24流程/48PNG、Local2与Hub3回归通过，1648证据24586096字节及全部绑定经独立新意见passed登记和新联合复审；5个回归是前述27的子集，不合称32个独立用例。两个新wheel构建并逐新模块/HTML核源码一致，不冒称安装后业务。材料预备入口补到TRIAL_GUIDE，明确从清单取可执行文件/语言目录及显式验证；验收README更新当前ESXi授权，并将007停用环境说明限定为历史记录。新PR只读审查及处理版本隔离补充均原文保留，远端原件路由/处理版本混合/合并表头/路径Web详情与已commit无用候选GC继续待修。


2026-11-26：按已确认B8/A9补纯Hub原件路由与处理版本隔离，不新增CLI参数或调整SPEC。DocumentSearch.original沿配置Hub认证二进制通道读取，验证当前HID、引用epoch/材料、原件资格、长度及SHA，不回源或解析；联合候选身份加入P，同V/P的结果SHA冲突排除并报告partial，远端命中P/result与引用一致。旧bundle读取前只作拒绝性快照核对，真正资格/签名仍由各端验证；不同P/result/raw混用拒绝并要求重新检索，同快照和旧文本兼容。专用测试observer与既有共享restart_server分离，未修改被保留Windows字符串argv逻辑。新用例按设计补服务source/network正负控与不可吞异常基线、每入口全文/profile/全表/信息和原字节独立预期；首轮needs_revision及后续表格绑定遗漏均保留。第二次版本用例修订后曾因磁盘仅约140MiB在准备时SQLite I/O错误，原生独审记insufficient_evidence；未将其当产品红灯，保留全部原始证据。仅移除无绑定旧可重建安装venv；旧pytest-93在任务残留服务PID/ctime/完整argv/exe/cwd核对后正常停用，全文件无损归档逐SHA校验再移除临时副本，释放空间后32MiB SQLite提交/quick_check实测通过。同测试字节重取完整四目标红灯并独立expected_failure登记。新产品两主项分别1通过99.18/72.90秒，相关回归分别12/34通过34.89/213.82秒，1261/896份证据及同版绑定逐SHA核验；两份新上下文独立绿灯passed均已登记，见evidence/remote-query-routing-development.json。双包构建成功，Local包内新DocumentSearch逐字匹配；只认构建/源码核验，不认安装业务。不预先认领整条SC9/A9或Web/服务/HTTPS/E/H/X。另092ab9d的两条普通CI六份官方ZIP/SHA/CRC/JUnit已回收：Mac/Ubuntu各458过67skip，Windows457过66skip2个保留审计失败；四个配置终态用例在普通CI因未备实际OCR材料skip，依其独立Mac专项，不能把skip算passed。见evidence/ci-regression-092ab9d.json。

2026-11-26：按B8/A9修复合并列主格起点在默认窗口左侧时表头缺失：document_results以真实column_span判表头与列窗相交，merged_into仍只占本坐标；正常table及超额fallback共用，正文格锚点语义、解析和预算不改。新TC两端分别24目标（普通/全局×DOCX/XLSX×64/2001/16000码点×两份），未修订测试，均在遗漏A1真实红灯并独立expected_failure；同版主项各1通过12.21/20.31秒、相关回归7/10通过96.33/68.06秒，491/494份证据和全部当前绑定核验，两份独立绿灯passed已登记。ASGI TestClient真实上传/处理/读取及独立全格定位、全文、原字节，删除源后查询；不称TCP/TLS/Web画面/服务或全SC9/E/H/X通过。双包构建CRC及包内源码逐字一致，只认构建。见evidence/merged-column-header-development.json。abf两条CI六份官方原件SHA/CRC/JUnit回收：Mac/Ubuntu各两次459过68skip，Windows两次457过67skip3失败；2个为保留的argv审计，新增1个为准备阶段HTTP断连。家庭Windows在全273源文件一致的独立档案实跑复现，日志明确run_pending队列锁超时后HTTP断连；作为新产品问题待修，不能混入保留缺口。见evidence/ci-regression-abf46ca.json及windows-upload-queue-diagnostic.json。abf全PR新上下文审查needs_revision原文已补PR并保留，合并表头以外GC/路径refresh收尾/路径Web详情/服务CLI身份及完整验收仍未关闭。

2026-11-26：针对Windows实机后台队列锁超时，run_pending重复启动改非阻塞合并，取得协调权后的真正故障继续抛出；消费函数原样抽出，释放OS锁后再查本DB持久待办，防空队尾丢启动。测试前两次因TestClient等待后台的门依赖及强制第二kick进OS锁而needs_revision，均保留；冻结第三版以真实commit持久pending/原SHA/CID事件启动独立释放Timer，原产品四分支真实RuntimeError红灯独审expected_failure。Mac同版4主项通过4.29秒、8相关回归通过119.50秒，183证据/94绑定核验；独立绿灯意见仍needs_revision/design：同父目录不同DB共享队列锁而owner只查自身DB，当前补丁存在另一档案丢启动的静态风险，尚未复现。维护者明确保留此缺口，不新增拟议TC、不应用cross-archive-proposal进一步修复、不专跑，不算SPEC豁免。此前启动的Windows11独立274源文件复验完成：4队列+1远端原件共5通过无skip，终端389.54秒/JUnit suite367.87秒计时面不同；ZIP3483660字节/1508成员及1507项清单全SHA/CRC核验，24远端原件/逐入口身份与实际字节、控制/日志、6次正常服务停用经独立补充复审，无队列RuntimeError，cleanup_errors空。只认SSH管理员源代码组件，不认标准用户/包安装/SCM/E/H/X；原native needs_revision不变。双包构建CRC及46/47源码成员一致，只认构建。见evidence/upload-queue-development.json、windows-upload-queue-supplement-review.md。12e5128只读PR检查点意见已补PR并保留，旧表头F3关闭，其余既有缺陷及完整验收未完成。


2026-11-26：路径refresh终态独立TC在Local真实HTTP、Hub真实CLI入口重取红灯；首轮不存在Hub API及后续把实时来源资格当作快照字段的问题均保留。v3 Local expected_failure已登记，Hub仍因把搜索根封套身份误当命中字段而needs_revision；维护者明确保留该测试缺口，不应用待授权封套修订、不专门复跑。候选产品补丁已撤回并仅以惰性patch.txt存档，当前PR的路径refresh发布拒绝终态缺陷仍未修复，15项普通回归不能代替主项验收。见evidence/path-finalization-retained.json。

2026-11-26：7c2348a的push/PR两轮共六份官方CI ZIP按官方digest、CRC、JUnit实际回收。Mac/Ubuntu每轮465过68skip0失败；Windows PR464过67skip2失败、push463过67skip3失败，其中两份共享argv审计按维护者决定保留，另一新增staging-dedup的WinError5临时目录错误仍单独调查；同项PR轮passed不抹去push失败。新增4队列、1远端原件、2合并表头在六份产物均实际passed，共42实例。见evidence/ci-regression-7c2348a.json。7c独立PR检查点needs_revision原文保留，组件改善不关闭完整SC1/R008。

2026-11-26：Windows临时目录错误另作原生环境调查。普通RemoveDirectory得到ENOENT，真实FileDispositionInfo删除待定且句柄未关闭时scandir/旧walk得到WinError5，最后句柄关闭后目录消失。新采样用例先核持续共享拒绝、根缺失、256MiB及+1精确计数，之后真实PermissionError失败；原始证据/清理有效，但独审needs_revision/design已登记：强制异常后成功与本PLAN权限异常即失败约定冲突，不能认作产品expected_failure。未修改监督器或放宽既有OCR断言。一次完整重采样的具体SPEC澄清及未应用产品补丁另待维护者确认；相同症状复现不等于此前CI根因已查明。见evidence/windows-temporary-observation-diagnostic.json。

2026-11-26：维护者确认上述一次完整重采样澄清，SPEC B9/A10已同步，替代此前权限异常一律立即失败的采样细节；保留持续拒绝/根异常时的失败保护。实施只改共享document_supervisor临时空间采样，首次子路径PermissionError后废弃部分计数并立即完整重扫一次，第二次异常继续抛出，不添加sleep/任务重试/额度更改。TC-008-live-temporary-observation修订设计后先在原产品重取红灯并独立复审，再冻结同字节绿灯；真实Windows分别核恢复后的完整计数、持续拒绝、根异常、原256MiB/+1与清理，保持既有staging缺OCR断言不变并实际回归。Mac/Linux相关回归与三OS普通CI另行保留实际版本结果；不认领整个SC10、原CI根因或E/H/X。此条按本次明确确认的建议执行，不重新打开已保留取消/C1/共享argv/跨档案队列/路径刷新封套用例。

2026-11-26：按确认的B9/A10一次完整采样规则，仅document_supervisor加入首次已知子路径PermissionError的立即完整重扫；原部分计数丢弃，根异常/未知或范围外错误路径/第二次异常仍失败，未加sleep或修改256MiB/300秒。自然用例修订为真实Windows两删除待定目录13/19字节、保留37及根首次清单外新增11字节，恢复必须完整48；持续子目录拒绝最多两次walk、根拒绝不重扫、空目录0、根缺失、真实256MiB/+1及句柄清理均有独立断言。原产品有效红灯和绿灯测试字节相同，分别新上下文expected_failure/passed登记；原v1设计冲突及格式修正前意见保留，不追认旧红灯。

2026-11-26：绿灯第一轮主项通过但回归调用漏证据目录，第二轮同主项/Mac6通过但串行两OS总300秒超时，均blocked保留，不据此认交付；未改产品或测试断言，第三轮按平台拆调用取得formal green：Windows真实采样1过（JUnit0.975秒）、Mac原6staging回归6过134.90秒，274证据/1413750字节及280绑定全SHA核验、独立passed登记。额外家庭Windows容量回归因整个测试看门狗240秒终止（首20MiB PDF实际74.468秒、预期缺OCR失败），无JUnit、exit15，27原件及ZIP CRC/SHA完整追回，cleanup_errors空；这是未完成补充，不是passed或维护者豁免。C1数值共享部分由Mac完整回归支撑，三OS常规CI继续验证相同已提交测试；不更改产品每任务时限来迁就整批执行。见evidence/temporary-observation-development.json。两个wheel构建exit0，Local46/Hub47源码成员及变换shim逐字/CRC核，仅认构建不认安装。原CI一次WinError5的完全因果链仍未证明；GC/路径refresh收尾/路径网页详情/服务CLI及E/H/X未关闭。

2026-11-26：e8bb1bd的push/PR六份官方CI原件全部回收并核官方digest/长度/ZIP CRC/JUnit：534项，Mac/Ubuntu每轮465过69skip0失败，两Windows均465过67skip2失败。新增Windows原生采样两轮passed，其他OS对该专用用例skip不计通过；原6项staging在六份产物全部实际passed，共36实例，含此前随机WinError5的dedup。余2失败均为维护者保留的旧共享argv worker-audit0==2，未改skip/xfail/断言。Mac/Ubuntu构建/独立安装步骤success，Windows因pytest失败后续构建/安装skipped，不推断已验。家庭Windows额外容量watchdog未完成事实不被新CI追认；原一次错误的完整因果链仍不宣称已重构。见evidence/ci-regression-e8bb1bd.json。新上下文PR增量审查未发现新实质产品问题、整体needs_revision，意见已补PR；其D1建议把旧诊断index显式标历史，随后仅改标签和当前状态，旧意见原文保留。GC容量候选尚在本地准备，不混入本提交已验产品或该次CI。


2026-11-26：已commit失效候选GC首个子域采用保守用途证明，而非仅扫当前DB缺少引用即删文件。修改document_snapshots、document_transfers、document_processing、managed_document_uploads、Hub processed_documents及document_protocol六处：put→capture、处理原件/结果→attempt、commit→receipt/stage用持久pin覆盖；capacity.lock只串行短准入/用途读取/退休/删除，不跨解析、网络、guard或SQL写事务。先持久退休CID/AID/UID，再unlink无最后用途字节，保留发布ledger、连续授权当前候选、最新结果和活跃用途。独占owner同时绑定持久archive identity与DB路径，schema提交后、capacity锁外先初始化身份；同父目录另一档案的同submission不能据当前库receipt退休，既有合法UID回放先精确校验返回，不做新增canonical GC。旧path-only/未知/多owner、崩溃pin、未登记回执或接收stage均保守保留，不能把未删字节当已释放；reclamation加入恢复排除目录，Windows拒删仍计费。此为既定B5/B7/B9的内部实现，无新用户参数或额度变更。

2026-11-26：TC-008-canonical-candidate-capacity按自然设计先在两创建端取得v3同字节红灯并独立expected_failure，再用最终同版产品绿灯。每端普通/全局×none/旧ready/旧partial×两份共12目标逐个替代/移除最后用途；26次物理记录覆盖起始236MiB及恢复准入后的256MiB，254MiB为替换阶段合计推导，不冒称另有物理采样。每份当前原件/CID/AID/可重试目标、旧八份独立全文/全表/覆盖/原件及原ref保留，旧begin/part/commit/CLI retry逐拒绝且状态/字节不变，12次满额拒绝在正文写入前。主项Local1过130.23秒+9目标回归101.07秒，Hub1过169.96秒+8目标回归36.97秒，无skip；各注册独立passed，17为两批执行数，其中恢复用例重复，不称17个互异用例。见evidence/candidate-reclamation-development.json。两wheel构建CRC/源码核对通过；另Mac最低Python3.11独立基础Hub安装，无Local或处理extras时构造档案/owner并执行已公布processing-status入口通过，仅为补充smoke，不代替完整安装/跨OS E/H/X。

2026-11-26：早期候选与失败不覆盖：v1 Local容量主项过但两端上传回放回归失败；静态独审另发现跨档案同submission误退休UID。v2修订后Local主项+11回归通过，owner路径复用另经独审确认P1，v3把稳定档案身份加入owner并保守处理旧登记。Hub v2已到第11目标时watchdog的matching→cmdline出现真实AccessDenied，未处理退出的堆栈混进缺OCR错误，容量TC正确拒绝，主项仍失败；25回归通过不追认主项，最终v3成功不证明监督已修。各独立报告和实际失败摘要保留。正常退出竞态仅假说，监督源码本轮未改，需要另按B9/A10补PID观察及watchdog健康红绿灯，不能放宽当前断言。

2026-11-26：本子域不关闭完整GC/SC10/R008：共享SHA最后owner、连续重叠来源、无用results/stage、put/commit登记窗口、未知/旧登记、崩溃/旧DB恢复及Windows in-use仍需各自动态验证；跨档案同submission和停机DB改名/旧路径复用目前只有独立静态修订证据，不称已实测。既有维护者保留取消/C1/共享Windows argv/跨档案队列/路径refresh封套决定不变，不修改或专跑。路径refresh产品终态、路径Web详情、服务CLI交接和其他完整交付要求仍未闭环；e8普通CI早于本次GC代码，后续最终源码CI须另取实际原件。当前PR继续draft/needs_revision。

2026-11-26：针对真实监督日志里的cmdline AccessDenied，另建TC-008-process-identity-observation，仅验证身份辅助函数：创建时间核验后命令行不可读时，只有独立确认已退出/僵尸才视为不存在；仍存活、状态也不可读时仍明确失败。以两个真实自有进程的存活正控、错token/创建时间、拒绝注入及POSIX真实僵尸状态先取红灯，再冻结同字节绿灯和原6项staging回归。Windows源码组件验证另取同源证据，不把Popen启动器PID当解释器PID；复用公共创建时间/进程树/argv/exe/cwd核验，准备断言前登记清理责任、累积历史成员，并在启动器等待后逐一复核。仅改matching的已确认退出分类，不改预算、等待或任务重跑，不认定此前现场异常根因；完整watchdog健康监控、5秒失败/任务树/槽位恢复仍待另验。测试v1 Windows准备失败及两轮测试修订、原始红绿和意见均保留；已决定保留的其他用例不重开。

2026-11-26：上述身份helper最终v3红灯在原3e产品复现并注册expected_failure，冻结测试SHA2a5bb383c12f1c093d8dbc027bed10d88125a4ef2a934e413281079b5d569171；新matching后Mac主项1过0.61秒、原6staging回归6过140.43秒，独立passed登记。回归214份JSON中的27份保留错误经独立逐字核为缺OCR组件，无本轮watchdog堆栈混入；早一轮green-v2确有AccessDenied的事实保留，不因本轮通过关闭现场问题。家庭Windows同源源码组件1过2.26秒，两实际launcher→解释器、四历史成员退出/exit0/无强清理及存活拒绝正控均独审passed登记；POSIX zombie在该OS不适用，不冒充Windows Job/普通用户/安装或服务验收。两wheel构建成功，Local45py+1HTML、Hub47py+1HTML逐字/CRC核对，仅为构建证据。见evidence/process-identity-development.json。原3e的两轮三OS普通CI六官方原件也已追回并核digest/长度/CRC/JUnit：Ubuntu均467过69skip0失败，Windows均467过67skip2保留重启审计失败，Mac分别466过69skip1失败与465过69skip2失败，均为新GC错误守卫；短JUnit及完整失败job日志未给出实际error值，不能确定四候选原因中的哪一项，也不能从当前helper断言反推已修。该CI不包含本次未提交helper字节；见evidence/ci-3e29255.json。整体draft/needs_revision及其余SPEC缺口不变。

2026-11-26：1abe6cd新上下文PR审查已按角色/主入口逐跳、PLAN差异、A1–A12及原件完成：matching增量未见新实质产品问题，限定红绿/Windows组件证据可信，F1监督健康、F2路径refresh终态、F3路径网页详情、F4服务CLI交接、F5保留跨DB队列及完整验收仍needs_revision；原报告原字节归档evidence/pr43-review-1abe6cd.md，已补PR。其后两轮三OS普通CI六官方ZIP/digest/长度/CRC/完整JUnit已全部回收：两Ubuntu均468过69skip；Mac PR468过69skip0失败、push466过69skip2GC守卫失败；两Windows均468过67skip2保留重启审计失败。新身份helper六份产物均实际passed，不能据一次Mac通过盖掉另一次GC失败，也不能反推未知error值或宣称watchdog已修。两workflow仍failure，见evidence/ci-1abe6cd.json。未提交的监督健康开发用例及其审批不属于该CI或本次交付代码；生产监督健康逻辑尚未修改。


### 2026-11-27—28 六项问题修复的实施调整

维护者要求修复监督健康、路径刷新终态、路径资料详情、Hub CLI服务交接、同目录多档案队列和失效候选回收六项问题，重新开放相应队列及路径用例；2026-11-28明确授权必要测试修订、执行及独立复审继续进行，不再逐轮询问。其余已保留的在途来源取消、C1重启、旧Windows共享argv审计等缺口不因此关闭。本轮已重新允许家庭ESXi，Windows仅VM76（MAC 00:0c:29:8f:cb:f6）、Ubuntu仅VM75，在独立任务目录执行；Ubuntu实机为22.04，不替代SPEC的24.04平台格，Windows管理员源码执行不替代标准账户/SCM验收。

实现顺序及变更位置：

1. `document_supervisor.py`为受核验的worker注册内核退出事件（macOS kqueue NOTE_EXIT、Linux pidfd），在退出竞态中只凭确证归类退出；存活进程的拒绝访问仍报错。控制端同时监测独立看守，意外退出包括exit0均终止自有任务树并以失败收尾；持久记录精确token/worker的清理证明，之后才释放槽位和负载。Windows新增`document_windows.py`，用CreateProcessW扩展属性JOB_LIST在创建时原子加入私有kill-on-close Job，不采用启动后再绑定的窗口；包含实际创建时间身份和控制端退出后的回收核验。两个独立wheel及Hub内置共享模块均须纳入该新文件。
2. `documents.py`与`document_snapshots.py`将路径refresh的发布拒绝收尾限定为相同document/CID/latest AID/config的短事务CAS，保留原解析错误与已发布快照，不改新尝试。普通/全局、首次/旧ready/旧partial、重叠连续来源分别验证；恢复后旧text/table/original-info/download引用逐一拒绝，过期请求前后完整业务表（含Hub处理jobs与receiver表）保持不变。
3. 本机`static/index.html`的路径资料行复用已有保存详情组件，展示published/latest/retry，partial覆盖读取保存结果。独立DB/保存原件与结果物理SHA构造期望，再核API和实际页面，禁止查询重新打开源文件或解析。
4. Hub新增`document_execution.py`：同state活跃服务持内核lease、发布状态并消费持久处理jobs；CLI先保存原件，再提交精确上下文，让服务执行新DOCX/XLSX/PDF。无活跃同state服务时明确CLI前景处理；活跃服务故障不静默降级。多HTTP生命周期允许同state后继协调器接班；managed pending仅在服务启动续办一次，不周期性改变用户任务状态。`document_cli.py`、`hub.py`与`_archive.py`接入。专用handoff观察器与旧共享argv观察器隔离，实际自检及逐解释器身份/任务token证明服务与CLI各自执行位置。
5. `managed_document_uploads.py`按规范化DB路径维护进程内启动协调器，保留父目录OS全局内容槽。不同DB各自等待并只消费本库持久队列；同库重复kick仍合并。验证同父目录两库、各两文档，仅一次kick也全部完成，且第二份不靠人工重启或重复触发。
6. `document_snapshots.py`用明确注册的稳定档案身份与实际DB路径读取同目录其他库的只读用途快照，汇总最后合法用途/发布ledger/接收stage后才回收；未知/旧/重用路径归属不猜测。pin使用OS持有的租约；处理pin须有同token整树退出和负载清理证明，Windows以实际Job约束及原生退出核验恢复。先持久退休过期CID/AID/UID再删除字节；拒删仍计费，历史发布字节继续保留。`document_processing.py`将任务token写入pin关联。

验证方法的调整：正式TDD保持同版红灯→独立复审→冻结测试绿灯及相关回归→新上下文复审。总容量回归从单次300秒原生批次拆为独立补充控制器，不增加产品每任务300秒/1GiB/256MiB预算，也不以超时批次追认通过。平台补充按业务分组落盘退出码、完整JUnit、原始附件、源码清单与传输ZIP摘要，全部校验后才供复审。单平台通过不能代替平台特有内核行为验证。

测试基础设施修订与产品边界分开：新只读退出观察器仅在完整归属登记后按pid/创建时间等待真实退出，不在退出中重读易变argv/exe；身份无法确认仍等待原截止，不延长时限或发送信号。Windows仅测试自有JSON就绪文件在原deadline内重试短暂PermissionError/FileNotFoundError，坏JSON立即失败；原产品输入及预算扫描不使用该helper。文本握手按各OS真实换行核验，不改变正文/结果字节要求。此前真实失败、超时与工具环境错误全部保留，后续通过只适用于实际冻结版本。


2026-11-28补充：独立定点诊断用公开采集与SQLite backup复现同父目录复制库保留相同archive_id时的跨库退休：副本移除来源后，原库SQL授权仍有效，但共享retired可使原CID/AID失效，后续准入删掉候选。回执重复身份保护不足以防止该路径。按既有未知/歧义归属保守规则，在产生任何canonical退休、pin清理或字节删除前，将持久registry与当前实际DB身份/路径共同检查；复制身份存在多个路径时整次跳过canonical GC，仍按物理残留计费，不自动决定权威副本，不修复历史retired或复活旧引用。验证覆盖已登记副本、尚未登记副本首次准入及第三个独立库触发，原库合法候选、原字节、重试及实际账目保持；不同身份的正常共享最后用途仍须真正回收。

Ubuntu实机健康补证705.87秒批次13过1失败的原始记录保留：Local12目标、Hub前8目标完整，Hub第9目标在所有protected资料核对期间先耗尽测试30秒准备门，watcher正常退出，之后故障命令无法握手；不据此认产品五秒恢复失败或Hub剩余4目标通过。修订仅增加测试准备进度握手：父端在完整保护检查之间写当前token/nonce与递增step，worker/helper据新进度续其30/60秒idle门；重复/错身份/倒退step不能续门，未使用进度的旧用例保留原门。产品总任务300秒及资源限额、故障观察8秒、五秒失败/整树/槽位/负载回收判据不改；所有protected检查保留，注入前再次核真实三成员活着且无gate超时。实际响应耗时在五秒断言处采样，避免后续旧资料读回把证据计时字段延后。新增5项进度控制与原11项身份/就绪控制组成16项独立证据，再重取受影响红灯、绿灯和平台执行；不能用测试修订反向改判原失败。


本轮定点结果（2026-11-28，源码以evidence/six-fixes-development.json逐文件SHA为准）：F1最终Mac Local/Hub各12故障目标完整通过，原生主项各1过与16/15项相关回归、两新上下文passed已登记；GC最终Mac14过1Windows skip、7回归及独立passed已登记。F2两端各12路径目标、F3路径详情12画面已有独立passed，其原生执行源码早于新增复制身份保守分支，保留精确版本，不伪称全源码相同。最终代码的服务交接/跨库队列5实例与24相关回归另捕获29过；原生补跑在业务执行前因SC1整体设计版迁移blocked，未更改状态或伪造新native green，当前独立补充复审另列。Windows最终GC/Job与控制29过2POSIX skip、Ubuntu22.04最终Hub健康12目标及5进度控制共6过，原件已恢复核验并独立passed；Windows两端路径各12目标先前同源切片通过，保留其SHA/身份边界。最终两包构建/全成员/独立安装97映射、18命令及基础文本检索读取独立passed；不替代三OS最低Python/原生OCR安装。剩余Linux补充、普通CI、最终PR审查与完整R008义务继续待办，旧失败/超时不改判。来源与各意见见evidence/six-fixes-development.json。


2026-11-28完整PR独审3c2c42c按角色入口及A1–A12核验，发现F3网页详情虽提供三JSON，但缺CLI必填document_id；另指出Hub父层/add/refresh/reprocess帮助缺支持格式/参数取值来源，README→指南路径实际可达，均属局部信息不足而非解析故障。按既有B4/B5/A11补齐：Local nativeDetails以textContent显示当前文档ID并标明--document-id，不增加API字段或网页重试按钮；Hub document_cli仅补argparse help/description，参数/类型/必填/default/dispatch剔除说明后的AST与3c2c42c严格相同。独立DB身份→每个真实页面ID可见/唯一，既有三JSON、coverage、12目标及禁回源/禁解析全部保留；SC1自然设计v4后，旧产品真实缺ID红灯经独立expected_failure，再冻结主项1过+3相关回归、12张本轮PNG/trace并独立passed登记。最早覆盖指针元数据blocked（尚未执行业务）保留，不伪称产品红灯。

本补丁最终v3只改变Local静态HTML及Hub CLI说明，两者相对已验六批v2均明确列SHA差异，不再称全部64源文件仍逐字相同；其余62产品文件相同，Hub CLI除帮助值外AST相同。验证风险限定为页面交接、UTF8帮助和打包资产：Mac真实浏览器12ID/三JSON及3回归；Mac独立安装Hub与Windows/Linux源码各4只读帮助原字节、模块归属、未创建state；两包97源/wheel/安装映射、18命令以及安装后4帮助均经独立复审。没有据此豁免完整E/H/X、最低Python/身份或资源矩阵。完整PR旧报告原样脱敏归档，最终源码新上下文补充审查与每head普通CI结果通过PR持续记录，不用docs-only自引用CI制造循环；公开入口见evidence/six-fixes-followup.json中的稳定PR验收评论链接。


### 2026-11-28 全量剩余验收续办

维护者明确重新开放PR43全部剩余问题和验收，授权必要测试修订、执行与独立复审直接继续，不逐轮询问；完成更新PR但不合并、发布或升级日常实例。旧的保留决定及失败原件继续追溯，不再作为本轮停止依据；SPEC行为与验收条件不降低。继续沿AT-SMM-008当前定义，先修Windows观察与调查数据库停止后错误，再补取消/重启/读取、PDF/回收、最低Python和E/H/X，最后做需求级验收与PR新上下文复审。

共享测试设施`document_formats_platform.py`集中使用Windows CommandLineToArgvW正规化原始str，POSIX列表原样保留，worker按精确模块/任务token识别；restart、retry子进程源读守卫和handoff复用，并记录raw类型。四项真实参数/worker/源读正负控制及Mac/Windows原重启回归分别19过，独立候选复审通过，完整平台/普通CI仍单列。

历史Windows一次SQLite WAL重开I/O错误保留成因未定。Mac8/Windows16次原停止方式未重现该错误；Windows实际记录到venv启动器wait返回时真正Python仍可能存活。只修测试停止证明：先登记实际树，保留原硬停止，重开数据库前另等待全部已登记后代退出；不响应者清理后使测试失败，不能只凭启动器退出宣称已停。新增真实自然退出/不响应后代及外国进程控制，未来SQLite失败保存扩展错误码与停止证据。测试extra显式加入已有固定psutil，默认产品依赖不变，离线lock仅补该extra元数据。Mac和Windows各15项原同步/凭据/混合检索与新控制通过，独立调查/候选复审通过，不宣称历史I/O已确定根因或已修产品数据库错误。精确版本、范围和原件摘要见evidence/completion-checkpoint-20261128.json。

2026-11-28续办：来源取消SC8三项在Mac普通用户前景完成正式3过及独立passed登记；共享C1重启SC7补原半传/首次pending默认配置0，并覆盖每端12目标的partial、empty-success、旧ready加新pending配置1。逐目标冻结CID/AID/config/created_at、独立全文顺序/全表/原件及旧请求存储不变，正式4过44.71秒，新上下文执行复审passed。18次停止中的4次屏障强停与14次正常停止分别保留，不认运行中worker或原生服务恢复。

新增SC10两个有限组件用例：六项真实字面数值边界及加1拒绝，17个真实PDF过滤器/预测器/嵌套Form/压缩对象及reader守卫实例。预测器原件在guard前由原生reader核固定像素；所有真值来自源材料，纯原生文字不强迫渲染。正式分别6过1.44秒、17过1.13秒，新候选和新执行Reviewer均passed。只认各自分配项，不从这些小样关闭完整PDF安全或其他资源预算。原错误和需修订意见保留，脱敏入口evidence/completion-acceptance-20261128.json。

最低Python补充采用独立可移植驱动而保留原Mac专用测试不变：从锁文件导出含hash的documents依赖，两环境分别同步后仅安装对应准确wheel，逐文件核安装资产，实际产品均3.11、-I、非源码cwd、Hub不能import Local；普通/全局每端八份四类文档，完整文本/全表/原件与移除源后的旧引用逐份核对。Mac准备调试5过，正式最低版本与其他OS仍按各次原件/复审记录判断。三OS专用CI使用实际普通身份，Windows新建独立无Administrators组账户，不能拿filtered管理员代替；只把控制端公钥交runner，私钥在启动CI前持久化并解密自检。CI调试/正式证据需官方artifact摘要核验、解密、逐文件打开及独立意见才能认passed。本补充不改变SPEC，不以最低安装替代完整E/H/X。

首轮专用CI 46091817689两POSIX作业成功，Windows真实标准账户两业务在输出全局项目中文名时因隔离测试命令-I屏蔽PYTHONUTF8而在cp1252编码失败，尚未到文档采集；测试CLI改为与通用Probe相同的-I -X utf8。采证另查明同一公钥的Windows CRLF字节指纹误拒绝：新producer以解码公钥的规范PEM计算指纹，decoder兼容同一精确公钥已生成的LF/CRLF指纹，原GCM/AAD、官方归档和逐成员摘要验证不变。合法UTF8-BOM JSON/清理记录可读，坏JSON仍拒绝；pack前独立冻结原字节，源和恢复分别核冻结值。两份opaque采证控制误用.docx后缀改.bin，真实格式样本不改。旧原包117成员认证/摘要正确但格式检查不完整的记录原样保留，未给recovered_verified。新最低版本和证据小样CI均统一使用启动前已持久化、自检的控制端公钥；失败原件继续保留，按新版本真实重跑及完整回收再认平台通过。见evidence/completion-cross-platform-diagnostics-20261128.json；不改变产品或降低SPEC。

2026-11-28续证：6811238的最低版本CI 46093625455三OS七项均实际通过，官方原ZIP逐摘要/长度核验、解密并逐成员打开后，各平台另取得独立限定范围passed意见。Windows实际无Administrators组的临时标准账户；Ubuntu24.04普通UID；Mac普通UID。每平台两包隔离3.11，16资料/32完整文本/64表格/304源单元及32次原件下载。Mac本机同候选另有正式7过19.051秒及新执行意见；证据格式正式19过1可选旧样本skip，当前真实CI原件回收正式14过无skip并独审。该回收小样只有一个HTTP服务及其监听/线程，不是H服务验收。各原件和脱敏意见入口见evidence/completion-platform-proof-20261128.json；历史错误不改判，完整E/H/X仍未关闭。

为覆盖常规CI未安装OCR/浏览器导致的跳过，增加独立source回归入口及三OS专用CI。先安装锁定依赖、明确准备真实OCR/语言/字体和Chromium，再在普通身份执行全部document及hub_documents源码测试；Windows仍创建不含管理员组的新用户。每个pytest item单独分配原始证据命名空间；整个任务work连同pytest-tmp、准备/控制器原始stdout/stderr完整加密保存。敌意格式原件保持原字节装入tar并逐SHA核验，不按扩展名冒充有效文档；链接/junction在递归前识别，只保存目标及类型元信息，禁止跟随。采证和加密使用独立于产品依赖安装的解释器/cryptography入口，准备失败不靠重新安装产品掩盖。该方法属于C1源码回归，所有skip、失败和原始stderr按实际记录，不能替代E安装包、H受管服务或X无组件接收。候选先独立复审、小型本机/Windows真实junction控制，再进入三OS调试，正式覆盖按所得原件及独立意见单列。

2026-11-28跨平台继续：真实Windows CI把venv启动器PID与门内实际Python后代PID相等比较而失败，改为验证登记启动器树内的实际PID/ctime/完整argv/物理解释器、源路径与token；Mac补声明当前控制器实际framework executable，与已有Server设施一致。当前Mac/Windows各六项实际进程/源读控制通过。Ubuntu22.04补充正常处理32次中一次复现看守退出1，原stderr精确指向测试hook对正常退出空argv的断言；观察器仅对可核验活任务注入故障，退出/额外观察元信息消失时原结果原样返回，不修改产品监督逻辑。新40次无异常且实到6次空argv；原24.04CI与历史内核AccessDenied完整因果链不据此认定。Local/Hub各12故障目标候选分别1过38.32/220.63秒并独立passed；组合首轮附加控制失败及34MiB证据超限保留。拆创建端只为保存全部原件，不减目标或断言；最终同版正式复验仍待完成。

同轮发现清晰扫描原件的编号73428被读成/3428，CER为1/48=2.0833%。保留原debug8并以相同原件/独立绘制真值补入原OCR质量TC，与原中英双页网格同次执行；红灯实际1失败3通过，经独立原图核对为expected_failure。修补仅将固定二值化阈值180替换为实际灰度直方图的有界256级类间方差阈值，pipeline记为v3并保存实际阈值；300dpi、16MP、30秒、整任务预算、OCR次数/PSM、本地组件路径及保存的旧结果均不改变。相同冻结测试4过8.02秒，原生零OCR、混合PDF和首次失败重试13相关回归过13.03秒，独立绿灯passed已登记；只关闭该质量修复，不认完整E/H/X。新两包已重建并核OCR模块逐字等于当前源，最低安装CI及source CI触发增加产品/依赖路径，确保此类修补实际触发新版本回归。旧CI和旧包证据保留精确版本；最终CI/原件回收、完整平台业务及需求级判定另列，不以本段数值代替。


2026-11-28：补齐实际完整源码回归时，保留并逐份回收4edd旧三OS官方artifact、GCM原件及内部raw tar。Linux为345过8失败14跳过，Mac6失败、Windows15失败；不将旧结果重写。修订C1测试设施：Hub CLI已交服务执行，因此配置发布门/刷新worker按实际service PID、ctime、argv和owned tree核身份；仅并发刷新项启用request-scoped读守卫，读请求仍实际拒源文件/解析/子进程，明确的创建动作可正常处理，默认全局读守卫不变。统一Windows launcher-tree与实际exe路径比较，冻结历史CLI字节为LF，restore内部清单键用POSIX相对表示；发布等待绑定实际CID/AID及非publication_pending，网页下载绑定本次真实response而非上一条事件。C1控制器显式放入源码namespace、按pytest item隔离全部原始证据，并准备SHA绑定的任务自有uv副本，避免Windows凭据子进程丢失setup-uv PATH。后者仍须新真实Windows CI；28项Mac同版分item实跑通过216.99秒、286源码before/end相同，经同候选独审passed，不能替代三OS或完整E/H/X。

2026-11-28：实际Windows旧完整源码原件另暴露真实产品问题：两端网页更新在替换reclamation/retired.json时WinError5，新CID失败而旧发布保留。真实Windows组件复现覆盖三个GC元信息JSON，先登记测试观察器exe大小写/链接回收故障needs_revision，再以真实DOCX两次公开refresh准备非空旧集合、独立磁盘JSON和真实CID/AID取得3失败1正控通过的业务红灯并独立expected_failure。实现仅在Snapshots中为archives/owners/retired的短读与原子写统一metadata.lock，不持到解析/网络，不重入capacity.lock，链接/特殊文件仍拒绝；既有prepare-restore已排除整个reclamation目录。完全冻结同版测试真实Windows4过12.95秒，Mac last-use/pin/身份/备份等相关回归22过2Windows专属跳过46.67秒，独立绿灯passed登记。此Windows SSH组件身份为管理员，不认E/H普通客户端或网页修复已通过；实际两端网页更新、新head三OS CI和原件回收继续。两独立wheel已重建并核shared模块逐字等于修复源。

2026-11-28：最低Python311实际三OS新run46101806180在e233848源上均独立passed，1720清单原件全部重算/打开；每平台16原件、208源文字单元、32源表/152源格，前后32全文/64表/304格次/32下载。仅最低安装，POSIX未有独立最终树/端口扫描，不冒称完整E/H/X。两端watchdog-health补动态工厂绑定至94文件后，12目标各完整正式执行/独审：Local41.41秒、Hub241.79秒；第一次Hub正式请求漏timeout而默认60秒，保留insufficient_evidence，另精确正常关闭该任务孤儿服务/子进程及端口后以300秒新记录完成，不改产品预算。上述watch及最低安装适用GC修复前的精确源；最终当前源覆盖另据新CI/需求级结论。

2026-11-28：提交可复用的独立安装包CLI/HTTP/stdio/网页主路径驱动与只读/定位探针。Mac e233848 wheel的32份ready资料、路径/选择/拖入、普通/全局和正常无待办重启已候选v3独审passed；Word cell path与可选字符span按独立源部件定位桥接，32全文/72完整表正控和316拒错控制完整保留。只认ready读取子域，不据此取消完整E1生命周期/关联/同步/深表及三平台、H1–H5和X六方向。新脱敏汇总见evidence/completion-current-recovery-20261128.json，原始证据/旧失败仍私有持久保存；PR保持draft，不合并。


2026-11-28：继续补齐网页上传原缺口：两端真实浏览器在普通选择/全局拖入两轮三格式中，逐空项目、pending/processing、ready及最终切换项目核完整DOM ID集合/数量/唯一性；第二轮门内逐全部旧三份核状态/详情及独立全文、全表、原件保持。观察器以实际浏览器DOM正控及漏首/漏后/重复/外项目/空项目残留/坏行反控验证。两端候选分别4过并独立passed，正式再各4过并取得新上下文执行passed，已原生登记。原25MiB超限及Local v2有效调试均保留；完整证据不减，既有JSON无损包装改为JSON超过8MiB或全部附件超过20MiB时启动，保存gzip及原字节双摘要/长度，所有截图/trace保持原字节；每次绑定全部产品与实际递归测试/动态helper113文件，不复制无关测试设施。Hub轮询先清空后await造成部分截图瞬时空库，独审实际打开对应trace完整DOM和门内旧资料读回，不声称连续每帧展示或据此关闭E/H/X。

0320622新最低Python CI46107496120三平台各7过0跳过，官方ZIP长度/摘要/认证信封及1720解密原件均实际打开，另取独立最低安装passed。每平台16资料、32全文、64全表、304源格次、32原件下载，均保留源移出后原ref；POSIX仍不认未记录的最终树/端口扫描。脱敏报告和精确版本入口evidence/completion-web-and-minimum-20261128.json。完整源码C1、E1生命周期/关联同步/监督、H三服务、X六方向及最终需求/PR审查继续，PR保持draft不合并。


2026-11-28续证：0320622完整源码原件分开核验：Linux357过1失败15跳过（已完整回收），Mac356过2失败15跳过、Windows347过3失败23跳过（两者仅认证选定原始诊断，不冒完整成员回收）。旧网页失败来自各次DOM重绘后分次innerText读到空第三面板；观察器改为单次实际浏览器evaluate冻结connected/open/可见文本和三个JSON，只在断开或details关闭时有界重取，错值仍立即拒绝。真实同步整行替换/三错值反控保留；两端新正式各5过并取得独立执行passed。旧CI不改判；Windows该轮GC四组件与两端真实网页更新/删除在原JUnit均passed，仅按精确旧版记结果。

同轮Windows另一失败为实际备份复制PermissionError：Hub正在持有的services/hub-processing锁被公开prepare-restore误列作可恢复数据。新增真实活Hub租约并按公开清单复制，与原三分支、六资料和旧布局一起执行；有效红灯Mac1失败5过、Windows2失败4过并独立expected_failure。产品仅在运行排除集合加入services，不在测试里跳锁；冻结同版绿灯Mac6过28.75秒、Windows6过90.82秒，另18相关回归过/1Windows专属跳过，新上下文独审passed登记。各分支持久raw/results/transfers、数据库、当前保护逐字一致；Windows SSH管理员身份只证明锁组件，不认E/H普通客户端或原生服务。

发布提示的旧Windows原trace另核实：上传结果先显示成功，随后await资料列表刷新，通知在同步读取后59.443ms真正变为完成。保留原24流程/端及48状态图，最终通知使用原拒绝/成功表达式有界等待，另真浏览器控制拒绝永久processing或错误终态；候选独审通过，完整新执行另列。为避免每次诊断都必须下载数百MiB整体，源码CI新增固定名单的原始诊断小集合并独立加密上传，逐原字节/SHA保留，准备失败也列missing。完整归档、认证、上传及验收实际打开原件要求不减少，小集合不能认full recovery或业务passed。上述两项是观察/采证方法调整，不修改产品行为或SPEC。脱敏入口evidence/completion-c1-browser-and-restore-20261128.json；E/H/X及最终交付继续，不合并。


2026-11-28 X1候选方法补齐：使用三个实际OS creator与六个不同OS基础Hub receiver独立CI，传输包仅含合成原件/创建端结果/独立真值/实际平台与身份收据摘要；token、DB、签名材料和完整身份仅在私有原件。接收端在实际-I产品解释器中先核处理库不可导入、产品prefix/PATH/显式OCR变量/常规OS路径中无OCR和语言数据，再安装任务私有观察hook；不能以configured=false或禁止调用代替未安装证明。少块、缺结果与stage阶段用同一组合法未来引用逐份核text/table/info/original拒绝，正式发布后相同引用成功，并核完整唯一文档/origin全集、丢回执重试及真实重启；签名只从任务独立库只读取得用于观察，不写库或绕过HTTP接收。

共享E/X观察设施增加实际system/spawn/fork/exec、UDP/stream/DNS通道，stdlib socketpair及任务已accept的stream回复采用真实调用帧/套接字端点限定。MCP仅放行冻结完整实际argv与准确DB；实测Windows3.14.10原生CreateProcess事件命令行损坏，因此仅在即时canonical subprocess.Popen._execute_child代码对象/模块全同的调用帧中读取实际参数，原始事件原样保留，直接private API及错命令仍拒绝。Mac29过1Windows专属跳过、真实Windows管理员SSH24过6API缺席跳过，独立候选v2 passed；同OS协议组件4资料passed但明确x1_qualified=false。三creator/六receiver均待实际CI、完整原件回收和独立执行意见，不认X1或整R008已通过。只调整验证方法，不改变SPEC行为；入口evidence/completion-x-candidate-20261128.json。


2026-11-28安装内容子域续证：新增installed_extended与独立执行入口，在原32份基础上补两端各两复杂XLSX（两日期制）、243行深Word/深XLSX及混合PDF共10份。Mac普通UID在精确restore修复wheel、冻结v4探针完成42份各入口与源文件移除后旧引用/正常重启读回；独立候选v2 passed仅该子域。2983真实命令原字节181787323在结束后无损gzip，保留双SHA/长度、10原trace/130PNG及全部原始响应/下载；不因压缩删减观察。工作进程仍是产品原有-B/-m并实际isolated=0，入口才是-I，均记真实prefix/cwd/身份。新document-formats-installed-content.yml在三实际OS复跑同内容子域，不能冒全E/H/X；Windows普通账户清理改为按已保存SID先撤ACL再删账户。真实Windows小控逐根/子文件核SID已去、其他ACL保持、账户/目录实际消失，独立候选v2通过；刻意先删账户后的旧SID实验1332失败保留。实际三OS业务、完整原件回收及独立执行意见另列。冻结Mac结果早于后续网页刷新稳定性改动，不称最终全部资产同版。入口evidence/completion-installed-content-20261128.json。


2026-11-28网页稳定性补充：真实状态采证另观察到两端资料库在同项目刷新请求发出后、响应返回前先清空旧行。用真实服务响应route.fetch后仅延迟交付（字节不改）的双项目浏览器控制取得两端红灯，独立意见确认有效UI复现，未据此签成原SPEC失败或错clip唯一根因。两HTML改为同项目await期间保留旧行，切项目立即清空；最新响应校验后同步重绘，陈旧响应继续拒绝。同冻结测试两端2过，另实际验证切B待答旧A不出现、先回B后回A仍为B，独立绿灯passed，4原PNG/原trace已打开。该小型健壮性修复不改变业务授权/引用或SPEC边界，Hub只读与无项目分支仅静态核对。完整发布24流程/48图每端继续单独原生执行和新上下文复审；候选passed不代替正式结果。入口evidence/completion-library-refresh-20261128.json。


2026-11-28发布状态采证补齐：原两端各24流程/48业务画面及各48全文/72全表/48原件不减。实际Locator截图成功仍可能是已替换节点的错clip，故观察设施v5显式绑定同一ElementHandle的before/screenshot/after；仅实际断开可重取，成功还须同Handle连接和绝对文档几何稳定，已生成的拒收PNG原字节另存，不改图或抹去。真实静态离屏像素、首截图后实际DOM替换红→蓝、独立等待中替换及连接但隐藏时原错传播均有正反控制。候选两端逐图/逐原件passed后，同源正式Local4过49.51秒、Hub4过53.84秒，新上下文执行Reviewer分别核815/801附件、58/52PNG及115冻结源，三publication分配passed均已原生登记。原错图、detached、v4 Local正式失败及Hub旧私有passed但因提前改公共源导致native登记blocked均保留；v5在全部登记前不再动所绑源。只关闭该子域，不认整个SC1或E/H/X；精确源/意见/限定证据入口evidence/completion-publication-state-20261128.json。


2026-11-28 Windows E/X准备修订：df7真实标准账户SID/session2已启动，安装Local资产核验exit0后控制器读取原wheel遇PermissionError，两条都尚未开始文档业务。原失败未留ACL，不推断protected DACL/deny ACE或uv机制。新入口复用minimum的wheel-only ACL处理，限定本任务Work内实际.whl且拒link/reparse祖先；Local可缺、Hub必有，以兼容基础receiver。即时记录通用Work grant之后、wheel修订前后ACL；E/X实际业务控制器在Probe之前另记录同SID/session/实际ACL与整wheel字节SHA，继续保留原安装校验。Mac实际双包/Hub-only正控及错误预备SHA拒绝；HomeWin私有session0子进程微控未取得completion，保留失败，不据此认ACL可读或猜启动原因，也不豁免正式session>0。独立静态和Mac控制意见认为ready_for_actual_CI，后续以真实CI普通token继续取证；私有NoNewWindow探针不带入正式入口。仅改变测试材料准备/诊断，不改产品权限规则、SPEC或E/H/X验收义务。入口evidence/completion-windows-wheel-preparation-20261128.json。

2026-11-28 Windows新一轮原件诊断：4d真实标准账户通过原wheel读取且E完成16份路径资料；首个浏览器失败定位控制器转账号后未继承PLAYWRIGHT_BROWSERS_PATH，非产品异常。测试准备将任务绝对browser cache写入配置/read_paths，实际控制器在Playwright driver启动前恢复；准备时目录尚未下载允许不存在，执行时须存在。显式browser优先，不受另一个失效cache设置阻断。两方向Windows X原日志显示发布请求在boundary读body时ClientDisconnect，尚未发布而非已保存丢回执；修订为真实HTTPS读取200响应头、关闭并丢弃应用层回执正文（不read/JSON解码，底层可能预读），再独立确认四份已发布后幂等重试，保留未来引用、完整集合及真实重启。两次旧失败及原件保留；Mac同OS组件通过只证明协议探针，不认X方向通过；最终按真实CI原件和独立意见判定。不改变SPEC或产品行为。

2026-11-28 生命周期实际补测发现并修复首次失败后重试的来源标识遗漏：真实安装包中本机重试发布ready，但captured_by_source_id仍NULL，获准同步后processed/begin两次400，其他五份可接收；独立从实际HTTP CAS和wheel/源快照确认。创建端_publish_reprocess在发布同一事务内选当前capture连续有效且revision匹配的来源，仍合法旧collector优先，否则确定性选择；不放宽Hub边界，无源回滚。旧实验档案通过当前retry_target明确reprocess恢复，同原件/profile/结果时不改已发布V/P或引用，不增加隐式同步迁移。保留真实初次失败红灯、缺失/退休来源2红1绿、修复6绿、确定排序补强4绿和受影响10回归；这些执行有重叠，不合称独立总数。新wheel安装后完整生命周期/同步、三平台和服务继续另验；入口evidence/completion-retry-collector-20261128.json。

2026-11-28 原生Windows服务能力先行验证：新增实际SCM/LocalService的最小Word上传探针，使用精确安装包、原服务启动及工作进程，无解析器/PYTHONPATH/服务环境替身。项目由固定白名单管理员CLI创建，真实非管理员交互会话客户端经认证HTTPS上传并读取；先验证服务工作进程可导入安装模块，再展开H1–H5。复用007SCM设施的可选factory/runner/wrapper，默认启动方式保持，008仅向受限Work复制同摘要wheel。公共清理观察变严：每次原生命令保存实际返回码及原stdout/stderr，删除前后实际查询本任务SCM注册项和防火墙规则，查询错误、超时或残留必须失败，不能以删除命令exit0代替不存在证据。候选独立v2仅判静态ready_for_actual_windows_ci；不据此认Windows业务、OCR或完整服务验收通过。方法调整不改变SPEC及产品权限，后续保留实际失败和完整私有加密原件。

2026-11-28 原生SCM最小Word实际红灯：CI46133002388的标准非管理员session2通过HTTPS提交，LocalService19/session0父服务正常，真实任务因base Python找不到smm_hub失败且无发布。官方artifact15258334469完整188成员认证回收并独立确认P1，不以Mac组件代替Windows证据。修复监督器仅no_site服务上下文：同一base解释器直接进入原Job，用-I-S及显式当前受保护安装根加载包/依赖后runpy；不使用venv launcher、不继承cwd/PYTHONPATH/base site，不改变stdin门、资源预算或清理。普通前景仍原-B-m。实际Mac无site/污染cwd与PYTHONPATH模块入口及相关观察3过1Windows跳过，仅局部；同一冻结SCM Word重验及完整H1–H5继续，不能据静态候选就绪关闭红灯。

2026-11-28 服务导入红灯闭环：10d真实SCM Word复验46133972702完整191成员认证回收并取得独立执行passed，实际服务Job worker完成发布，标准账户检索/读回正确，原失败保留。仅关闭该导入缺陷，不认完整H；防火墙前后0只证明无残留，未冒称删除了存在规则。

继续新增统一安装态生命周期与原生服务驱动，普通E沿用同一业务/断言，由真实三OS身份分别执行；POSIX H使用实际system launchd/user-systemd而非前景等价。新Web创建项目四资料用独立命名，不复写已有fixture原件；缺语言期间读原生三格式和已接收扫描件，真实OCR进程与native stop发出相配，停后启前须未发布才认中断，pending同AID或failed按公共retry_target同CID新AID恢复分别记录。测试设施调整：HTTP解析前持久保存原status/bytes；详情截图绑定同一handle展开及JSON/几何前后，拒收图原字节保留；任务门由.pth显式绑定参数以适配服务无登录环境；默认关闭检查历代正文/身份/结构文件名，授权前先全SHA验证接收缓存，合法received全offset复用不强制重发，冷raw/result仍实际观测且逐origin公开完整读回不减。E7实际SQLite I/O根因未定；E8重绘折叠、E9文件名桥接、E10过严缓存重发控制分别独审为设施问题，均保留失败，不改判整E通过。完整E、H三服务、当前CI原件及最终PR Review/需求判定继续；入口evidence/completion-lifecycle-native-candidates-20261128.json。

2026-11-28 生命周期设施续修：项目归属拒绝测试通过真实sources的source_id→revision映射取比较值，不要求files提供未约定字段；完整读回增加独立Unicode/LF窗口公式，实际网页选择合法limit=50，并核可见全文和逐格坐标/跨度/文本全集。可选Playwright导入移到实际浏览器测试函数内，普通CI无acceptance依赖时仍可收集并明确skip，不能用该skip代替E/H。真实Chrome正文/表格观察正反控制另运行。E12已进入真实重启后的读回，但本机SQLite I/O/Tracing.stop ENOSPC造成未完成，原失败、不可正常打开的trace和实际PNG均保留，不改判通过；已结束环境及浏览器证据完整SHA校验后无损归档到任务私有测试机，后续以提交冻结的真实三OS CI重验，避免本机空间继续干扰。方法增强不修改SPEC义务。

Windows服务验收分层补齐：先独立运行四格式真实标准浏览器能力组件（不称完整H），复用原SCM安装、保护ACL和固定维护RPC，依次核项目创建、四格式全文/全表及可见DOM和原件SHA。管理员只配置冻结OCR路径/权限和观察，不承担实际解析；采样真实OCR、worker、SCM进程token的SID/session/内核创建时间，与前后PID创建戳、argv、父链及原子Job监督记录绑定。身份观察器以真实Windows self/own-child、whoami SID及错SID/session/AID/parent/creation控制；网页观察以真实Chrome缺cell、错坐标/跨度/文本反例控制。组件之后仍按专用H驱动补H2接收零处理、H3持久/活动OCR停启、H4缺语言与真实worker异常及H5实际清理，不减少已确认H1–H5。只调整测试实施方法，不改变产品权限与SPEC。

完整Windows H使用专用SCM驱动继续：普通Local仅复制自己的测试观察环境，不能复制或写Hub程序/档案；Hub观察器由管理员预置在本任务受保护安装根，分别接受已实测维护身份和LocalService，内容入口及worker/OCR启动仅允许LocalService。维护RPC固定当前任务路径和动作，保留每次真实CLI返回码及stdout/stderr供拒绝理由核对；当前活动任务的AID、PID/创建时间、模块/参数、服务祖先和原子Job同时核对后才故障注入。H1四份网页及一份CLI路径、H2扫描投影/零处理/真实OS拒读/越端管理、H4首次与替换缺语言保存重试和实际worker异常后五秒回收/下一合法任务，H3三类真实OCR在途停启及原文引用持久读回，均独立保留实际结果。原生清理仍复用受限SCM删除前后注册/规则查询和进程端口验证，不触碰日常服务；长客户端的测试设施截止时间单独增加，不改产品预算。候选先编译与独立复核，再进入真实CI调试/正式执行；此前Word及四格式组件不代替完整H。
Hub CLI原件由管理员实际输出到管理员自有、标准账户只读的任务目录，再以实际SHA/长度核对的IPC收据交标准账户自行保存，避免标准账户可改目录决定管理员输出位置。真实OCR允许任务的自动续办单独绑定当前授权AID，在resume-captured窗口启动并等终态；不把普通查询/服务控制窗口全局开放解析。无待办正常重启从启动前开始收集全局事件，仅将实际维护身份、当前state-dir、冻结SCM映像及本任务sc/netsh/ACL完整命令相符的管理启动排除；所有业务子进程/解析/OCR/源文件读取仍必须为0。
Windows E新失败46139824520已独审：真实负控子解释器拒绝连接，但计数窗混入已有Local进程的合法Hub流量。自检现在按本窗唯一实际owner/argv/身份/PID归属，继续要求隔离/UTF8/实际SID/session/is_admin、准确解释器prefix及精确拒错类型；他进程任何源文件/处理/child或被拒网络仍失败，业务assert_read_only继续全局不筛PID。原失败与396原始事件不改判，身份归属回放只为测试修订依据，新冻结CI另执行。
POSIX新H中断失败的实际原件另核：Linux读日志时遇尚未追加完的JSON尾行，最终日志均完整；macOS真实新launchd进程的合法process入口被service-control观察阶段拒绝，未启动新worker，不能据此判产品不能恢复。统一观察修订为仅消费LF已提交记录、跨文件保持已消费前缀稳定，停止全部写入进程后必须严格核无残尾，完整坏JSON/日志截短仍立即失败。真实split UTF-8/JSON写入和较早时间戳迟到记录正反控另验，绝不丢完整事件。续办窗口在三平台复用当前AID匹配：服务父入口核frame的capture.attempt_id，worker解析入口核实际task-token；启动到终态不得出现观察器拒绝，不得把设施造成的failed转为成功retry。正常无待办重启包含启动前全局观察，只排除核实维护身份/当前state及本任务完整原生命令，业务子进程/解析/OCR/源文件打开仍为0。此为修正测试干扰，不改变产品或SPEC。
C1失败详情用例新增采证修订：旧Windows6e1官方triage仅足以确认分次inner_text→JSON解析失败，旧DOM未在该小集合中，不能独立推断具体重绘。沿用已审同ElementHandle前/截图/后原语，保留两端各普通/全局两个项目、OCR/加密两类独立原件及全部错误/CID/AID/retry_target和源字节/mtime断言；不改产品。Mac真实Chrome新调试3过、8图与两trace已独立核验，可进入三OS source CI，但不称新Windows或整C1通过。长错误在真实可滚动详情中，单截图只体现当时视窗，完整字段与trace仍保留。
原生SCM四格式4370实际组件46140116105已完整回收369成员并独立限定passed，仅关闭Web四格式能力；不认完整H/E/X。完整H25d首轮46141857743另有真实H1红灯：管理员合法CLI采集的2601字节Word原件保存正确，实际LocalService worker读该raw报PermissionError，V/P0且未发布。独审排除字段桥接、异步pending及观察器故障门；第一轮没有raw icacls，具体DACL根因不猜。下一轮测试只增加管理员只读原raw/目录icacls及SDDL、owner和字节SHA收据，不在验收中修权限，保留实际产品失败供定点修复。脱敏入口evidence/completion-native-formats-and-cli-permission-20261128.json。
后续补证还将首次实际OCR UID/创建时间、父worker/AID和服务创建事件即时保存，不等全部三动作完成；取得完整采样并落盘后才将其当作held目标。异常中止时由probe保留拥有的stop线程，外层清理先有界等其结束，仍未结束只报告deferred/error，不并发发送第二disable。该边界已独立静态复核就绪，新的真实业务仍待执行；验收不会修文件ACL或代替产品权限修复。

2026-11-28 Windows跨创建者快照权限修复：f50真实SCM第二轮已完整回收689原件，实际raw目录owner为LocalService但DACL仅OWNER RIGHTS/SYSTEM/Administrators；四网页raw由LS创建可读，管理员CLI的2601字节raw由管理员拥有，实际LS worker读同SHA原件PermissionError。独立复审支持真实H1权限缺陷，快照根本身仍有继承LS权限，不把它误写为根也无LS。
实现限定受管Windows Hub新008快照目录：Hub显式配置db目录工厂，Local、无服务profile前景Hub、POSIX及007 `.documents` 均保持原策略。setup/enable明确管理员动作以固定root handle仅设置OWNER为Administrators；不设置DACL或递归改子项。内容目录先核真实Admin/LS actor与根owner/DACL，用NtCreateFile的RootDirectory逐单组件创建/打开，新建时原子附固定BA/SYSTEM full、LS modify的继承DACL；existing仅核不维修，reparse拒绝，既有未发布008坏目录明确报错。管理员家目录等外部祖先不增加list/read-security要求；不通过扩大祖先ACL帮助产品通过。shared snapshot桶、processing AID和transfer ID使用同一工厂；旧文本管理路径、旧文件ACL/owner/内容不改，不新增全树迁移。官方API依据为NtCreateFile的相对目录与仅创建时应用SecurityDescriptor、SetSecurityInfo的OWNER单独标志；不用filesystem禁用的SetKernelObjectSecurity。
Home真实Windows管理员SSH只做组件：v2 rename pin失败保留；v3补实质目录read access后2过；v4为机器默认owner假定错误，未通过；最终v5显式构造个人SID owner再做负控，2过9.04秒。新目录并发/继承、existing700拒绝、旧child及外部hardlink的完整owner/DACL/字节不变、root仅owner改变而DACL不变、rename/junction/越界/宽根拒绝均实际检查。此不是LS处理或普通交互客户端证据；新SCM完整驱动另把Hub放在LS仅X/RA的任务祖先下，真实LS逐项验证祖先LIST/READ_CONTROL被拒且state可读，再按H1–H5完整业务复验。两wheel构建且新模块与shared文件逐字匹配，不据此宣告H通过。
POSIX f50中断恢复另实际取得原CID显式重试成功、旧引用原文/全表/原件一致及服务清理；首失败只有新增文档后旧命中的动态bm25_score改变。测试仅将hit.bm25_score从发布稳定值比较中归一，仍要求有限数值，保留其余完整hit、origin/V/P/资格/正文/表格/原件与旧ref逐项一致；新增真实前后分数及错身份/版本/资格/正文/单元格/字节与非有限分数拒错控制。历史run仍失败，remove/replace及最终全入口重放需新实跑，不以局部恢复冒完整H。

2026-11-28 Windows E观察修订：f50真实标准账户交互CI已完整回收2069原件并独审，进入故障注入前，监督worker为venv redirector 788，实际门内解释器5668为其直接子进程；active.children精确登记两者且原子Job的worker FILETIME对应788。测试把二者PID强制相等而提前失败，并非已证明产品监督失败；kill/五秒终态/后续合法任务与末端重启尚未执行。修订仅Windows分支，以实际PID/psutil创建时间、两份内核Job ticks、源AID/完整模块与argv、declared venv/base exe、SID/session、实际controller及其属于本轮仍活server launcher树、登记children全集绑定实际解释器与监督root。直接同PID路径仍严核，非Windows保留原同PID要求。原预算、实际kill、五秒全树回收、旧引用和下一合法文档均保留；arming后的任何采样/断言失败也进入finally按receipt AID释放并解除armed，未拿到receipt只中止该任务门，不让测试自留60秒阻塞。纯元数据错parent/controller/PID复用/ctime/role/module/Job/ticks/路径控制只能证明观察器，真实Windows仍另跑。
SCM最小祖先控制补闭环：.pth中的AssertionError可能被Python打印后继续，不靠启动没崩推定权限控制正确。观察器先保存每个真实LS启动的三检查结果，交付前逐main/worker实际identity与同PID下一次启动边界要求唯一完整收据、实际六身份字段及精确desired-access/denial/WinError；少/重复/错权限/错身份/PID复用及错服务/state都拒绝。此仅测试/采证增强；旧b443无消费的调试不补判为新版控制passed。

后续b443真实SCM在最小祖先条件下四份网页原件start/part成功、commit均400，错误仅提供祖先WinError5。原始传输state均committed且四份raw SHA/长度正确，最终无source/job/capture/worker，不能将此定为NtCreateFile失败或仅凭filename定到legacy `_root`。Home另运行真实LocalService/session0、独立ProgramData副本runtime和一次性SCM元数据诊断：祖先stat/lstat/resolve/is_symlink与相同legacy `_root`方法均成功，list真实拒绝；当前native factory及实际LS写raw均成功。此只证明该环境组件，不代CI或H。测试新增窄trace，仅记录真实LS中filename精确等任务祖先的PermissionError发生模块/函数/行号，原错误/业务返回不改；新冻结CI据原栈定位，不通过扩大祖先授权消除错误。

2026-11-28 发布等待测试修订：b443真实macOS system launchd原件确认 HubNEXTLEGAL 的处理状态先ready，但publication_pending=true、V/P0且published_snapshot为空；测试此时立即检索得到空结果，最终数据库及同SHA原件/正文/全表已正常发布。此轮仍失败，不反推产品搜索失败。共享上传等待改为成功状态必须当前CID/SHA/V/P/状态的发布快照一致、result SHA非空、original_available且pending=false；failed仍立即返回，原截止时间/5秒故障要求不增加。错CID/SHA/版本/状态/未发布及超时正反控制7过1Windows专属skip，独立候选复核就绪；新真实两平台原生服务重验另执行，旧Linux b443成功原件独立回收中，不以候选控制代H通过。

2026-11-28 最小权限链接检查修复：3e42真实SCM窄trace独立证实四份上传commit的WinError5由pathlib.lstat→documents._link→ManagedDocuments._root产生，raw完整落盘但未登记处理任务。Windows链接检查改GetFileAttributesW读取条目自身reparse属性，避免完整lstat附加元数据访问；普通缺失/拒绝等错误保留分类和filename。官方API在UNC共享根的ERROR_BAD_NETPATH53仅对严格普通/扩展UNC共享anchor回退原lstat；不回退descendant、设备命名空间、ADS/非法组件或其他错误，回退错误继续抛。不修改祖先ACL、不忽略reparse、不声称只由SYNCH权限造成。POSIX逻辑保持。
Home真实LocalService v3证明四种READ_ATTRIBUTES/零access sync/overlap CreateFile均Win5，直接属性查询成功；同最终产品helper的v5实际LS SID19/session0读取祖先及state成功，missing为真实FileNotFoundError2，祖先list仍拒绝，组件服务删除query1060。最终递归66源码的管理员组件v10为15过8.31秒（JUnit8.256），含真实junction/normal/missing、旧权限/外部hardlink不变以及UNC设备/后代/错误分类控制。v8漏importers收集失败、v9规范UNC尾斜线断言失败保留，v10只修测试Path规范化；UNC错误模拟不冒称真实SMB。Mac共享控制17过2Windows专属skip，只算控制。独立候选及组件复审和原SHA见新证据入口；新冻结完整SCM/H仍须实际执行后判定。

2026-11-28 完整SCM e6实跑补证：46154279881官方artifact15266709105（12424202字节、digest19447bd7…3362）998成员全部canonical解密/SHA回收。真实最小祖先下H1四网页格式及管理员CLI已成功发布，H2直接索引/OS源拒读及H4两次真实语言缺失后缓存重试均执行到；整体仍失败。首次失败是fault测试在upload返回pending后立即把全局观察阶段切archive-only，真实LS控制端13ms后启动当前worker被测试audithook禁止，supervision gate_open=false/worker=null/0.00377秒，随后等不存在的gate30秒超时，未执行实际kill，不能当产品监督失效。独立复核确认该阶段干扰；测试新增只读hold-fault RPC先绑定真实gate/AID/PID创建时间/argv/SID、当前服务祖先、active worker/原子Job和原预算后才切archive-only并读旧资料，再在kill前重新核实。finally覆盖arming本身/上传/采样/读取/故障；无receipt仅解除本任务gate，有receipt精确release当前AID。产品、实际kill及五秒收尾断言保持，新冻结完整SCM另实跑，不借释放门或后续重试当故障通过。

2026-11-28 接收结构校验补测：覆盖审计指出旧007正文stage测试与X合法新格式sync不能代替processed raw/results坏包矩阵。SC7自然设计新增TC-008-processed-bundle-validation，v5两处来源/清单原子性措辞经独审后修为v6：同来源清单内两个不同document_id，非法条件是清单仍声明另一未完整stage成员，而非把合法省略成员当非法；不要求Hub重解析原件或指定table_id算法。当前先完成17结构/绑定双目标子域，完整>1MiB分块、成套前资格、清单/晚到矩阵仍待继续，不因TC同名认整个SC7通过。
最终结构测试同SHA红v3为13过4失败11.98秒，两个目标均实际触发table location/cells缺字段及cell对象/location缺失的KeyError/AttributeError，TestClient重抛，未冒称捕获TCP500。全部旧公开V1全文/全表/raw/FTS保留，observer启用后合法双V2 stage正控成功。仅在共享document_results.validate中明确table location/cells和cell对象/location结构校验，以既有ValueError形成明确4xx，不在API blanket catch异常。冻结同字节绿17过0skip12.14秒，12项真实Word/Excel更新/nativePDF与观察器回归0skip2.69秒；独立执行复审确认34坏commit皆400、34合法V2stage、旧整套重复204次保持。仅关闭四形状缺陷；无原路径open直接探针、首次/替换完整包矩阵和整个R008尚未通过。

2026-11-28 POSIX原生停止观察修订：371真实macOS system launchd的失败PID5389是当前文档worker，OCR为5391。旧检查在disable成功后立即以kill(pid,0)断言PID不存在，未取失败瞬间status/创建身份，最终supervision/cleanup显示父控制器退出后终止；不能据此追认当时为僵尸，也不能认定产品泄漏。新观察器从实际disable之前并发采样已登记PID/ctime/argv/exe整树，记录每次查询开始/结束；live下界取开始、确定exit上界取结束，AccessDenied与未确认创建身份的zombie继续unknown/waiting。确定同身份退出后保留immutable证据，不再误认复用PID。父控制器退出后的子树回收上界核5秒，launchctl/systemctl本身运行时长单记，不新增整个bootout必须五秒的更严契约。实际端口独立核关闭。
stop命令在独立线程执行，拥有者在启动前登记给probe；成功前join并再次核异常，finally保留全采样/异常/是否返回。外层native stop与命令线程两层均由cleanup按字段动态读取并有界等待，迟登记或尚活均禁止第二次disable，不丢失所有权。独立候选复审指出并收闭初版线程遗留、采样起点低估、异常完成竞态及一次性读取所有权竞态；v4仅SlowMetadata控制自身受全局psutil替身影响而失败，v5保留原失败并取8过0skip1.14秒。含真实self live、双base Python退出、真实POSIX僵尸、错ctime、未知拒绝、命令失败/阻塞、查询延迟和迟登记拒重入控制。此为测试观察方法修订，不改产品或资源预算；新冻结真实H须另跑后判定。


2026-11-28 SCM停机取消修复：cd822真实SCM官方1066原件独立核实，H4实际worker kill在0.333491秒完成且下一Word可用；H3 retain首次停止仍因真实OCR自身30秒超时而超过CLI原25秒等待。产品修复不增加任何超时：每次受管Hub.server创建私有停止Event，SCM handler先通知后请求Uvicorn退出；原监督器在spawn前、活动循环及完成后观察，按原Job/tree路径结束实际子树，保存合法CID原件和错误供明确新AID重试。未启动的持久队列不消耗；已failed尝试的遗留操作票只退休，不隐式沿用AID重处理。处理服务保持独立lifespan stop，取消消费后仍持有原租约直到真实应用结束，避免管理员CLI误判为无服务而前景接管。publish入口已观察到停止则拒绝；已越过入口检查的短原子发布可以整套完成，不承诺无锁信号回滚纳秒级已进入提交。Local/无服务Event及POSIX原行为保持，接收端仍直接索引。
最终冻结同版33项组件/交接/队列/接收回归0skip通过30.52秒，含真实worker取消5秒回收、两份未启动job新Archive/lifespan消费、failed票不重跑、真实结果ready后managed替换发布前停止以及旧全文/三表/raw/ref保留和删源显式同CID新AID重试；完整前后源码绑定和私有原字节保留。新增late-publish用例先前误套路径refresh旧资格、误从files取source_revision的两次测试失败保留，修为公开managed replacement和library取当前revision，不改产品资格规则。两wheel构建成功；独立候选意见就绪，最终冻结执行与完整实际SCM仍分开复审。新冻结真实H须原样重验，不拿组件替代实际LocalService/OCR停启、remove/replace、普通客户端和最终清理。脱敏入口evidence/completion-service-shutdown-20261128.json。


2026-11-28 Windows源码C1身份分工修订：b443官方compact triage独审证实普通账户嵌套原42项仅受管Hub凭据维护节点失败，41项passed；setup/protect_state的既有管理员root owner前提不可通过放宽产品ACL或skip消除。明确Windows源码C1在同HEAD/解释器/依赖/全部源码绑定下，由实际Admin运行原managed凭据/重启/混合检索节点且不改断言；实际普通账号保留其余41项及compatibility自身业务断言。只有明确冻结的C1配置与原receipt SHA启用分工，默认pytest保持原42项命令，其他OS、普通安装E和SCM H身份不变。
Admin端实际collection固定原全集，完整原件SHA/bytes/link metadata与三phase收据绑定；普通端再收集原全集，要求41+1精确无缺/多/交集，实际collected列表不许重复、报告逐事件保存且任何重复phase/失败或skip均拒绝。管理员原件在普通Work可写范围外，仅原receipt授RX；普通子进程与账户清理后由CI复制原件，final gate再核冻结target、唯一真实Stdledger与copy receipt同SHA、HEAD/source bindings及原件全集/全phase，不准另一份自洽receipt替代。全部私有原字节随源码加密归档，缺证或copy校验失败仍使整job失败。
测试自己的合成Git项目放系统临时目录以保持原nested pytest默认语义；退出后逐文件/链接metadata完整tar、逐成员摘要核对再清理，只读到链接自身，不跟随pytest-current symlink/junction。初版放repo内导致duplicate-name实际解析成SMM的失败保留，未改原断言。最终macOS冻结5文件19个拒错/链接原件控制0skip通过；原42项实际分41+1全126phase通过11.73秒，三临时原件tar均完整验证，独立意见允许进入Windows真实CI。此只证明组织和采证，不冒Windows身份/ACL或整C1已通过；真实新源码三平台另实跑。脱敏入口evidence/completion-c1-maintenance-role-20261128.json。


2026-11-28 SCM d17现场续证：46160451783官方15268744586完整1003成员认证回收；独审994非敏感成员逐SHA，9敏感仅由canonical验证不另读取。首次失败为Admin观察器读取正在由监督器原子更新的active.json时PermissionError errno13，现场未保留winerror/第二次读，不能猜Win5/32或确定持久ACL/瞬态内核根因；没有实际kill收据，H3尚未开始。finally放行后真实Word0.5308842秒完成、DBready V/P1且cleanup；最终服务stop2.643407秒发生在任务完成后，不能冒挂起OCR retain已绿。
仅修测试采样：沿用原fault gate绝对30秒deadline，只对该观察文件打开时Permission/FileNotFound有界重取，每次留完整error属性/时间并核同PID创建身份；成功读后再核身份，原AID/token/worker/Job/gate/祖先/预算检查全保留。持续拒绝仍抛原错误，完整坏JSON不重试，读或采证完成晚于原deadline拒绝，不重跑文档、不修改ACL/产品超时。7个正反控制与五文件前后绑定0skip通过，含read后/证据落盘后越界、身份/坏JSON/持续拒绝，独立候选passed允许冻结实跑；不以观察器原read收据代RPC held或实际kill/H通过。真实SCM另执行。入口evidence/completion-scm-live-observation-20261128.json。


2026-11-29 processed全摘要错误修复：按已独审SC7 v6与补充v2自然设计，用首次/替换两模式、两个独立冷目标及同源持续gamma非目标验证raw/result均>1MiB。实际完整错误body每块header均为其真实SHA，commit明确400全摘要错误；随后同绑定新submission传真正字节仍末块400。独立读332源码原字节、真实Hub缓存、wrongbody和HTTP证明全局incoming以声明SHA命名却保留错误body，八目标均受阻，是实际产品缺陷。
仅在BlobTransfers._read_blob既有capacity.lock内，对非canonical incoming且已经读到声明完整长度、全SHA确错的暂存先清理再抛既有校验错误；不足长度的合法续传前缀保留，canonical快照从不按incoming删除，不改传输绑定/限额/TTL或发布状态。最终同字节测试/helper红v4为4失败6过32.78秒，绿v2为10过0skip56.83秒，332文件前后相等且红绿只差该7行产品修复。八个错误完整SHA目标合法fresh恢复；八个partial目标只发尾块续传；16个相同有效future引用在真实完整manifest之前的192次text/table/info/raw读均拒绝、发布后1296个<=16000字符窗口拼回独立XML真值，16全表/原件信息及实际下载逐字一致；替换旧ref四视图拒绝32次，gamma旧引用的完整内容/版本/原件保持。两canonical故障注入控制仅用测试自有存储，明确错误不会删canonical诊断字节，测试自行恢复所注入故障后核旧ref，不冒产品自动修复磁盘坏数据。
原green-v1在传输/发布及future读回已通过后，误要求同源新manifest的received_at不变而4失败；逐原件差分仅hit BM25和hit/text/table的received_at。按现有publish语义，仅在final gamma处严核新时间为带时区ISO、非倒退且各视图一致后归旧值，再用既有有限BM25归一比较其余全字段；发布前old_bundles仍严核。失败原件不改判。
相关26项结构/队列/真实TTL预约与当前内容保留/旧sync回归0skip过74.39秒，源码绑定同最终绿轮；两wheel构建并核shared transfer模块等源。独立组件绿意见passed，非完整SC7或R008passed。完整十节点开发采证合集不塞单次25MiB正式登记；按自然边界分首次/替换的错误完整SHA、首次/替换的prefix续传（每TC保留两body kind与两目标）、canonical组件，每正式TC独立目录和实际预算，父义务须全部适用子域完成后才认领。其他坏块/同提交及V-P/完整清单CAS/晚动作仍继续，不以此子域代整个恶意包矩阵。入口evidence/completion-full-sha-recovery-20261129.json。


2026-11-29 原生服务实测闭环：035 Windows完整H官方2143成员、309 macOS完整H官方4875成员、b443 Linux完整H官方4858成员均已canonical认证回收并各自独立限定通过。Windows挂起OCR不放行即停机整树4.6692656秒，same CID显式new AID；真实worker kill收尾0.1401524秒；macOS实际system launchd未完成same CID/AID续行，父退出至整子树清理保守上界0.136202秒，命令耗时另记。三平台全入口全文/表格/原件与旧引用/清理见各自完整原件；不把旧版H追认为当前979或完整R008通过。当前Windows passing观察器没有发生重试，不反推旧PermissionError内核根因。脱敏入口evidence/completion-native-services-20261129.json。


2026-11-29 processed协议补证：首次/替换两模式各双目标+持续gamma，8项坏块、12项完整manifest/CAS、8项begin nonce/同V-P真实内容绑定分别0skip通过并独立限定复审。全部保留接收端零处理/实际源open拒错正负控、发布前samefuture四视图拒绝与发布后完整16k全文/全表/原件信息及逐字原件、旧引用/版本/身份保护。manifest补入独立hub_processed_stages完整SQL相等断言，finish默认保持原publish行为，仅已实际发布场景明确publish=False；容量用例额外列出预期自有failed候选时先核列表全ID唯一，再精确对照并过滤唯一已知row，其他未知行不豁免。三个早期子域依各自冻结绑定，不冒当前产品或SC7全部passed，stage原帧保存与晚动作/TTL/持久中断/资源仍分别执行。入口evidence/completion-processed-protocols-20261129.json。


2026-11-29 失败processed暂存容量修复：真实256MiB物理+未到达预约下，first/replacement各physical7785989+预约260649467，外层同V/P拒绝包的beta独占结果1261470字节无合法用途却受内部committed保护，老化25h后新1B仍400；独审确认为P1资源缺陷。冻结red-v2两失败5.09秒，green-v1同test/helper且仅两产品差异，两通过0skip17.44秒。完成body验证后外层stage事务ValueError，仅在退出Hub/SQLite锁后持capacity锁原子写nonce失效marker，不直接删共享blob；后续正常准入由既有GC按stage/pub/currentCID/AID/live/foreign/pin保护判断。合法managed失败候选不全局套TTL。绿实际走允许的eager回收，物理降6524519、可多预约1261470后仍严守256MiB；旧发布全文/全表/实际原件、合法stage、failed CID receipt、live alias及samefuture最终完整发布实际保持；旧info本子项未单独请求。拒绝nonce三路重放拒绝。343源码前后冻结红绿两产品变化，限定绿独审通过，两wheel等源构建；40项协议/TTL同版回归0skip256.23秒，独审另闭环。硬崩溃发生在inner committed至stage/marker之间的持久窗口仍独立调查，不用正常异常绿灯掩盖。入口evidence/completion-rejected-processed-capacity-20261129.json。


2026-11-29 常规Windows CI采证修复：035 run46161772059只有test_managed_hub_atomic_role_directories_and_existing_acl_safety失败，原Get-Acl模块autoload在读权限前失败，具体PSModulePath根因未确定，667passed/110skip不冒全通过。只将测试descriptor替换为独立GetNamedSecurityInfoW读取owner/group/DACL+SDDL并finally释放两处分配，保存15份真实描述符；原权限/hardlink/rename/junction/UNC断言全部保留，产品ACL不改。Home VM76真实Admin冻结66文件原件21成员，15passed0skip3.05秒、before/after相等并独审通过；明确此为elevated SSH组件，不替标准账户E、LS H或全C1/最终平台CI。随后processed两产品变化不倒装进该冻结组件版本。入口evidence/completion-windows-acl-observation-20261129.json。

2026-11-29 上述40项协议/TTL冻结回归已完成独立执行复审，逐件读取19095附件及343源码绑定，结果限定passed；不含未选的17结构变体、并发、断电、跨OS或新wheel实装。本轮服务原件解码缓存已在复审句柄关闭、私有官方密文重新核SHA/size/UID/mode后退休两份可重建大ZIP，原件密文、canonical恢复入口、manifest、bounded view和意见均保留，私钥不读出或传远端；这不删除权威证据。


2026-11-29 result晚到第一组补证：Local/Hub×新CID/同CID新AID四格，每格普通/全局×ready/partial×首次未发布/有旧发布×双目标，共64target+8control。真实结果门后建立公共上传或CLI重处理heir；旧caller释放后核新latest/ticket/payload不被清除，再完整发布读回。独立origin/V-P/raw-text-resultSHA、所有source Word锚点/单元格位置与partial原生页几何、全表/原件info及实际字节和旧ref拒绝均核。初v1长PDF锚点越页准备失败保留，旧弱元数据候选needs_revision保留；v2独立预期与位置强化，冻结345源码4passed0skip126.71秒、独立候选及另执行审通过。明确112门为服务caller、16为真实Local CLI，不冒全为服务worker；后续TTL五产品变化及追加规范结果保全不倒装到该冻结运行。remove/source/暂停等组另验。入口evidence/completion-post-result-heirs-20261129.json。

2026-11-29 processed TTL保存快照恢复修复：真实ACK后注入客户端中断，非OS断网；同一source两cold>1MiB目标及gamma旧发布，一cold raw半传自有时钟老化25h，两fresh CLI旧版固定HTTP400/pending。live续尾完整读回通过。最终red-v3同test/hook，1pass1fail11.89秒；green-v3仅5产品差异，2真实HTTP+36安全控共38passed0skip21.57秒，349源码前后等，独审v2限定passed。严格TTL ValueError子类/Hub异常handler保detail字符串+additivecode，普通错误不触发重试也不fallthrough后台任务；生产传输只识别processed路由HTTP400有界确码。锁内核Hub/config/generation/control/dirty/source submission/sequence/signature CAS，持久新source提交/单调seq；锁外对同spool至多重试一次，不refresh/重新处理/改授权，final ACK再核当前nonce和seq。真实CID/AID/P不变，规范producer原字节固定保存，改后同HOOK本轮1正5负与业务baseline，避免只空日志自证。早green-v2缺原件/自证意见保留insufficient，不覆盖；旧pytest临时档案由默认三轮自动淘汰，改显式任务basetemp且规范字节保存至run附件。第一cold各格过期不冒两目标各自过期，hard-crash未闭环。README增加普通sync恢复入口及冲突查看方式。入口evidence/completion-processed-transfer-recovery-20261129.json。

### 成套接收在字节完成后的硬退出窗口补验

在正常拒绝后回收之外，新增实际任务 Hub 的硬退出：真实原件与结果完成内层校验、尚未执行领域暂存时精确终止已登记的服务进程，保留同库/HID/epoch重启。红灯确认未被领域接受的独占结果因 committed 标记永久占额，精确256MiB物理与预约总额下新增1B仍被拒绝。实现仅为 processed 增加持久 pending acceptance；领域事务退出后才确认 accepted，重复成功提交不可降级，原raw-only及006/007语义不变。既有合法stage、发布、连续授权候选、共享传输及活跃pin继续保护字节。

实际7项硬退出补验通过：坏绑定在TTL后回收并拒绝旧begin/part/commit；first/replacement两模式各验证领域前、领域已提交但记账/ACK前、已接受重复提交三个合法窗口。后两种使用任务自有25h时间戳输入和真实准入GC，检查stage保护或原nonce长期有效；完整发布后按独立原件/文本/全表/定位/原引用读回。另51项相关回归通过（0 skip），包括低级标志/失效围栏、普通发送端TTL恢复、raw-only过期、拒绝容量和32个晚结果移除目标。开发组件证据与独立意见摘要见 evidence/completion-processed-domain-acceptance-20261128.json 及 completion-post-result-removal-20261128.json。

此补验证明限定的源树macOS/真实localhost服务窗口，不冒称最终包、三平台或全部SC7/R008通过。没有精确kill于拒绝到失效标记之间，不作断电/fsync保证；旧无flag的实验008 committed状态保守保留，不声称已迁移。全协议及最终平台仍在后续固定版本验收中核对。

### 连续来源授权发布与撤销补验

复用真实处理结果门和路径来源公开CLI/API：两份原来源都已实际refresh并连续授权同CID，处理新profile后撤一份而保留另一份。实际红灯发现Hub wrapper仍要求所有旧来源存在，过严拒绝合法发布。改为在Hub guard内冻结并重核原(source ID,revision)的有效交集，至少一份连续有效即可；不能以后来同ID新revision或新增投影重新授权。继续由原Snapshots检查当前CID/AID/config和完整资格；异常仅在原Hub上下文仍匹配时收尾当前精确token，不能漏收尾或伤及新任务。

两端16目标（ready/partial、普通/全局、双独立资料）通过；撤一份后held旧P1仍完整可读，新V1/P2发布后旧引用退出，新结果/全表/定位/原件均核独立源真值。另两端×撤最后来源/改变原来源revision共32目标通过，有效资格不能复活、旧请求不能新建attempt，当前失败收尾及两个无关控制保持。实际Server/CLI源读取guard均有正负自控，任务路径封闭及清理经独审。证据摘要见 evidence/completion-continuous-source-publication-20261128.json。此修复恢复B5既定连续授权语义，无SPEC行为或数值调整；后续刷新标记/新待办/暂停与最终平台仍单独验收。

### 资源与同profile生命周期补证：已完成子域

按SPEC现有原值执行，不降低预算：真实跨sheet100000/100001非空格及完整结果16MiB竞争、含一个native页的50/51需OCR页、真实Tesseract暂停直至原30秒页超时、两个独立目标真实总300秒终止。300秒样例是明确故障停顿160秒→原Word解析→160秒，记录真实中间结果未发布、期间三次旧成套/双控制读回、原终止动作到完整监督成员/lease/临时载荷回收≤5秒，以及同CID保存字节恢复。50页真实OCR完成，51页末单元按预算partial；页码样本AI被识别为Al的旧失败保留，改清晰页标记而非修改OCR/期望。100000结构本身允许，但完整规范结果仍受16MiB限制，不能要求其一定ready或截前N格伪成功。

同profile两端16目标实际验证：无变化refresh保持CID/AID且0新worker；明确retry允许新AID/1新worker，但V/P、结果和旧引用不变；旧AID拒绝后doc/current/attempt/auth/列表完整语义不变。统计同时覆盖实际CLI和Hub处理服务。最新三产品修复的既有40协议回归亦通过。各自原件/独立意见及限制见 evidence/completion-resource-lifecycle-components-20261128.json，不据此认全部SC10或正式R008通过。

验证执行方法增加任务自有完整冻结源码副本，以便长预算期间继续无依赖修订；保存源文件前后SHA、实际pytest cwd/sys.path/PYTHONPATH、实际已加载模块__file__/SHA/ROOT及真实Popen启动参数。不能以指回原依赖环境的.venv链接代替运行来源证明。旧缺收据运行保留不足意见，新收据由新运行取得。原任务tmp保全改用独立唯一basetemp，结束后可在逐成员SHA/原字节核验的无损tar/gzip保全后清理冗余视图；不删原始证据。一次低余量时的SQLite磁盘I/O失败仍记录根因未定，不把相关性冒成ENOSPC结论。1GiB全树RSS、256MiB任务临时额度、同档案跨controller单槽和最终平台/正式登记继续单独完成。


### 来源刷新围栏、真实空间/内存与跨控制端槽位补证

沿用SPEC现有预算，新增Temp/RSS真实4格：精确任务临时空间256MiB及+1、单个进程各小于1GiB但登记整树真实RSS超1GiB，原终止动作到完整任务成员、lease和临时载荷回收均≤5秒；两个独立CLI在同一archive排队，第二worker真实spawn前核第一worker同身份已退出，无需再次操作即可继续。临时文件为稀疏逻辑st_size配额，不冒称物理磁盘ENOSPC。保护线程不触发，完整旧资料/独立控制及保存原件恢复均核。4passed0skip29.15秒，候选v2与实际独审限定passed。

Local/Hub旧结果发布后的source revision、仅refresh_id变化的空枚举、新CID/AID刷新三动作共6格、48目标+12控制完成。Hub新待办需在释放旧结果前实际持久pending，精确payload CID/AID和完整票行在旧caller退休后保持；新结果再正常发布，另来源旧快照按其连续资格保持。6passed0skip180.65秒，新冻结包含实际模块/ROOT和Popen来源收据，独审限定通过。旧v1设施故障与v2来源/待办证据缺口保留，未倒填。入口 evidence/completion-source-resource-fencing-20261128.json；这些组件结果不代替最终平台矩阵和正式逐需求判定。


### 来源原件预算与保存原件重试补证

真实140MiB新增格式原件整源拒绝的红灯发现仅为诊断错误：实际128MiB门正确执行，却共用旧16MiB文案。窄修拆开新格式错误提示，旧1000候选/16MiB行为保持。相同测试红2fail4.37秒→绿2pass0skip4.48秒，尾部核无新capture/attempt、连续重叠来源可读、独占资格退出所有view/raw、独立20MiB正控完整。另真实6×20+8MiB=128MiB全部7成员通过；仅末文件+1且未refresh时同CID保存重试成功（新AID、capture0/attempt+1），有真实父/子正文及scandir/listdir守卫自控和baseline，随后完整refresh拒绝128MiB+1并撤回七份旧ref，另一来源控制不变。2passed0skip6.77秒，独立限定通过。首轮目标captured_at比较设施失败保留，修订只允许其合法刷新，正文/结构/版本等其它字段及控制整对象严格。入口 evidence/completion-source-raw-budget-20261128.json；处理结果累计128MiB另行验收，不拿本组代替。


### 暂停上传不取消合法本机处理补证

Local/Hub两个真实HTTP进程，普通/全局×ready/partial×双目标共8份：真实新结果门内按所展示generation暂停项目上传，本机仍正常V2/P2；Hub旧版完整可读。核从服务启动到暂停期全部真实发送CAS原字节及暂停前Hub raw/results/transfers库存，冷新原件/规范结果/摘要/全文/锚点均未提前发送或缓存。独立允许Q真实发送自身新raw/result并在Hub完整读回，证明wire非空；恢复前删全部源文件并开父/子源读守卫，恢复后8份真实raw/result都见于wire，Hub全文/全表/定位/覆盖/原件与源真值完整一致，旧ref全部失效。直接parser/OPC/scan/processor/import十路负控+正常JSON/file正控、已有processing/Popen双负控和源读自控都有同进程baseline；业务零新增事件，两server正常退出。1passed0skip34.10秒，独立限定passed。入口 evidence/completion-post-result-pause-20261128.json；共享P/Q推进/离线撤回再资格另验，不以本组冒称。


### PDF表格范围说明与处理结果来源预算

复杂PDF真实原生文字/定位/原件可用，但无边框未检测到网格时缺实际结果中的表格支持范围与非穷尽说明。有效窄红2fail0skip0.91秒后，仅在PDF规范coverage持久附table_structure能力和范围外unsupported/几何非穷尽说明，pipeline标v2；不伪造已发现表格实例、不将所有正文改partial。已发现非网格仍逐页框unsupported/文件partial，完整独立单页网格仍正常。相同样例绿2pass0skip1.85秒覆盖6份/8页全部源文字、位置、合法表/格、真实PNG与原件；既有native/mixed/OCR/安全4文件28pass0skip8.82秒，独审限定通过。旧快照不自动重写/解析，仅未来明确处理产生新metadata。

来源处理结果预算另用真实完整Word单格：每规范结果恰16MiB，8独立路径/ID物理去重同一SHA但逻辑累计128MiB全部发布；第9份后逻辑144MiB整源拒绝、旧全部view/raw资格退出，第九份无发布。raw合计仅81KB避免混淆原件预算。源独立8388104字符全文/1×1结构及paragraph定位对每实际canonical逐字核，全部ID召回、合法首尾读/info/raw核；超大单格按16000窗限制明确拒绝不截断，撤回后旧表400原因必须是采集版本失效。2passed0skip22.74秒，独审限定通过；这不是128MiB+1结果总量实验。入口 evidence/completion-pdf-coverage-result-budget-20261128.json，保留各实际HTTP原件落盘范围及未覆盖平台，不提升为全部SPEC交付结论。


### 新格式真实读取中变更补证

补_read_raw独立分支，区别既有TXT _read_file竞态：每次原os.read先真实返回65536B且未EOF，再对两个独立DOCX做原位改写、同长度/同旧mtime但新inode替换、真实leaf链接。三case六目标均在capture前拒绝，captures/attempts全行前后严格不变、故障窗无新worker；逐文件失败的来源仍按既有语义partial/errornull/failed2/ready0，不冒整源预算failed。所有旧text/table/info/raw拒绝；注入后的实际源lstat/mtime/SHA或链接目标与外部树保持，另一资料完整不变。显式修复并refresh后六份V2/P2全文/三全表/格/跨度/partpath/原件均与独立源真值核，旧ref不复活。3passed0skip3.48秒，独审限定通过；首轮source状态层级设施错误保留。入口 evidence/completion-raw-read-races-20261128.json。此组为共享普通POSIX组件，不冒Windows sharing/ACL、同inode恶意恢复mtime或完整安全交付通过。


### 历史档案升级、命令发现性与安全文件补证

使用不可变006/007真实历史源码（分别83b50fc、d8894d4）建立旧档案，完整保存旧引用、TXT/MD、对话、005/007授权、配置与守卫，再由当前代码升级、真实FTS重建及Hub重启读回。另以SQLite真实第三表DDL拒绝验证显式一致备份恢复；do_not_restore守卫不回滚，007按当前status绑定恢复并更新epoch，旧Hub引用不可复活。4passed0skip8.13秒，29实际隔离子进程UTF8模式/stdout与模块来源均核，独立限定passed。早两轮准备/旧引用oracle失败保留。历史源码以逐成员Gitblob/SHA固定打包，CI无需旧Git完整历史；此为迁移源组件而非最终包/平台矩阵。入口 evidence/completion-legacy-upgrade-20261128.json。

发现性在Local/Hub×新/已有四状态执行38次真实CLI帮助，228正负控及完整状态不变；四篇用户文档/54本地链接与锚点实际读取。冻结器明确通过documentation root读取真实主树文档，不假定其复制了文档；末尾hash保持的原始记录不因后续PLAN链接目标变化而重写。4passed0skip6.36秒，1050实际子模块来源及UTF8参数通过独审。入口 evidence/completion-help-discovery-20261128.json。

安全文件两端24真实worker覆盖17恶意见证及7阳性：宏、危险ZIP路径/链接/重复、XXE、包类型/结构错误及实际密码Office/加密ZIP明确失败，不执行宏/外链/公式。每worker同身份文件/HTTP/子进程9自控，实际合法完整正文/表/定位/原件与失败DB无发布均核；密码夹具独立正确/错误密码、Office HMAC和ZIP全成员RAM验证。2passed0skip15.89秒，独立限定passed。测试extra增加固定msoffcrypto-tool6.1.0，只用于可重复生成/独立验证密码夹具，不成为产品处理依赖或解密功能。首轮Local JSON列表转tuple设施故障保留，Hub已到范围单列。有限Python审计不冒未来原生库全内核监控，TestClient创建端不冒installed网络Hub或最终平台。入口 evidence/completion-office-security-20261128.json。

### 共享暂停项目与独立设备身份补证

共享P/Q组8目标（普通/全局×ready/partial×双份）真实Hub HTTP验证：P暂停、Q允许仍推进共享成套；离线撤回显示pending，重连退出所有旧读取资格。同bytes重新纳入新CID/AID而V/P保持2/2，旧引用不复活；P重新ready但仍暂停时实际sync继续拒P检索，明确允许P后才恢复。全部全文/全表/定位/原件及直接接收零处理自控、源读守卫和清理均核。1passed0skip24.16秒，独立限定passed；控制只允许合法received_at单调变化，不称整JSON绝对不变。入口 evidence/completion-shared-qualification-20261128.json。

两个独立Local设备/档案向同真实Hub提交同名项目、文件及完全相同raw/result，独立origin均可召回，仅同origin本机/Hub副本合并。撤回第一origin不伤第二全部旧引用，第一重新纳入旧引用不复活，fresh集合精确。1passed0skip4.55秒，独立限定passed；对remote旧引用沿现007代理503+精确Hub400文案拒绝，再按解封inner引用核实际Hub四视图400，不改变产品HTTP规则来满足过严测试。初轮oracle失败保留。入口 evidence/completion-distinct-origins-20261128.json；本组不替基础Hub无解析依赖或六向跨OS接收。


### 私有文档联合重排与处理版本身份补证

正常两端候选各自返回后，以独立源全文/词频在并集重新计算BM25，逐候选rerank_score、完整identity顺序及rank均核，不用各端原FTS分数冒重排。真实私有Word排在共享文档之前；共享Local/Hub V1P1合并，暂停后保存原件配置变更重试为Local V1P2时，Hub V1P1仍为独立命中，各原文/完整表/信息/实际原件都绑定origin/V/P/raw/resultSHA。实际父API HTTP 76事件41载荷含shared原件/规范结果阳性，无私有原件/全文/名字/ID/SHA外发；私有与共享项目范围精确，源文件删除后读取守卫不增加。1passed0skip2.61秒，独审限定passed。入口 evidence/completion-federated-processed-ranking-20261128.json；父API wire不冒CLI/worker全流量或最终平台。


来源处理结果精确补证：另一新运行以8×15MiB+8MiB完整规范包=128MiB全部9ID发布，仅更新尾包为实际8MiB+1，单包仍低于16MiB，但整源128MiB+1明确拒绝。当前CID/latestAID/rawSHA/bytes与实际worker resultSHA/blob全字节、独立源全文/1×1定位绑定，完整原件保留；没有把校准器期望长度当实际生产证明。旧发布V1P1成套保留但资格撤回，三独立锚点无前缀泄漏，全部旧view/raw拒绝，独立控制保持。2passed0skip21.78秒，候选v1缺实际尾包证明的意见保留，v2和执行复审限定通过。此运行补充而不重标原128/144结果，见同一脱敏入口的exact_plus_one_supplement。


FTS新格式补验：在上述合法Local V1P2/Hub V1P1及私有Local V1P1三命中下，对两真实库分别提交FTS rebuild，documents/captures/attempts/snapshotstate四表全行严格不变，再核两正常候选独立重排及identity/reference全集；原先冻结旧ref全text/table/info/raw逐份仍可读且源读guard不增加。1passed0skip3.03秒、388源码前后绑定，独立限定passed。无新CID/AID或领域变更不冒全parse/子进程监控，也不把FTS内部索引行变化当业务状态改变。见同一脱敏入口的fts_rebuild_supplement。


### 分开读取两个列表时的测试采证时序修订

实际dc4c Ubuntu普通CI在上传准备第一次files/library先后GET跨过processing→failed时失败，尚未到真实crash门；这是观察器误要求跨请求原子一致，不能叫产品crash失败。仅upload轮询把原35秒绝对deadline传entries，完整原响应/差异保留；期限内必须取到完整一致pair，持续不一致仍拒，无deadline的其它entries仍首对严格。3个观察器正反控制+原真实Hub硬退出容量用例4passed0skip9.18秒并独审限定通过，原同库/HID/epoch、原件/表格/全文及容量/typedTTL/alias/失败候选保护完整。新实际upload没有再次straddle，过渡分支由独立正控验证，不伪称真实竞态已再次出现。第一轮负控正确拒绝后误取pytest重写消息类型的两处设施失败保留，修一行规范化而不改产品。入口 evidence/completion-observer-consistency-20261128.json；最终平台普通CI另跑。


### 配置Hub后的真实入口范围与空白MCP引用补证

审查扣除既有CLI空白/深表默认窗后，用一套Hub A↔B↔C关联、Local A/C各两独立新格式Word与Hub B两独立Word，实际Local CLI/真实stdio/Web三入口各六查询：默认all ABC、仅本机AC、A默认AB、A仅本机A、Hub根B为ABC、C默认BC。每组完整origin唯一集合及独立正文/hash/V/P严格，双向一层/第二层排除与参数桥均可区分。六真实PNG及完整trace独立打开，界面可见全文集合/数量与真实响应吻合。发现并修测试辅助方法覆盖combined为local的问题：base search增加keyword archive_mode且旧默认保持local，installed Local分支显式combined；新default-A真实调用此helper并须包含B、不含C。旧E结果不倒装combined已测。

两份Local空白Word/Excel从实际files取得original_reference，真实stdio只读原件信息并核format/origin/V/P/SHA/长度/available，同一ref实际CLI下载逐字等原件。Hub空白CLI已有，不手造远端wrapper或新增空白MCP发现功能。源文件删除、child源读守卫实际自控baseline不增，两个HTTPserver正常退出/端口清理。1passed0skip10.15秒，388绑定/73实际父模块/25实际child启动，独审限定通过；v1所需浏览器1255但本机缓存1228的环境失败保留，仅已到CLI/stdio单列不补算Web。准备任务私有匹配runtime后同代码v2完整通过。入口 evidence/completion-configured-scope-entries-20261128.json；不外推全部E/H/X、会话反向MCP/Web或平台矩阵。


Windows dc4c普通CI另一失败在shutdown测试打开原子替换中的active.json（errno13），停机动作尚未开始；现场无winerror/再次读取，不能确定内核拒绝原因或叫产品停机失败。测试shutdown及installed lifecycle的两个直接读复用已有read_live_json，在原10秒/fault绝对deadline内前后核已登记held child PID/创建身份，仅Permission/FileNotFound打开不确定性可有界再取；坏JSON、持续拒绝及身份变化仍失败，ACL/产品/任务预算不改。14passed0skip3.14秒及独审只覆盖7shutdown+7观察器控制，实际整树退出0.072466秒且原件保存/重试/旧成套/队列/cleanup均核；实际本轮打开无失败，不反推旧Windows根因。installed lifecycle本子项只有静态ready，最终包/Windows真实CI另跑，见同一observer入口的active_snapshot_supplement。

### 最终原生验收的完整自然用例与载体方法

沿用AT-SMM-008当前定义000003，保留145原检查、62原TC及106已分配动作/预期；39原缺口按唯一自然owner补设计，最终80唯一TC/83场景条目，三跨场景TC各保一段完整合取源，不能分variant局部覆写。已独立干净上下文审设计v3为ready（仅准备，不是正式通过）。真实长程CI观察采用已审manual方法：测试仍由现有runner真实执行，Agent逐TC检查全部已分配动作/状态/平台/原件、真实PNG/trace及退出清理，不以dispatch exit0或job绿色代业务结论。独立短自动项仍在C1实际执行，不改变产品行为或SPEC数值。

单一完整步骤源为scripts/acceptance/document_formats_final_manual_cases.md；从已审v3复制仅澄清页头/运行提交引用，各TC正文与行数严格不变。先通过records.source重取真实全文/SHA/行范围并刷新inspected，登记十二场景完整设计及匹配，再冻结最终代码/测试/步骤/PLAN和本次分支提交。原件只接受该次真实run/head/job/attempt及官方digest绑定。

最终载体7业务批24job：C1三OS源码，MIN三OS Python3.11独立包，E-content与E-lifecycle各三OS普通身份，H-posix实际launchd/systemd两格，H-win真实LocalService/标准客户端完整H1–H5一格，X三创建端与六不同OS接收方向九格。保留具体9成员证据探针再加1job，共8批25job。Windows保留既定Admin维护/Std业务分工及服务身份，不能改用管理员前景冒普通E/H。最终CI执行前更新原生计划，每TC收完整当前结果；不得把前版CI回填成新版本。

全部官方完整密文及可恢复密钥引用持久保全，逐成员SHA/type/length认证并实际打开需复核的全文/表/原件/PNG/trace。单原生attempt总量≤25MiB/64图，用本TC完整有界原件/可读全custody及精确member/trace定位承接，不截断、不只hash/bool。旧结束的冻结源码/临时档案可逐成员无损压缩；已独审的解码提取缓存仅在官方原密文远端重新核SHA/size/UID/0600并保完整manifest、恢复入口及意见后退休，CI私钥不读出或复制。最终逐需求独审与PR复审仍须另完成，用户已授权必要测试修订执行独审，停止点为更新PR #43、不得合并/发布/升级日用服务。

本轮最终冻结提交推送已会触发的同HEAD C1/MIN/E-content/X载体，承接此前已定稿设计与匹配的真实执行；E-lifecycle/H-posix/H-win/具体probe再以workflow_dispatch派发。同HEAD同动作不重复启动一份仅为取得另一trigger event，所有实际run仍逐个核head/job/attempt与源/包/身份；本轮设计之前或其它HEAD的旧CI不能改标。此为触发方式分工，不减少任何场景、平台或业务操作。

### 最终干净上下文复审后的文档边界修复

a485129 的干净上下文 PR Review 又确认四项产品边界，本轮补修仍以原 B2/B3/B5/B7/B9 和 A3/A4/A7/A10 为依据，不改变已确认需求或额度。此前已通过的旧版本/旧组件意见保留其真实适用范围，不能代最终同版验收。

- 网页原件的字节校验与领域登记分开：ManagedDocumentUploads 使用 pending acceptance，仅领域事务完成后 accept；第二次领域检查拒绝时退役本传输身份。领域已落盘的合法 CID、当前失败候选及其他活跃共享上传各自保护原件；中断发生在领域登记前时，未取得资格的独占字节可随 TTL 回收。三真实 hard-kill 窗口分别验两端；过期 pending nonce 仍拒绝，不为恢复而复活旧身份。
- PDF 先检查显示像素中的未覆盖区域；均匀装饰图或已由可靠原生字符覆盖的底图不探测/启动 OCR。预栅格复用于确有遗漏的 OCR，保留原单页30秒绝对截止。原生网格中有扫描格时复用已有明确网格，只遮原生字符；保留原生表头/扫描格的方法及源顺序，不能把整表框涂白后丢扫描值。该处理仍限现有完整单页矩形网格，未新增图片语义或外部模型。
- XLSX 显式空白合并保留空 master 与真实跨度，不向空白矩形补值，不重复非空单元格。
- 两端网页批上传轮询发现资料不再属于原项目列表时，将对应项终止等待；允许显示等价移除说明或移出结果行。同批仍合法资料独立继续，结束后恢复下一次上传。没有新增“初始上传必须永远显示原 AID”的行为。

组件证据包括完整39项格式回归、真实30秒OCR超时、两端首/第二项移除四组浏览器操作、三窗口真实进程退出及真实256MiB预约/共享/失败候选保护回归。精确版本、原件与独立意见登记在本轮 completion-review-boundaries 证据入口；最终 C1/E/H/X 仍须冻结后新跑，不以这些组件结果提前判定通过。

### Windows 活跃状态快照读写的窄修

a485129 实际 SCM 原件表明同任务 active.json 原子替换报 WinError5，任务正确失败清理后，验收程序第二次取 worker 产生 NoSuchProcess；故主动终止 worker 的业务未到。该次原件没有记录历史打开句柄的共享标志及精确读写重叠，不能宣称唯一历史根因已证明。Home VM76 的真实对照确认：普通 reader、共享删除 reader（含直接 CreateFileW 不经 CRT）持有目标时，原 os.replace 均拒绝；同目录共享 reader 配合 ReplaceFileW 时成功，旧句柄读旧完整字节、新路径读新完整字节。

因此只让 document_supervisor 的两处 active lease 写入显式选择 atomic_json(shared_readers=True)：Windows 已有目标用 ReplaceFileW（flags=0，保留已有 ACL）；仅 ERROR_FILE_NOT_FOUND 回原首次创建路径，其余错误保留原 winerror 与源/目标文件名直接失败，不吞错、不等待/重跑、不放宽预算或 ACL。其他 atomic_json 调用与 POSIX 替换保持原方案。测试 live JSON 读适配器使用共享读/写/删除，仍在原 deadline 内核同一 PID/创建时间；持续拒读、错误 JSON、身份改变和证据保存超时均拒绝。Windows 实机对照含非共享删除 reader 对新写路径仍真实拒绝、首次创建/更新、完整旧/新快照与持续拒读；实际 LocalService 的受限目录权限、停止清理和下一任务复用必须由新版 SCM H4/H5 验证，普通管理员组件不代替服务。

实现依据：[Microsoft ReplaceFileW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-replacefilew)、[文件移动与替换](https://learn.microsoft.com/en-us/windows/win32/fileio/moving-and-replacing-files)及上述实际 Windows 对照；不将 FILE_SHARE_DELETE 单独视为所有 rename API 都可覆盖已打开目标的保证。

### 观察器继承接口及最终自然设计增补

a485129 普通 CI 的 macOS/Ubuntu 看守用例在准备资料时出现 SocketCreator.entries 的旧签名 TypeError，未到业务故障注入。仅让该子类沿用基类原 deadline 和完整 files/library 比较，并由既有 await_state 将自己的原截止传入；仍保存跨请求过渡、持续不一致仍失败，不改产品或测试目标。第一次只改签名而漏传 await_state deadline 的失败保留；修后需两端完整原业务复验。

前述最终自然设计 v3 的80 TC/145检查身份和原义继续保留。新 v5 只给相应七个自然 owner 增补上述已复现边界及实际观察步骤，更新单一 manual source、设计和 source/match 绑定，经独立候选复审后再启动最终新版载体。原有正文不变的表述仅对应 v3→v4 页头定稿，本轮七项增补以本节及 v5 实际差异为准，不把前版执行覆盖回填到新代码。

### 可靠文字映射退化的网格 OCR 补齐

f9a6778 的再次干净上下文复审指出 B3 已包含的“文字映射不能可靠使用”路径：原生网格几何正确，但格内 Unicode 为替换符时，整表框仍被去重，OCR无法补回可见文字。两份清晰2×2嵌入字体原件真实复现 partial/乱码格；视觉字形与独立源字面值一致，非新格式或图像语义要求。最初缺 pypdf 的收集失败和“省略ToUnicode仍可由字体cmap恢复”的夹具前置失败保留，不作为产品红灯。

仅修 PDF 创建端：按可靠文字片段建立去重字形框；不可靠格不能作为已有原生文字涂白。复用已知原生网格几何，由真实OCR补坏映射内容，可靠表头/片段保持 native，补入内容标 OCR；profile区分为v4。已知映射失效后的原生布局及OCR共享原30秒绝对截止，仍受整任务300秒/内存/临时空间监督。OCR不可用时保可靠原生段落/格，未知格用null及unrecognized/原因明确区分真实空格，整体partial；完全无可用内容仍走已有failed规则，不发布乱码或伪空白。

新增两文件在“全格映射坏”和“可靠原生表头+坏映射值”两种有依据差异下，分别验真实OCR配置可用和无配置，共四节点：完整正文/唯一2×2结构/四格/行优先顺序/逐格方法、400×300源尺寸及独立格框、原件与源指纹；缺OCR时只保可信内容，73428无虚构命中。原格式回归同跑，保每次冻结源与输入/原结果；未运行的状态不倒填。自然用例只给SC4混合PDF的原owner增补动作/预期，保145检查与80唯一TC，不另造格式需求。

f9及a485未完成的旧载体已按具体run/HEAD记录停止，已完成结果和旧失败继续保留；它们不能改标修复后的最终同版通过。完成本次独审、当前步骤source/match重绑及重新构建后，再冻结新提交，重跑原8批25job并回收原件；用户授权的停止点仍是更新PR #43且不合并。

### Windows 旧档迁移与安全用例的进程观察一致性

a485129普通CI的Windows全部日志在收尾后确认另六项设施失败：四条旧档迁移已完成seed体、通过历史成员全退出/无force，但测试清理主动使用psutil terminate后的exit15被{0,1}白名单拒绝；两条安全用例到首个ready Word的174行才因“supervision根PID必须等于真实parser PID”失败。旧日志未保存成功termination请求或完整祖先链，不能把这些旧PID的具体父子关系、15的唯一来源追认为实测，也不将未到的升级/恶意文档尾部计为通过。

仅改测试设施，不改产品/权限/预算：旧档helper保存每个创建身份复核后成功发送的termination_requests，只有Windows确有本任务主动终止、历史树全部结束、端口关闭且无强制兜底时才接受15；其余未知退出仍拒绝。安全观察器在parser尚未进入处理、等待host登记时保存逐跳实际PID/ctime/argv/exe/cwd/parent身份，必须追到已登记的当前测试控制进程。共享enrolled_worker_members把supervision/cleanup绑定到该活登记链的真实任务根；POSIX仍是parser自身，Windows只允许参数、目录及声明解释器均匹配当前token的真实启动器祖先。全部任务成员都须明确退出；8秒观察期限内拒绝访问仍视为未确认，不能当已退出或去掉任何安全断言。平根/真实启动器两个正控，以及错ctime/token/父子链接/平台/程序/目录/外部PID/循环八个反控验证观察器不因适配而泛化接受。

先跑本机七节点完整回归（两端有限Office恶意见证、006/007真旧源升级及恢复、身份观察反控），再在Home VM76独立任务目录用原锁定依赖实跑同七节点；该SSH身份为管理员组件，不能代最终C1普通Windows用户或E/H/SCM。Windows首次依赖准备因继承的代理隧道失败，测试尚未开始；保留原sync日志，仅在第二次依赖准备子进程中去掉代理变量，业务测试仍沿原环境且禁止外部副作用，不改系统代理或TLS校验。新的helper源码摘要再绑定到全部最终匹配，正式三平台与实际服务仍须同版重跑。

Windows专项v2实跑已过前述观察器门，后续发现两个测试输入/表示问题：ZIP构造API在Windows把反斜杠成员改为普通斜杠，实际发送的原件已不是拒绝样本；006 guard相对路径用系统分隔符而允许集合用POSIX分隔符。仅修夹具逐字保留源成员名并写后回读自检，以及guard收据统一as_posix并在断言前保全对比。原实际失败与原ZIP保留；不修改OOXML路径拒绝规则，也不将误样本ready认作产品漏检。旧430项manifest中仅两份egg-info被依赖安装重建，428项产品/测试文件完整一致；后续源包只包含Git源码及本轮新测试，排除可重建egg-info，并在依赖准备后及测试结束均核完整绑定。

随后以orig_filename自检的正确原件在Home Windows真实公开上传取得有效产品红灯：原始ZIP名确有反斜杠，但ZipFile读入后的filename将其正规化，Package只查正规化值而错误接纳发布。这与之前失真样例属不同执行，独立复审核对原字节、公开CID/AID和真实parser后确认。仅修创建端OOXML Package在原始orig_filename上检验路径，并拒绝与filename不一致的正规化/截断；不解压到磁盘，未发现或宣称磁盘逃逸。保留所有原路径/成员数/展开量/外链/宏及原件指纹约束，合法Word/Excel继续按原流程。符合已确认B2/B9/A10的不安全容器路径拒绝承诺；既有自然用例已要求该真实原始路径，不新增规格或缩减验收。修后须重跑两端完整有限Office恶意/正常见证、四条旧档升级恢复与进程正反控，实际三OS与服务载体仍须新版执行。

### C1 整批限时与原件保管的实施调整

6239ef7 的 Linux 完整 C1 实跑为 684 节点、665 passed / 19 skipped，原件和独审按其实际版本保留。macOS 的 compact 原件则记录整个 pytest 子进程在 6600 秒被外层停止：593 个终态进度标记、登记到第 594 个节点，尚无完整 JUnit、最终结果或清理回执，不能判完整 C1 通过，也不能把没有失败标记解释为最后用例通过。Windows 的标准身份父程序另有同值等待门；该静态事实不是其实际失败原因的替代证据。

完整源码回归的批次上限改为 9000 秒，由 prepare 写入绑定的 target.batch_budget；Windows 父程序读取同一记录的 9600 秒上限，为子程序初始化和最终回执留出空间；workflow 的 180 分钟覆盖准备、业务批次、原件收集与上传。实际结果及父程序报告保留这组限时。单个产品任务 300 秒、OCR 页 30 秒、异常终态与清理 5 秒以及所有输入、断言、资源限制、跳过归属保持原规格。本调整只修验收编排，不能用延长整批时间掩盖产品任务超时；按新编排重新执行完整 C1，再逐节点核结果和原件。

Windows 原批次实际在 6590.61 秒取得完整 JUnit：640 passed / 3 failed / 41 skipped，不能称为超时。两个安全用例停在密码夹具生成器摘要前置校验：LF 源码转为 CRLF 后的摘要精确等于 CI 报错值。沿用仓库已有的指纹材料约定，仅在 .gitattributes 对该生成脚本增加 text eol=lf；原密码样本、生成脚本正文和原始 SHA 断言不改。实际 Git core.autocrlf=true 的旧/新规则检出控制分别重现错误摘要和恢复原生成器全部字节。另一项快照取证拒读仍须独立定位，不能用这两个前置校验修复代替其暂停、冷数据和恢复验收。

快照拒读在独立 Home VM76 任务中以原测试和产品字节复现：接收端 upload-queue.lock 的实际读取返回原生错误33，文件长度1；原测试清理服务后，同一文件读回唯一字节00。该诊断首轮在更早的HTTP等待超时，第二轮仅为到达拒读位置使用30秒诊断客户端，保留两次失败和差异，不作为正式C1或响应时延通过。旧CI缺报错文件名，不能反推一定是同一锁。产品 control_lock 对首字节的原生锁能解释此类读拒绝；不修改产品锁或权限。

修订暂停用例的文件观察：仅Windows上当前接收档案的四个明确协调锁路径可延期读字节，先核普通文件、长度恰为1，且全部受保护冷数据均长于它；文档、结果、元数据和未知文件仍按原完整字节与名称检查。服务真正停止后，补核每个延期文件的设备/文件身份、长度和实际NUL字节，不能伪造live SHA或默吞PermissionError。新增六个观察器正反控制，覆盖正常、非零字节、超长内容、伪装的其它档案锁、未知拒读及身份替换；不删除既有业务节点或减弱暂停前后完整wire、正文/全表/原件、引用失效及恢复断言。macOS实际六控制加原暂停/恢复场景7项通过；Windows开发补验和正式普通身份完整C1分别记录，诊断客户端配置不能替代正式原客户端。

Windows第一次修后开发补验已完成六控制、暂停窗口检查及四个协调锁的实际清理后00字节核对，继续到恢复整组同步时遇到30秒诊断客户端等待超时，保留该未完成结果。仅本用例的四次显式批量同步改用180秒有界请求等待；该操作传输并索引整组保存结果，规格未要求10秒内完成。共享测试Server.call增加可选的单次timeout，省略时保持原10秒；状态、查询、其它控制调用和原响应/错误断言不变，不增加重试。macOS按原查询限时及新单次批量限时再实跑7项通过；Windows以同一代码及原默认查询限时补验，完整C1仍须另跑，不能把开发补验或协调锁子项当作整体验收。

第二次Windows修后开发补验仍为六控制通过、完整场景未完成：恢复sync-policy的原10秒等待超时。实际choose在释放guard/数据库事务后调用self.sync(project_key=...)再返回状态，因此这个选择请求也包含整项目同步。仅本用例的该POST选择请求同样用180秒单次等待；前置GET状态、查询、其它不含同步的控制仍为原10秒，不修改产品或增加请求重试。暂停选择必须在随后释放受控发布门之前完成，原CLI成功/发布版本/全wire/源读取与零处理guard仍核对，不能借等待时间增加隐去等待内容处理或重新解析。该新版本再次做有源码前后绑定的开发补验、独审，并由完整三平台C1闭环，不能把前两次失败改标成功。

产品实现仍冻结为 6239ef7 的文件内容。后续仅验收编排、记录或说明发生变化时，分别记录实际 workflow/run/job/artifact 的 Git HEAD 和产品文件摘要；不得把旧 artifact 改标为新 HEAD。已完成的 MIN、E、H、X 可沿用其真实原件和独审，但必须独立核实产品文件、该载体实际使用的脚本、测试断言、依赖与材料均未改变，注明沿用范围和推论依据。变化会影响对应执行路径时重跑受影响的完整项；新 C1、自动触发的其它 CI 和整体判定仍按各自真实记录核对。最终匹配须刷新实际查阅文件的摘要，保留 80 TC / 145 检查，不通过版本名称替代内容一致性证明。

本机整理原件曾因大量小文件缓存占用磁盘，未据此改写产品结论。完整官方密文继续保存在私有存储；控制端使用原标准 decoder 执行 AEAD 和全部成员校验后，可将完全相同的明文 ZIP 复制到私有 UID1000、目录0700/文件0400 的存储。逐份完成实际读回、完整摘要/长度/权限核验及独立复审后，才退役本机冗余 ZIP；私钥不离开控制端。每次读取重新核完整 ZIP 及原认证清单，业务原件、图片和轨迹仍可精确定位和打开。有界派生视图不是完整原件；失败派生缓存仅在逐字无损压缩并读回核验后压缩保留，原错误、原密文、认证回执和源文件继续保留。此为证据存放方法调整，不改变 A12 的完整、可读、可追溯要求。


### 最终 macOS 退出观察测试的线程握手

c07751b 的完整 C1 已取得三平台 JUnit：Windows、Linux 成功；macOS 为 690 项、668 passed / 1 failed / 21 skipped，不能判三平台完成。唯一失败发生在测试自己的 late-command 登记时序：0.03 秒 timer 配合 0.15 秒 join 后，outer thread 尚存活，未取得后续 child ownership 断言的前置。保留原失败、完整密文与认证原件，不将其解释为产品未清理。

仅修该测试，用 outer thread 的 join 入口显式释放登记事件，确保登记确在 cleanup 进入等待后发生；子 command thread 保持待释放，cleanup 仍必须逐层等待并报 wait-pending_native_command_stop，不能并发第二次 disable。每次等待为有限2秒，不改产品任务、OCR页或终态清理的预算。timer 调度不再承担前置。其余退出识别、创建身份、拒读及超时断言保留。当前8项本机回归和独立候选/调试复审完成，漏看子字段及预先缓存两字段的反例均被拒绝，无存活测试线程。正式受影响载体须再次执行，旧 Windows/Linux 原件只能按实际不变路径复用，不改标 HEAD。


### 真实 OCR 异常及旧引用入口的补证

正式逐项复审保留了三类真实证据缺口，补测仍承接原80个自然TC/145检查，不改变产品行为或原有通过条件。旧档迁移补证继续使用不可变006/007历史源码生成的旧库和旧引用；在同一库正常升级、真实FTS重建及重启前后，通过真实CLI、stdio MCP和网页核搜索、旧引用全文/Unicode片段、完整来源身份及旧原件not_captured。006首次打开当前本机Web会初始化本机文档保护文件，新增显式entries-verify测试操作只允许这一精确新路径；原有保护文件仍逐字保持，任意其他新增保护文件仍拒绝，原verify和故障/显式恢复逻辑保持原约定。四条原迁移/恢复实跑与新增两条入口路径共同组成完整证据，不将后两条代作恢复验收。所有查询指向任务旧档案，禁止回源/处理/子进程及任务端点外网络；正常网页启动不重写旧Agent根目录配置。

OCR补证用独立安装的Local及Hub、真实普通身份和任务自有独立组件文件，在三平台分别执行引擎缺失、语言文件不可读、引擎可读但不可执行三种真实OS故障。两创建端×三故障×首次/旧ready/旧partial/本次仍有可用原生页四状态×普通/全局两项目，共48个独立目标；旧ready/partial包含非空完整表格。核保留旧全文/全表/原件、失败或partial范围、缓存probe与实际失败的区别、恢复组件后的同CID新AID和V/P、删除源副本后的保存原件重试、旧引用拒绝和默认不上传的真实外发字节。Windows在自有文件只拒绝RD或X，保留读取安全描述符所需权限，记录并精确恢复原Owner/Group/DACL；不改变产品账户或授权规则。实际OCR在途取消、服务身份缺语言及恢复仍由已核H原件承担，读文件屏障不能替代真实Tesseract进程。新增独立三平台E补证workflow，沿用标准账户父子分工和完整加密原件回收；不冒充H系统服务验收。

测试曾因同时修订无关测试文件触发全源码摘要检查：48个故障/恢复动作虽已完成，该次整体仍保留失败，不能宣称source_unchanged或同版通过。后续在源码冻结后完整重跑，不放松摘要核对。已有OCR字符误识别原件保留；恢复用例改用两份已知短标签的独立扫描输入代表，仍严格核全部恢复文字/范围/表格/原件，不放松识别断言或改写原错误。OCR质量与复杂内容边界继续由原专门用例承担。

### 采证工具与传输字节边界的补证

为原共享网络观察检查补充真实parent/独立child各自安装同一观察器后的默认及标准库fallback socketpair双向收发、asyncio启动，以及业务connect/create_connection（含loopback）真实拒绝、无意外接入和非ASCII原stdout/stderr。观察进程身份监测在安装hook前准备；此为观察器组件验证，不代表基础Hub具备可选解析依赖。原有子进程渠道、MCP例外及禁止可选组件导入的反控保持。

为原1MiB传输上限补充first/replacement、两独立目标、raw/results的1048577字节真实块请求，SHA和offset正确以单独定位长度拒绝；拒绝前后未接收进度、旧发布/引用及持久状态不变，同组数据随后以1048576字节合法块完整发布。原16MiB HTTP等号/+1控制已由实际既有Hub契约原件证明，不虚称缺失或以结果预算代替HTTP预算。

采证补充两条真实runner在业务开始前缺配置失败的控制，保存原stderr二进制、实际argv/退出身份/context，使用任务合成密钥执行标准加密/验证并逐字核两份本地传输副本及恢复原件；此为合成采证控制，不宣称真实provider或CI业务通过。JSON分别核合法开头BOM、token之间非法BOM、尾部非法BOM及两者组合；字符串内合法U+FEFF仍有效。全部原输入/错误/信封/恢复字节保存，旧错误密钥、摘要、密文、context、清理、上传失败及离线恢复控制仍保留。


### 空本机档案的网页远程原件补证

最终逐项复审实际打开三平台 E-content/E-lifecycle 原件后确认：设备投影的网页路径合法合并了本机相同版本，不能证明本机无副本时直接读取 Hub 保存的投影原件。这是原 SC9/remote-route-other-entries 的证据缺口，不据此宣称产品缺陷。新增独立 Mac C1 网页补证脚本，复用已有 remote_world 的真实 Hub、发送端和空读取端：Hub 自有/另一设备投影×普通/全局×DOCX/XLSX/原生PDF×两个独立目标，共24份。发送端停止、来源副本删除并启用已有正负校准的禁止来源读取/解析/外部网络守卫后，从真实本机网页搜索，逐份核 archive_scope=hub、完整origin/V/P/原SHA/resultSHA，全文、全表、原件信息及浏览器实际下载字节均对应独立输入；本机档案前后保持无文档，处理与持久状态不变。保留原已有 CLI/API/stdio、错误Hub及合并副本原件，不由新脚本替代。

新增同范围的单Mac CI载体并保存完整加密原件，使该补证可复跑；它是源码 C1 普通身份的网页入口，不冒充三平台安装版 E、系统服务 H 或跨系统 X。OCR 新增三平台载体继续独立承担48个实际OS故障及恢复、8个真实网页替换失败；两份脚本互不调用。新增文件未进入已启动的19cd2c0源码C1用例选择，按实际执行路径与未变依赖核对其既有结果，不改标旧HEAD。


### Linux 隔离 OCR 组件的完整运行时布局

正式三平台补证的首轮 Linux 在测试复制件的 `--version` fail-fast 处失败：原始已冻结 Conda 引擎及语言枚举成功，复制后的相同引擎字节因缺 `libtesseract.so.5` 无法装载，尚未构造产品服务或进入48目标循环。独立核验 ELF 的依赖及 `$ORIGIN/../lib`，确认是测试准备遗漏库，不以此宣称产品失败或通过。测试隔离组件统一在 POSIX 保留准备好的 `bin/../lib` 布局及相对链接；macOS 原分支行为不变，Windows 保留同目录 DLL 逻辑；可变引擎和语言数据仍独立 inode，原库仅不可变链接或复制，不修改产品/权限/预算或任何业务断言。

在独立 Ubuntu 普通账户对实际已准备 Tesseract 5.5.4 做精确函数 AST 组件验证：旧逻辑重现缺库，新逻辑的引擎版本与原件逐字一致、语言枚举与实际 `ldd` 装载路径正确，原引擎/语言字节及身份保持。该检查只运行标准库复制与原生程序，不导入 SMM；其宿主系统 Python 3.10 不代表产品支持3.10，也不替代最低版本或48目标业务验收。保留首轮完整官方失败原件及独立归因；修订完成并独立复审后，正式三平台48目标/8网页替换及清理/不变条件仍须完整执行。

### Windows 故障夹具的 ACL 基线初始化

df4df40 的真实普通账户 OCR 补证在第九个目标恢复任务自有语言文件权限时失败：icacls 注入拒读权限后出现 NTFS 的 DACL 自动继承标志 AI，Set-Acl 恢复时保留了 AI，Owner、Group 和三条有序继承 Allow ACE 虽与最初基线相同，完整 SDDL 仍不相等。独立新文件的直接首次回写控制也实测到 D:→D:AI。独立核对完整原件后认定为测试夹具故障；前八个引擎缺失及恢复目标完成，第九个只到实际拒读后的失败状态，余下目标未执行，不能判 Windows 整体通过。

仅在产品服务、配置探测和任何故障基线建立前，对两个任务自有独立复制件执行一次原 DACL 回写；只允许首次增加 AI 标志，Owner、Group、有序 ACE 和其他标志保持精确相同，第二次回写必须幂等。随后每次故障仍严格恢复并比较完整原基线，不在故障后重定基线或剥除控制位，不修改原始组件、产品权限、预算或48目标/8次网页替换的断言。

家庭 Windows VM76 上的真实组件小验复现旧首次回写差异，并验证新初始化后两轮 RD/X 拒绝及完整 SDDL、字节和文件身份恢复。该小验采用 SSH 管理员身份、系统程序的任务复制件，只直接调用冻结的准备/SDDL 辅助函数，不运行 SMM，也未旁路普通账户限制；它只能支持夹具语义修订，不能替代独立普通账户的完整三平台正式补证。另两次凭据子进程尝试未生成结果，原因尚未确定，保留失败与临时账户删除回执，不称其成功。候选独立复审后重新执行三平台完整 OCR 补证，按真实版本保存全部原件，再由不同 Reviewer 核对业务结果。

### 旧档入口测试网页的跨平台正常退出

19cd2c0 的完整源码 CI 为701节点：macOS 680 passed/21 skipped，Linux 682 passed/19 skipped，Windows 658 passed/2 failed/41 skipped。Windows 两个新增旧档入口节点在测试自有 Local Web 的 finally 清理时报残留进程；已认证 compact 原件的 contextlib 正常退出路径表明该次阶段的 CLI、MCP 和网页主体已返回，但不能由 compact 确定具体阶段、残留成员归属或完整业务细节。完整原件仍须回收，不把该失败解释为产品缺陷。

测试自己的 loopback 服务增加随机 nonce 绑定的正常退出入口，通过 Uvicorn should_exit 走原 lifespan/atexit；错误 nonce 必须403且同一身份继续可读。控制端核响应与已登记的 nonce、PID/创建时间、数据库和 argv 身份相符，在原15秒内等待 launcher 与全部登记成员退出，再核端口关闭、退出码0和完整审计终态。失败兜底可强制清理同创建身份及 argv 的自有进程，但强制路径必须使该用例失败并如实记录，不得标为正常通过。保留全部旧引用、来源、正文、原件缺失及无重解析/外网/源读取断言，也不替代原四项迁移与故障恢复义务。

修后本机对006、007两代及迁移后/重建重启后两阶段实际补跑，保留完整命令、浏览器轨迹和状态图；候选复审通过后再执行新版三平台完整源码回归。旧版其他节点只能按未变的实际路径复用，不能改写其运行 HEAD 或将尚未回收的业务材料判为通过。

首轮正常退出候选在本机两节点通过，但独立复审发现：若 launcher 提前退出，finally 的重新登记分支可能跳过已验证的 serving worker；失败兜底再次抛错还可能丢失停止回执。保留该版成功原件及需修订意见。修订为启动时持久登记已核身份、收尾只做并集增加；无论 launcher 是否退出，都要求正确 nonce 的正常停机响应，并用既有只读退出观察器有界等待全部成员，AccessDenied 属于未知/仍待退出，不能当作已退出。兜底的登记、kill、wait 及端口观察异常逐项保存，停止回执与 stdio 放入 finally，任何兜底、身份异常、存活成员或缺少正确停机响应均失败。自然业务输入、预期与平台义务不变，修后重新调试和独立复审。


### 终审三项产品修复与快照观察补齐

430e6cd 后的干净上下文复审发现三项原规格内的实际缺陷，按原验收判据取得红灯后修复，不改变已确认需求：

- Excel 数值公式存在空 `<v/>` 时误认为已有缓存值。创建端把默认或显式数值类型的空值判为缓存缺失；合法空字符串缓存、零、FALSE、错误和普通缓存值保留原义。两创建端、普通/全局项目的独立原件核正文、检索、表格、定位及原件；同版红灯与绿灯和既有 XLSX 回归均保留。
- Local 与 Hub 网页遇到跨行合并单元格时，下一行重复填补已被 rowspan 占用的列，显示列发生偏移。两网页按当前窗口计算已占用区间，只填空闲间隙，并裁剪可见 colspan；保持原单元格来源和点击定位。真实浏览器用纵向/矩形/横向合并及稀疏列控制逐格核坐标和原表结构，另跑原完整阅读与下载用例。表头与正文分别计算占用，不改变后端结果。
- Local 文档接口在完整读入请求后才执行领域校验，缺少与 Hub 相同的实际 16MiB 流式请求上限。Local 在进入领域处理前累计实际请求字节，等于上限仍允许，超过立即413并停止读后续帧。两端 begin/part/commit、三种 Content-Length、等号/超一字节/额外尾部验证实际 ASGI 流、领域调用、完整暂存与既有发布状态；不把该 ASGI 验证宣称为畸形报头的真实网络测试。合法分块及实际进程重启回归另保留。

上述产品改动使前述“产品内容冻结为6239ef7”不再适用于本次最终版本。旧载体的真实 HEAD、内容摘要、原始结果及独立意见保留；不得把它们改标为新版本。最终构建、受影响入口与跨平台载体按实际新源码、依赖及观察器重新绑定；只沿用经独立核实不会受改动影响的证据，并明确说明范围。

另发现共享测试 transfer_state 只匹配旧 `.documents` 路径，漏扫实际 `.document-snapshots`。这是已有无持久状态变化断言的证据缺口，不据此宣称产品发生额外写入。观察器限定扫描当前档案的管理目录及真实快照根，逐项记录文件长度/摘要、空目录、链接及特殊文件，不跟随链接，不吞选中路径的 I/O 错误；只排除普通 advisory lock 的易变字节，不遍历无关档案。五个独立正反控制验证真实路径、同长度修改、空目录、读取失败、链接和特殊锁文件；FIFO 控制在15秒有界子进程内执行，避免观察器错误导致测试挂死。

该补齐影响原替换重试两项、管理边界四项及共享候选最后使用回收六项，共12个业务节点。使用明确准备的真实 OCR 组件完整重跑这12项，并加 FTS-only 观察器控制与组件就绪控制，保留真实原件、请求、状态前后及源摘要。原独立 GC 完整库存证据不由此失效；未调用此观察器的缓存公式测试不因间接导入重复执行。若新观察发现差异，先按原规格区分纯惰性空协调目录与真实内容/预约/所有者残留，不为消除测试差异而放松状态保护。

430e6cd 的 Linux 网页上传失败另由完整响应、轨迹与快照确认：页面快照早于对应 GET 响应完成，原失败保留。只在释放处理门后的最终发布观察中，对同来源身份、同配置、无错误且仍明确等待发布的合法旧状态使用同一20秒绝对截止；错误身份、错误版本或已发布错误数据立即失败。原 pending/processing 断言及完整资料 ID 集合保持。真实 Chromium 正反控制之外，必须完整重跑两创建端、选择与拖入、两轮上传的原业务流程，不能用 DOM 自控替代最终上传验收。

最终停止点仍是补齐验收、独立审查并更新 PR #43；不合并，不发布，不升级日常实例。


### 已声明类型的公式缺缓存校验修复

3cab553 的干净上下文 PR 复审又复现原 B2/A3 范围内的缺陷：布尔公式没有 `v` 缓存节点时，创建端在保留公式之前验证不存在的布尔值，导致整份 XLSX 失败；共享字符串及 ISO 日期的缺缓存走同类路径。Microsoft Open XML 的公式约定允许省略缓存节点。修复只在存在公式、完全没有 `v` 且属于上述三类时跳过不存在值的校验，保留公式并使用原 missing/null/unknown 契约；数值、错误及字符串原处理保持。已有非空无效缓存和未知类型仍拒绝，布尔/共享索引/日期的空 `v` 仍属无效缓存；既有数值空 `v` 兼容处理和合法空字符串缓存保持，不通过放宽无效文件来修复缺缓存。

首版补测曾把可省略节点误推为所有类型空节点均应接受，独立复审判最早设计需修订；原失败、意见及登记退回记录保留，不算有效产品红灯。修订后的自然设计及冻结用例区分缺缓存和无效缓存：两创建端、两项目中五个已支持类型完全缺 `v` 的20个独立目标，含共享字符串/ISO日期有效缓存及原有数值/布尔/错误/空字符串对照；另16个实际无效缓存上传必须失败且不发布。原完整 XLSX 三表/日期/更新/公式零调用测试及数值空缓存两端回归同命令执行，取得有效红灯后才应用四行逻辑修复；同一测试字节的绿灯及8项深表格/窗口回归另由新上下文 Reviewer 核对，不授整个 SC3 或平台矩阵通过。

3cab553 的各 CI、原件及复审继续保持其真实 HEAD；它们不覆盖新增缺缓存分支。冻结后按新产品执行适用平台验证，最终来源绑定和完整自然用例恢复到实际版本；历史结果只按明确不变的路径及输入范围复用，不改标版本。本机14项库存业务补证与24份真实网页上传已完成独立执行复审，其实际源前后相同记录保留；后续仅缺缓存分支变化不能回填为这些已结束尝试的源版本。


### 2026-11-29：修复跨进程采证追加并前置平台校准

真实 da06fe3 Windows OCR 验收在专用故障矩阵开始前的守卫自检中断；完整原件出现带终止换行的半条 JSON。独立认证/逐成员核验及原字节重放确认是采证 writer 缺陷，Windows CRT 共享追加的 EOF-seek/write 竞争有现场并发身份、官方实现和逐字节调度模型支持；未有现场系统调用轨迹，不把推论说成已观测的调度，也不把此失败认定为产品 OCR 缺陷。原失败与已执行的准备/上传步骤保留，专用故障矩阵仍待重跑。

只改任务自用观察器：同 owner 保持原日志路径，线程锁和同目录进程锁包围完整追加事务；POSIX 使用 flock，Windows 使用字节范围锁。二进制 UTF-8/LF 写入直到全部字节完成，关闭后解锁；锁或写入失败明确暴露，严格 reader 不跳坏行、不修复原件。SCM 复用相同 HOOK，新增锁文件继承原任务目录既有 ACL，不扩大管理员/LocalService/普通客户端权限，不改产品预算、权限、状态或功能。

修订先保留旧实现失败，再校准真实六进程各三线程、360个唯一大记录/中文及换行、确定性非原子追加后端、写入失败及持锁进程退出。首版独审发现单次写入反例仍可全过，故保留 needs_revision；补正短写及中途0/None/异常、独立进程锁释放和原坏前缀持续拒绝后，10项本机校准及同版独审通过。该候选结论只覆盖本机设计/调试，不授 Windows 或业务矩阵通过。

将这组校准与既有网络/进程通道校准一并前置到实际使用共享 HOOK 的 E-content/E-lifecycle/E-OCR、POSIX/SCM、PureWeb、X 创建/接收流水线，在安装 OCR/浏览器前失败即停止；完整原件收集和加密回收保持原流程。先执行真实三平台校准、普通账户 Windows OCR 故障矩阵及共享 SCM 路径回归，再由另一独立 Reviewer 核对本轮完整原件。已有81/83场景条目的当前完整用例通过不代替最终平台/业务原件两个聚合项；最终R008与PR结论仍须等必要格和原件全部闭环，不自动合并。


真实 Windows 前置校准在29e39fe首先阻止业务准备，原完整加密回收包确认360条记录的全集/唯一性已正确，唯独把 `Popen.pid` 当解释器PID导致假失败。Windows venv重定向器和其Python子进程身份不同；保留这次失败和独立P1意见。只修测试：每个真实writer通过独立stdout报告参数key、实际PID、完成的三个线程及60条记录；线程异常明确使进程失败，父端核六个实际PID唯一、逐key绑定每条日志，并保留360全集、完整正文和严格reader断言，不从被测日志取预期PID、不跳Windows。修订经独立代码/Mac候选校准复审及不同启动器PID正控、错误PID/key/重复PID/线程失败负控，随后继续真实Windows校准和E/H业务；纯组件校准或Mac模型不替代实际标准账户和LocalService服务。


### 2026-11-30：修复网页校准驱动的跨平台假失败

3cab553 Linux完整源码回归的唯一失败为网页observer自检：每30ms主动替换行在第一次合法等待观察前启动，阻止点击/稳定性准备；原692通过/1失败/19跳过与完整原件不改判。独立原字节与真实Chromium反复重放支持校准自身抢占deadline的高置信归因，不冒称恢复了旧执行被pytest.raises吞掉的内部栈；随后认证回收的da06 macOS紧凑原件也显示同节点/同行失败（708通过/1失败/21跳过），并非自动认定新产品缺陷。

只修改该selfcontrol函数，`assert_ui_snapshot`、合法等待判定和所有文档上传业务函数AST保持。以第一次真实合法观察作为替换驱动的握手，保留原0.2秒调用期限、真实DOM替换计数、错误身份即时拒绝；独立1500mswatchdog触发即失败并清理两个timer。首候选独审又实际证明点击超时仍可掩盖总deadline重置，保留needs_revision；追加仅影响该observer的受控时钟与真实DOM有限步骤校准：初始101截止、100/100.6/101.2时钟，正好两次合法等待/替换后必须拒绝，第三次独立RuntimeError不能被预期AssertionError吞掉。Python标准库/Playwright时钟和产品任务预算不改，恢复模块绑定。该版本已取得独立Mac候选/反控结论，Windows/Linux新控制仍按真实CI执行，不把逻辑时钟或Mac通过当平台业务通过。

Windows解释器身份修订另已在VM76真实Windows11/Python3.14.10上执行旧版1失败/9通过、新版10通过/0跳过，8份输入前后摘要不变、82份原件远端逐字一致并经另一Reviewer实审；身份为Admin/session0，只授组件校准。d8a0491实际SCM完整H流水线成功，原件按独立H1–H5复审；它不代替E普通账户或H其他平台。当前完整用例匹配保持83条目/80唯一TC/145检查，修订inspected时补实际动态writer、guard primitives及直接observer_stream测试owner，刷新真实源摘要，不改自然用例或用当前hash覆盖旧执行。


### 2026-11-30：拒绝非法负共享字符串索引

完整PR复审通过Local/Hub实际创建端发现，XLSX普通共享字符串值和公式缓存的负索引被Python负索引语义接受，可能将其他位置文字错误发布并检索。按SPEC B2已有的内容准确性/非法结构失败约定，先建立两端普通格/公式及合法边界、非法负值、上界与非整数控制；首版窗口测试故障、第二次SQLite I/O环境故障分别保留独审意见，在未改产品上以修正后同版测试重新取得可信8失败/16通过红灯。

只在真实共享表索引前检查非负及表长上界，缺失缓存与其他类型校验不变。同版24项绿灯、原XLSX/公式缓存/日期更新/表格31项回归及新上下文独立绿灯均已登记，Local/Hub独立wheel构建且parser成员逐字相同。该补充限定为窄修复；先前81项完整场景意见保留其真实版本，最终需恢复完整匹配并按变化路径重核适用性。平台执行保留实际HEAD，新叶子需按当前三平台源码测试/发布包验证；不把旧平台结果改称新代码执行，不授R008或合并。


### 2026-11-30：按创建身份核验 Windows 验收进程清理

257跨系统验收在最终清理失败：实际任务主进程已被taskkill终止，但CIM只保存PID列表、旧断言首次见另一PID仍在就中断，缺创建身份、最后端口和主/清理异常的独立记录。完整失败原件保留，不能确认历史运行时根因为产品残留、PID复用或退出延迟。修订仅作用于任务控制器/观察器，不改SMM产品权限、内容流程或服务。

Windows前景控制器在就绪时登记完整CIM创建身份，停止前更新并保存父链、创建UTC ticks、程序/argv原字节；排除比当前父身份更早的历史子PID。角色和已登记子身份保留到真正清理确认，launcher先退也继续核已知子进程；倒退/缺失的创建信息、查询失败均按未知处理。初次登记处于原就绪40秒期限内；停止时的身份更新、停止命令、所有身份及端口观察使用同一原15秒截止及剩余等待；不另加10秒，把每轮失败及全部端口保留，只有明确连接拒绝算端口关闭。X接收另分别保存业务完成、业务异常和清理异常，证据写失败以原异常及补充notes暴露，不声称已持久保存。

先保留v1六项独审needs_revision反例，再修正退出判断、角色丢失、总预算、端口未知/异常和主异常保留；v2 Mac候选有效。真实Windows进一步发现1秒端口正控不成立：不同已关闭loopback端口在0.1/1秒返回10035未知，在3/5秒返回10061（本次约2.05秒）；不推出固定OS延迟或具体内核/防火墙原因。改为单次连接使用原共同剩余时间，仍不将10035算关闭；新增精确15秒余量反控可拒绝旧min1函数。最终Mac10通过/1个Windows-only跳过及设计复审有效；真实Windows组件11项通过，另实际venv launcher→解释器→HTTP子进程的独立PID/CIM及同一15秒内停止/关闭端口已经执行，正式独立执行复审另记录。两次附加私有校准runner故障均保留，不归类为产品失败，未让其替代真实业务。

将清理校准加入已有七份workflow的八个早期观察器步骤，保留原网络/追加/reader检查，先在对应OS跑同套控制，再准备昂贵依赖和业务。Admin/session0的家庭机纯组件不替代实际标准账户X/E或LocalService H；提交后按冻结控制器重跑真实Windows标准账户X，并保留原失败、实际HEAD与所有原件。各旧平台证据及新产品叶子适用性分别核对，最终平台/原件聚合与R008仍待完整独审，不自动合并。


### 2026-11-30：补齐SCM活任务标记读取与完整用例

48cbff8实际SCM H1–H5流水线仍失败，完整2225份原件及409项实际源绑定已认证并独审；两个真实LocalService OCR PID读取active.json报不存在，同创建身份分别在约32.577/24.441ms后完整采证成功。最终停止在观察错误列表断言；底层打开/ReplaceFile时序无系统轨迹，不认定唯一根因或已证产品缺陷，不把随后成功回填旧H通过。原失败及当轮真实身份、AID、任务终态/清理证据完整保留。

只增强测试控制器document_formats_scm_formats的monitor_ocr：统一使用既有read_live_json共享读，不阻止写方替换。每个原OCR身份使用一次1秒观察截止，逐次fresh核OCR/worker/service创建身份、父链、worker命令/AID，保留每次失败读及完整lease内容；lease中的token、worker/controller PID与ctime、两Job kernel ticks和atomic标志必须匹配真实采样。完整错目标/坏JSON不得通过重读洗成正确；仅同任务初始gateFalse可等下一次监督反映，仍使用同一截止，证据写入或确认超时失败。正常已退出的发现目标不获身份样本，不以退出作采证成功，不改产品任务预算/权限/状态/正文。

候选v1先保留Job/controller错误反例及真实monitor调用层未覆盖的needs_revision意见，再补完整绑定与两个OCR目标的真实monitor/reader/RPC控制。新集成控制实际截获callback覆盖observed集合的观察器错误，保留8失败/26通过/2跳过及冻结源码；修正回调名后同版34通过/2个Windows-only跳过，独立反控可拒绝删闭包、吞错误、隐藏RPC错误及误把正常退出记错误。SCM早期前置另跑既有live_json两Windows句柄正负控制和新SCM lease模块，先过真实共享/拒读语义再准备昂贵服务；提交后重跑完整真实Windows SCM，由另一Reviewer核当前原件。候选Mac通过不代替Windows/H通过。

完整用例恢复v24曾漏普通非公式共享值的非法索引义务，保留design需修订；在原SC3三个checks内并回两创建端非公式值/公式缓存的非法与合法首末项，关联已审24项索引测试和31项原回归，其余82条自然用例与原三表/更新/日期义务不变。v25来源准备复审READY，不授执行；后续以最终代码刷新所有实际owner绑定和当前资格，不把旧81项阶段意见自动当当前通过。最终SC12两聚合及R008继续待核，不合并。

### 复审补充：公式、配置和网页反馈

完整 PR 独立复审新增四项实际问题，保留原提交/失败证据，先以真实两创建端公共入口取得业务红灯，再按同版测试实施窄修复。共享公式改为按引用词法区分工作表限定、结构化引用、整行/列和真正的A1引用；首版漏处理合法交集，保留独审需修订及两节点真实失败，再修正立即相邻的函数括号判定。公式测试18项及57项回归通过，已取得独立绿灯。网页补齐公式/缓存详情及可见的缓存可能过期、不重算说明；空内容成功不计上传失败，实际浏览器两端红/绿及原表格/上传回归均单独保存和独审。

配置编辑后的无变化路径刷新保留原已发布采集/处理及旧引用，显式重处理才冻结新配置。真实ready/partial两端四节点及7项回归通过；首次套件被原生外层默认60秒截断的事实保留，改用支持的300秒仅影响整套控制器等待，不改产品单任务预算。额外交叉边界复核确认，共享capture_metadata同时供受管上传使用，另一连续来源可能让新submission复用旧结果却携新profile摘要。新增专门TDD，将复用上下文限定为无变化来源刷新；明确新上传必须建立新CID/AID，原提交幂等重放仍复用其合法回执。该补充分开记录，不能用先前四节点绿灯认领未覆盖的上传分支。

### 复审补充：真实服务重启后的网页认证连续性

fbe026e真实SCM原件核验发现，旧控制器重启后新建页并重新选择凭据，只能证明旧引用和新认证可用，不能证明H3要求的无需再次选择凭据；三平台共享该方法，均补同一边界。保留旧平台原件及其具体已验证范围，不把原流水线绿色扩大为完整H通过。

测试控制器在实际Hub服务停止/启动前后保留同一浏览器page/context和window标记，分别要求该页真实认证search/read/original完成；reload/reselect/替身页不能通过。初版另要求保留File对象，这项观察假设已由下述真实生产页面和三OS原件证伪；最终方法允许认证后清空FileList，只绑定原输入节点和后续change事件，不增加产品凭据保留要求。首候选真实replay组合遇到同步Playwright与asyncio及第二驱动冲突，保留独审需修订、两项实际集成失败；修订让其他浏览器借用同一驱动，只有保留驱动时stdio在独立线程执行。8项真实Chromium/HTTP及stdio集成校准和不同上下文独立候选复审通过，只授方法校准，不授OS/H/R008。

将原8项和新增真实生产页面2项，共10项校准加入SCM/POSIX真实浏览器安装后、业务前步骤，原件写入已有完整collector的工作目录；原服务安装身份、任务预算、全文/全表/原件、故障恢复和清理断言保持。提交冻结版本后执行真实Windows LocalService、macOS launchd、Linux user-systemd全套H1–H5，再由另一执行Reviewer核完整原件与实际同页轨迹。最终恢复完整83条目/80TC/145检查的当前匹配，逐变更路径判断历史原件适用性，补齐SC12及独立需求和PR结论；不自动合并。

### 3f18完整预审补修与实际平台失败

干净上下文按完整PR模板审阅base..3f18及实际原件，新增三项产品P2和一项测试方法P1。三OS真实H原件均独立确认已认证页面因FileList已清空而触发旧观察器前置错误，最终同页重启读回未完成；此前已到的安装/处理/活跃OCR恢复与真实清理单列保留，失败不改判。新方法只绑定同页/context/window/输入节点和之后的重选事件，允许产品清空选择框。新增实际生产Hub页面正/负控制：认证后输入空仍能同页调用，重新选择同token后再清空仍由change计数拒绝；旧8控制不删。10项本机校准及新上下文候选复审有效，仍须冻结新版本重跑真launchd/user-systemd/SCM完整H并独审。

产品补修按既有SPEC B2/B3/B6/B8实施：OCR布局支持完整单列及页面占比小的清晰表，同时以不完整内边界、框形汉字和单格带文字框作几何回归，防止列数放宽后猜错结构或损伤普通正文；两端Web按实际显示源行映射rowspan，保持稀疏行、明确窗口和源跨度信息；纯结果验证补已知header_rows的类型/行号范围，坏认证包在替换前拒绝，缺省/空/有效行仍正常，不改变Hub只消费声明结构、不重解析真假边界。

新TDD先在未修产品上保全可信红灯并独立登记，再统一改产品并取得同版绿灯和适用回归、新上下文绿审。表头初版缺原包采证的限制保留，最终采证新增全部初始/下一版/实际发送raw与canonical包后重取同版红。Web首版错误inclusive端点的needs_revision保留；修正后完整八节点实际4失败4通过，但50MiB采证超单次25MiB，保留blocked记录。最终以同一冻结测试按Local/Hub两批（各四节点）正式执行，使用真实滚入表格后的viewport原图及未截断trace；两份窄红绿联合才覆盖本轮两端，不累加冒称整TC通过。任何输入/行为无关的采证修订均记真实执行版本、原失败和边界。

本轮新增测试通过source C1自动选择，并将实际生产页面校准加入两H工作流。完成后重新构建双包，刷新完整83/80/145自然用例及实际owner摘要，逐当前代码路径核旧原件适用性，补必要平台/完整原件及独立R008/PR结论，更新PR后保留未合并。

### 复审补充：接收的合并续格结构

实际认证ASGI诊断确认：带独立非空文字的单元格可借`merged_into`跳过跨度校验，commit和发布均成功，随后命中搜索因缺`row_span`返回HTTP500。沿用SPEC B1结构校验和B2合并格不复制文字的既定要求，新增正式双目标拒绝测试及None/空串合法续格无跨度对照；保留合法v1/v2完整搜读和原件、接收零重处理守卫。只拒绝自相矛盾的非空续格，查询上下文从真实主格获取跨度，不要求合法空续格补造跨度；旧已保存异常结果不可冒充有效。认证ASGI范围明确，不替代socket/TLS、其他平台或整体验收。正式红、绿、回归与独立意见分别保留，不用诊断脚本冒充正式通过。

### 已确认表格缺陷的修复与同版回归

扫描网格不再要求至少两列或占页面八分之一宽；连续外框与行界、内部残缺竖界、边框外独立墨迹共同判定，排除把部分合并隔线折成单列或把田回日口当表的已复现反例，保留清晰薄框单格。OCR处理档案pipeline标识升至v4，避免实际算法变化仍冒旧处理配置。宽/窄单列与两列对照的两创建端六节点均实际处理，逐普通/全局双目标核正文、全部格、位置、搜索、表与原件；6项主测试和14项几何/真实中文OCR/混合及复杂PDF回归通过，窄范围独立绿审已登记。

两端Web表区用实际显示的源行计DOM rowspan，源跨度和属性详情保持真实源值，空续格不重复造主格。稀疏/密集与两种源空格表示分别四节点每端，主测试两端各4通过、另各2回归；每端完整原始截图32份/trace4份独立落盘并分别复审，不合并超过单次证据上限。另当前旧Webviews/反馈12项整体回归通过；首聚合采集同名trace被后续节点覆盖，仅保留末节点，完整逐项原件改用既有source_suite.item_evidence隔离目录复跑，保留首聚合记录及限制，不以摘要冒原始请求。

接收结果的header_rows只允许缺省或表范围内整数列表；bool、浮点、标量、null及越界值在发布前拒绝。非空伪合并续格明确拒绝；合法空续格无需补造跨度，检索上下文只认实际主格。表头14项及25项结构/绑定回归、合并续格3项及20项表头/上下文回归均已实际通过，独立绿审分别登记后才认窄修复完成。

原生SC7最后设计合并N5义务后，旧N4绿请求因设计不是当前版在执行前被拒；保留此工具阻塞，不算产品失败。用最新完整设计、同一未改测试与命令，在实际旧3f18产品字节上重取N4红v4，七文件修复字节无损保存并finally恢复；首红审登记因产品已修而被拒，保留该记录，再于短暂实际恢复旧绑定期间登记独立重发意见，finally恢复固定修复字节后执行正式绿。无修改历史意见/目标，也无借另一个版本代码冒同版执行。

### 完整来源准备 v29 复审后的补正

v29保留83条目、80个唯一TC与145检查，已列3575绑定字节相等，但独立复审确认缺实际产品owner：41个已改src中30个未列，包括接收与检索真正消费的document_results、Hub接收桥、解析/worker/协议实现；另缺提供认证请求、4xx断言和完整状态比较的World辅助文件，以及兼容用例真正依赖的005/Vibe辅助。保留v29需修订意见，不把已列文件总数当完整性依据。

v30对每个场景绑定当前受版本控制的全部产品src，并沿所选测试/脚本的本仓库实际导入补齐传递提供者、conftest原件采集器及构建/依赖声明；逐一核本PR41个实际产品变更均纳入，明确列入document_results、processed_documents和hub_document_helpers等实际消费位置。自然用例、原验收检查与产品行为不变。新增绑定只用于核对最终证据对应代码，不能由准备完成推导业务通过；新匹配与完整独立候选复审分别留存，再继续原件适用性和最终需求判断。

### 复审补充：合并指针结构和跨表头显示观察

真实 HTTP 与生产网页诊断确认，空对象/空数组在 Python 与 JavaScript 中真假不同，能使接收的非空格在网页被当成续格隐藏。修复共享结果校验：保留旧普通格的 null、空字符串、false、零等无标记表示；非空续格必须使用从1起的整数坐标对象，目标为存在的真实主格且跨度覆盖续格，续格不能另带独立文字。只验证声明结果内部结构，不重新解析原件，不改变创建端处理归属或同步授权。真实空主格和合法 None/空串续格继续接收。

以冻结的24项双目标公共接收测试记录可信红灯并独立复审，再修改校验器；绿灯实际执行此前负例未到达的两目标拒绝、两份旧快照/引用/全文/全部表/原件保持，以及合法下一版发布。另用已准备真实 OCR/Chromium 的48项扫描单列表、稀疏合并显示、表头、续格和接收验证回归；按每个 pytest item 隔离采证目录，避免同名 trace 或源包覆盖。原48项中17项仅保留JSON/输出的限制照实记录；另原样补跑这17项，在原Receiver.begin前只观察保存最终传输包，保存102份真实DOCX/规范结果/声明，转调原方法，不修改输入或断言。补证与原绿灯分开记录。旧774提交的五项窄绿灯保留实际版本，不能改名为新提交实测。

三OS服务失败原件显示，同源跨度2的表头在一个已显示源行中可合法显示为DOM跨度1；旧测试误将两个数字强制相等。改按各行组实际源行和列窗口核有效显示跨度、可见格值/位置/源详情，并在全部点击结束后用同一视口快照核表头与正文共同列边界。20项校准包含生产两端普通/全局独立资料、Word跨行表头、稀疏XLSX和横向截窗；移动整块表头80px、正文单格错列和源详情损坏必须拒绝，恢复后必须通过。生产页面允许认证后清空FileList，仍绑定同page/context/window/输入节点及后续change事件。校准只授观察方法可用，不代替真实OS服务、重启和清理；提交冻结后重跑SCM/POSIX及受影响生命周期，保存原失败而不回填通过。

完整83条目/80TC/145检查的来源绑定，补齐动态 pytest 子进程、stdio worker、读入编译的旧CLI和实际 glob 选入的测试；冻结 Git 中 src/tests/scripts/.github 的全部相关源文件并刷新自然语言用例文本与摘要。源文件绑定仅声明版本适用性，不能代替业务执行。继续完成最终平台原件回收、逐用例独立复审、SC12两聚合和R008判定，再执行干净上下文PR审查；不自动合并。

### 复审补充：有客户端连接时的 Hub 关停及验收重试清理

564版本真实 Windows SCM 本轮已完成表格检查、同一认证页重启前读回和凭据连续性检查的前段；最终在 H3 的真实 `hub disable` 等待25秒超时，重启后半段未到。全部83个已记录HTTP请求都已在停服前200结束，日志包含等待连接关闭，但缺逐行时间与当时socket状态，不能唯一断言原现场的阻塞来源。另独立确认重复停止时查询已消失PID的 NoSuchProcess，以及校准目录包含长完整测试名导致 icacls 失败、临时账户完整清理回执未生成。保存主失败、两个清理错误和实际服务最终删除等已证范围，不由后续成功覆盖。

先在未改产品上运行任务自有源代码诊断：直接调用 `Hub.server()` 的真实TLS子进程，正常请求完成后关闭peer约0.305秒退出；保留原始TLS peer时27秒仍活着，关闭peer后正常退出。此诊断不是浏览器或真实Windows服务复跑。随后将正常标准库 `HTTPSConnection` 的池连接冻结为窄TDD：两独立Hub ID/document_epoch，已读完整认证响应的保留连接与正常关闭对照，停止信号与SCM一致。v1在运行前因manual匹配被工具阻塞；v2新测试误读不存在的archive_id字段，保留两项KeyError测试故障，未计产品红灯；v3改为真实document_epoch后在原产品重新取得1失败/1通过的可信红灯并独审。红灯held首目标超25秒，第二目标未达；绿灯两状态的两目标均实际达到。

只在 `src/smm_hub/hub_admin.py` 的真实服务工厂配置10秒HTTP连接/请求优雅收尾，为应用和文档清理留出时间；保留既有CLI25秒停止等待和所有文档任务预算。显式停止仍触发原文档停止事件，不能靠验收先关保留网页或重新选择凭据通过。该修复针对已复现故障类，不将组件诊断冒充旧Windows现场唯一因果。2项同版源TLS绿灯和原31项逐用例回归已实际通过，窄绿审已独立登记；最终36项校准另有完整原件和方法复审；真实服务仍须在提交版本上复验。

验收控制器 `document_formats_scm_native.py` 在调用可能失败的停止操作前保留已登记PID和创建时间，只有已有登记时才容许重试发现root已退；所有已知子身份仍按原8秒期限核退出，未知初始root、AccessDenied及PID复用继续拒绝，成功保存清理证据后才清空旧树。首版8项方法控制在旧控制器2失败/6通过，修复后8通过；独立候选复审随后发现真实父类成功停止后会清空service_pid，原mock返回值漏掉该状态，保留needs_revision。第二版直接执行真实父类RPC状态转移，补停止后子检查/保存失败重试、初始None、拒读后旧登记失效和独立保存名控制；12项在首版4失败/8通过，后另以根查询拒读反控取得实际失败，再修未知状态失效标记。最终13项通过，完整登记的root PID/创建时间专用于重试，绝不将None解析成维护者自身；未知新采样使旧完整资格失效，保留原8秒后代观察期限，逐次证据文件名独立。上述模拟OS身份不冒充真实SCM。校准资料用完整nodeid的短ASCII摘要作目录名，原case和预期仍保JSON/轨迹，不改变授权或业务断言。增加长共同前缀的唯一/稳定/短名控制；共享carrier共36项，由三OS原生服务workflow在昂贵业务前运行，同一套输入、身份观察和拒错规则保持一致。

新增实现/匹配位置：`tests/document_formats_hub_shutdown.py`、`tests/test_document_formats_hub_shutdown.py`、`tests/test_document_formats_scm_stop_retry.py`，以及原浏览器校准与共享carrier；同时保留未改的原始红/绿测试来源。停止控制文件在原keep清单遗漏的限制照实保留，后续按真实源路径与SHA逐字保全红3份、绿及原回归8份、最终36校准4份stop.json，独立审计与原文件核对，绝不回写正式target或伪称原附件已包含。

构建两发布包并逐字核包内实际修复；提交冻结后执行36项各平台校准和完整Windows SCM/macOS launchd/Linux systemd H1–H5、同页重启与全部清理回执。根据实际叶子/输入和平台边界评估其他已完成回归适用性，保存真实HEAD，不改名旧runtime。恢复完整83条目/80TC/145检查的来源匹配与独审，补齐当前用例、SC12两聚合、R008判定和干净上下文PR审查，再更新PR；不自动合并。

### Windows 停机源组件的测试身份补正

0c74真实Windows SCM任务在业务前36项校准中，34项通过，两项新增TLS停机组件在alpha就绪前退出；原server.stderr首先明确拒绝手写测试根的所有者，后续DACL检查尚未到，未取得实际owner SID，不能据此宣称具体ACL错误。夹具手工mkdir并写完整hub.json后直接调用Hub.server，遗漏现有Hub.setup的Service.preflight/protect_state。保留该次真实失败、完整原件和独审，不计产品红灯，不授H1–H5。

只修测试准备：在Windows管理员为本用例新建的独立state中先调用现有Service.preflight/protect_state，再写证书、凭据和数据库；不修改产品ACL、所有者校验、服务身份或计时。Windows普通账户C1不具备这项受管服务准备权限，明确将这两个组件节点记为不适用并保留skip理由；不能算它们已通过。SCM管理员校准仍必须实际完成相同两节点、两独立Hub目标、保留/关闭池连接对照及全部36项且零skip，最终逐项聚合须核同产品与同测试源原件，不以C1 skip或外job绿色代替。Mac/Linux继续执行这两节点。所有H1–H5真实原生业务义务不变。

后续TLS采证清单补入实际stop.json，原正式红/绿及旧校准附件遗漏的历史与后补独立保存记录均保留，不回写旧target。根控制器一次忘设已有Chromium目录造成15通过/21skip，carrier按原规则拒绝ready；只补执行环境后，新目录36项实际通过且来源前后不变。这两次仅是源Mac方法调试，Windows权限修订必须以新提交实际SCM校准及完整业务结果独立复验，不由本机通过推定。

### 2026-11-30：PR #43 增量收尾

沿用 `AT-SMM-008` 和已确认 SPEC，不创建新验收、不更改支持范围。先读回旧83条目/145检查、源码/安装E1/服务H/跨端X/最低版本及原件独立意见；保留其实际代码版本、输入与限定范围。新版验收工具、重新登记ID或无关文字变化均不构成整批重跑理由。旧矩阵不自动成为本轮新代码的整项通过。

本轮按真实五项复审反例分批处理：

1. **恢复后的原件身份**：在 `document_snapshots.py` 建立文档行生命周期的快照关联清理，兼容旧版已留下的孤立元数据；不可变已发布字节继续保留。读结果、列原件资格时校验捕获归属、当前原件及结果摘要。新增 `test_document_formats_recovery_identity.py`，经真实 Hub CLI 恢复，两独立新TXT实际复用旧投影行号，核正文/原件信息/下载拒绝、旧引用失效、自有DOCX不被误清、重新允许的处理结果正常接收。内部损坏测试与旧版孤立状态准备单列为防御检查，不冒充日常用户操作。
2. **表格主格重叠**：`document_results.py` 以声明矩形的扫描线验证，时间按单元格数量O(n log n)，不展开总行列。新增 `test_document_formats_overlap.py`，在同一零解析观察器下拒绝两目标四类坏包，逐份核旧整套不变，再正常发布合法V2；大尺寸稀疏/相邻主格及合法续格为正控。
3. **Word hMerge**：`document_formats/word.py` 将restart/continue及省略val的物理单元组成逻辑主格，与gridSpan/vMerge组合；保留续格文字及其物理来源路径。定位增加可选 `source_paths`，纯结果验证及检索定位支持该兼容字段。`test_document_formats_hmerge.py` 核两独立输入、空/非空续格、跨度、组合纵向/嵌套、真实Local/Hub创建端采集、检索、表视图及原件。不以这些源级调用宣称重新执行了原生服务或网页几何矩阵。
4. **本机帮助**：只补 `documents reprocess --help` 的同项id/retry_target取值指引；核真实帮助及剥离呈现参数后的AST一致，必填项/类型/默认/分派不变。
5. **JBIG2扫描PDF**：保留已证失败和固定guard，不把部分合法扫描PDF静默排除。有限设计复核发现现有PDFium公开API不能计量内部region/symbol/Globals的累计展开；最终位图预留或1GiB树RSS不能代替B9解压额度。该项停止于有界解码方法缺失；继续实现前需提出覆盖内部解码的预算回调、可证明预界或受控解码器，再做像素/掩码、字典归属和限额控制。不反复重跑合法样本来代替这项证明。

执行与证据：先保存新增业务反例红灯并独立复核；局部测试错误保留历史，校正真正原因后只重跑受影响测试。本机以 `scripts/acceptance/document_formats_incremental.py` 首批执行60项受影响源路径、加入独立组件后执行103项，复用已有逐用例采证器，保存两份输入/规范结果、真实CLI/认证HTTP观察、下载原件、JUnit、实际源码/测试摘要及依赖版本。三平台同一候选复用 `document-formats-source.yml` 的显式 `incremental=true` 调度跑定向源路径并保存独立原件；常规Test packages继续承担构建与其既有回归范围。定向批次不认领JBIG2、真实服务身份/权限或完整E/H/X重验。原件只在独立复审后形成对应范围结论；历史材料只有其版本/依赖/原件确实变化才局部失效。最终PR分别列通过、失败和未验证，保留R008未满足及不合并/不发布状态。

增量组件复核补充：Snapshots也被独立字节暂存组件使用，尚无documents表；触发器仅在文档表建立后安装。已用原有processed_acceptance七项真实复现缺表回归，修复后加入原有transfer_recovery_controls一并回归，其他有效意见保留。本轮新增独立workflow在未入默认分支时无法调度，改为上述已有workflow增加显式窄入口；原自动全量路径不变。

### JBIG2判据解释修正与有限实施

独立边界复核v2撤销上节对C1的过强停止条件：SPEC的PDF流解码输出额度不等于所有codec内部工作区累计。JBIG2最终1bit样本、Globals去外层滤镜后的流输出按原计量；内部符号/区域位图及Gray8转换是工作区，仍受1GiB树RSS/300秒/256MiB临时空间监督。不新增native逐分配回调要求，也不把所有image/Globals追加为页内容32MiB。原v1判断保留历史，以此修正为准，需求和预算均不变。

新增worker内隔离图像路径：只构造固定白名单PDF字典，含已先核尺寸并预留输出字节的JBIG2数据，以及已由原guard处理外层滤镜的Globals；不复制原PDF对象图/掩码/动作等。临时mask及中性Decode仅用于取出无调色板Gray8，再还原packed1bit样本，原图Decode/Mask/SMask在最终受控中间材料恰好应用一次。原件不变，原任务监督/排队/网络禁用均沿用。新增两份非对齐、非对称合法合成源的像素/极性/遮罩红绿与额度、尺寸、字典错型/循环控制；真实两创建端监督OCR后项目检索/全文/原件及既有字典样本窄验证，按实际差异执行三平台组件，不重跑未变四修复或原生身份矩阵。独立复审真实结果后再收口，不用早期原图预检失败冒充业务红灯。

### 2026-11-30：增量收口的执行与停止点

五项已证问题的局部实现/验收已完成：四修复以c148221三平台各103项及不变的15个关键文件保留意见；新增PDF路径以ce620d1三平台各44项、两包实际成员及Hub-only安装控制补齐，均零跳过并有独立复核。最新常规包CI run 46385313491三平台成功，Linux/macOS各1011通过220跳过，Windows1008通过223跳过；跳过不认领业务通过，旧E/H/X/MIN等材料按其真实版本和依赖范围继续保留。原83条/145检查不为新技能、ID或纯记录变化重建/重跑，native旧Git资格门禁与累计业务事实分别报告。

最终材料为 acceptance-incremental-20261130.md 及 evidence/incremental-20261130.json；原始ZIP/JUnit/包日志和局部独立意见留在本任务私有证据目录，公开索引只列脱敏版本、数量、原件ID/SHA及限制。完成累计独立PR审查并将实际结论写入PR后停止，不合并、不发布、不升级日常SMM。纯证据收口提交不改产品/测试/driver/workflow/依赖，沿用上述实际执行代码，不为记录版本重启80分钟矩阵。
