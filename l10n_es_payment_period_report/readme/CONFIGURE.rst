Both methods select the trade creditors by account code prefix. The prefixes
are returned by ``_get_account_prefixes`` of the wizard, which follows the
standard Spanish chart of accounts:

* Suppliers (400, 401, 403, 404, 405, 406) and sundry creditors (41) for the
  trade creditors. The normal method takes the supplier invoices and receipts
  booked on payable accounts with these codes, and the abbreviated method
  their balances.
* Subgroup 60 for net purchases and subgroup 62 for external services, used
  only by the abbreviated method.

The ICAC Resolution leaves fixed asset suppliers and finance lease creditors
out of the scope, which these prefixes already do (523, 524). Companies with
other account codes, or that need to leave out more creditors, extend that
method; ``_get_invoice_line_domain`` allows further filters on the invoices of
the normal method.

The law starts the payment period on the receipt of the goods or the provision
of the services, and on the invoice receipt date only in the cases of Law
3/2004. Invoices do not record those dates, so the wizard offers the invoice
date or the accounting date as an approximation. A module that knows the real
date, from the receipts of the purchase orders for instance, can return it by
extending ``_get_date_start``.

The agreed payment period is taken for each instalment of an invoice, from
the invoice date to the due date of that instalment, so the payment terms of
the suppliers must reflect what was agreed with them. ``_get_legal_days`` can
be extended to read it from elsewhere.

For the abbreviated method, trade creditors balances include VAT while
purchases and external services do not; the Resolution does not set any
adjustment, so the figures are taken as they are booked.
