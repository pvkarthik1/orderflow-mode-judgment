# Outcome: loyalty_tier backfill

**Mode:** Plan mode. Nothing ran until Karthik approved the plan.
**Trial run:** 2026-12-29, 13:19 to 13:20 IST, by Claude, on a scratch copy
**Real run:** 2026-12-29, 13:32 IST, by Karthik, on `orderflow.duckdb` in this folder
**Status:** applied. All 500 customers have a tier. The data is synthetic, and nothing was committed to git.

## Did Plan mode hold up?

Yes. The ticket could not be run as written, and planning is where that showed. The strongest reason turned out to be the missing business rules, more than the risk of the backfill itself. Plan mode also missed one problem, described below.

## What was decided during planning

| Question the ticket left open | Decision | Decided by |
|---|---|---|
| Which orders count as spend? | All except cancelled and refunded | Karthik |
| Where do silver and gold start? | 500.00 and 2000.00 | Proposed by Claude, approved with the plan |
| Tier for customers with no qualifying spend? | Bronze | Proposed by Claude, approved with the plan |
| Do tiers update after the backfill? | No, one-time snapshot | Follows the ticket |

## What happened

### Real run

| | Before | After |
|---|---|---|
| `loyalty_tier` column | Did not exist | `VARCHAR`, `NOT NULL`, default `bronze` |
| Bronze | - | 294 |
| Silver | - | 165 |
| Gold | - | 41 |
| Customers | 500 | 500 |
| Orders | 3,795 | 3,795 |

Karthik ran the preview first and used `--apply` only after its numbers were confirmed against the plan. All four built-in checks passed. Claude then recalculated the tiers from the orders in this database, and all 500 matched.

### Trial run on the scratch copy

| Step | Result |
|---|---|
| Preview | 500 rows to write, 3,795 orders read, full history. Matched the plan. |
| Limited run, 20 customers | All checks passed, then rolled back with no trace |
| Full run | 294 bronze, 165 silver, 41 gold. Matched the plan. |
| Second run | Same result |
| Undo | Snapshot identical to the "before" state |

## What planning caught

In each case the backfill `UPDATE` itself runs without an error. The numbers were measured on the same data.

- **Units.** Amounts are stored in minor units. Comparing them with 500 and 2000 makes 421 customers gold instead of 41.
- **Join.** An inner join leaves 63 customers with no tier: 50 who never ordered and 13 with only cancelled or refunded orders.
- **Spend rule.** Counting cancelled and refunded orders changes the tier of 27 customers.

We didn't run the task in Edit mode, so we can't say it would have made these mistakes. It would have had to guess the thresholds and the spend rule, with nobody checking the guess first.

## What planning missed

- **`NOT NULL` blocked new customers.** The approved plan made the column `NOT NULL`. In testing, adding a customer without a tier then failed, which would break sign-ups in a live system. The script now also sets a default of `bronze`. **This is the one change from the approved plan.**
- **The script's checks can't judge the thresholds.** With the wrong units put in on purpose, every check passed and 421 customers became gold. Only a person reading the preview would notice.

## Checking the predictions in justification.md

| Prediction | Result |
|---|---|
| A status or money field makes spend ambiguous | Yes: `order_status`, and amounts in minor units |
| A business question beyond the thresholds | Yes: the spend rule and the zero-spend tier |
| Something besides the customers table must change | Partly: only the setup steps and `README.md`. There is no API, model or test here. |
| A decision on tiers going stale | Yes: they are a snapshot and will go stale |

## In hindsight

- The plan predicted the real result exactly: 500 rows, split 294 / 165 / 41. Having those numbers beforehand is what made the preview worth reading.
- The undo argument was weaker than `justification.md` made it sound. The tier can be recalculated from `fct_orders`, and undo was one command. What can't be undone is a campaign sent using wrong tiers.
- Planning took about seven minutes, so next week's deadline was no reason to skip it.
- Edit mode would be fine for the next change of this kind, such as re-running the script with the same approved rules.

## Still open before the campaign

1. Get a yes on the thresholds from whoever owns the loyalty program. Approving this plan is not that sign-off.
2. Run `python add_loyalty_tier.py --apply` again just before the campaign. For 34 customers the tier depends on orders not yet delivered, so a cancellation could lower it.

Done after the run: `README.md` now lists the column and the script. `setup_orderflow.py` is unchanged, so `--reset` rebuilds the table without the column and the script has to be run again. Don't add the column to its `CREATE TABLE`: its insert supplies exactly five values and would fail.
