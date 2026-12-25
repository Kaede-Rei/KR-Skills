---
name: repo-analysis-intake
description: Analyze a software or robotics repository when the user's question or next action is unclear. Inspect local evidence first, compare relevant GitHub upstreams before recommending changes, and clarify only decisions that remain open.
---

# Repo Analysis Intake

## Core principle

Do not require the user to know how to formulate a repository analysis request

The repository itself should provide most of the context needed to discover useful questions

Inspect first

Ask only what cannot reasonably be inferred

Guide the user toward the problem they actually want solved

## Trigger examples

Use this skill for requests such as

- 帮我分析一下这个仓库
- 看看这个项目现在什么情况
- 我很久没看这个项目了
- 帮我看看这里有没有问题
- 分析一下这两个仓库
- 我不知道现在应该从哪里继续
- 看一下这个项目下一步应该做什么
- 我想改这个项目但还没想清楚怎么改

Do not require the user to provide a complete analysis specification before inspecting the repository

## Repository first

Before asking clarification questions inspect the directly available repository evidence

Prefer checking only information relevant to understanding the current project state

Typical sources include

- README and project entry documents
- top-level directory structure
- docs and plan files
- recent commits
- active branches when relevant
- recent pull requests
- open issues when relevant
- build and dependency files
- tests
- CI configuration
- directly relevant source modules

Do not perform an exhaustive repository audit before understanding the user's goal

The purpose of this first inspection is to generate better questions

If the user provided multiple repositories, branches or versions, perform only enough initial comparison to expose the meaningful differences before asking what they care about

## Identify the goal

Infer up to three plausible goals from the evidence. If several plausible goals would lead to different work, use the [examples by intent](references/intentions.md) to narrow the choice. Skip clarification when the task is clear.

## Resolve remaining ambiguity

When a choice affects the answer, follow the [clarification examples and limits](references/clarification.md). Ask one decision at a time, grounded in the repository. Check the desired depth and scope only when unresolved. Stop once the goal is clear. Usually one or two turns suffice. After three, give the strongest supported analysis unless the remaining ambiguity poses a material risk of solving the wrong problem.

## Analysis contract

Before deep analysis internally establish

- primary question
- relevant repository scope
- expected deliverable
- known constraints
- explicit non-goals when important

If these are sufficiently clear, stop asking questions and begin analysis

Do not require the user to formally approve an analysis contract unless a major ambiguity remains

## Compare relevant implementations on GitHub

After the initial repo inspection identifies the capability or approach in question, search GitHub before judging a technical choice or recommending a change. Check the project's own code and declared dependencies to see what is already reusable. If the goal is still too broad, narrow it first. For project status or a purely local fact, use repository evidence alone unless the user asks for external comparison. Honor an explicit offline or local-only scope

- Search by capability, ecosystem and relevant upstream terms using available GitHub search, `gh search`, or web search scoped to GitHub. When context is private, search using public terms
- Start with the official project, standard or framework maintainers, or the original authors. Verify the exact claim against upstream source, tests, documentation, or releases. Use popularity to discover candidates and upstream evidence to establish authority
- Compare the one to three most relevant options on actual behavior, API and version fit, and integration and maintenance cost. Check the license when proposing a dependency or copying code
- State what the project can reuse directly, adapt, or borrow as a pattern, and what gap still calls for local work. Link to the source that supports each relevant claim

Reuse already verified evidence for the same question and fill only gaps that affect the conclusion. If the search found no suitable match, state the decisive mismatch or scope checked. If access was limited, state the gap and continue with the repository evidence

## Analysis output

Open with the answer to the user's question. Follow with the few findings that explain it, placing file, commit, runtime or GitHub evidence next to the claim it supports. Mark interpretations and unresolved uncertainty where they affect the answer

When GitHub evidence informs the decision, name the best upstream fit and the part worth reusing. Tie any remaining gap to the smallest recommended next action. Include sections only when they help the reader navigate distinct material

If the user requested execution and the modification is sufficiently clear, continue to implementation

## Handoff rules

Use `systematic-debugging` when the primary goal becomes failure diagnosis

Use `mini-step-plan` when the primary goal becomes implementation planning. Pass the baseline, verified GitHub links and version or interface evidence, the reuse decision and any relevant search gap so planning can continue without repeating covered searches

Use repository comparison when the task involves two branches, versions or repositories

Use `brainstorming` only when multiple materially different architectures remain plausible after repository inspection

Do not invoke additional processes merely because they are available

The user's current goal remains more important than the workflow

## Quality gate

Before continuing verify

- the repository was inspected before asking the user to describe it
- questions were generated from repository evidence
- no unnecessary questionnaire was used
- no already-known context was requested again
- an uncertainty option was provided when asking the user to choose
- clarification stopped once the real task became clear
- the requested action depth was inferred when possible
- recommendations that could reuse existing work are supported by relevant GitHub evidence or name the search gap
- the resulting analysis directly answers the discovered goal
