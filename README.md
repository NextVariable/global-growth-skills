# Global Growth Skills · 海外增长 Agent Skills

用五个可独立安装的 Skill，帮出海团队选择首批客户、写清产品价值、验证获客渠道、跟进购买和复盘增长实验。

Five standalone Agent Skills for international go-to-market work. Choose one by the decision you need to make. The local GTM Harness is optional.

**只有 8 台 AI 录音设备样机，第一批发给谁？** 两周内只能指导 4 人。先找有线下访谈安排、能确认录音许可的独立顾问，首批最多寄 4 台。再看他们有没有用整理出的要点跟进客户，决定剩下的样机怎么分配。

这是一个假设场景。[看完整决策和改判条件](examples/ai-recorder.md) · [安装一个 Skill](#quick-start) · [查看历史对照](#evidence) · [中文文档](docs/README.md)

## Skill map

| 现在要解决什么问题 | 独立 Skill 与源码 | 可以直接拿走的结果 |
|---|---|---|
| 先进入哪个市场，服务谁？ | [GTM Strategy](https://github.com/NextVariable/global-gtm-strategy-skill) | 首选客群、暂缓选项、关键反证与验证办法 |
| 客户为什么愿意换掉旧做法？ | [Growth Content](https://github.com/NextVariable/global-growth-content-skill) | 一条标题、一页英文文案或带证据边界的定位 |
| 预算和承接能力只够一条渠道，选哪条？ | [Launch & Acquisition](https://github.com/NextVariable/global-launch-acquisition-skill) | 渠道取舍、招募稿、费用与排期 |
| 怎么推进试用、购买和续约？ | [Sales & Retention](https://github.com/NextVariable/global-sales-retention-skill) | 跟进邮件、购买条件、首次使用与续费计划 |
| 这次结果值得追加投入吗？ | [Growth Experiments](https://github.com/NextVariable/global-growth-experiments-skill) | 可比的分母、观察窗口、继续或暂停的依据 |

## Quick start

The commands below preview and install Launch & Acquisition only. Reload your client and ask `$global-launch-acquisition` for one channel, a draft and a stopping rule. Share your audience, budget and constraints. Output can be written in the language of your market.

以获客为例。使用 Git 和 Python 3.10+，在仓库根目录执行。第一条安装命令仅预览，第二条才写入。已有同名目录会受到保护。也可以按上表中各仓库的说明单独安装。

```sh
git clone --branch main https://github.com/NextVariable/global-growth-skills.git
cd global-growth-skills
python3 scripts/install.py --dest ~/.agents/skills --only global-launch-acquisition
python3 scripts/install.py --dest ~/.agents/skills --only global-launch-acquisition --install
```

重新加载客户端，直接在 Codex 中输入以下需求。

```text
使用 $global-launch-acquisition。我们有 8 台英文 AI 录音设备样机。
目标是验证独立咨询顾问会不会把访谈记录用在下一次客户跟进。
两周内可用 4 个远程指导名额。有一个允许招募的顾问社群，
也有一位科技博主愿意评测，但没有观众职业分布。
请选一条优先渠道，解释暂缓另一条的原因，起草英文招募帖。
只交草稿，不发布、不联系用户、不寄样。
```

**只要一份稿件，做到这里就可以了。** 需要接着做时，把已确认的用户、限制、依据和未决问题交给下一个 Skill。[产品背景模板](templates/product-brief.md) · [手工交接示例](handoff-example.md) · [五个固定版本](catalog.json)

## Optional GTM Harness

反复改价、跨阶段复核或需要中断后继续时，可以使用本地 Python 工作流。它保存证据、决策和草稿的依赖，帮助判断哪些要重看。项目目标与单份稿件的要求分开记录。

例如，已注明“不报价”的标题可以在产品改价后沿用，引用旧价格的邮件应重新核对。[同项目两份稿件的命令](docs/harness.md#同一项目分别起草) · [数据契约](docs/harness-contract.md)

### Run the Harness offline

以下命令在仓库根目录运行固定样例，使用临时数据库。样例展示调价后的局部更新，不调用模型，不发送消息。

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

- [AI 录音设备出海](examples/ai-recorder.md)是人工编写的教学示例，展示五个 Skill 分别能交付什么。
- [硬件订阅文案历史对照](examples/ai-recorder.md#历史对照)保留了普通提示和 Skill 各自做得更好的地方，附两份旧稿和盲审记录。
- [验收记录](validation/README.md)区分安装、离线回归与真实模型试用。商业采用、获客、转化及收入提升尚未验证。对外使用前请复核来源、授权和承诺。

## Versions and documentation

`main` 提供日常维护版本。复现历史发布请使用 [v1.0.0](https://github.com/NextVariable/global-growth-skills/releases/tag/v1.0.0)。V1.1 的 [PR #3](https://github.com/NextVariable/global-growth-skills/pull/3) 仍为 Draft / Blocked。

[文档索引](docs/README.md) · [范围](docs/product-scope.md) · [维护记录](docs/maintenance.md) · [更新日志](CHANGELOG.md) · [升级与回退](docs/upgrading.md) · [贡献](CONTRIBUTING.md) · [安全](SECURITY.md) · [MIT](LICENSE)
