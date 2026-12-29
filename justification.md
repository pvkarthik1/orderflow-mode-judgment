# Justification: Plan mode or Edit mode?

**Written:** 2026-12-29 13:12 IST, before opening an agent on the task and before reading any project code.
**Based on:** the ticket text only.

## The ticket

> Add a `loyalty_tier` column to the customers table and backfill all historical rows based on lifetime spend (bronze / silver / gold, thresholds TBD by whoever implements it). We need this live before the marketing campaign next week.

## Decision: Plan mode

Adding a column is a small edit. This ticket is not, for four reasons.

1. **A business rule is missing.** The thresholds are "TBD by whoever implements it". They decide which customers marketing treats as gold, so they need an owner's sign-off. In Edit mode an agent would pick numbers and carry on, and the guess would end up looking like a requirement.

2. **"Lifetime spend" is undefined.** Do cancelled, refunded or unpaid orders count? Is tax, shipping or discount included? What about customers with no orders? Each answer moves customers between tiers, and a wrong one raises no error.

3. **The backfill touches every historical row.** A bad code edit is reverted with a diff. A bad backfill has to be detected, recomputed and re-run, possibly after the campaign has already used the wrong tiers.

4. **I don't know the codebase yet.** I can't say how migrations are run, where order totals live, what else reads or writes customers, or whether the tier must stay current after the backfill. Plan mode is read-only, so I can find out at no risk.

## The case for Edit mode

The deadline is next week, and the code change itself is probably small. But planning costs under an hour, while a wrong backfill found mid-campaign costs far more. The deadline is a reason to plan quickly, not to skip planning.

I would have chosen Edit mode if the ticket had given exact thresholds, a definition of spend, and a request for the column only, with no backfill.

## What I expect planning to surface

Written down now so `outcome.md` can check it:

- [ ] At least one order status or money field that makes "lifetime spend" ambiguous
- [ ] At least one question only the business can answer, beyond the thresholds
- [ ] Something other than the customers table that has to change (model, API, tests or order flow)
- [ ] A decision on whether tiers update after the backfill or go stale

If none of these turn up, Plan mode was overkill and `outcome.md` should say so.

## Rule for leaving Plan mode

No migration or backfill runs on real data until the thresholds and the spend definition are confirmed by someone who owns them.

---

## Note added later (2026-12-29 13:21 IST, after the run)

Everything above this line is exactly as it was first saved.

**Correction to the header.** It says "before opening an agent".

**The same decision in terms of reversibility.** Adding the column is cheap to undo. The backfill is cheap to undo only until someone uses the tiers. Once the campaign has gone out to the wrong customers, dropping the column doesn't take it back. Plan mode puts the check before that point. It doesn't make the SQL more correct.
