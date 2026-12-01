This module computes the average payment period to suppliers that
Spanish companies disclose in the notes of their annual accounts
(additional provision three of Law 15/2010, ICAC Resolution of 29
January 2016 and Law 18/2022).

Two methods are available in the wizard, and only the selected one is
computed:

- **Normal annual accounts** (ICAC Resolution, article 5.1 to 5.4):
  - Ratio of paid operations: each payment made in the period is
    weighted by the days from the invoice start date to the payment
    date. An invoice paid in instalments contributes each instalment
    with its own days, and the invoices of previous years paid in the
    period count up to their payment.
  - Ratio of operations pending payment: the amount still unpaid at the
    end of the period, rebuilt from the reconciliations done up to that
    date, is weighted by the days from the invoice start date to the end
    of the period.
  - Average payment period: weighted average of both ratios, with the
    total payments made and pending.
  - Law 18/2022 figures: monetary volume and number of invoices paid in
    a period shorter than the legal one, and their percentages. The
    legal period is 30 days, or the one agreed with the supplier for
    each instalment up to 60 days.
- **Abbreviated annual accounts or SME** (article 5.5): average trade
  creditors balance (opening and closing) divided by net purchases plus
  external services, multiplied by 365.

The normal method takes posted supplier invoices and receipts. Only
payments count as such: credit notes, other invoices and exchange
differences reconciled with an invoice reduce its amount instead, and so
does an early payment discount taken when paying it. Credit notes are not
operations pending payment, so the ones still not applied at the end of
the period, or refunded by the supplier, are left out.

Both methods read the Spanish chart of accounts: suppliers (400, 401,
403, 404, 405, 406) and sundry creditors (41) for the trade creditors,
and the abbreviated method also subgroup 60 for net purchases and
subgroup 62 for external services. See the configuration section to
adapt them.

The report covers the selected company and its branches, which file the
same annual accounts, and reads the account codes of that company
whatever the active one is.
