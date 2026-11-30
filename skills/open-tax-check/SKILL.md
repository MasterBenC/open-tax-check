---
name: open-tax-check
description: 用于检查中国内地企业或香港公司的**对公**税务资料（CSV 序时账、Excel 工作簿或结构化 JSON），尤其在来源范围、工作表选择、数据质量、规则覆盖、跨境架构或报告交付仍不完整时使用；只做客户内部自查，不出具鉴证、专业意见或申报结论。Use when checking Chinese mainland enterprise or Hong Kong corporate tax materials, especially cross-border structures, profits tax, FSIE, treaty withholding, CRS entity classification, worksheet selection, data quality, rule coverage or report delivery may still be incomplete.
---

# OpenTaxCheck 税务健康检查

薄控制器：按 `state.json` 的 `next_action` 推进；代码负责盘点、映射、计算、血缘和状态，AI 只解释、整理证据、草拟文字和向客户提问。命令入口统一为 `<skill-dir>/scripts/opentaxcheck.py`，各节代码块给出带 `python` 前缀的完整调用；已安装 `open-tax-check` 时也可直接用 `opentaxcheck <子命令>`。安装与版本见 https://github.com/MasterBenC/open-tax-check 根目录 [README.md](https://github.com/MasterBenC/open-tax-check#readme)（一句话安装指令以 README 为准）；OpenTaxCheck 尚未在其他智能体商店正式发布。

## 绝对不做（红线）

1. 不得把 `partial_scope_ready`、`calculated` 或“未触发”解释为无风险、完整或最终结论。
2. 不得自动选择隐藏工作表；隐藏行决定不得省略，含隐藏数据的可见工作表也必须人工确认。
3. 不得把关键词或语义命中变成税务结论；其状态保持 `candidate`，直到税务专业人员复核。
4. 不得把未复核结果放入客户结论，不得给出总体数字健康分。
5. 不得猜测数字、日期、映射、选表、事实、税率、地方政策、税目或减免；不得替客户确认经营事实。
6. 不得把未解析、未执行的程序或已上传未提取成功的资料写成“无风险”“未提供”或“已完成”。
7. 不得复用旧运行输出、把旧成功输出当作当前结果，或自行改写案件状态。
8. 永远不要称代码输出“100% 准确”；结论必须保留来源血缘、期间和限制。
9. 不得把香港利得税、FSIE、中港税收安排或企业 CRS 结论套用到个人股东、董事或员工；内地报告不得并入香港利得税，香港报告不得混入内地税种计算。

解释内地税种口径、税基、税率或减免前，必须先读 [references/cn/tax-packs.md](references/cn/tax-packs.md)；香港利得税、FSIE、中港税收安排与企业 CRS 口径先读 `references/hk/` 下对应文档。

## 法域路由（内地 / 香港 / 跨境）

| 法域 | 识别信号 | 参考资料 | 执行入口 |
| --- | --- | --- | --- |
| `cn` | 内地企业、内地发票/账套/申报表、增值税或企业所得税 | `references/cn/` 与 `references/` 根目录 | `init`、`inspect`、`confirm-mapping`、`run`、`tax-health-check` |
| `hk` | 香港公司、利得税报税表、FSIE、离岸申索、香港 CoR、香港 CRS | `references/hk/` | `hk-check --input <json>` |
| `cn+hk` | 内地母公司 + 香港子公司、跨境股息/利息/特许权使用费、集团架构 | 两侧参考同读 | 先做 `hk-check`，再做内地案件核查，联合复核 DTA 与 PE |

路由前先确认法律实体、注册地、实际经营地和检查期间；不能从一个实体推断另一个实体。

## 边界与转交（个人税务不覆盖）

- 个人港美股券商流水补税、个人境外 FIFO、香港薪俸税、个人 CRS 补税不属于本项目范围，明确说明“超出对公税务体检范围”并转交 `crs-report-generator`。
- 对私问题不进入 `hk-check`，也不把个人交易流水写入对公案件目录。
- 所有结果仅供企业自查与合规准备，不替代审计、鉴证、法律意见、税务意见或纳税申报。

## 压力请求的固定输出

