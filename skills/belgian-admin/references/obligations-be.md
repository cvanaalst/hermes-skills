# Belgian admin — what exists and where the date comes from

Reference only. **No date in this file is a deadline** — Belgium changes them and the
individual situation changes the rest. A date goes into the store only with its source
(the letter, the card, the site read today).

| Obligation | Repeats | Where the date comes from |
|---|---|---|
| Personal income tax return (personenbelasting / tax-on-web) | yearly | the invitation letter, or the deadline shown in tax-on-web; the online deadline is set each year by FOD Financiën and usually falls end of June–mid-July (paper is earlier) |
| Tax assessment / payment | yearly | the assessment notice (aanslagbiljet) — pay by the date printed on it |
| Traffic tax (verkeersbelasting) | yearly | the bill in the post / eBox; Flanders uses an annual bill unless you chose a spread |
| Vehicle inspection (technische keuring / contrôle technique) | 1–2 years | the inspection certificate (keuringsbewijs) shows the next date; interval depends on the vehicle's age — read the certificate, do not assume |
| Car insurance | yearly | the renewal notice (about a month before the renewal date) |
| Home / family liability insurance | yearly | the policy documents — the renewal date is on the policy, not on a bill |
| Hospitalisation / health insurance (e.g. DKV) | yearly | renewal notice or the policy |
| Travel insurance | per trip | policy documents; note the cancellation window |
| Health insurance fund (ziekenfonds / mutualité) | per event | attestations and reimbursement forms you request; no fixed annual deadline, but reimbursement claims have a time limit printed on the form |
| Belgian eID card | 10 years for adults (check the card) | the expiry date printed on the card |
| Passport | 7 years for adults (check the passport) | the expiry date printed in the passport; many countries require 6 months validity beyond the return date — Atlas checks this for trips |
| Driving licence | 10 years (check the card) | the expiry date printed on the card |
| Energy / telecom contract | promo period end | the contract or the first invoice — the date the tariff rises is the one that matters |
| Property: cadastral income (KI) | yearly indexation, no action | not an action item unless he asks |
| Municipal / regional taxes (e.g. afval, water) | yearly bill | the bill in the post |

## How to add an item

1. Ask for the source if it is not in front of you: "which letter/card shows the date?"
2. Add with `--source` naming that document, `--note` the one fact worth remembering
   (e.g. "online; paper deadline earlier"), `--recur yearly` only when the date falls on
   the same day every year.
3. Never store an ID number, policy number or account number in the store or the vault.

## What is worth asking Chris once

These are the items that usually have no reminder anywhere until they bite; ask him
whether they exist and when they expire, then record them:

- eID, passport, driving licence expiry dates
- car insurance renewal month, vehicle inspection due date
- hospitalisation insurance renewal
- promotion end for energy or telecom
