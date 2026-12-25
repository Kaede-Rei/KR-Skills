# When an investigation or experiment earns its own step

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
