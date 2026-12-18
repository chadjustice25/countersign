# 001-alpha
**Status:** open · **Assignee:** Alex (claude-code) · **Branch:** `task/001-alpha`

```harness-spec
{"spec_version": 1, "id": 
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
