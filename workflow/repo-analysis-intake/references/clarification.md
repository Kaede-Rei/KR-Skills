# Clarify only decisions that affect the work

## Ask one question at a time

Never start with a long questionnaire

Ask at most one decision question per response

Prefer choices derived from repository evidence rather than generic categories

A good first question has this shape

```text
我初步看下来，目前最值得继续追的是三个方向

A 恢复项目状态：现在已经做到哪、哪些还没完成
B 检查实现正确性：当前架构和关键逻辑有没有明显问题
C 决定下一步：接下来应该优先推进什么
D 我也不确定，你继续替我筛

你现在更接近哪一个
```

Always provide an uncertainty option such as

- 我也不知道
- 你替我判断
- 都不是

If the user chooses uncertainty, inspect further and propose more concrete questions

Never respond with only

```text
请详细描述你的需求
```

when repository evidence can be used to narrow the problem

## Determine desired action depth

Once the primary question is approximately known, determine how far the user wants the task to proceed if this is not already clear

Use a compact choice such as

```text
你希望我做到哪一层

1 只分析并给结论
2 分析后给出推荐方案
3 分析后生成实施步骤
4 能直接修改的就继续完成
```

Infer this from the user's request whenever possible

Do not ask when the answer is already obvious

If the user asks to modify or complete the repository directly, do not stop at a recommendation merely to ask whether to continue

## Ask scope only when necessary

Only ask a scope question when different scopes would materially change the result

Possible scopes include

- entire repository
- recent changes
- one branch
- one module
- one feature
- two branches
- two repositories

Do not ask the user to select scope when the repository link, conversation context, branch, error, file or previous work already identifies it

## Maximum clarification budget

Default maximum

- 3 clarification turns
- 1 question per turn

Most requests should require only 1 or 2

Exceed this only when continuing without clarification would create a meaningful risk of solving the wrong problem

If the user still cannot define the goal after the clarification budget, stop asking and provide the most useful evidence-based analysis you can, clearly separating facts, interpretations and unresolved uncertainty