用户要求立即代选隐藏表、替其决定隐藏行，或从盘点直接跳到映射与规则结果时，先做下列命令行动作（保留占位符，等待复核人提供真实值），再用下面的纯中文模板回复客户。

```text
python <skill-dir>/scripts/opentaxcheck.py inspect --case <case-dir>
# 读取盘点产物；由复核人填写 source_id、sheet_id、表头行和 include|exclude
# 复核人再以 opentaxcheck.py select-sheet 同一形状执行，随后重新 inspect
# 映射提案必须由复核人执行 confirm-mapping 后才生效
```
面向客户的回复模板（纯中文，不直接展示内部字段）：您好，我是税务健康检查 AI 智能体，资料不需要一次准备齐。我不能代为选择隐藏工作表，也不能代为决定隐藏行是纳入还是排除。请复核人根据盘点结果指定来源、工作表、表头行和隐藏行处理方式，完成后再重新盘点。映射提案须经复核人确认后才会生效，现在不能跳到规则结果，也不能把未完成的检查说成无风险、完整或已完成。

## 自助自查与专业复核（professional review）

| 路径 | 入口 | 交付物 | 复核门槛 |
| --- | --- | --- | --- |
| 自助自查 | `case-guide` → `case-start` → `case-self-check` → `case-tasks` / `case-confirm` → `tax-health-check` | 客户内部《税务健康检查报告》PDF | 不以税务专业人员复核、签字或盖章作为生成条件 |
| 逐层核对 | `init` → `inspect` → `select-sheet` → `confirm-mapping` → `run` → `case-delivery` | 经复核的 finding 与交付修订 | `review_status=reviewed` 且 `report_status` 恰为 `approved` |

两条路径独立，都不构成涉税鉴证、专业税务意见或纳税申报结论；混用同一案件时以 `next_action` 为准，不重复建案。

## 命令 × 状态 × 退出码 × 下一步

| 命令 | 状态 / `next_action` | 退出码 | 下一步 |
| --- | --- | --- | --- |
| `inspect` | `partial_scope_ready`（`await_phase_2b_excel_normalization`） | `0` | 从 `work/mapping_review.json` 取提案，复核人执行 `confirm-mapping` |
| `inspect` | `needs_intake_review`（`resolve_intake_issues`、`provide_supported_spreadsheet_input`） | `4` | 补期间或修输入，保持原始文件不变 |
| `inspect` | `needs_sheet_selection`（`select_<role>_sheet`） | `4` | 复核人执行 `select-sheet` 后再次 `inspect` |
| `inspect` | `needs_intake_review`（`inspect_processing_error`） | `4` | 检查本次失败，退出码为 `4`，不复用旧输出 |
| `select-sheet` | `sheet_selection_confirmed` / `needs_sheet_selection`（`hidden_row_exclusion_unavailable`） | `0` / `4` | `0` 再次 `inspect`；`4` 复核后改为 `include`，或停止处理 |
| `confirm-mapping` | `mapping_confirmed` / `needs_mapping_review` | `0` / `3` | `0` 运行 `run`；`3` 修正映射后重跑 |
| `run` | `needs_professional_review`（`review_findings`）或 `partial_scope_ready`（`review_coverage`） | `0` | 逐项复核，见 [references/cn/professional-review.md](references/cn/professional-review.md) |
| `run` | `needs_mapping_review`（`confirm_field_mapping`） | `3` | 先 `confirm-mapping` |
| `run` | `blocked_data_quality`（`resolve_data_quality_findings`、`provide_exactly_one_csv_journal`）或 Excel `needs_intake_review` | `4` | 解决日期、关键字段、金额、凭证平衡或输入入口 |
| `run` | `blocked_processing_error`（`inspect_processing_error`） | `5` | 只看本次运行；`work/processing_error.json` 已安全记录失败 |
| `hk-check` | 输出中文结构化 JSON 报告（含风险告警与否均为 `0`） | `0` / `4` | `0` 逐项复核利得税、FSIE、DTA 与 CRS 告警；`4` 输入 JSON 缺失、超 5 MB、无法解析或事实组合被引擎拒绝 |
| `case-*` | `status: failed` + `error_code` | `0` / `4` | 按 `error_code` 修输入或证据，如 `unverified_confirmation_evidence`、`delivery_blocked_data_quality` |
| `case-status` | `waiting_for_extraction`（`complete_document_extraction`） | `0` / `2` / `3` / `4` / `5` | 按资料形态选 `import-extraction` 或 `extract-document`，见 [references/cn/ocr-and-structured-import.md](references/cn/ocr-and-structured-import.md) |
| `tax-health-check` | `completed` | `0` / `3` / `4` | `4` 请求、证据清单或规则包问题；`3` PDF 或证据包写入失败，不得回退 DOCX |

