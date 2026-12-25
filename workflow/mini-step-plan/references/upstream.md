# Evidence for implementation choices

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
