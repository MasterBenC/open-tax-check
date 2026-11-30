# OpenTaxCheck｜开源税务健康检查

OpenTaxCheck 将确定性的 Python 税务规则引擎和宿主 AI 税务项目助理结合起来，用于中国内地企业和香港公司的**对公**税务健康自查。宿主 AI 负责理解资料、向客户追问和解释结果；Python 负责来源绑定、金额、期间、勾稽、规则、状态和交付。报告不以税务专业人员批准为生成条件，但不替代涉税鉴证、专业税务意见或纳税申报结论。个人港美股券商流水、个人境外 FIFO、香港薪俸税和个人 CRS 补税不属于本项目范围，请转交 `crs-report-generator`。

## 一句话安装指令

把下面这句话直接发给支持 Skill 的 AI 智能体：

> 请从 https://github.com/MasterBenC/open-tax-check 获取最新版 OpenTaxCheck，把 `skills/open-tax-check` 安装到你当前智能体的 Skill 目录，在该仓库根目录以可编辑模式安装 Python 包（`python -m pip install -e ".[excel,report]"`；本包尚未发布到 PyPI，不要从包索引安装它），再运行 `python -m playwright install chromium`，并在处理客户资料前执行仓库自带的离线宿主回放和完整虚构案例验证；不要替客户确认经营事实。

当前官方安装源是上述 GitHub 仓库，Hermes 可直接从该地址获取；Codex、Claude Code、Qoder、OpenClaw、WorkBuddy 等请按各自宿主当前的官方 Skill 安装机制导入该目录。OpenTaxCheck 尚未在其他智能体商店正式发布，不要把第三方转载或同名条目视为官方版本。需要手动安装时运行：

```text
git clone https://github.com/MasterBenC/open-tax-check.git
cd open-tax-check
python -m pip install -e ".[excel,report]"
python -m playwright install chromium
```

## 当前版本范围

当前开发版本为 **OpenTaxCheck v2.0.0**（中港对公双法域）；此前的 `v1.0.0`、`v1.1.0`、`v1.2.0` 已通过 GitHub Tag/Release 公开发布。v1.1.0 起的远端 CI 已在 Windows、macOS、Linux 与 Python 3.11–3.13 组合上通过：

- 香港对公引擎覆盖利得税两级制、FSIE、中港股息 DTA、企业 CRS 分类、2027 年 AEOI 登记提醒和 2025/26 一次性宽减；
- 新增 `hk-check` 子命令，输入结构化 JSON，输出客户可读的中文风险报告；
- 中国内地企业体检的既有 Python API、CSV/Excel 流程、JSON 字段和单元测试保持兼容；
- `.xlsx`、`.xlsm`、`.xls` 可进入安全盘点层，程序会记录文件哈希、工作表结构、有限表头信号、候选角色、公式/合并/隐藏信息和资料覆盖矩阵；
- 唯一、可见、高置信且不含隐藏数据的工作表才可自动选择；其他情况进入 `needs_sheet_selection`，由复核人运行 `select-sheet`；
- 隐藏工作表不得自动选择；选择含隐藏数据的工作表时，隐藏行必须明确选择 `include` 或 `exclude`；
- CSV 和已确认映射的 Excel 都支持业务行标准化、凭证借贷平衡检查、试算平衡表勾稽、首批确定性规则、语义候选和内部 Markdown 草稿。
- 常见资产负债表、利润表、现金流量表和纳税申报表可解析为严格来源绑定合同，并执行实体、期间、币种、单位、报表内部和跨表勾稽；强制勾稽失败进入 `blocked_data_quality`；
- 自助案件状态、中文补件任务、客户确认和受影响税种增量重跑可持久化恢复，宿主不能自行把案件改写为已完成。
- 安全压缩包（ZIP）输入会拒绝路径穿越、链接、重复成员、加密成员、压缩炸弹、过深目录、Windows 保留设备名和缓存篡改，并支持同一案件安全重跑。
- Fengniao 企业信息和云 OCR 已提供 provider 合同、授权边界和正式离线 provider 回放；仓库不内置真实网络传输或客户凭证。
- `--complete` 完整虚构案例覆盖 2023–2026 的序时账、试算平衡表、三张财报、四类申报表、PNG/PDF、客户冲突确认、工作底稿、报告和证据包。
- Codex、Hermes、WorkBuddy、扣子、Qoder、Claude Code、OpenClaw 已提供 host-neutral 离线合同回放，并分别校验不同的目标布局与发现标记；这不运行任何真实宿主，真实宿主运行时验证仍 pending。