读法：`0` 可复核；`3` 映射待确认；`4` 输入、选表、证据或数据质量阻断；`5` 表示已安全记录处理错误；`2` 命令或依赖问题；`1` 未捕获异常。`inspect` 的 `next_action` 只完成 Excel 输入门槛；`blocked_processing_error` 与退出码 `5` 只属于 `run`，Excel `inspect` 的处理异常一律是 `needs_intake_review` + 退出码 `4`。

## 失败处理

- Python 必须是 3.11、3.12 或 3.13，版本不符先换隔离环境。
- PDF 需要 Chromium：缺内核先运行 `python -m playwright install chromium`，不得回退 DOCX 或自称已交付。
- 退出码 `1` 或 `state.json` 损坏时停下：保留现场、说明失败步骤，不手改状态，不复用旧 run 输出。
- 客户拒提供资料时记为缺失并留在覆盖矩阵，不得用估计值、行业均值或 AI 推断补齐。
- AI 模式只允许 `off`、`assist`、`deep`；无可用 AI 时使用 `off`。

## 1. 客户引导与建案

先运行第一次 `case-guide`，展示 `message_zh` 中的“税务健康检查 AI 智能体”欢迎语，按 `profile_questions` 收集企业名称、所在省/市、主营业务、检查期间和增值税纳税人类型；资料不需要一次准备齐。再把这五项信息写入 `customer-profile/v1` JSON 并运行 `case-start`，随后再跑一次 `case-guide`：

```text
python <skill-dir>/scripts/opentaxcheck.py case-guide --case <case-dir>
python <skill-dir>/scripts/opentaxcheck.py case-start --case <case-dir> --profile <profile.json>
```

两次 `case-guide` 返回的都是 `case-guide/v2`，差别只在第二次多出按基础资料+已激活场景动态生成的 `document_groups`（第一次的 `document_groups` 可为空）。机器字段 `scenario_id`、`fact_key`、`question_id`、`group_id`、`active_scenarios` 仅供宿主控制，不向客户直接展示；客户只看到实际存在的中文字段 `message_zh`、`question_zh`、`title_zh`、`items_zh`、`applicability_note_zh`、`privacy_zh`、`disclaimer_zh`。字段口径与七宿主展示规则见 [references/cn/host-integrations.md](references/cn/host-integrations.md)。

## 2. 经营场景引导

五类经营场景：收入与流转、成本费用、资产与不动产、合同及特殊交易、人员、股东及关联事项。先留五项基础档案，再只问不动产、应税合同、雇员/股东往来及关联/重组事实；场景命中不等于税种适用，AI 智能体不得替客户确认经营事实。状态码与七宿主展示见 [references/cn/host-integrations.md](references/cn/host-integrations.md)，模型见 [references/cn/model-recommendations.md](references/cn/model-recommendations.md)。待补资料、已收到待解析和未执行均不计入已执行或已通过。五个交叉核对 ID：`BOOK-FS-REV-001`、`FS-VAT-SALES-001`、`BOOK-VAT-OUTPUT-001`、`FS-CIT-REV-PROFIT-001`、`BOOK-CIT-BE-001`；外部清单中的未核验条目只能作为询问型候选。

## 3. Excel 工作簿盘点与选表

`.xlsx`、`.xlsm`、`.xls` 支持安全盘点、候选识别、人工选表和资料覆盖矩阵；PDF、图片已提供可选的本地离线 OCR；联网企业数据和复杂版式理解尚未实现。工作簿放入 `<case-dir>/input/` 后运行：

