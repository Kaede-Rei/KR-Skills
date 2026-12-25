# Relating a paper to a project

## Research and project connection

Only add a connection when it is useful and technically grounded

Default to at most three meaningful connections

Classify each connection as one of

### Directly reusable

The paper's method or component can be reused with relatively small changes

### Adaptable

The core idea transfers, but the representation, controller, data, hardware, or assumptions need meaningful changes

### Research inspiration

The paper suggests a new question or hypothesis but does not directly provide a reusable solution

Be explicit about what comes from the paper and what is newly proposed for the user's project

Avoid generic statements such as `this is very suitable for your project` without explaining the actual technical bridge

## Reproduction boundary

A deep reading may identify a minimal reproduction idea, but do not automatically turn the explanation into a large implementation plan

A useful end state is

```text
Paper idea
    ↓
What would need to be reproduced
    ↓
Minimal research hypothesis
    ↓
Possible experiment
```

If the user asks to implement, reproduce, or integrate it, use `mini-step-plan` when available and keep the paper explanation as context rather than mixing the two workflows
