---
name: mini-step-plan
description: Create or revise 步骤.md and Codex implementation plans for a defined engineering goal. Connect local evidence and relevant GitHub reuse decisions to the fewest actionable steps with observable checks
---

# Mini Step Plan

## Core principle

Keep the current engineering goal more visible than the process

A valid plan uses the shortest path that can implement and verify the requested capability without expanding it into a research program, refactor, benchmark suite, or documentation campaign

Minimal means no unnecessary work, not missing implementation detail. A detailed step can be the smallest sufficient step. Evidence and executable steps are both required: a strong research table does not replace instructions for implementation, and detailed instructions do not replace evidence for the chosen approach

## Scope contract

A plan or `步骤.md` request covers planning only. Inspect relevant sources, compare options as needed and describe future checks. Return requested text in chat or write only the requested plan file. Start implementation only when requested, following the user’s scope and sequence

Before using another skill, check its workflow against the current request. For planning alone, limit helpers to read-only diagnosis and comparison. If a workflow requires extra files, commits, changes to the project, hardware access or a switch to another planning workflow, apply just the relevant reasoning here. Do the same if the skill is unavailable. Never let a helper expand the deliverable or permissions

Make the goal, baseline, scope limits and observable completion criteria easy to find. Put each criterion in the first step that can prove it, including checks that require several changes to work together

## Before planning

Perform a lightweight context check using the actual project sources available

Identify

- current implementation and stable baseline
- directly relevant files, interfaces, configuration and tests
- project code style, naming, logging and comment format
- already completed work that must not become a new step
- explicit user constraints and non-goals

Reading code, understanding architecture and locating modification points are normally preparation for a real implementation step, not standalone main steps

Create a separate investigation step only when unresolved technical uncertainty blocks implementation and cannot be removed by the normal pre-edit inspection of the implementation step

For a bug or unexpected behavior, first apply the root-cause investigation from `systematic-debugging` within the scope above. Use observed failures and code paths to distinguish confirmed causes from hypotheses. If diagnosis still requires a change or experiment, describe the discriminating check and its possible next actions in the plan

### Research each key technical decision on GitHub

Before choosing a path or size, identify the decisions that affect implementation or verification, including failure handling, ownership and integration. Check what the project, standard library, platform and installed dependencies already provide

Skip GitHub for a fixed edit only when all of the following hold. Cite the local evidence and omit upstream fields in that case, regardless of task size

- The user specified the exact change and did not request research
- Local sources establish the entry point and a check that distinguishes the intended result from the old behavior
- No technical choice remains, including external behavior, versions, compatibility and failure handling

Search GitHub separately for each key decision, including when the local reading suggests custom work. Look beyond current dependencies when an independent implementation could fill a gap. Honor an explicit offline or local-only scope and identify any resulting evidence gap

- Search separately by capability, failure mode and dependency version using GitHub search, `gh search`, or web search scoped to GitHub. Use public terms for private project contexts. Start with the official project, framework or standard maintainer, or original authors. When the natural upstream covers only part of a decision, search for maintained implementations of the uncovered part
- Open the relevant source, tests, documentation or release and check actual behavior, version and API compatibility, integration and maintenance cost, and license when adding a dependency or copying code. Use repository ownership and first-party evidence to establish authority
- Decide what to reuse as-is, what needs a thin adapter, what is useful as a reference, and what remains local. Prefer the closest sufficient implementation. Propose new local code only for a concrete mismatch with a checked option or a project-specific responsibility the upstream leaves to its caller
- Cover all key decisions before selecting steps. One repo can support several decisions when specific evidence covers each one. If a step introduces an uncovered material decision, check it first and update the basis before returning the plan

Carry each decision into the draft with its inspected evidence, reuse boundary, local gap and implementing step. Keep this correspondence in the plan itself, using matching decision names or links rather than a second tracking document. A local symptom, search-result title or list of repository links is not a substitute for a checked upstream behavior. Cite only what the inspected source supports and label the project's proposed extension separately

Carry forward verified evidence from `repo-analysis-intake` or the conversation for the same decision and compatible version. Search again to fill coverage gaps or recheck outdated evidence. If you did not find a usable match, name the strongest options or meaningful search scope and the disqualifying gap. If access failed, report the affected decision and treat the reuse conclusion as provisional

Complete this search while preparing the plan. If a concrete uncertainty still blocks implementation, apply the investigation step gate

### Resolve competing approaches

Only when materially different architectures remain plausible, use the comparison method from `brainstorming` within the same scope. Weigh the options against the project constraints and carry the recommendation and decisive trade-off into this plan

## Relative task sizing