Excel 映射提案在明确执行 `confirm-mapping` 前始终不生效。未经结构化导入的资料仍标记为 `present_unparsed`。AI 智能体优先使用自身 OCR/视觉能力，本地离线 OCR 为可选后备；真实联网 provider 仍需宿主环境单独验证。

当前 `main` 另含未发布的客户报告 v3：正式客户报告只提供固定版式中文 PDF，HTML、Markdown、工作底稿、机器快照和证据包仅作为内部审计产物，不提供 Word。v3 已在 Windows 与 Python 3.12、3.13 完成本地 Chromium、完整回归、构建和隔离 wheel 验证；Windows、macOS、Linux 与 Python 3.11–3.13 的远端 CI 验证已通过。公开路线不代表已经交付的能力，详见 [docs/roadmap.md](docs/roadmap.md)。

## 工作方式

1. 初始化案件并明确实体和检查期间。
2. `inspect` 安全盘点 Excel/CSV 输入，生成输入清单、工作簿清单、选表候选和资料覆盖矩阵。
3. 仅在自动选择条件全部满足时接受工作表；否则按 `state.json` 的 `next_action` 人工选表，并记录来源哈希、sheet、表头行、隐藏行决定和 schema 版本。
4. 映射提案必须由复核人确认并绑定来源；随后才可运行标准化、勾稽和规则。
5. 勾稽通过不表示不存在税务风险；所有 finding 仍须专业复核，且未解析资料会保留在覆盖矩阵中。

命令形状、状态与退出码的完整对照表以 [`skills/open-tax-check/SKILL.md`](skills/open-tax-check/SKILL.md) 为准；Excel 进入细节、税种规则包、逐层核对流程与首次对话示例分别见其 `references/cn/excel-intake.md`、`tax-packs.md`、`professional-review.md`、`example-dialogue.md`，本文不重复。

### 经营场景税务风险地图（`case-guide/v2`）

客户引导先用第一次 `case-guide` 取得 `message_zh`、欢迎语和 `profile_questions`；第一次返回的 `document_groups` 可为空，不能当作动态资料清单。收齐五项基础档案后调用 `case-start`，随后必须再次调用 `case-guide` 取得第二次 `case-guide/v2` 动态引导。机器字段 `scenario_id`、`fact_key`、`question_id`、`group_id`、`active_scenarios` 仅供宿主控制，不向客户直接展示；客户仅看到实际存在的中文字段：`message_zh`、`scenario_questions.question_zh`（如实际提供 `help_zh` 才展示）、`document_groups.title_zh`、`items_zh`、`applicability_note_zh`、`privacy_zh`、`disclaimer_zh` 等。五类导航场景是：收入与流转、成本费用、资产与不动产、合同及特殊交易、人员、股东及关联事项。

场景命中不等于税种适用；AI 智能体不得替客户确认经营事实，只能展示问题、整理客户原话和证据。六个英文内部值是接口状态码：`executed_clear`=已执行且未见异常、`executed_risk`=已执行需关注、`awaiting_evidence`=待补资料、`received_unparsed`=已收到待解析、`not_applicable`=不适用、`not_performed`=未执行；宿主只展示中文字段/文案，不直接展示代码。待补资料、已收到待解析和未执行均不计入已执行或已通过，当前资料下未发现异常也不表示无税务风险。

第一版场景地图关联五个固定交叉核对 ID：`BOOK-FS-REV-001`、`FS-VAT-SALES-001`、`BOOK-VAT-OUTPUT-001`、`FS-CIT-REV-PROFIT-001`、`BOOK-CIT-BE-001`。外部清单中的未核验条目只能作为询问型候选；100+ 清单不能自动变成税种适用、税率、风险或结论，文档不声称已覆盖 100+ 自动规则。升级 OpenTaxCheck 包可获得新版场景目录和已核验规则，历史交付保持只读。

## 香港对公税务体检（`hk-check`）

香港侧是独立的确定性引擎，位于 `src/open_tax_check/hk/`，只使用 Python 标准库，金额和比例统一用 `decimal.Decimal`，不接受 `float` 计算税额。它覆盖利得税两级制、关连实体唯一提名、2025/26 一次性宽减、FSIE 各类收入、中港股息 DTA 和企业 CRS 分类。

输入 JSON 使用字符串金额，避免二进制浮点误差；`profits_tax`、`fsie`、`dta`、`crs` 至少提供一项：