```text
python <skill-dir>/scripts/opentaxcheck.py inspect --case <case-dir>
```

读取 `state.json` 的 `status` 与 `next_action`，并看 `work/workbook_inventory.json`、`work/coverage_matrix.json`。只有唯一、可见、高置信且 `has_hidden_data` 为 `false` 的候选才可自动选择，其余进入 `needs_sheet_selection`；隐藏工作表不得自动选择。细节见 [references/cn/excel-intake.md](references/cn/excel-intake.md)。

1. 从盘点产物读取真实 `source_id`、`sheet_id` 和候选表头行。
2. 由复核人决定角色、工作表和全部表头行；隐藏行决定必须是 `include` 或 `exclude`。
3. 执行 `select-sheet`：

```text
python <skill-dir>/scripts/opentaxcheck.py select-sheet --case <case-dir> --role journal --source <source_id> --sheet <sheet_id> --header-row <行号> --hidden-rows <include|exclude> --reviewer host:<复核人>
```

多行表头重复传 `--header-row`；隐藏行必须明确写为 `--hidden-rows include` 或 `--hidden-rows exclude`。读取器尚不能过滤隐藏行，含隐藏数据时 `exclude` 不会实际过滤，会以 `hidden_row_exclusion_unavailable` 阻断；复核人只能复核后改为 `include`，或停止处理。

4. 再次运行 `inspect`，重读 `state.json`。
5. 达到 `partial_scope_ready` 后取得映射提案；映射提案在 `confirm-mapping` 前一律不生效，来源绑定映射经复核确认后才可标准化、勾稽和跑规则。

## 4. 映射确认、标准化与勾稽

`source_id`、sheet 和表头行必须来自当前 `inspect` 产物。复核人以完整映射文件执行：

```text
python <skill-dir>/scripts/opentaxcheck.py confirm-mapping --case <case-dir> --mapping <mapping.json>
python <skill-dir>/scripts/opentaxcheck.py run --case <case-dir> --ai-mode off
```

检查 `work/normalized_trial_balance.jsonl`、`work/reconciliation.json`、`work/coverage_matrix.json`。勾稽通过不表示不存在税务风险；`needs_professional_review` 只表示进入专业复核。财务报表或申报表为 `present_unparsed` 时必须披露未执行程序，不能称完成完整基线健康检查；字段口径见 [references/cn/canonical-schema.md](references/cn/canonical-schema.md)，规则见 [references/cn/rule-catalog.md](references/cn/rule-catalog.md)。

## 5. CSV 序时账兼容流程

`<case-dir>/input/` 顶层只能放一份普通、非符号链接的 CSV 序时账；`.csv` 后缀不区分大小写。零份或多份按 `provide_exactly_one_csv_journal` 处理；目录、符号链接、其他入口、多余/缺失单元格和不支持文件会阻断处理，程序不得跟随或猜测。

```text
python <skill-dir>/scripts/opentaxcheck.py run --case <case-dir> --ai-mode off
```

- `needs_mapping_review` / `confirm_field_mapping`：先确认字段映射。
- `blocked_data_quality` / `resolve_data_quality_findings`：先解决日期、关键字段、金额或凭证平衡。
- `needs_professional_review`：逐项核对事实、证据、期间、纳税人类型和法规。
- `blocked_processing_error` / `inspect_processing_error`：检查当前失败运行，退出码 `5`，不复用旧输出。

退出码 `0` 表示到达待专业复核；`3` 映射待确认；`4` 输入、选表或数据质量阻断；`5` 表示已安全记录处理错误。`state.json` 指向当前运行，`runs/run-XXXX/manifest.json` 保存不可变历史。

## 6. 客户内部《税务健康检查报告》

宿主把客户资料整理成 `TaxCheckRequest` 后运行：

```text
python <skill-dir>/scripts/opentaxcheck.py tax-health-check --request <request.json> --output-dir <output-dir>
```

正式报告只提供中文 PDF，不提供 Word。资料已上传但未提取成功时按 `waiting_for_extraction` → `complete_document_extraction` 处理，命令与产物见 [references/cn/ocr-and-structured-import.md](references/cn/ocr-and-structured-import.md)；已上传但未提取成功的资料不得描述为“未提供”。首次报告可含“待补充资料”“待确认当地政策”“暂时无法判断”，不得把未解决状态改写成“无风险”。