Use T-shirt sizing, an Agile relative estimation technique. After choosing the implementation path, assess the remaining work by affected components and interfaces, integration or migration effort, key uncertainty and the verification the result requires. Size the work before breaking it into steps. Use the following anchors to select this skill's output format. [Atlassian estimation guide](https://www.atlassian.com/agile/project-management/estimation#how-story-point-scales-work)

| Size | Scope anchor | Default output |
|---|---|---|
| XS · Extra Small | Local change at a known entry point with a direct check | Compact |
| S · Small | Bounded change within one subsystem or a small integration on a known interface | Compact |
| M · Medium | Coordinated change across components or a material interface change | Full |
| L · Large | Cross-subsystem work with compatibility, migration or staged verification | Full |
| XL · Extra Large | Several phases that can be verified and delivered independently | Full for the current phase |

Show the size, its full name and one concrete reason near the top of every plan, such as `**规模** XS（Extra Small） · 改动集中在现有 CLI 入口，运行三条命令即可验证`. If a material unknown makes the estimate provisional, name it in the reason

Treat already completed capabilities as baseline evidence. When revising a plan with execution history, preserve completed items and size only remaining work

Use [COMPACT_TEMPLATE.md](COMPACT_TEMPLATE.md) for Compact and [STEP_TEMPLATE.md](STEP_TEMPLATE.md) for Full. Honor an explicit user format

## Step deletion test

For every proposed main step ask

> If this step is removed, can the current goal still be implemented and verified correctly

If yes, remove it from the main plan or move it to Later Optional

Do not create separate main steps for routine build, documentation, commit, formatting, inspection, reporting, code reading, architecture understanding, or locating modification points when they can be part of the relevant implementation step

## Investigation step gate

A standalone investigation step is allowed only when all are true

- a concrete uncertainty blocks implementation
- normal inspection inside the implementation step is insufficient
- the investigation has a specific question to answer
- the investigation has an explicit exit condition
- resolving it will directly determine the next implementation action

Do not create vague steps such as

- analyze the project
- understand the code
- design the solution
- inspect the architecture

unless one of them satisfies the gate above

## Minimum evidence ladder

Use the lowest-cost evidence that can directly establish the current completion criterion

Default ladder

1. static inspection or configuration validation
2. existing unit or component tests
3. build, lint or compile checks
4. simulation, replay, recorded dataset, CSV or rosbag
5. bench or subsystem hardware test
6. full real-machine test

Do not move to a more expensive evidence level when a lower level already proves the required criterion

A higher level is justified only when the completion criterion depends on behavior that the lower level cannot establish

Reuse one valid dataset or experiment for multiple checks whenever technically sound

Plan verification with existing checks, direct commands or disposable probes. When a short command and expected result establish the criterion, put those next to the change. Keep existing test assets in place. The final change must contain no new test files, fixtures, harnesses or `tests/` directory, including tests written outside that directory. Use inline or temporary probes for gaps and clean up any temporary files created for verification before delivery

## Experiment gate

Default to zero or one hardware experiment per capability

Add another experiment only when all are true

- existing tests, static checks, simulation, recorded data, CSV or rosbag cannot establish the result
- the experiment directly proves a current completion criterion
- the experiment is not merely useful for future research or optimization

## Plan change budget

During execution, new findings must not automatically cause a full plan rewrite

For every newly discovered item ask

> Does this block the current goal or invalidate the current plan

If no

- move it to Later Optional
- do not change current progress counting

If yes

- record the evidence
- make the smallest incremental plan change required
- preserve completed steps
- preserve still-valid future steps
- add, split, or revise only the minimum blocked portion

A plan may grow from S to M or M to L when evidence requires it, but it must not be replaced by a new large plan merely because new optional work was discovered

## Execution prompt contract

Write each step as a task-specific instruction that can serve as its Codex prompt. Name the change, the actual file or interface when established, and the check that proves the result. Include the chosen upstream reference in the step when the executor needs it

### Make each step implementable

For each unfinished step, explain the observable capability delivered and enough of the change that the executor does not have to choose a new architecture before starting

- Locate the responsible existing files, functions, interfaces or configuration. Describe what stays in use and which checked upstream behavior is reused, adapted or only referenced. Mark new names or interfaces as proposed, rather than implying they already exist
- State how the behavior changes. Include the relevant algorithm or data transformation, producer/consumer connection, state transition, persistence or compatibility rule, and failure handling when that behavior is part of the task. Select the details this step actually needs, not a fixed inventory for every change
- Split coordinated changes into concrete subitems under the same capability when this makes the implementation clear. A single sentence such as “add interlocks”, “improve replay” or “tighten requests” is insufficient when several entry points or distinct behaviors must change
- Pair the change with a concrete input or fault, an existing check or executable verification method, and an observable expected result. A command alone, “run regression” or “verify it works” is insufficient. Use established tolerances or identify a material threshold still to be supplied; do not invent acceptance numbers
- Name the prerequisite interface or output, relevant constraints and any unresolved blocker the executor needs. Show how the next step uses the result. Preserve existing contracts unless the task requires changing them