```json
{
  "company_name": "示例香港贸易有限公司",
  "profits_tax": {
    "entity_type": "corporation",
    "assessable_profits_hkd": "3000000",
    "has_connected_entities": true,
    "elected_two_tiered": true,
    "group_nomination_confirmed": false,
    "apply_2025_26_reduction": true
  },
  "fsie": {
    "is_mne_entity": true,
    "items": [
      {
        "income_type": "interest",
        "received_in_hk": true,
        "meets_economic_substance": false
      }
    ]
  },
  "dta": {
    "shareholding_percentage": "25",
    "has_valid_cor": true,
    "has_business_substance": true,
    "third_party_redistribution_ratio": "0",
    "dividend_amount": "1000000"
  },
  "crs": {
    "primary_business_type": "trading",
    "passive_income_ratio": "20",
    "passive_assets_ratio": "30"
  }
}
```

```powershell
opentaxcheck hk-check --input .\hk-request.json
```

输出为中文结构化 JSON，包含利得税、FSIE、DTA 和 CRS 分节、风险等级、判断说明和建议动作。香港报告只覆盖对公事项，个人薪俸税、个人境外券商流水、个人 FIFO 和个人 CRS 补税应转交 `crs-report-generator`。

## 快速开始

需要 Python 3.11、3.12 或 3.13。先建隔离环境并装包，本节后面所有 `opentaxcheck` 命令都依赖它：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[excel,report]"
```

装好后先做客户引导。面向客户时，AI 智能体先运行第一次 `case-guide`，展示返回的 `message_zh` 欢迎语，并按 `profile_questions` 收集企业名称、所在省/市、主营业务、检查期间和增值税纳税人类型；资料不需要一次准备齐，可以按引导逐步补充。再把这五项信息写入 `customer-profile/v1`，调用 `case-start`，随后调用第二次 `case-guide`：

```powershell
opentaxcheck case-guide --case .\cases\demo
opentaxcheck case-start --case .\cases\demo --profile .\customer-profile.json
opentaxcheck case-guide --case .\cases\demo
```

第一次 `case-guide` 只用于欢迎和五项 profile questions；第一次 `document_groups` 可为空。`case-start` 后必须再次 `case-guide`，第二次才返回 `scenario_questions`、`active_scenarios` 和按基础资料+已激活场景动态生成的 `document_groups`；数量不固定。机器字段 `scenario_id`、`fact_key`、`question_id`、`group_id`、`active_scenarios` 仅供宿主控制，不向客户直接展示；客户仅看到实际存在的中文字段：`message_zh`、`scenario_questions.question_zh`（如实际提供 `help_zh` 才展示）、`document_groups.title_zh`、`items_zh`、`applicability_note_zh`、`privacy_zh`、`disclaimer_zh` 等。条件清单只是询问资料，不代表已经认定契税、印花税或其他税种适用。推荐用宿主当前可用的前沿通用模型（需具备结构化 JSON 输出、文件读取和命令调用，例如 DeepSeek、Qwen、GLM、混元、豆包、GPT、Claude 各家的当前稳定版）；型号随厂商迭代变化，按宿主实际可用的稳定版选，不绑定版本号。模型只影响资料理解和对话辅助，不能改变税额计算、案件状态、证据要求或报告结论；缺少结构化 JSON 或工具能力时使用 `off`。

```powershell
opentaxcheck init --case .\cases\demo --entity "虚构科技有限公司" --period-start 2025-01-01 --period-end 2025-12-31
```

把不含真实客户信息的测试 `.xlsx`、`.xlsm`、`.xls` 或 CSV 放入 `.\cases\demo\input\`，然后运行：

```powershell
opentaxcheck inspect --case .\cases\demo
opentaxcheck select-sheet --case .\cases\demo --role journal --source aaaaaaaaaaaaaaaa --sheet sheet-0001 --header-row 1 --hidden-rows exclude --reviewer host:user
opentaxcheck confirm-mapping --case .\cases\demo --mapping .\mapping.json
opentaxcheck run --case .\cases\demo --ai-mode off
```

结构化财报和申报表由宿主 Agent 输出 `financial-statement/v1`、`tax-return/v1` 合同后验证；案件导入会从 `work/input_manifest.json` 重新绑定来源文件和 SHA-256，不信任宿主提供的路径、实体或期间：

```powershell
opentaxcheck validate-structured-document --kind financial-statement --input .\financial-statement.json
opentaxcheck import-structured-document --case .\cases\demo --source <source_id> --kind tax-return --input .\tax-return.json
```

`proposed` 只表示待客户确认；不确定的宿主 AI 输出不得进入税务计算，也不能自行升级为 `confirmed`。合同验证不证明申报正确、来源真实或税务处理适用。

### 可恢复的自助案件

准备严格的 `TaxCheckRequest` JSON 后，可让任一宿主 Agent 使用同一组命令：

```powershell
opentaxcheck case-self-check --case .\cases\demo --request .\request.json
opentaxcheck case-status --case .\cases\demo
opentaxcheck case-tasks --case .\cases\demo
opentaxcheck case-confirm --case .\cases\demo --input .\confirmations.json
```

### 高频账税交叉核对

完成选表、字段映射和账套规范化后，先由客户或明确授权的人员确认受控科目分类：

分类合同的 `reviewer` 必须使用 `human:<姓名或授权标识>`，没有显式人工确认声明时失败关闭；AI 智能体不得自行填写该声明。

```powershell
opentaxcheck confirm-account-classification --case .\cases\demo --input .\account-classification.json
```

系统固定执行五项高频核对：账套收入与利润表营业收入、利润表营业收入与增值税申报销售额、账套销项税额与增值税申报销项税额、利润表收入/利润总额与企业所得税申报、账套业务招待费与企业所得税申报。金额采用精确十进制；只有绝对差异不超过 `10.00` 元且相对差异不超过 `0.0001` 时才标记为容差内。金额差异属于税务风险提示，不属于数据质量阻断，也不等于漏税或应补税结论。

系统一次最多向 AI 智能体提供三项待补问题。智能体只能展示问题、协助识别资料和整理客户原话；不得选择科目分类、解释类别、修改阈值、伪造证据或关闭差异。客户提供可核验资料后，使用：

```powershell
opentaxcheck confirm-cross-check --case .\cases\demo --input .\cross-check-confirmation.json
```

解释必须绑定当前问题、检查编号、来源清单 SHA-256、确认人、带时区确认时间和当前案件中可核验的证据引用。纯文字解释只能进入“已说明、待核验”；只有带证据的有符号金额桥接精确等于原始差异时才能关闭该项。原始金额、原始状态和历史审计事件始终保留。正式客户交付仍只提供中文《税务健康检查报告》PDF。

私有恢复快照保存在 `work/tax-health-snapshot.private.json`；面向宿主的脱敏快照、中文补件清单和报告分别保存在 `work/tax-health-snapshot.json`、`work/customer-tasks.json` 和 `output/税务健康检查报告.md`。确认回写只接受问题标识、事实键、值、确认人、带时区时间戳和证据引用，不接受宿主提供的案件状态。前置账务或报表勾稽已处于 `blocked_data_quality` 时，命令拒绝生成正常税务报告。

补件完成后，可用 `opentaxcheck case-delivery --case .\cases\demo` 发布一个不可变的 `tax-delivery/v1` 修订。交付目录为 `work/deliveries/revision-0001-report-v3/`（实际编号跟随案件快照），正式客户报告固定为《税务健康检查报告》PDF；HTML、工作底稿、机器快照和证据包仅作内部审计产物。PDF 失败时不会发布修订或更新指针；历史 v2 目录只读保留。

`customer-confirmation:<question_id>` 表示宿主代客户提交的声明引用，只用于记录声明与问题的绑定，不是文件证据、签名或税务事实真实性证明；宿主仍必须向客户展示中文问题并保留限制说明。

`aaaaaaaaaaaaaaaa` 仅是命令格式示例，绝不是可复用的真实 `source_id`。必须从当前案件的 `work/workbook_inventory.json` 或 `work/sheet_selection.json` 读取实际来源标识，并在来源变更后重新 `inspect`。

若状态为 `needs_sheet_selection`，先从 `work/workbook_inventory.json` 和 `work/sheet_selection.json` 取得 `source_id`、`sheet_id` 和候选表头行，再由复核人执行：

```powershell
opentaxcheck select-sheet --case .\cases\demo --role journal --source <source_id> --sheet <sheet_id> --header-row <行号> --hidden-rows exclude --reviewer host:<复核人>
opentaxcheck inspect --case .\cases\demo
```

当前读取器尚不支持实际过滤隐藏行。含隐藏数据时，`exclude` 不会过滤后继续处理，而是阻断并记录 `hidden_row_exclusion_unavailable`；复核人只能在复核后改为 `include`，或停止处理。不得省略该决定。隐藏工作表只能在人工复核后显式选择，不能自动选择。

macOS 或 Linux 使用 `source .venv/bin/activate` 激活虚拟环境；其余命令相同。

### 兼容的 CSV 筛查

当 `input/` 顶层只有一份非符号链接的普通 CSV 序时账时，既有流程仍可运行：

```powershell
opentaxcheck run --case .\cases\demo --ai-mode off
```

Excel 文件不能交给 CSV 适配器冒充 CSV 处理；只有来源绑定映射经复核确认后，`run` 才会标准化 Excel、生成勾稽和规则结果。

## 运行虚构示例

仓库保留一份完全虚构且借贷平衡的 CSV 文本作为可审查的示例源。默认模式会在独立案件目录中生成 `journal.xlsx`、`trial-balance.xlsx`，以及仅供兼容流程检测且保持 `present_unparsed` 的财务报表和纳税申报表文本占位证据；随后从 `inspect` 产物读取真实 `source_id`，取得映射提案后写入并确认来源绑定的虚构映射。仓库不提交 `.xlsx` 二进制。

```powershell
.\.venv\Scripts\python.exe scripts\run_fictional_example.py --output work\phase-2b-demo --format excel
```

已激活虚拟环境时，也可运行：

```text
python scripts/run_fictional_example.py --output work/fictional-demo
```

完整的 2023–2026 自助案例使用一条命令运行：

```powershell
python scripts/run_fictional_example.py --output work/self-service-v1-demo --complete
```

完整模式只生成 `input/journal.xlsx`，不会再复制 `journal.csv`；同时包含试算平衡表、三张结构化财报、增值税/附加税费/企业所得税/个人所得税四类申报、PNG 和 PDF。它会执行客户确认冲突与重新确认，并在 `work/deliveries/revision-*-report-v3/` 生成正式 PDF、内部 HTML、Excel 工作底稿、机器快照和证据包。Chromium 渲染或 PDF 校验失败时不会发布该修订。

完整模式还会把 `welcome → awaiting_documents → check_in_progress → awaiting_customer_input → draft_report_ready` 写入 `work/customer-journey.json`，并验证上传资料后不会重复欢迎开场。报告、客户交付说明、机器快照和交付清单必须使用同一个修订号。

`--output` 必须指向不存在或空目录；runner 会拒绝非空目录，避免覆盖已有数据或混杂旧产物。Excel 和 CSV 示例的业务招待费发现及金额一致；Excel 的序时账与试算平衡表勾稽通过，状态为 `needs_professional_review`。主要中间产物包括 `work/normalized_journal.jsonl`、`work/normalized_trial_balance.jsonl`、`work/reconciliation.json` 和 `work/coverage_matrix.json`。默认模式的财务报表和纳税申报表相关程序仍是 `present_unparsed`，只有 `--complete` 构成完整虚构验收基线。公司、交易、凭证、金额、人物和结论均为完全虚构。

## 输出

### Excel / Phase 2B 输出

- `state.json`：当前状态和下一步动作；
- `work/input_manifest.json`：输入清单、哈希与安全诊断；
- `work/workbook_inventory.json`：工作簿和工作表盘点；
- `work/sheet_selection.json`：自动选择或人工候选；
- `work/coverage_matrix.json`：资料覆盖状态和未执行程序；
- `reviews/sheet_selection.json`：存在人工选表时的来源绑定决定。
- `reviews/mapping_review.json`：复核人确认的完整来源绑定字段映射；提案本身不生效。
- `work/normalized_journal.jsonl`：标准化序时账；
- `work/normalized_trial_balance.jsonl`：标准化试算平衡表；
- `work/reconciliation.json`：试算平衡表自身和序时账至试算平衡表的勾稽结果；

资料缺失、未解析或程序未执行时，覆盖矩阵会明确记录 `missing`、`present_unparsed` 或相应 `procedure_status`，不会描述为“无风险”。勾稽通过不表示不存在税务风险。

### 可验证证据包

为《税务健康检查报告》生成交付审计包时，证据清单和证据根目录必须同时提供：

```powershell
opentaxcheck tax-health-check `
  --request .\request.json `
  --output-dir .\output `
  --evidence-manifest .\evidence-manifest.json `
  --evidence-root .\customer-evidence
