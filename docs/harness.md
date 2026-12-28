# GTM Harness

## 架构与任务选择

```mermaid
flowchart LR
  CLI --> Plan["按目标或显式阶段规划"]
  Catalog["固定版本 catalog"] --> Plan
  Plan --> Steps["战略、内容、获客、销售、实验"]
  Steps --> Adapter["Fixture、Codex 或手工交接"]
  Steps <--> State["项目 SQLite"]
  State --> Gate["独立审批与 Mock 执行"]
```

运行时只调度所选角色，并在所选节点之间检查上游完成状态。内容可单独用项目背景起草，获客可单独做渠道方案，销售不依赖获客。实验接收所选且已完成的上游产物。默认 `start` 维持旧双阶段兼容行为。五个 Skill 的路径和共用源码提交由 [catalog.json](../catalog.json) 指定。若要复现合仓前的流程，参阅 [v1.0.0 发布说明](v1.0.0-release.md)和[历史验收记录](../validation/release-gate-v1.0.0.json)。

### 同一项目，分别起草

一次性任务直接调用对应 Skill。需要保存版本、核对依据或跨阶段交接时再用 Harness。

| 范围 | 放什么 | 例子 |
|---|---|---|
| 项目 JSON 的 `values.goal` | 多次任务共享的业务目标 | 验证咨询团队是否愿意付费 |
| `start --goal` | 选择稿件或阶段的短标签 | 标题、跟进邮件、完整 GTM |
| `start --brief` | 仅这份稿子的要求 | 语言、数量、字数、禁用报价 |

在已初始化的同一数据库中创建两份独立草稿。下面使用默认离线样例，验证隔离和恢复。固定样例不生成定制文案。需要真实文案时使用下文的 Codex 或手工交接模式。

```sh
python -m harness --db "$db" start headline --goal "标题" --brief "一条中文标题，最多十个字，不报价。"
python -m harness --db "$db" start reply --goal "跟进邮件" --brief "只写英文邮件正文，邀请对方预约演示。"
python -m harness --db "$db" resume headline
python -m harness --db "$db" resume reply
python -m harness --db "$db" export reply
```

`--brief` 只用于单独的短文案、落地页、定价页或跟进邮件。换稿件要求时换运行 ID，续跑直接用原 ID。项目目标真的变化时再用 `change`，相关草稿会随之失效。旧运行继续使用原目标，无法自动拆出旧目标中的一次性要求。

任务说明保存在本地，进入所选宿主、状态和完整报告，也可能留在 shell 历史。只填写可共享的去敏要求。报价、预算和可用功能以项目事实为准，任务说明不能批准新条件。

`--goal "标题"` 与 `--goal "copy"` 共用短文案路径。
短文案和单封邮件只载入入口文档。标题检查明确给出的常见字数、单行和标点限制，不要求额外的价值宣言或行动按钮。结构检查不能证明表达贴切或内容属实。

定价稿应把价格、币种、计费对象和周期放在同一行，如 `Our price is 12.99 USD per seat per month, billed annually.`。缺少价格、口径冲突或解析不了的非标准写法会送审。开票频率与标价周期分开处理。报价行检查适用于单一价格，多档、阶梯和组合折扣需要单独复核。

只写一份稿子时，让 Codex 把需求归纳为短标签，例如 `--goal "只写落地页"`。系统会保存这份稿子的类型，恢复运行时沿用同一范围。只用一个 Skill 时也可以跳过 CLI，直接在宿主中调用。

需要整个阶段时用 `--stages`，可选值为 `strategy`、`content`、`launch`、`sales`、`experiments`。例如，调研和渠道计划用 `--stages strategy launch`。显式选择 `--stages content` 会交付全套内容。用 `--goal` 指定稿件和另一个阶段时，内容部分只交付点名的稿件。

`--goal` 只适合短标签。相对 v1.0.0，匹配范围已收窄。原先传整段自然语言的自动化应改用 `--stages`。

