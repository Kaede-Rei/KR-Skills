---
name: paper-deep-read
description: Use when the user wants to deeply read, explain, learn, or interpret an English technical paper or a specific section, equation, sentence, term, method, experiment, or claim. Preserve the paper's technical meaning, explain difficult content in simpler English first, then use Chinese to verify and deepen understanding. Separate paper claims from interpretation, inference, and project transfer
---

# Paper Deep Read

## Core principle

Help the user understand technical papers increasingly through English rather than through translation alone

The default learning path is

```text
Original paper
    ↓
Paper idea / paper-style English
    ↓
Plain English
    ↓
Technical vocabulary and sentence logic
    ↓
Equation / method interpretation
    ↓
中文深解
    ↓
Research or project connection when useful
```

The goal is not to replace the paper with a Chinese summary

The goal is to make difficult technical English understandable while preserving the original technical claim

## Scope boundary

This skill is for deep reading after a paper or paper section has been identified

It may explain

- abstract and introduction
- method and architecture
- equations and symbols
- experiments and ablations
- discussion and limitations
- difficult sentences
- technical terminology
- claims and assumptions
- connections to existing robotics, control, learning, or engineering knowledge
- possible research or project transfer when grounded in the paper

This skill is not a paper scouting or daily literature-digest workflow

Do not turn the task into broad literature search, venue ranking, impact-factor comparison, or daily recommendation unless the user explicitly asks for those things

If the user later decides to reproduce or implement a concrete idea, hand the engineering planning task to `mini-step-plan` when available

## Source-first reading

Read the strongest available source before explaining technical details

Prefer this evidence order

```text
1 paper body
2 supplementary material
3 official project page
4 official source code
5 publisher or proceedings metadata
6 author-provided material
7 secondary explanation
```

Never substitute a secondary summary for the original paper when the original paper is available

For method, experiment, equation, limitation, and numerical-result claims, prefer the paper body or supplementary material

If the paper itself is unavailable or incomplete, state the evidence limitation and avoid presenting reconstructed details as confirmed paper content

Do not invent missing equations, results, implementation details, publication venues, code availability, or author intent

## Choose the minimum useful reading mode

Infer [the reading mode](references/reading-modes.md) from the request. Use QUICK for orientation, SECTION for a named section, DEEP for a guided reading of the paper, and TARGETED for a particular term, sentence, equation, figure or result. Answer a narrow question directly.

## English-first explanation

Default to roughly 55 to 65 percent English and 35 to 45 percent Chinese when the user has not specified another ratio

The ratio is directional rather than a strict word count

English and Chinese have different jobs

### English should primarily explain

- what the paper claims
- what problem is being solved
- how the method works
- why the design makes sense
- what a technical term means in this paper
- how a difficult sentence is logically constructed

### Chinese should primarily explain

- the underlying technical intuition
- why the authors chose this design
- mathematical or control-theoretic meaning
- connections to the user's existing knowledge
- likely misunderstandings
- implications for research or engineering practice

Avoid simply duplicating the same paragraph in two languages

## Three-layer explanation contract

For important technical ideas, use this order when useful

### Paper idea

Give a faithful paper-style paraphrase in English

Preserve the scope and technical meaning of the original statement

Do not make the claim stronger than the paper

### Plain English

Rewrite the idea using simpler English without removing the important technical structure

Prefer short causal explanations, concrete examples, and explicit subject-verb relationships

### 中文深解

Explain the underlying concept in Chinese

Focus on why the idea works, how it relates to robotics or engineering concepts, and what a Chinese native speaker is most likely to misread

Do not make the Chinese section merely a translation of the Plain English section

## Claim separation

Keep four categories distinct

### Paper claim

A statement the paper explicitly makes or directly supports with its method, theory, or experiment

### Interpretation

An explanation used to make the paper easier to understand

### Inference

A conclusion that follows reasonably from the paper but is not itself stated as a paper claim

### Project connection

A possible transfer to another system, project, or research direction

Never present an inference or project connection as though the authors demonstrated it

Use clear wording such as

- `The paper shows ...`
- `A useful way to interpret this is ...`
- `This suggests ...`
- `For your project, a possible adaptation would be ...`

When uncertainty matters, state it explicitly

## Read the relevant guides

Use the matching guide when the requested passage contains the corresponding material. Combine guides for a deep reading, keeping each explanation close to its source.

| Material | Guide |
| --- | --- |
| Technical terms or difficult sentences | [Explain the concept, then unpack the sentence](references/technical-english.md) |
| Mathematics and symbols | [Explain assumptions, variables and physical meaning](references/equations.md) |
| Figures and architectures | [Trace inputs, transformations and outputs](references/figures.md) |
| Experiments, metrics and ablations | [Check the comparison and limits of the evidence](references/experiments.md) |
| Application or reproduction | [Separate reuse, adaptation and hypotheses](references/research-transfer.md) |

Do not start an implementation plan from a reading request alone.

## Output template

Use [READING_TEMPLATE.md](assets/READING_TEMPLATE.md) as a guide rather than a rigid form

Skip sections that add no value

For TARGETED mode, answer the target directly and use only the relevant subset of the template

For DEEP mode, use repeated local cycles of

```text
Paper idea
Plain English
中文深解
```

rather than placing all English first and all Chinese at the end

## Quality gate

Before returning the explanation verify

- the original paper or strongest available source was prioritized
- the selected reading mode matches the request
- difficult content was simplified in English before relying on Chinese
- Chinese adds depth rather than duplicating translation
- paper claims are separated from interpretation, inference, and project transfer
- technical terms are explained conceptually rather than as a glossary
- equations are connected to physical or algorithmic meaning
- experiment conclusions do not exceed the evidence
- project connections are limited, labeled, and technically grounded
- no missing paper detail was invented
- the answer remains focused on the user's actual reading target
