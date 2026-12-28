# Global Growth Skills · Product scope

Five independently installable Agent Skills help teams take a product to an international market. Start with the question a team has to answer this week. A decision, a short draft or a calculation can be the entire deliverable.

## Which part should I use?

| Task | Start here | What to check |
|---|---|---|
| Choose an initial market and customer | GTM Strategy | Who can you reach, what would they replace, and what evidence would reverse the decision? |
| Explain value | Growth Content | Can the audience use every promised feature today? |
| Reach prospective customers | Launch & Acquisition | Which channel fits the available time, budget and capacity? |
| Support first use and purchase | Sales & Retention | What action demonstrates value, and which terms have been approved? |
| Decide whether to continue | Growth Experiments | Who had time to complete the task, what was counted and what would stop the test? |

[Choose and install one Skill](../README.md#quick-start) · [Worked hardware example](../examples/ai-recorder.md) · [Capability details](capabilities.md)

For a second task, pass on the relevant facts, uncertainties and approved decisions in [plain text](../handoff-example.md). Each [Skill directory](../skills/) is self-contained. The [catalog](../catalog.json) pins all five to one source commit for reproducible installs.

### When to use the optional GTM Harness

Use the local workflow when you need saved decisions, source review, selective updates or recovery after interruption. For example, an approved price change can require a new quote while a headline that explicitly omits price remains usable. Only selected stages run. The operator reviews the result before external use.

## Maintenance scope

- Current maintenance on `main` covers the catalog, installer, workflow reliability, examples and documentation.
- [v1.0.1](v1.0.1-release.md) is the current maintenance release. [v1.0.0](v1.0.0-release.md) and its results remain available for historical reproduction.
- V1.1 failed acceptance. [PR #3](https://github.com/NextVariable/global-growth-skills/pull/3) remains Draft / Blocked. [Decision and evidence](maintenance.md)

## Out of scope / non-goals

- No sixth Skill and no new research provider.
- No new agent runtime, multi-agent architecture, orchestrator or SQLite rewrite.
- No SaaS frontend, CRM, outreach automation, ad buying or unsupervised
  marketing action.
- No claim that an unmet question or an unverified assumption is a fact.
- No invented market size, demand, adoption or willingness to pay.
- No automatic publishing, customer contact, CRM write or ad spend.

## Evidence boundaries

- Engineering validation, model quality and business outcome are three
  different claims and are reported separately.
- Structural benchmark scores are deterministic delivery-shape checks; they are
  not commercial-quality scores.
- V1.1 underwent real-model acceptance. The final candidate completed Content
  from a saved Strategy checkpoint. Acquisition was rejected and later stages
  did not run. Earlier runs and deterministic checks retain their recorded scope.
- Real commercial outcomes remain unmeasured.
- Public Hacker News or GitHub activity is a signal, not demand, adoption,
  paying customers or market size.

## Version stop conditions

A version may be released only when all of the following hold:

1. Deterministic suite is green: harness tests, installer tests, privacy scan
   (current and history), static analysis, release gate.
2. CI is green on the exact release head.
3. No open P0 (security or data integrity) or P1 (core GTM task blocked) defect.
4. README, release notes and the runtime version string agree.
5. The shared source commit resolves and all five Skills install in a clean directory.
6. Evidence boundaries are recorded, and every unexecuted check is marked
   NOT TESTED with its reason.
7. The Product Owner authorizes merge, tag and GitHub Release.

## Freeze rules

- Maintain the released 1.0 line. V1.1 stays frozen as a draft.
- Record outstanding issues in the maintenance backlog. Resuming V1.1
  requires explicit Product Owner authorization based on a real usage need.

## Maintenance mode

- No automatic next version and no automatic V1.2 / V2.0 work.
- Backlog classes:
  - **P0** — security or data-integrity defect.
  - **P1** — a core user task cannot be completed.
  - **P2** — experience, performance or documentation improvement.
  - **Future** — unvalidated feature ideas.
- P2 and Future items are not scheduled without evidence.