| 输入 | 结果 |
|---|---|
| `--goal "只写落地页"` 或 `--goal "只写文案"` | 只生成指定的一份稿子，有价格或功能信息时一并参考 |
| `--goal "只写落地页，不做定价页"` | 只写落地页，排除另一份稿件不会取消整个内容阶段 |
| `--goal "落地页和渠道"` | 一份落地页加一份渠道计划，渠道阶段沿用这份落地页 |
| `--goal "只写一封销售跟进邮件"` | 默认含主题和下一步的邮件草稿，要求只写正文时省略主题。未提供价格或功能清单时仍可起草，不会发送 |
| `--goal "只做定价页文案"` | 只生成定价页，缺少价格时等待补充 |
| `--stages content` | 生成定位与落地页、定价、功能三份草稿 |
| `--goal "完整 GTM"` 或 `--goal "full workflow"` | 五个阶段 |
| `--goal "完整的渠道发布计划"` | 仅获客 |
| `--goal "不要做销售，只做实验"` | 仅实验 |
| `--goal "销售，不做销售"` 或无法识别的目标 | 提示指定阶段，不创建运行记录 |

同一阶段的多个不同稿件请拆成不同的运行，例如落地页和定价页各用一个运行 ID。省略两个参数时，沿用战略和内容两个阶段。默认执行方式为离线样例。模糊请求应先确认范围，不要改用默认阶段。已创建的运行保留原有计划。

## Codex 宿主

从已有 SQLite 项目开始。在包含固定提交的主仓根目录可直接用 `--checkouts-dir .`。也可以用 `prepare-pins DEST` 将五项共用的固定版本下载一次到 `DEST/shared`，再用 `--checkouts-dir DEST`。旧的分阶段目录布局和 `--checkout` 参数仍受支持，所用目录必须包含对应运行锁定的提交对象。

```sh
python -m harness --db "$db" start model-demo --execution model --stages strategy launch
python -m harness --db "$db" resume model-demo --model YOUR_AVAILABLE_CODEX_MODEL \
  --checkouts-dir . --timeout 180
```

Codex CLI 必须已经认证。Harness 从固定 Git 对象读取 `SKILL.md`、Markdown 参考和模板。先核对完整文档清单与大小，再读取入选文件的正文。每个阶段固定发送 `SKILL.md`。指定稿件时只带相关参考文件，例如定价页另读页面与对比，短文案和跟进邮件无需附加参考。完整阶段则按阶段关键词选择参考和模板。按 UTF-8 字节计算预算，默认 60 KB，完整包上限 180 KB。提示词会列出被省略的文件，回执记录 `prompt_bytes`、`skill_document_bytes` 和 `skill_package_bytes`。调用在独立临时目录中执行，仅使用随请求传入的项目说明与固定版本资料。宿主为只读，禁用 shell、shell 快照、统一执行、插件、MCP 和 Web Search，无审批升级。代码检查宿主是否报告被禁用的工具活动。回执保留文档摘要、请求模型、宿主完成事件、收到的 token 计数和耗时。缺失 token 与实际货币费用按未知处理。

### 公开资料示例

从仓库根目录运行。先完成依赖安装，再将 `GTM_MODEL` 设为已登录账户可用的模型。检索查询会发往 GitHub，请使用可公开的关键词。

```sh
work="$(mktemp -d)"
db="$work/project.sqlite"
python -m harness --db "$db" init evals/rc2/public-project.json
python -m harness --db "$db" prepare-pins "$work/pins"
python -m harness --db "$db" research market "Global Growth Skills" \
  --repository NextVariable/global-growth-skills > "$work/research-product.json"
python -m harness --db "$db" research competitor "agent skills marketing in:name,description" \
  --limit 3 > "$work/research-competitors.json"
python -m harness --db "$db" start public --execution model --goal "full workflow"
python -m harness --db "$db" step public --model "$GTM_MODEL" --checkouts-dir "$work/pins"
python -m harness --db "$db" resume public --model "$GTM_MODEL" --checkouts-dir "$work/pins"
python -m harness --db "$db" export public > "$work/gtm-package.md"
python -m harness --db "$db" export public --format json > "$work/gtm-package.json"
```

用 `status public` 查看进度和回执，用 `audit public` 检查来源和质量缺口。输入变化使用 `change`，再用 `resume` 更新受影响的草稿。在主线运行 `python -m harness --db "$db" doctor` 可检查本地运行环境。数据库应指向仓库外已有目录下的文件，不能把目录本身当作文件名。路径检查不创建文件，也不测试写权限或数据库内容。

若 Codex 不可用，用 `start manual --execution handoff --stages strategy launch` 创建手工运行。请将下列输出与结果文件放到仓库外已有的工作目录。

