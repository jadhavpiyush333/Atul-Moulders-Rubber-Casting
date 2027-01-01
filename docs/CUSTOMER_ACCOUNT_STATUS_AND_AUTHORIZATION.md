# Customer Account Status and Authorization

## Lifecycle

The customer lifecycle is:

```text
PENDING -> APPROVED
PENDING -> REJECTED
APPROVED -> SUSPENDED
APPROVED -> REJECTED
SUSPENDED -> APPROVED
SUSPENDED -> REJECTED
REJECTED/ANONYMIZED: no self-service status change
```

`PENDING` means a mobile-verified registration is awaiting successful profile/onboarding validation.
`APPROVED` means successful registration is active and protected customer access is allowed.
`REJECTED` means owner rejection is final for normal authentication.
`SUSPENDED` means a previously approved customer is temporarily blocked.
`ANONYMIZED_DELETED` means the account is permanently unavailable.

Legacy migration mapping is conservative:

- `PENDING_ONBOARDING` becomes `PENDING`.
- Legacy `ACTIVE` becomes `PENDING`, because the old status represented consent activation rather than owner approval.
- `SUSPENDED` remains suspended.
- `ANONYMIZED_DELETED` remains anonymized/deleted.

Customers cannot assign or change these states. Customer registration does not require owner approval.
Owner status changes are limited to legitimate security controls such as suspension or rejection and require owner MFA,
shop app identity and trusted-device verification.

## OTP and registration

OTP verification creates a `PENDING` customer if none exists. OTP verification never creates an ordinary access token for an unapproved customer.

Pending customers receive a narrowly scoped `customer_registration` JWT for profile/onboarding operations only.
Successful validation of required registration details and consents transitions the customer to `APPROVED` and returns
a normal customer access token. The frontend must not activate or approve the account.

Ordinary customer endpoints require `customer_access`, `APPROVED` status and the current authorization version.

## Owner operations

Owner endpoints:

- `GET /v1/shop/customers/pending`
- `PATCH /v1/shop/customers/{customer_id}/status`

The status payload permits `APPROVED`, `REJECTED`, or `SUSPENDED` and requires a reason. Status transitions are server-controlled and audited atomically with the customer status update.

## Stale JWT invalidation

Customer tokens include `authorization_version`. Every owner status change increments the version. Protected customer dependencies reload the current customer row and require:

- Exact customer role.
- Exact customer audience.
- Exact customer access token type.
- `APPROVED` status.
- Authorization version equal to the database version.

This makes already-issued tokens unusable immediately after suspension, rejection or restoration. Restoration requires reauthentication because restoration increments the authorization version.

## Audit trail

Status changes write `AuditLog` entries with owner actor ID, previous status, new status, reason, authorization version and request IP. No OTP, JWT or secret values are stored.
