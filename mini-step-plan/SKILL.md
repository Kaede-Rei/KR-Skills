---
name: mini-step-plan
description: Create or revise 步骤.md and minimal engineering implementation plans. Check existing code and relevant GitHub upstreams, assess relative size, and write the smallest verifiable steps.
---

# Mini Step Plan

## Core principle

Keep the current engineering goal more visible than the process

A valid plan uses the shortest path that can implement and verify the requested capability without expanding it into a research program, refactor, benchmark suite, or documentation campaign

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

If the request is primarily a bug, unexplained failure, or unexpected runtime behavior

**REQUIRED SUB-SKILL WHEN AVAILABLE:** Use `systematic-debugging` first and plan from evidence rather than guessed causes

### Check GitHub before choosing an implementation path

Use the local baseline to identify what the project already covers and which capability or behavior to compare upstream. For new capabilities, behavior fixes with an identifiable upstream, integration, or changes to a technical approach, search GitHub for comparable implementations before recommending a solution or splitting the work into steps. For a mechanical edit with a fixed approach, local evidence can be sufficient. Honor an explicit offline or local-only scope

- Search by capability, ecosystem and the terms upstream uses. Use available GitHub search, `gh search`, or web search scoped to GitHub. Use public search terms when the project context is private
- Start with official repositories, framework or standard maintainers, or the original authors. Use stars to discover candidates, upstream ownership to judge authority, relevant source or tests to check behavior, and releases to check version and maintenance
- Compare the strongest one to three candidates on actual feature coverage, interface and version compatibility, and integration and maintenance cost. Check the license when proposing a dependency or copying code
- Keep existing project code or dependencies when they already meet the goal. Otherwise choose direct reuse, a thin adaptation, borrowing a pattern, or a small local implementation. Explain the choice with links to the evidence that decided it

Carry forward verified upstream evidence from `repo-analysis-intake` or the current conversation. Search again only to fill a relevant gap or recheck outdated evidence. If the search finds no suitable option, state the decisive mismatch or the scope checked. If access failed, state the coverage gap and proceed from local evidence where possible

Complete this search while preparing the plan. If a concrete uncertainty still blocks implementation, apply the investigation step gate

### Resolve competing approaches

If multiple materially different architectures remain plausible after checking the project and upstream options

**CONDITIONAL SUB-SKILL:** Use `brainstorming`

Do not use brainstorming for bounded work with an obvious existing implementation path

If a referenced sub-skill is unavailable, perform only the minimum equivalent check needed to continue and never expand the plan merely because the dependency is missing

## Scope contract

Make the current goal, relevant baseline, material scope limits and observable completion criteria easy to find. Put each criterion next to the step that proves it. Add a separate acceptance check only for a result that depends on multiple steps

Treat a request for a plan or `步骤.md` as a planning deliverable. Apply the reuse search, sizing and per-step verification requirements without waiting for the user to list them. Start implementation when the user requests implementation

## Relative task sizing

Use T-shirt sizing, an Agile relative estimation technique. After choosing the implementation path, assess the remaining work by affected components and interfaces, integration or migration effort, key uncertainty and the verification the result requires. Size the work before breaking it into steps. Use the following anchors to select this skill's output format. [Atlassian estimation guide](https://www.atlassian.com/agile/project-management/estimation#how-story-point-scales-work)

| Size | Scope anchor | Default output |
|---|---|---|
| XS (Extra Small) | Local change at a known entry point with a direct check | Compact |
| S (Small) | Bounded change within one subsystem or a small integration on a known interface | Compact |
| M (Medium) | Coordinated change across components or a material interface change | Full |
| L (Large) | Cross-subsystem work with compatibility, migration or staged verification | Full |
| XL (Extra Large) | Several phases that can be verified and delivered independently | Full for the current phase |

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

For `步骤.md` and agent execution plans, put one shared execution note at the end. Explain that the executor uses the note and the chosen step together. Include the common instructions below once and use separate copyable prompt blocks only when the user asks for them. A chat recommendation can end after the verifiable steps

- Execute the selected step and read its directly relevant code, tests and configuration before editing. Reuse current interfaces and follow local naming, code, comment, logging and error-handling conventions
- Make the smallest change that fully satisfies the selected step and preserves existing behavior. Start with project code, the standard library, platform features or current dependencies. Expand only for a concrete gap in a supported flow. Keep refactors and documentation outside the edit unless required by the task. Create or switch branches, commit or push only when explicitly requested
- Use existing checks or one-off commands. Remove temporary verification artifacts created by the work before delivery and leave no new test files, fixtures, harnesses or `tests/` directory. Report changed files, actual commands and results, and any unverified criteria. Mark completion or PASS only with fresh evidence
- In natural-language explanations, new Markdown and reports, use no Chinese full stops anywhere and put no punctuation at the end of any paragraph. Preserve code, commands, configuration and existing comment syntax
- For important code changes use `requesting-code-review` when available. Before marking a step complete use `verification-before-completion` when available
- Keep optional discoveries outside current progress. Preserve completed work and revise only the steps affected by evidence that blocks the plan

## Plan presentation

Start with a single title named for the task. In the opening give the recommended approach and intended result, followed by the decisive local and GitHub evidence. Keep links with the claim they support. Put implementation steps immediately after this context and place each verification with its change

Compact uses a short list of steps. Full uses the same reading order and adds technical details, dependencies or cross-step acceptance only where those details help execution. Track a step's status in its own checklist item when needed. Omit empty sections, duplicate progress tables and repeated summaries. Add later work only when there is something concrete worth tracking

## Plan quality gate

Before returning the plan verify

- the opening explains the goal, chosen path and evidence for reuse or local implementation
- the opening names the relative size and grounds it in the actual change and verification scope
- each unfinished step advances the goal and pairs a concrete change with the lowest sufficient check
- the first action is easy to find, and shared execution instructions appear once at the end when needed
- the steps and execution note use the smallest sufficient change and verify without leaving new test assets
- any investigation, hardware experiment, or cross-step acceptance check is justified by the actual completion criteria
- the plan itself follows the punctuation rule. Check headings, bullet text, prose and the execution note for any U+3002 Chinese full stop or punctuation at paragraph endings. Use line breaks or rewrite where needed, preserving literal syntax