```

`--evidence-manifest` 和 `--evidence-root` 必须同时出现。生成的 `税务健康检查证据包.zip` 默认不复制客户原始证据文件，只保存已验证证据的标识和摘要；只有显式追加 `--include-evidence-files` 时，才会复制经过大小限制、路径安全检查和哈希验证的原件。

SHA-256 只验证文件身份和完整性，不证明客户陈述属实、纳税申报正确或不存在税务风险。证据包是交付审计包，不是可脱离原系统完整重跑的输入，也不是涉税鉴证或税务保证意见。宿主 Agent 上传含原件的证据包前，必须取得客户明确授权。

### 统一税务健康检查交付

`case-delivery` 的活动指针和修订清单只允许指向案件 `work/deliveries/` 下的普通文件。`delivery-manifest.json` 至少包含 `schema_version`、`revision`、`snapshot_revision`、`snapshot_digest`、`delivery_options`、`status`、`pdf_status` 和每个 artifact 的 SHA-256。v3 的 PDF 必须通过渲染与结构校验后才会得到 `verified` 状态并发布；失败时不留下正式修订或活动指针。

### 兼容的 CSV `run` 输出

- `work/mapping_review.json`：字段映射结果；
- `work/normalized_journal.jsonl`：标准化序时账；
- `work/data_quality.json`：数据质量问题；
- `output/findings.json`：硬规则结果和待复核语义候选；
- `output/report.md`：仅供内部复核的 Markdown 草稿。

CSV 日期确定性支持 `YYYY-MM-DD`、`YYYY/M/D` 和 `YYYY.M.D`。有效日期会被标准化，凭证按“会计月份 + 凭证号”检查平衡，年度税务规则按纳税年度分别计算；日期或关键行字段缺失/无效时，流水线会以数据质量问题阻止计算。

CSV `run` 要求 `input/` 顶层只有一份非符号链接的普通 CSV 序时账；`.csv` 后缀不区分大小写。不支持文件、目录、符号链接或其他顶层入口会阻止计算，且程序不会跟随目录或链接。CSV 行中出现多余或缺失单元格也会阻止计算，诊断不会回显单元格内容。

金额只接受 ASCII 数字、可选 ASCII 正负号、普通整数或小数，以及合法三位千分位。字段首尾空白会被忽略，空白金额按零处理。每个金额最多包含 18 位整数和 2 位小数；整套数据中借贷金额的绝对金额总额最多包含 20 位整数。程序使用 50 位十进制精度精确累加，仅在最终展示时按 `ROUND_HALF_UP` 舍入到 2 位小数。畸形千分位、`NaN`、`Infinity`、指数记法、全角数字、内部空格、货币符号、括号负数及越界值均为阻断项。

## AI 模式

命令行接受 `off`、`assist` 和 `deep`。当前 Python 核心不会自行调用外部大模型；`assist` 和 `deep` 只为支持 AI 的宿主 Agent 预留，不会绕过选表、映射、数据质量或专业复核门槛。保密或无模型环境使用 `off`。

AI 可以协助解释资料、整理证据和草拟文字，但不得静默修改原始数据、选表决定、计算公式、适用期间、正式规则或专业结论。

### 实验性的客户内部自查 API：《税务健康检查报告》

基础框架另行提供实验性的客户内部自查 API：

```python
from open_tax_check.tax_health import (
    continue_tax_health_check,
    run_tax_health_check,
)
from open_tax_check.tax_reporting import render_tax_health_report
from open_tax_check.tax_reporting import write_tax_health_report, write_tax_health_snapshot
```

宿主 Agent 负责将客户答复或补充资料转换为结构化确认；Python 核心不依赖任何模型，并以确定性接口校验确认和执行增量重跑。报告会在首次检查后立即生成；`needs_evidence`、`needs_local_policy` 和 `blocked` 等未解决项目会继续保留在后续渐进式报告中。

该报告仅供客户内部自查，不属于涉税鉴证、专业税务意见或纳税申报结论。不以税务专业人员复核、签字或盖章作为生成条件；是否申报、调整或另行咨询专业机构由客户自行决定。这个自查 API 与上文仍要求专业复核的 Phase 2B 客户交付工作流相互独立。

全国 20 个税费项目的 2023–2026 年适用性筛查规则包已经随版本内置，并且每项至少具备一条受控正式计算路径；这不等于已经覆盖每个税目、优惠和特殊计税情形。正式计算包括增值税的一般计税 13%/9%/6% 和符合条件的小规模 1% 路径，以及印花税、契税、房产税常见路径、城市维护建设税、教育费附加、地方教育附加、车辆购置税、车船税、船舶吨税、耕地占用税、城镇土地使用税、资源税、环境保护税、关税、消费税单一组成、土地增值税客户确认档次、烟叶税、企业所得税常见路径和居民个人综合所得年度汇算。个人所得税年度综合所得路径根据客户确认的应纳税所得额自动选择3%–45%法定档位和速算扣除数；经营所得、非居民、股息红利、财产所得和奖金单独计税等路径不会混用。增值税按 2026 年《增值税法》施行日分段，并要求客户确认不含税销售额、允许抵扣进项税额和税率路径；小规模路径禁止填入进项抵扣额。房产税只在地方减除幅度和计征方式已有证据时，按确认的房产余值1.2%或租金收入12%计算。车辆购置税按客户确认的法定计税价格乘 10%，烟叶税按实际支付价款总额乘 20%；免税、减税或特殊计税情形不会自动套用。印花税按 2023-08-28 证券交易税率调整分段；契税接受客户确认的省级具体税率并强制校验 3%–5% 法定幅度；附加税费以客户确认的实际增值税、消费税计征基础计算；小型微利企业路径强制校验 300 万元应纳税所得额上限。车船税、船舶吨税、耕地占用税、城镇土地使用税和环境保护税采用“计税数量×适用单位税额”，但只有客户已按同一税目、计税单位、期间和减免口径确认数量、单位税额、分类说明及证据时才计算。资源税和关税支持客户确认的单一从价或单一从量计算；关税按 2024-12-01《关税法》施行日分段。消费税只覆盖已拆分的单一从价或单一从量组成，复合计税须分别核对；土地增值税由客户提供增值额、增值率档次和速算扣除额，程序绑定四档法定税率但不替客户判定清算事实。程序和 AI 不会自动选择地方税额、产品税目、土地增值税档次、税则号列、原产地或税率。优惠、非居民、核定征收、复合计征、预征清算和贸易救济税等路径仍不完整。客户不需要单独安装规则包，升级 OpenTaxCheck 包即可获得新版官方规则包。规则包之外的第三方内容不会自动信任。

宿主 Agent 接入见 [七生态接入契约](skills/open-tax-check/references/cn/host-integrations.md)。Python 核心同时提供 `build_agent_question_tasks`、`task_payload` 和 `confirmation_from_task`，用于把缺口问题交给客户宿主 Agent 对话，再把结构化确认交回确定性核心。该契约覆盖 Codex、Hermes、WorkBuddy、扣子、Qoder、Claude Code 和 OpenClaw 的共同业务字段，但不声明平台认证，也未实现 MCP/HTTP 部署、认证或租户隔离。

维护者可以在无网络、无客户资料的环境中重放 provider 和七宿主合同：

```powershell
python scripts/replay_external_providers.py
python scripts/replay_host_integrations.py
```

两个命令只读取 `tests/fixtures/provider-replays/` 和 `tests/fixtures/host-replays/` 中的虚构 JSON，输出机器可读状态；它们不证明真实第三方服务可用，也不上传任何资料。

CI 在 Python 3.11、3.12、3.13 矩阵中运行 `python scripts/validate_installed_wheel.py --dist dist`：脚本创建隔离环境、安装刚构建的 `wheel[excel,report]` 和 Chromium，从不含仓库 `src` 的临时目录运行 `--complete`，并核对 `open_tax_check` 来自该环境的 `site-packages`。客户报告 v3 已在 Windows、macOS、Linux 的完整矩阵通过该验证。完整案例 runner 与虚构 fixture 是仓库验收驱动，按设计不放入 wheel；因此安装 wheel 的普通用户应使用 `opentaxcheck` 入口，只有仓库维护者运行上述验收脚本。

先运行 `pip install "open-tax-check[report]"`，再运行 `python -m playwright install chromium`。随后可用 `opentaxcheck tax-health-check --request request.json --output-dir output/` 生成正式报告。正式客户报告只提供中文 PDF，不提供 Word；HTML、工作底稿、机器快照和证据包属于内部审计产物。

AI 智能体应优先使用自身的云端 OCR/视觉能力读取 PDF、图片和扫描件；本地 OCR 只是没有云端视觉能力时的可选路径。已上传但尚未成功提取的资料必须标记为“已收到待处理”或“提取不完整”，不得写成“未提供”。

通用税额计算内核只接受调用方明确提供、客户确认且带证据引用的计税基础、税目、税率和扣除额。印花税法定税率只按客户确认的精确税目选择；AI 不得自动分类，当前规则包未提供的税率和地方政策不会由程序或 AI 猜测。

参数化规则包的安装、调用、公式和交付边界见 [`docs/calculation-packs.md`](docs/calculation-packs.md)。
需要一次启用全部 20 个参数化计算模板时，可在 CLI 追加 `--include-parameterized-packs`；默认流程只会在相应税种适用性和正式计算所需事实、期间及证据均确认后执行已内置的正式计算。

## 隐私与云端授权

当前核心默认只在本地处理，不收集遥测，也不向 OpenTaxCheck 项目方上传资料。统一的宿主文档抽取 JSON、授权和导入边界见 [文档抽取合同](docs/document-extraction-contract.md)。

### 本地 OCR（可选）

离线 PDF/PNG/JPEG OCR 通过 `local-paddleocr` provider 提供。安装可选依赖：`pip install -e ".[ocr]"`；模型必须由操作者显式预热：`opentaxcheck prepare-ocr --model-dir PATH`；案件提取使用 `opentaxcheck extract-document --case <案件目录> --source <source_id> --provider local-paddleocr --model-dir PATH`（`--case` 与 `--source` 都是必填，缺了直接报参数错误）。案件运行不会联网下载模型，缺少依赖或模型会返回 `not_performed`。烟测只有在 `OPEN_TAX_CHECK_RUN_OCR_SMOKE=1` 时才会执行；默认结果是明确跳过。专用 CI 烟测会在隔离环境中下载 PaddleOCR 官方移动模型并识别完全虚构的图片；一旦显式启用，依赖、下载或识别失败都会按失败处理，不再伪装成跳过。

真实项目应按机构制度执行最小化、脱敏、访问控制、备份和安全删除。日志、截图、Issue、Discussion、测试、提交记录和示例均不得包含真实客户数据或凭证。


## 可选知识库挂载（AI 引用）

宿主 AI 在解释法条、部门规章、加计扣除、高新优惠、发票或征管口径时，可按 [`skills/open-tax-check/references/cn/kb-mount.md`](skills/open-tax-check/references/cn/kb-mount.md) 挂载私有库 [MasterBenC/personal-kb](https://github.com/MasterBenC/personal-kb)（尤其是 `02-税务/`；交汇议题可辅以 `03-交汇专题/`）。私库不随本公开仓库分发，确定性计算引擎不依赖该库；未挂载时继续按引擎流程推进，并将法律引用标为 `needs_verification`。

## 规则覆盖与限制

兼容的 CSV 流程只包含用于验证架构的首批通用筛查逻辑，例如业务招待费扣除限额计算和少量确定性摘要关键词候选。业务招待费规则 `2026.2` 的收入基数仅汇总账内可识别的主营业务和其他业务收入科目；完整性仍未确认，必须与年度企业所得税申报表及视同销售收入核对。`calculated` 不代表最终申报税额。

“未触发”仅表示在已提供资料、已确认映射和当前规则版本下未命中，不表示没有税务风险。每条结果仍需结合适用年度的官方法规、企业事实、反向证据和专业判断复核。

## 贡献税务规则

欢迎提交可验证、可追溯的税务规则。每个规则提案必须说明税种、适用期间、纳税人类型、触发条件、排除条件、官方法规依据、计算公式、证据要求、常见误报、虚构测试输入、预期输出和专业复核边界。详见 [CONTRIBUTING.md](CONTRIBUTING.md) 和税务规则提案 Issue 表单。

## 社区与税争协作

GitHub Issues 用于程序缺陷和结构化规则提案，GitHub Discussions 用于公开问答、方法讨论和路线交流。涉及具体客户的复杂税收争议，应另行建立经过确认的私密协作渠道，不在公开仓库讨论事实。

微信：PosterNote；添加时请备注 GitHub。请勿通过 GitHub Issue、Discussion 或微信发送未经脱敏的客户资料。

## 免责声明

本项目输出是税务风险筛查和咨询辅助材料，不是审计、鉴证、法律意见、纳税申报或税务机关认定。使用前请完整阅读 [DISCLAIMER.md](DISCLAIMER.md)，并由具备相应经验的税务专业人员复核。

## 许可证

代码和项目文档按 [Apache License 2.0](LICENSE) 提供。该许可证不自动授予项目名称、标识、发起人姓名或形象的商标、背书或专业服务许可。
