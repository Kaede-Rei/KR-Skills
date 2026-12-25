# Executable steps and presentation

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
