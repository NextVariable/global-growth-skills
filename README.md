# Global Growth Skills · 海外增长 Agent Skills

一个仓库，五个可独立安装和调用的 Skill。帮出海团队选择首批客户、写清产品价值、验证获客渠道、跟进购买和复盘增长实验。

Five standalone Agent Skills for international go-to-market work. Choose one by the decision you need to make. The local GTM Harness is optional.

**只有 8 台 AI 录音设备样机，第一批发给谁？** 两周内只能指导 4 人。先找有线下访谈安排、能确认录音许可的独立顾问，首批最多寄 4 台。再看他们有没有用整理出的要点跟进客户，决定剩下的样机怎么分配。

这是一个假设场景。[看完整决策和改判条件](examples/ai-recorder.md) · [安装一个 Skill](#quick-start) · [查看历史对照](#evidence) · [中文文档](docs/README.md)

## Skill map

| 现在要解决什么问题 | 独立 Skill 与源码 | 可以直接拿走的结果 |
|---|---|---|
| 先进入哪个市场，服务谁？ | [GTM Strategy](skills/global-gtm-strategy-skill/SKILL.md) `$global-gtm-strategy-skill` | 首选客群、暂缓选项、关键反证与验证办法 |
| 客户为什么愿意换掉旧做法？ | [Growth Content](skills/global-growth-content/SKILL.md) `$global-growth-content` | 一条标题、一页英文文案或带证据边界的定位 |
| 预算和承接能力只够一条渠道，选哪条？ | [Launch & Acquisition](skills/global-launch-acquisition/SKILL.md) `$global-launch-acquisition` | 渠道取舍、招募稿、费用与排期 |
| 怎么推进试用、购买和续约？ | [Sales & Retention](skills/global-sales-retention/SKILL.md) `$global-sales-retention` | 跟进邮件、购买条件、首次使用与续费计划 |
| 这次结果值得追加投入吗？ | [Growth Experiments](skills/global-growth-experiments/SKILL.md) `$global-growth-experiments` | 可比的分母、观察窗口、继续或暂停的依据 |

## Quick start

一次只选一种安装方式。下面用硬件获客举例。若你从官网涨价案例过来，可直接[试写老客户邮件](#first-email)。无需安装 Harness 或其他 Skill。

在终端运行安装命令。已有同名安装时，先看[更新与回退](docs/upgrading.md)，避免覆盖自己的修改。

**在当前项目安装一个 Skill**（需要 Node.js 和 Git）

```sh
npx skills add NextVariable/global-growth-skills --skill global-launch-acquisition --agent codex --copy
```

换用其他 Skill 时，把 `--skill` 后的名称替换为表中的调用名，去掉开头的 `$`。

**按固定版本安装**（需要 Git 和 Python 3.10+）

下面两条 Python 命令分别预览和安装。可在 `--only` 后列出多个名称，省略该选项则安装全部五个。已有同名目录会受到保护。[从旧仓库迁移或回退](docs/upgrading.md)

```sh
git clone --branch v1.0.1 https://github.com/NextVariable/global-growth-skills.git
cd global-growth-skills
python3 scripts/install.py --dest ~/.agents/skills --only global-launch-acquisition
python3 scripts/install.py --dest ~/.agents/skills --only global-launch-acquisition --install
```

在 Codex 中重新打开目标项目，新建对话并输入 `$global-launch-acquisition`。确认能选中同名 Skill 后，把下面整段发到对话框。若找不到，检查项目下或用户目录下的 `.agents/skills/global-launch-acquisition/SKILL.md`，以及当前打开的项目是否正确。

```text
使用 $global-launch-acquisition。我们有 8 台英文 AI 录音设备样机。
目标是验证独立咨询顾问会不会把访谈记录用在下一次客户跟进。
两周内可用 4 个远程指导名额。有一个允许招募的顾问社群，
也有一位科技博主愿意评测，但没有观众职业分布。
请选一条优先渠道，解释暂缓另一条的原因，起草英文招募帖。
只交草稿，不发布、不联系用户、不寄样。
```

**只要一份稿件，做到这里就可以了。** 需要接着做时，把已确认的用户、限制、依据和未决问题交给下一个 Skill。[产品背景模板](templates/product-brief.md) · [手工交接示例](handoff-example.md) · [固定版本清单](catalog.json)

## First email

**复现官网的老客户邮件** · [查看模拟情境](https://francis-site.pages.dev/projects/global-growth/)

在一个没有同名安装的新项目中打开终端，运行下面这条命令，确认目标是当前项目的 `.agents/skills/global-sales-retention`。

```sh
npx skills add NextVariable/global-growth-skills --skill global-sales-retention --agent codex --copy
```

重新打开这个项目，在 Codex 新对话中选中 `$global-sales-retention`，输入下面整段。安装命令里不带 `$`，对话里要带。

```text
使用 $global-sales-retention。请给已付费的顾问团队写一封英文邮件。
老客户每队每月仍付 20 美元，新签才是 30 美元。手动 CSV 导出暂停，旧文件仍可用，恢复时间未知。
问对方下次交付是否必须导出新 CSV，若需要，问清用途和最晚需要时间。
只给邮件正文，不索要客户机密，不请求转介绍，不发送。
```

核对结果时，看邮件有没有说明老客价格不变、区分旧文件和新导出、问清交付需求。不要承诺恢复时间。[与历史英文草稿对照](validation/release-20261028/02-delivery-v2-current.md)。单独试写邮件无需跑完整流程。

## Optional GTM Harness

反复改价、跨阶段复核或需要中断后继续时，可以使用本地 Python 工作流。它保存证据、决策和草稿的依赖，帮助判断哪些要重看。项目目标与单份稿件的要求分开记录。

例如，已注明“不报价”的标题可以在产品改价后沿用，引用旧价格的邮件应重新核对。[同项目两份稿件的命令](docs/harness.md#同一项目分别起草) · [数据契约](docs/harness-contract.md)

### Run the Harness offline

以下命令在仓库根目录运行固定样例，使用临时数据库。样例展示调价后的局部更新，不调用模型，不发送消息。导出的简化样稿会显示 `needs_quality_review` 和较低的结构评分，用于演示复核提示。详见[评估说明](docs/harness.md)。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-harness.txt
work="$(mktemp -d)"
db="$work/project.sqlite"
python -m harness --db "$db" init examples/harness/project.json
python -m harness --db "$db" start demo --goal "完整 GTM"
python -m harness --db "$db" resume demo
python -m harness --db "$db" change examples/harness/price-change.json
python -m harness --db "$db" resume demo
python -m harness --db "$db" export demo > "$work/gtm-package.md"
```

## Evidence

- [开源产品英语首用盲评](validation/first-use-blind/README.md) · 同一简报，三对草稿，匿名换序评分。含原文、失访问题、修订及同题复测。

- [新签涨价，CSV 导出暂停，还要招新吗？](validation/release-20261028/02-delivery-v2-current.md) 这次历史模拟演练保留了[原始任务](validation/release-20261028/00-request-and-routing.md)、[改价前草稿](validation/release-20261028/01-delivery-v1.md)和[核验范围](validation/release-20261028/03-impact-and-status.md)。可对照新老客户邮件及暂停转介的条件。没有真实客户触达或付款。
- [AI 录音设备出海](examples/ai-recorder.md)是人工编写的教学示例，展示五个 Skill 分别能交付什么。
- [硬件订阅文案历史对照](examples/ai-recorder.md#历史对照)保留了普通提示和 Skill 各自做得更好的地方，附两份旧稿和盲审记录。
- [验收记录](validation/README.md)区分安装、离线回归与真实模型试用。商业采用、获客、转化及收入提升尚未验证。对外使用前请复核来源、授权和承诺。

## Versions and documentation

[v1.0.1 正式版](https://github.com/NextVariable/global-growth-skills/releases/tag/v1.0.1) 的[固定安装说明](docs/v1.0.1-release.md)可用于复现。需要[尚未发布的维护修复](CHANGELOG.md)时，把安装命令中的 `--branch v1.0.1` 换成 `--branch main`。复现历史发布请使用 [v1.0.0](https://github.com/NextVariable/global-growth-skills/releases/tag/v1.0.0)。V1.1 的 [PR #3](https://github.com/NextVariable/global-growth-skills/pull/3) 仍为 Draft / Blocked。

[文档索引](docs/README.md) · [范围](docs/product-scope.md) · [维护记录](docs/maintenance.md) · [更新日志](CHANGELOG.md) · [升级与回退](docs/upgrading.md) · [贡献](CONTRIBUTING.md) · [安全](SECURITY.md) · [MIT](LICENSE) · [第三方许可](THIRD_PARTY_NOTICES.md)
