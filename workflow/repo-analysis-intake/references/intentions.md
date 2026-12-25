# Generate candidate intentions

Based on actual repository evidence identify up to three likely analysis directions

Typical intent categories include

### Context recovery

Determine

- what the project currently does
- what has already been completed
- what remains unfinished
- what changed recently
- where development should resume

### Correctness review

Determine whether the current

- architecture
- algorithm
- control flow
- interfaces
- configuration
- assumptions

appear technically correct

### Failure diagnosis

Investigate

- runtime errors
- incorrect behavior
- build failures
- integration failures
- hardware/software inconsistencies

Use `systematic-debugging` when available

### Architecture or integration decision

Analyze questions such as

- how two repositories should be integrated
- whether an existing abstraction is appropriate
- whether a component should be reused or replaced
- how functionality should be migrated

### Repository quality

Inspect when relevant

- maintainability
- duplicated implementations
- CI
- tests
- documentation
- dependency organization
- version management

### Next-step decision

Determine the smallest high-value next action based on the current state