Choose Compact or Full to control presentation length, not completeness. Compact can combine these details into one item and its check; Full should preserve useful implementation detail in subitems. Do not shorten an already useful plan merely to reduce the number of lines. A request for a complete plan covers the whole requested capability even if the first implementation batch is smaller

For `步骤.md` and agent execution plans, put one shared execution note at the end. The handoff consists of the chosen step and this note. Keep each required input, check and expected outcome in the step, even if a separate acceptance section summarizes the combined result. Give the common instructions below once and use separate copyable blocks only on request. A chat recommendation can end after the verifiable steps

- Execute the selected step and read its directly relevant code, tests and configuration before editing. Reuse current interfaces and follow local naming, code, comment, logging and error-handling conventions
- Make the smallest change that fully satisfies the selected step and preserves existing behavior. Start with project code, the standard library, platform features or current dependencies. Expand only for a concrete gap in a supported flow. Keep refactors and documentation outside the edit unless required by the task. Create or switch branches, commit or push only when explicitly requested
- Use existing checks or one-off commands. Remove temporary verification artifacts created by the work before delivery and leave no new test files, fixtures, harnesses or `tests/` directory. Report changed files, actual commands and results, and any unverified criteria. Mark completion or PASS only with fresh evidence
- In natural-language explanations, new Markdown and reports, use no Chinese full stops anywhere and put no punctuation at the end of any paragraph. Preserve code, commands, configuration and existing comment syntax
- During authorized execution, use `requesting-code-review` for important changes and `verification-before-completion` before claiming completion when available and within scope
- Keep optional discoveries outside current progress. Preserve completed work and revise only the steps affected by evidence that blocks the plan

## Plan presentation

Start with a single title named for the task. In the opening give the recommended approach and intended result, followed by the decisive local evidence and any applicable GitHub evidence. Keep links with the claim they support. Put implementation steps immediately after this context and place each verification with its change

In `方案依据`, give each key decision its own entry showing the checked upstream, the part that can be reused or adapted, the exact work the project still owns and the step that implements the decision. For every proposed upstream reuse, give the GitHub owner and repository name, what the project does, the version, branch or commit checked, a repository link and a link to the evidence for the reusable capability. Include license or maintenance when they affect adoption. If a candidate is only a reference, say what is transferable. When selecting a local solution over upstream alternatives, explain the mismatch or missing evidence. A short plan can cover a single decision in one bullet

Compact uses a short list of steps. Full uses the same reading order and adds technical details, dependencies or cross-step acceptance only where those details help execution. Track a step's status in its own checklist item when needed. Omit empty sections, duplicate progress tables and repeated summaries. Add later work only when there is something concrete worth tracking

## Check the actual draft before delivery

Perform these checks on the plan you are about to return, not just on the skill file or an earlier example

- Trace every requested behavior to an implementation subitem and a check that would expose its absence or failure. Preserve completed baseline work; do not quietly defer a requested capability to optional work
- For a fixed edit, confirm the local check would fail on the old behavior
- Trace each key technical decision to upstream evidence for the claimed behavior and version or an explicit gap. Check each final evidence link, including reused links, against the inspected revision. Prefer commit permalinks. Read line numbers from the source file itself. Search snippets and extracted page views may renumber lines. If only the location is uncertain, link the checked file and name the symbol, test or section. If the behavior itself is unverified, report the gap
- Hide the rest of the plan and read just the chosen step and shared note. Can the executor locate the entry points, apply the intended change within its constraints and detect a failed interaction? Replace vague references to other sections with the missing details, without copying entire tables
- Check both directions together. If improving the evidence removed implementation detail, restore that detail. If adding implementation detail introduced a new technical decision, check its upstream and update the basis
- Confirm the opening states the recommended path, relative size and reason; verification uses the lowest sufficient evidence; dependencies are clear; shared execution instructions appear once when needed
- Remove Chinese full stops throughout the final prose and strip terminal punctuation from paragraphs, headings, list items, table cells and the execution note. Preserve code, commands, configuration, links and Markdown syntax

Repair missing evidence, missing steps or vague checks before returning the plan. If access or a material unknown prevents a decision, name the affected step and unresolved choice, keep independent steps usable and describe the plan as conditional at that point. Do not claim the plan fully researched or ready to execute while the executor still has to make that unacknowledged choice

Skill validation checks syntax and scaffold structure, not planning behavior. When reporting a skill change as behaviorally verified, inspect the generated plan and the corresponding tool evidence for both upstream coverage and executable steps. Distinguish planned verification from checks actually run. Do not append a ceremonial PASS checklist or create a separate evidence document merely to assert compliance
