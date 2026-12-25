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

Apply the [reuse and evidence checks](references/upstream.md) before choosing a path. Carry forward compatible evidence from intake. Check each uncovered choice, including integration and failure behavior. Record the upstream behavior, local gap and owning step. Honor offline scope and identify evidence gaps. Omit external research for a fixed edit only when the user specified the exact change without asking for research, local evidence identifies the entry point and distinguishing check, and no technical decision remains.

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

Use [COMPACT_TEMPLATE.md](assets/COMPACT_TEMPLATE.md) for Compact and [STEP_TEMPLATE.md](assets/STEP_TEMPLATE.md) for Full. Honor an explicit user format

## Step deletion test

For every proposed main step ask

> If this step is removed, can the current goal still be implemented and verified correctly

If yes, remove it from the main plan or move it to Later Optional

Do not create separate main steps for routine build, documentation, commit, formatting, inspection, reporting, code reading, architecture understanding, or locating modification points when they can be part of the relevant implementation step

## Unresolved questions

For a blocking uncertainty, use the [investigation, evidence and experiment criteria](references/investigation.md). Exhaust existing evidence first. A separate step needs a concrete question, an observable result and an implementation decision that depends on that result.

## Revising a plan

When updating existing work, apply the [plan change budget](references/revision.md). Preserve completed work, change only the blocked portion and keep optional discoveries outside the current progress count.

## Write the plan

Apply the [execution prompt and presentation rules](references/delivery.md) to the selected template. Lead with the recommendation and its evidence. Each step must name the actual change, what it reuses, where to make it, the check and its expected outcome. Put shared instructions once at the end of a written execution plan. Return a chat recommendation directly when that is all the user asked for.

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
