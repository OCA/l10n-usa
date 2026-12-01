To use this module, you need to:

1. Create a sales order or a customer invoice. The *Tax Based on Company
   Address* check comes:
   - checked when the company uses *Origin* sourcing and the customer's
     delivery address is in the company's state, or has no state and no
     country other than the United States;
   - checked too when the company uses *Destination* sourcing with
     *Customers Without Address*, and the delivery address has no ZIP and
     nothing locates the customer elsewhere: a state, a country or a foreign
     postal code on the customer, on its company or on the delivery or invoice
     address of the document is enough to leave it unchecked;
   - unchecked when the delivery address is in another state or another
     country, and otherwise whenever the company uses *Destination* sourcing.
2. Leave the check on to rate the tax with the address of the document's
   company or branch. Check it by hand for an in-store pickup by an
   out-of-state customer. Uncheck it to rate with the customer's address: on
   the sales order, *Tax Based on Shipping Address* shows again and chooses
   between the customer's delivery and invoice addresses; customer invoices
   always use the delivery address.
3. Click *Calculate US Tax*, or confirm the order. With the check on, the rate
   is the one of the company ZIP and the tax is named after the company's
   state (`US Sales Tax <state> <rate>%`).

The check can be changed while the order is a quotation (sent or not) and
while the invoice is in draft. It is recomputed when the company, the customer
or the delivery address of the document changes, and on sales orders also when
the invoice address changes. Changing the company setting, or the state or
country of a customer, does not change existing documents.

When the check is on and the delivery address is in a different state from the
company's, the draft order or invoice shows a warning. It does not block
anything: uncheck *Tax Based on Company Address* to rate with the delivery
address instead.

![Quotation rated with the company address](../static/description/usage_quotation_company_address.png)

Invoices:

- An invoice created from a sales order takes the order's check. Orders with a
  different value are never grouped in the same invoice.
- A credit note keeps the check of its invoice.
- Posting a customer invoice rates it again with its own check.

![Draft customer invoice rated with the company address](../static/description/usage_customer_invoice.png)

Special cases:

- Customer outside the United States: no US tax, as with the engine alone,
  even if the check is on.
- Customer without an address (counter sale): rated with the company address
  when the check is on. With *Customers Without Address* the check comes on
  by itself. A customer with no address at all who is really in another state
  is rated with the company address too, since nothing on the record says
  otherwise: filter the calculation logs by *Tax Sourcing = Origin* to list
  the documents rated this way and complete those customers. Completing the
  address later does not change existing documents: uncheck *Tax Based on
  Company Address* on the draft ones.
- Company without a complete US address (5-digit ZIP, state and United States
  as country) on a document with the check on: the draft document shows a
  warning and the customer's address is used.

In *Invoicing > Configuration > US Sales Tax > Audit > Calculation Logs*, the
*Tax Sourcing* column, also shown in the *Address* group of each log, tells
whether the rated address was the customer's (*Destination*) or the company's
(*Origin*). The address fields of the log show the address actually rated.

![Calculation logs with the Tax Sourcing column](../static/description/usage_calculation_log.png)
