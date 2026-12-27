# Changes

The current workflow is on `main`. [V1.0.0](https://github.com/NextVariable/global-growth-skills/releases/tag/v1.0.0) remains available. See the [maintenance record](docs/maintenance.md) for the blocked V1.1 candidate.

## [v1.0.1](docs/v1.0.1-release.md)

- 修复历史内容审查记录中四份报告的链接，补充固定版本安装和回退说明。

- 五个 Skill 的源码迁入 `skills/`，安装名与调用名不变。安装器与可选 Harness 共用一份固定源码。见[原仓快照与回退](docs/upgrading.md)。

- 单份稿件可使用 `start --goal 标题 --brief "一条中文标题，不报价。"`。同一项目的其他稿件保留原任务要求和检查点。旧运行和数据库格式保持兼容。
- 单封邮件支持只交正文。修复“不报价”的依赖和复核行为，提示检查零元试用、免订阅费、终身使用等承诺及明确指定的必含词。

- 仅移除策略草稿里没有数值的未知字段所附的单位。保留原有的约束、审批和下游一致性检查。
- 模型只能引用本次提供的市场摘录。没有可用摘录时，外部主张和引用列表必须为空。
- 定价和定位文案中的隐含免单、免收费用与零成本试用需要复核。区分促销承诺、明确的禁止条款与内部实验指标。
- 各阶段分别标明客户报价和项目预算。区分费用清单字段与额外收费，数值预测仍须核实来源，百分比换算系数不计作业务目标。

- 按任务筛选固定版本文档后再读取正文。明确不报价的邮件和落地页省略价格依赖。核对固定字数与整稿长度，区分只限制标题的要求。

- 单项文案按任务选择价格依赖，提示复核额外费用、促销承诺和未经证实的自动化能力。同步五个独立 Skill 的复测版本。
- 修正跨行更改计费单位、混淆季度与总预算、百分比折扣缺少依据的问题。复核短标题的明确长度与去重要求，降低中文客户称谓误报。
- 对明确的短目标按稿件和阶段执行，识别排除项，恢复运行时保留原范围。单份稿件按需选择参考文件。
- 单阶段只有一份已完成草稿时，默认导出简版。需要原完整报告可用 `export RUN --format markdown` 或 `--format json`。证据检查和审批规则保留。

## 1.0.0

- 将已验收 RC3（HEAD `251a52f`）整理为 V1.0 发布候选，不新增运行时功能。
- 新增 [Release Notes](RELEASE_NOTES.md)、[中英文发布指南](docs/v1.0.0-release.md) 与 [Release Gate](validation/release-gate-v1.0.0.json)。
- 修正发布文档中的证据表述：RC3 真实模型五阶段验收已于 `faa29ad` 完成（请求模型 `gpt-6.2-sol`，10/10 次调用，含一次内容重试）；`251a52f` 的来源分类修复由 19 个确定性用例覆盖，未重复执行五阶段模型评测。
- 明确三层证据边界：工程验证通过、真实模型执行已记录、真实商业效果 `not_measured`。
- 文档修复经原 PR 审查后以 merge commit `7112a7d` 合并到 `main`，该提交的 CI 检查通过。随后通过 PR #2 整理正式版发布文档，并在 `2c4a108` 发布 [v1.0.0](https://github.com/NextVariable/global-growth-skills/releases/tag/v1.0.0)。
- 运行时版本号从 `1.0.0-rc.3` 对齐为 `1.0.0`；不改变任何运行时行为。

## 1.0.0-rc.3

- Evidence Engine 2.0：claim 支持逐字片段而不只是整段摘录；新增 Claim–Evidence 映射、支持类型、重复合并、时效分级、证据缺口和 provider 指令注入阻断。
- 逐字匹配与语义支持分离：`support` 只表示文本命中，`semantic_support` 在具名评审前保持 `unverified`；新增 `review` 记录和 `needs_review`/`unsupported_claims` 状态，字符串匹配不再被当作事实已验证。
- 门禁只拦截“陈述外部事实却无 claim”的模型输出；无事实断言的建议不再被强制引用无关来源。包状态新增 `needs_evidence_review`。
- 来源分类：文本命中按 `operator_input`、`external_evidence`、`inference`、`proposal` 区分。操作者提供或批准的预算、目标、样本量、独立条件和观察期不再要求外部引用；竞品价格、市场规模、客户数量和成功率阈值仍须来源。模型不能自报来源类别或审批，内部事实也不会被标为 `verified`。导出携带逐条 `provenance`。
- 新增版本化决策契约：跨 Skill 交接携带 `decision_id`、`decision_revision`、`contract_sha256` 和结构化约束。未知阈值保持 `unknown`；下游只能复制或提出未批准的 `proposals`，改变人数、单位、分母、时间窗、预算或复用旧 revision 会在写入前失败。`revise-decision` 由操作者发起，保留旧版本并让旧草稿失效。
- `web-public` 抓取固定到一次解析得到的全局单播地址，使用原主机名完成 TLS 校验，阻断 DNS Rebinding/TOCTOU；不支持代理传输。拒绝私网、重定向、非 HTML 和超限响应。
- 来源失效改为精确依赖：只复核引用该来源的决策与草稿，新增无关来源不再误触发失效。
- 模型陈述外部事实却没有结构化 claim 时失败并提示重试；只给建议或假设时不强制引用。包状态新增 `incomplete_evidence`、`needs_evidence_review` 与 `needs_quality_review`。
- 新增只读 `web-public` Provider，可抓取显式公开 HTTPS 页面/定价页；拒绝私网、重定向、非 HTML 和超限响应。
- GTM Package 增加质量评分卡、事实/假设分离、指标公式/分母/护栏/判定规则和跨阶段一致性检查。
- Codex 上下文按阶段选择 Skill 文档并设 60 KB 预算，回执记录 prompt 与文档字节数。
- 新增 `research-web`、`audit`、`doctor` 命令和 RC3 四行业评测集。真实模型五阶段验收已在 `faa29ad` 完成（请求模型 `gpt-6.2-sol`，10/10 次调用，含一次内容重试）；确定性评测覆盖 fixture/reference。
- RC3 验收记录来自发布前阶段。该分支随后通过 PR #1 合并，正式发布见上方 V1.0 条目。

## 2026-10-28 · 维护修订

锁定五包修复版本并重跑真实下载，新增安装验收版本一致性检查；增加安全反馈与更新说明，以及 GitHub Actions 依赖更新检查。业务方法没有在此维护修订中改变；本地检查不能冒充真实客户效果或新一轮模型验收。提交历史和自动检查用于定位交付版本。

## 2026-10-24 · 首用与工程维护

统一首次使用路径、任务示例与仓库展示；补充文档链接检查与跨平台验证。各次行为测试仍绑定其原运行版本，不因文档更新自动升级验收结论。

## 1.0.0-rc.1

- 可选的五阶段编排，支持独立运行、组合、输入变更后恢复和 SQLite 迁移。
- 新增固定版本 Codex 只读调用、可校验的手工交接、来源检查和模拟审批网关。
- 保存真实 Codex 五阶段合成任务、公开产品配对运行及离线验收。多样本业务评测和真实外部工具接入待完成。


## 1.0.0-rc.2

- 增加公开 GitHub 研究、细来源依赖、逐字引用校验和市场数字复核提示。
- CLI 可准备固定 Skill、执行真实模型、恢复和导出 Markdown 或 JSON GTM Package。
- 增加公开产品真实流程、配对结果和 10 项离线任务基线。发布仍保持 RC。
