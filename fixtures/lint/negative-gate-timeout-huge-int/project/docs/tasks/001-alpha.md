# 001-alpha
**Status:** open · **Assignee:** Alex (claude-code) · **Branch:** `task/001-alpha`

```harness-spec
{
 "spec_version": 1,
 "id": "001-alpha",
 "family": "code",
 "task_type": "adapter-hardening",
 "status": "open",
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
  "src/types.ts"
 ],
 "gate": {
  "argv": [
   "@@PROJECT@@/checks/gate.sh"
  ],
  "timeout_s": 10000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000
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
- `src/types.ts`

## You may change
- `src/alpha.ts`
- `test/alpha.test.ts`
- This file's Status line and Result section.

## Build
1. In `src/alpha.ts`, reject a message with no title and say why.
2. Add a contract test in `test/alpha.test.ts` for each rule.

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