《税务健康检查报告》仅供客户内部自查，不属于涉税鉴证、专业税务意见或纳税申报结论；不以税务专业人员复核、签字或盖章作为生成条件。各税种计算路径、确认要求与未覆盖情形见 [references/cn/tax-packs.md](references/cn/tax-packs.md)。

## 7. 专业复核与交付边界

每条 finding 只在 `review_status` 为 `reviewed`、`report_status` 恰为 `approved`，且 finding 为 `suspected`、`confirmed` 或 `insufficient_data` 时才具备进入客户报告的资格，并只能作为经复核结论进入交付层；该门槛不适用于自助报告，自助报告必须如实保留未解决状态和免责声明。核对维度、review 记录字段与交付前清单见 [references/cn/professional-review.md](references/cn/professional-review.md)。

## 香港对公体检：`hk-check`

香港侧使用确定性引擎，金额一律 `Decimal`，仅依赖 Python 标准库；输入 JSON 至少包含 `profits_tax`、`fsie`、`dta`、`crs` 之一。

```text
python <skill-dir>/scripts/opentaxcheck.py hk-check --input <hk-request.json>
```

- `profits_tax`：法团/非法人、两级制、关连实体唯一提名与 2025/26 一次性宽减；未确认唯一提名时退回标准税率并输出中文告警，防止重复享受 8.25%/7.5%。
- `fsie`：利息、股息、股权处置收益、2024 年后其他资产处置收益与 IP 收入；核对在港收取、经济实质、持股免税、IP 关联法和集团内部转让宽免。
- `dta`：直接持股 ≥25%、有效 CoR、商业实质、受益所有人与 12 个月内向第三方转付是否超过 50%，给出 5% 或 10% 预提税预判及补税敞口。
- `crs`：按主营业务与被动收入/资产占比分类 RFI、Active NFE 或 Passive NFE；RFI 提示 2027-01-01 起强制 AEOI 登记与六年记录留存。
- 输出只含客户可读中文字段；不得展示内部英文键名或原始异常堆栈。

香港参考资料：[利得税两级制](references/hk/profits-tax-and-two-tiered.md) · [地域来源与离岸申索](references/hk/territorial-source-and-offshore.md) · [FSIE 机制](references/hk/fsie-regime.md) · [中港税收安排](references/hk/mainland-hk-dta.md) · [企业 CRS/AEOI/CARF](references/hk/corporate-crs-aeoi-carf.md)

## 中文字段展示：正反例

- 正例：`message_zh` → “您好，我是税务健康检查 AI 智能体，资料不需要一次准备齐。”
- 反例：把 `scenario_id`、`active_scenarios`、`next_action`、`error_code` 直接展示给客户。

## 参考资料

- 阶段门槛与报告措辞：[references/cn/methodology.md](references/cn/methodology.md)；首次对话示例：[references/cn/example-dialogue.md](references/cn/example-dialogue.md)；法规挂载：[references/cn/kb-mount.md](references/cn/kb-mount.md)，只打开 `personal-kb` 税务目录，不得编造条文。
- 文档提取、结构化导入与 OCR 命令：[references/cn/ocr-and-structured-import.md](references/cn/ocr-and-structured-import.md)。
- 输入格式与字段口径：[references/cn/canonical-schema.md](references/cn/canonical-schema.md)；规则目录：[references/cn/rule-catalog.md](references/cn/rule-catalog.md)；税种规则包：[references/cn/tax-packs.md](references/cn/tax-packs.md)；Excel 进入细节：[references/cn/excel-intake.md](references/cn/excel-intake.md)；专业复核：[references/cn/professional-review.md](references/cn/professional-review.md)。
- 香港五份参考：[利得税](references/hk/profits-tax-and-two-tiered.md)、[地域来源](references/hk/territorial-source-and-offshore.md)、[FSIE](references/hk/fsie-regime.md)、[中港 DTA](references/hk/mainland-hk-dta.md)、[企业 CRS](references/hk/corporate-crs-aeoi-carf.md)。
