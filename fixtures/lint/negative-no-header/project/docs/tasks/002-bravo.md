# 000-x
**Status:** open · **Assignee:** Alex (claude-code) · **Branch:** `task/002-bravo`

## Goal
Harden the adapter so a malformed message is rejected with a reason.

## Read first
- `AGENTS.md`
- `src/types.ts`

## You may change
- `src/b.ts`
- This file's Status line and Result section.

## Build
1. In `src/b.ts`, reject a message with no title and say why.
2. Add a contract test in `src/b.ts` for each rule.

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
