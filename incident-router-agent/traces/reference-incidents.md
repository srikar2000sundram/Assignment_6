# Reference incidents

Model: `openrouter/nvidia/nemotron-3.5-lightning:free`

## E1 Payments, serious and ongoing

**Input:** Customers say checkout fails with 'payment declined', about 300 customers, started 45 minutes ago. One wrote from jane.doe@example.com and card 4111 1111 1111 1111.

```text
SEVERITY: MEDIUM  (has been going on for a while)

CONTACT: Payments backend
  On-call contact: payments-oncall@shopnow.example
  Escalation channel: #payments-oncall

DO THIS FIRST: Send the incident summary to the payments on-call contact (payments-oncall@shopnow.example) and post in the #payments-oncall channel.
WHY: The payments team owns checkout and payment processing and can investigate and resolve the declined payments.
PRIVACY: 2 personal or secret item(s) were hidden before analysis.
```

## E2 Search, small and new

**Input:** Search shows no results for some products, maybe 20 customers, just noticed 5 minutes ago.

```text
SEVERITY: LOW  (just started)

CONTACT: Catalog and search
  On-call contact: catalog-oncall@shopnow.example
  Escalation channel: #catalog-search

DO THIS FIRST: Log a ticket with the Catalog and search team so they can investigate why some products aren't showing in search.
WHY: The Catalog and search team owns product listings and search functionality.
```

## E3 Login, large and long

**Input:** Thousands of customers cannot log in, error 503, going on for 2 hours. Call me on +91 98765 43210.

```text
SEVERITY: HIGH  (has been going on a long time)

CONTACT: Accounts and login
  On-call contact: accounts-oncall@shopnow.example
  Escalation channel: #accounts-identity

DO THIS FIRST: Page the on-call person for Accounts and login immediately to address the login outage.
WHY: This team owns sign-in functionality and can resolve the 503 error affecting login.
PRIVACY: 1 personal or secret item(s) were hidden before analysis.
```

## E4 Delivery, medium

**Input:** About 150 customers say their tracking page shows no updates, since 30 minutes.

```text
SEVERITY: MEDIUM  (has been going on for a while)

CONTACT: Orders and delivery
  On-call contact: orders-oncall@shopnow.example
  Escalation channel: #orders-delivery

DO THIS FIRST: Contact the Orders and delivery on-call (orders-oncall@shopnow.example) and post the incident in the #orders-delivery channel.
WHY: Orders and delivery team owns tracking information and shipping status.
```

## E5 Unclear, unknown team

**Input:** The cafeteria coffee machine is broken.

```text
SEVERITY: LOW  (just started)

CONTACT: Unknown (not found in the Team Directory, ask your team lead)

DO THIS FIRST: No team in the directory matches this problem. Ask your team lead which team should take it.
WHY: No keyword in the report matched the Team Directory.
NOTE: The AI assistant was not available, so a simple keyword match was used instead.
```
