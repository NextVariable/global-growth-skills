# Global Growth Skills

Five independently installable Agent Skills for international go-to-market work.
Choose a market, write copy, plan a launch, follow up with prospects or design an experiment.

**Start with the decision you need to make.** For example, if you have two weeks and $300 to reach your first users, try Launch & Acquisition. Ask for one channel, a schedule and a way to tell whether it worked. You can use that Skill on its own.

[Skill map](#skill-map) · [Quick start](#quick-start) · [Example outputs](#example-outputs) · [Optional GTM Harness](#optional-gtm-harness) · [Documentation](docs/README.md)

## Skill map

| Decision | Independent Skill | Typical output |
|---|---|---|
| Which market and customers should we pursue first? | [GTM Strategy](https://github.com/NextVariable/global-gtm-strategy-skill) | Market and customer selection, competitive trade-offs, entry path |
| How should we explain the product’s value? | [Growth Content](https://github.com/NextVariable/global-growth-content-skill) | Positioning, landing page copy, articles and social drafts |
| How do we reach the right audience? | [Launch & Acquisition](https://github.com/NextVariable/global-launch-acquisition-skill) | Channel choice, launch plan, partnerships and execution checklist |
| How do we support purchase, activation and renewal? | [Sales & Retention](https://github.com/NextVariable/global-sales-retention-skill) | Discovery, pilots, follow-up, activation and expansion plans |
| What should we test next? | [Growth Experiments](https://github.com/NextVariable/global-growth-experiments-skill) | Experiment design, metrics, safeguards and continue/stop criteria |

Skill instructions are primarily in Chinese. Drafts can be produced in the audience’s language.

## Quick start

### Try one Skill

Follow the install instructions in the relevant repository above, or use this catalog with Git and Python 3.10+. The first command after checkout previews the selection. The second installs the pinned Launch & Acquisition Skill in a fresh destination.

```sh
git clone https://github.com/NextVariable/global-growth-skills.git
cd global-growth-skills
git switch --detach v1.0.0
python3 scripts/install.py --dest ~/.agents/skills --only global-launch-acquisition
python3 scripts/install.py --dest ~/.agents/skills --only global-launch-acquisition --install
```

Reload the client, then invoke a Skill with your product and constraints:

```text
使用 $global-launch-acquisition。
我们做英语日志排查工具，已有可运行示例、落地页和45秒演示。
两周能投入12小时，预算300美元，最多支持4个新团队。
请选一条优先获客路径，给具体执行包、时间安排和观察方法。
本次只准备，不对外发送或发布。
```

Expect a draft to review. The Skill does not contact prospects or publish anything.

### Combine Skills when needed

For a landing page and launch plan, share the [product brief](templates/product-brief.md) with Growth Content, review its copy, then pass the agreed positioning to Launch & Acquisition. See the [manual handoff](handoff-example.md).

To install the entire catalog in a fresh destination, omit `--only` from the preview and install commands. The installer preserves licenses and refuses to overwrite existing installations.

## Example outputs

- [RC3 GTM package](evals/rc3/example-package.md) — deterministic reference output showing positioning, channel planning and experiment design.
- [RC2 model-generated package](evals/rc2/example-package.md) and [JSON](evals/rc2/example-package.json) — historical draft from a public-product evaluation, with its evidence review state.
- [Manual handoff](handoff-example.md) — pass the product context, decisions and open questions between Skills.

## Optional GTM Harness

Use the local Python CLI when you need shared evidence, approved constraints or checkpoints across stages. A run can use an offline fixture, an authenticated Codex host or manual handoff. You can skip this setup for the Skill example above.

<details>
<summary>How the Harness coordinates work</summary>

```mermaid
flowchart LR
  Context["Product brief and evidence"] --> CLI["Harness CLI"]
  Catalog["Catalog: five pinned Skill versions"] --> Plan["Stage selection and dependencies"]
  CLI --> Plan
  Plan --> Host["Fixture, Codex or manual handoff"]
  Host --> Checks["Evidence and decision checks"]
  Checks --> State[("Local SQLite checkpoints")]
  State --> Plan
  State --> Export["Markdown and JSON for review"]
```

- **Scope the work.** Select stages by goal or explicitly. Run only acquisition, for example, or coordinate all five stages.
- **Trace evidence.** Track quotes, freshness and conflicts from public GitHub or an explicitly supplied public HTTPS page. Check whether each quote supports the claim before relying on it.
- **Preserve decisions.** A versioned decision contract carries approved constraints across stages and keeps proposals visible for approval.
- **Resume and revise.** Checkpoints save completed work. Changes to context or evidence invalidate affected drafts so they can be regenerated.
- **Review the output.** Export drafts and use `audit` to inspect evidence coverage and structural gaps.

</details>

### Run the Harness offline

From the cloned repository, run the fixture workflow. It uses a temporary local database and makes zero model calls.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-harness.txt
work="$(mktemp -d)"
db="$work/project.sqlite"
python -m harness --db "$db" init examples/harness/project.json
python -m harness --db "$db" start demo --goal "完整 GTM"
python -m harness --db "$db" step demo
python -m harness --db "$db" resume demo
python -m harness --db "$db" change examples/harness/price-change.json
python -m harness --db "$db" resume demo
python -m harness --db "$db" export demo > "$work/gtm-package.md"
```

For a single channel task, use `start channel --stages launch`. The guide includes a reproducible public-research example, authenticated Codex execution and recovery commands. [Harness guide](docs/harness.md)

## Release and maintenance status

**Stable: [v1.0.0](https://github.com/NextVariable/global-growth-skills/releases/tag/v1.0.0).** Active development is frozen and the project is in maintenance mode. V1.1 underwent real-model acceptance and received **FAIL**. [PR #3](https://github.com/NextVariable/global-growth-skills/pull/3) remains Draft / Blocked. Real commercial outcomes were not measured. [Release status and maintenance record](docs/maintenance.md)

## Validation and limits

The stable release has deterministic regression and installer checks, with Linux, macOS and Windows CI. Historical model runs are tied to the commits documented in the release notes. Fixture scores describe output structure. Claims and free-text decision consistency still require human review. The Harness produces internal drafts and plans. Real customer acquisition, conversion and revenue effects remain unmeasured.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/validate.py
```

[Validation records](validation/README.md) · [V1.0 release notes](RELEASE_NOTES.md) · [Quality boundaries](docs/quality.md)

## Documentation and project policies

[Documentation index](docs/README.md) · [Product scope](docs/product-scope.md) · [Architecture and recovery](docs/harness.md) · [Technical contracts](docs/harness-contract.md)

[MIT License](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md) · [Changelog](CHANGELOG.md) · [Upgrade and rollback](docs/upgrading.md)
