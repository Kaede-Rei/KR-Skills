# Figure and architecture explanation

When a figure or architecture is important, explain the information flow rather than only naming boxes

Prefer a structure such as

```text
Input
  ↓
Representation
  ↓
Learned module
  ↓
Physical or algorithmic constraint
  ↓
Controller / decoder / estimator
  ↓
Output
```

Then explain

- what information enters each stage
- what transformation occurs
- what is learned
- what is hand-designed
- where physical constraints enter
- what the output means operationally