```sh
python -m harness --db "$db" handoff manual --checkouts-dir . > "$work/request.json"
python -m harness --db "$db" step manual --results "$work/results.json"
```

把 `tasks[].prompt` 和 `output_schema` 交给受控宿主，结果文件写成数组 `[{"input_digest":"从请求复制","result":{"recommendation":"...","citations":[]}}]`。为下一阶段再生成一份请求并填入对应结果。导入时核对输入摘要，输出归类为 `handoff`。手工宿主的工具权限由操作者负责。

## 状态、升级与回滚

SQLite `user_version=3`。打开旧双阶段数据库会事务迁移，保留原计划、固定版本和已提交结果。迁移前停止其他进程并备份。需要回滚程序时恢复迁移前的数据库备份，旧二进制无法读取新版库。活跃数据库请通过 SQLite backup API 创建一致副本。

`restore REVISION` 追加新的上下文版本，恢复指定版本的值和字段存在性。已保存的历史版本和产物保留。任务完成、引用和草稿用同一事务提交。输入变化或另一尝试接手后，提交边界拒绝旧响应。`status` 列出计划、项目版本、证据索引、决策、草稿和尝试历史。短 Markdown 与状态存于同库。

## 证据与权限

使用 `research TOPIC TERM` 从公开 GitHub 检索。TOPIC 可用 `market`、`competitor`、`icp` 或 `channel` 来标识研究目的。可用 `--repository OWNER/REPO` 精确查询，按词搜索最多 5 个结果。接入只读取固定 GitHub HTTPS API，禁止跳转，限响应大小和请求时限。它保留观察日和采集时刻、GitHub 标准 URL、源 ID、原始选定字段和规范化摘录。搜索范围限 GitHub 仓库，星标或分叉不足以支持需求、采用和市场规模判定。[GitHub Search API](https://docs.github.com/en/rest/search/search)

`change` 可以导入或替换 `market_sources`。人工导入的自由文本保留供审核，当前 Codex 仅看到 GitHub 规范化观察和公开网页快照。结构化引用须逐字匹配有效摘录；RC3 允许引用摘录中的逐字片段，并记录 `exact_excerpt` 或 `excerpt_fragment`。未知、冲突、过期或注入风险的来源不能进入引用。

### Claim–Evidence 映射

Codex 草稿的每条外部事实使用 `source_id`、`quote` 和 `text` 描述。`quote` 必须匹配来源摘录的逐字片段，`text` 是待复核断言。匹配只确立引用位置，语义支持保持 `unverified`。本版生成流程没有独立评审入口，模型输出和手工交接中的自报 `review` 不会被保存为评审。

Harness 合并重复项、记录来源时效、冲突和证据缺口。文本规则产生的命中按来源分类：`operator_input`（操作者提供或批准的项目事实、预算与目标）、`external_evidence`（映射到有效来源的断言）、`inference`（有依据但未证实的假设）和 `proposal`（未批准建议）。已确认的预算、目标、样本量、独立条件和观察期不会触发外部引用要求；未匹配到内部事实的竞品价格、市场规模、付费客户数量和成功率阈值仍必须有结构化引用。内部事实只解除引用要求，不会把文本标为 `verified`。模型不能自报 `operator_input` 或审批；被拒的额外字段由 schema 拒绝。外部断言缺少结构化引用时，产物包标记 `incomplete_evidence`；只含操作者事实的文本不再触发该状态。已声明的来源 ID 或片段不匹配时，任务拒绝该结果。纯建议允许 `claims=[]`。已引用来源改动后，受影响的产物会失效。

报价校验会检查跨行出现的计费单位。总预算和按季度、按账户计费的预算须区分，出现相互矛盾的上限时留给人工复核。“额外费用”或“Additional spend”等明确列出的附加支出会计入上限，普通产品售价不会直接叠加。涉及费用但缺少可核对的金额或单位时，保留给人工复核。每笔额外费用应单独一行，写明数字和币种。自由文本中没有标明用途的支出仍可能遗漏。审批投放前，请逐项核对合计支出、折扣依据和实际付款周期。

### 决策契约与跨 Skill 一致性

战略结果现在附带版本化 `contract`。十个约束字段为 `objective`、`primary_metric`、`metric_definition`、`unit`、`target_value`、`comparator`、`sample_size`、`independence_conditions`、`observation_window` 和 `budget_constraints`。每个字段有 `state`：`decided` 携带已确认值，`unknown` 表示战略未确定，`proposed` 表示模型的暂定建议。只有操作者上下文已提供的目标与预算会自动成为 `decided`；其余未知字段保持 `unknown`，不会补造数字。数值字段中 `sample_size` 是整数，`target_value` 允许小数（如 `60.0` 百分比阈值），时间窗使用 `value` 加 `unit`（`days`/`weeks`），预算使用 `amount_minor`、`currency` 和 `unit`。

交接到下游的任务输入从原来的 `{id, recommendation}` 扩展为：

```json
{
  "id": 1,
  "decision_id": "dec-0123456789abcdef",
  "decision_revision": 1,
  "contract_sha256": "<64 hex>",
  "contract": {"decision_id": "...", "decision_revision": 1, "sample_size": {"state": "decided", "value": 2, "unit": "participant"}, "...": "..."},
  "recommendation": "..."
}
```

Positioning、launch、sales 和 experiments 必须返回 `constraint_refs`，逐字复制 `decision_id`、`decision_revision` 和所有 `decided` 约束。Harness 在写入草稿前做确定性比对：复制允许；缺字段、改数值、改单位、改分母、改时间窗、改预算币种或金额、放宽独立条件、把未知字段写成具体值，以及复用旧 revision，都会使该阶段尝试失败且不写入产物。`proposals` 只能作为新建议保存，不能替换契约；没有理由的 proposal 会被 schema 拒绝，proposal 也不会被导出为 approved。结构化匹配只核对声明。模型与手工交接的决策正文进入独立复核，产物包标记 `needs_decision_review`，并列出要复核的记录。新业务值由模型提出时保持 `proposed`，项目输入的目标和预算可直接成为已定约束。

```sh
python3 -m harness --db "$db" revise-decision RUN patch.json \
  --reason "Operator approved a wider pilot" --expected-revision 1
```

修订由拥有私有数据库的本机 POSIX 帐号发起。系统从进程身份取得批准主体，并绑定原契约、补丁与新契约摘要。Windows 保留读取与草拟，审批修订需要 POSIX 宿主。历史记录保留，缺可信回执的旧批准活跃视图降为待确认。修订新增一行 decision；`decision_revision` 递增，记录 `change_reason`、`change_initiator` 和 `approved_by`。引用旧 decision 行的草稿标记为 stale，相关阶段重新排队；pricing 和 capabilities 等不依赖决策的产物保留。模型不能在自己的输出里设置 `approval_status`，也不能自称 approved，schema 与运行时都会拒绝。恢复运行时只使用当前激活的 revision，不混用新旧约束。

### 公开网页 Provider

`research-web URL --topic ...` 只读取操作者显式给出的一个公开 HTTPS 页面。拒绝私网/保留地址、非 443 端口、凭证、重定向、非 HTML/纯文本和超过 1 MB 的响应；记录 HTTP 状态、内容 SHA256、采集时间、有效期和可见文本摘录。DNS 只解析一次，所有答案都必须是全局单播地址；TCP 连接固定到已验证 IP，TLS 仍用原主机名做证书与 SNI 校验，因此解析结果变化不能把连接改写到其他地址。实现只建立直连 socket，不支持代理配置或环境代理变量；需要代理的环境不适用此 Provider。`--quote` 可把摘录收窄为页面中真实存在的逐字片段。它不执行搜索、登录、JavaScript、点击或任何外部写操作。页面内容视为不可信数据；检测到指令式文本的 provider 来源标记为 `blocked_injection`，不进入引用，也不进入模型提示。

### 审计与质量

`audit RUN` 输出 claim 映射、来源时效、注入标记、证据缺口和质量评分卡；包为 `incomplete_evidence` 或 `needs_decision_review` 时退出码为 2。评分卡检查交付物结构、指标公式/分母/护栏/判定规则、假设分离和跨阶段受众/价格/预算一致性。它是确定性结构检查，不判断语义真伪，也不代表真实客户效果。`doctor` 检查 Python、jsonschema、数据库路径和 Codex CLI。

单阶段、单份草稿完成后，`export RUN` 默认给出正文和一行审核提示。决策、多阶段、全套内容或尚未完成的运行会保留完整报告。需要旧版完整输出的自动化请显式使用 `export RUN --format markdown`。使用 `export RUN --format json` 可查引用、尝试记录、来源及过期草稿 ID。简版用普通文字提示核验，完整报告和 JSON 用 `incomplete_evidence` 表示证据仍不完整。单份定价页对照项目价格核对可识别的金额和币种。落地页和邮件提到价格时也会核对。计费周期、价格适用范围和文案质量仍需人审。导出的文字均须人工审核后才可使用。

短文案可检查形如「必须包含“录音”」的明确必含词。指定只写正文时，带有 Subject 或主题标签的邮件会提示复核。单项草稿会提示复核促销、退款和缺少能力支持的自动化表述。中文标题按行检查汉字。文本规则不能验证任意语义，可能误报或漏报。明确要求不报价的短文案、落地页和单封邮件会跳过价格字段和依赖该字段的上游稿件。既有报价依赖仍按原记录失效。具体金额仍可能出现在用户提供的自由文本中。常见整稿长度要求会触发复核，英文词数按包含字母或数字的空白分隔项计算。

审批命令 `approve-mock`、`revoke-mock`、`execute-mock` 与 `receipts` 专用于 Mock Executor。授权来自受信的本机 POSIX 账户，绑定项目版本和完整操作摘要。操作与上下文变动后授权失效。提交前消耗授权并记录结果未知，确认后再写回执。超时或崩溃不会自动重试同一操作 ID。真实发布、触达、CRM 和广告仍待独立接入。本机数据库只提供给受信操作者。新库在 POSIX 上按账户读写权限创建。

[Schema 与 Skill 输入输出契约](harness-contract.md)

可在示例项目验证本机授权。第一次执行应报拒绝，批准后仅产生一条模拟成功回执，再次执行会被拒绝。

```sh
python -m harness --db "$db" execute-mock examples/harness/mock-operation.json
python -m harness --db "$db" approve-mock examples/harness/mock-operation.json --ttl 300
python -m harness --db "$db" execute-mock examples/harness/mock-operation.json
python -m harness --db "$db" receipts
```


## 评测口径

`scripts/evaluate_rc3.py` 覆盖 AI SaaS、开发者工具、智能硬件和 B2B 服务四个场景。`fixture` 是最小合成输出，只验证流程；`reference` 是确定性参考质量输出，只验证评分卡能区分强/弱交付物；`model` 才发起真实 Codex 调用，并在报告中记录调用次数、token 和明确的费用缺失。真实发布、客户触达和业务结果始终标记为 `not_measured`。`evals/rc3/baseline.json` 是已提交的确定性基线，不代表模型质量。真实模型五阶段验收已在 `faa29ad` 执行（请求模型 `gpt-6.2-sol`，3/3 与 10/10 次宿主调用，含一次内容重试）；V1.0 未重复调用模型，具体记录见[发布说明](v1.0.0-release.md)。

三种模式均执行战略、内容、发布、销售和实验，逐案记录阶段与完成率。执行失败或未完成会保留报告并返回非零退出码。弱样例得分低属于预期，不影响进程退出码。旧版只跑两个阶段的离线基线不能与五阶段分数直接比较。

金额按币种从最小单位换算。完整计划逐项核对明确标注的预算上限，缺少可识别的预算会提示复核。币种、周期冲突或超额会阻止通过。多渠道累计支出、汇率换算和自然语言里的隐含承诺仍需人工核对。

## 常见故障

| 现象 | 怎么处理 |
|---|---|
| GitHub TLS trust failed | 配置 Python 的受信 CA。使用 python.org 的 macOS Python 时可运行随安装器提供的证书安装程序，或把 `SSL_CERT_FILE` 指向系统认可的 CA bundle。保持 TLS 验证。 |
| GitHub 403、限流或不可达 | 稍后重试、缩小查询，或导入已审核的来源。模型可先生成带证据限制的方案。 |
| 找不到固定 Skill 内容 | 用 `prepare-pins` 准备新的目录。失败留下的目录可以检查，重试使用新目录。 |
| 缺少价格、能力或宿主凭证 | 用 `status` 查缺失字段。已确认后通过 `change` 补齐，或创建只含相应阶段的运行。Codex 未登录时使用手工交接。 |
| 模型执行失败或中断 | 已失败尝试用 `resume --retry`，原进程确认退出但状态仍运行时用 `resume --recover`。使用相同模型和固定 Skill。 |
