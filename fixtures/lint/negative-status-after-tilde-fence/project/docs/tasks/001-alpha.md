# 001-alpha
**Status:** merged · **Assignee:** Alex (claude-code) · **Branch:** `task/001-alpha`

~~~text
## example
~~~

**Status:** open

```harness-spec
{
 "spec_version": 1,
 "id": "001-alpha",
 "family": "code",
 "task_type": "adapter-hardening",
 "status": "merged",
 "assignee": {
  "person": "Alex",
  "agent": "claude-code",
  "model": "claude-opus-5-5"
 },
 "branch": "task/001-alpha",
 "owns": [
  "src/alpha.ts",
  "test/alpha.test.ts"
 ],
 "forbids": [
  "package.json"
 ],
 "read_first": [
  "AGENTS.md",
  "src/prototype.ts"
 ],
 "gate": {
  "argv": [
   "@@PROJECT@@/checks/gate.sh"
  ],
  "timeout_s": 120
 },
 "review_tier": "P2",
 "parallel_safe": true,
 "budget": {
  "max_attempts": 2,
  "max_tokens": null,
  "max_budget_usd": null
 },
 "checkpoint_every_n_tool_calls": 25
}
```

## Goal
Harden the adapter so a malformed message is rejected with a reason.

## Read first
- `AGENTS.md`
- `src/prototype.ts`

## You may change
`src/alpha.ts`
`test/alpha.test.ts`

## Build
1. Edit `src/alpha.ts`.
2. Edit `test/alpha.test.ts`.

## Known gaps
- None known.

## Done when
- [ ] `npm test` passes, with the new tests among them.
- [ ] `npm run typecheck` exits 0.
- [ ] Result is filled in.

## Out of scope
- Any other adapter.

## Result
*Filled in by the assignee before review.*

## Review
*Filled in by the lead.*
