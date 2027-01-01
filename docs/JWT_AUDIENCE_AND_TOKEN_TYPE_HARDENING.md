# JWT Audience and Token-Type Hardening

**Status:** IMPLEMENTED and TESTED.

## 1. Existing vulnerability

The adversarial review confirmed that `decode_access_token()` used an issuer and signature check but did not require an expected audience. A validly signed JWT without `aud` could be accepted.

The root cause was that token creation did not add an audience or token-purpose claim, and the decoder did not pass an expected audience or required claims to PyJWT.

## 2. Required claims

All application access and MFA challenge tokens now require:

- `sub`: non-empty string.
- `role`: exact application role.
- `token_type`: exact token purpose.
- `aud`: exact configured application audience.
- `iss`: exact configured issuer.
- `iat`: present and valid.
- `exp`: present and valid.
- `aal`: present.
- `jti`: unique token identifier.

Optional `nbf` claims are verified by PyJWT when present.

## 3. Token types and audiences

| Token | Audience | Token type | Role |
|---|---|---|---|
| Customer access | `JWT_CUSTOMER_AUDIENCE` | `customer_access` | `CUSTOMER` |
| Owner access | `JWT_OWNER_AUDIENCE` | `owner_access` | `OWNER` |
| Owner MFA challenge | `JWT_OWNER_AUDIENCE` | `owner_mfa_challenge` | `OWNER_CHALLENGE` |
| Pending customer registration | `JWT_CUSTOMER_AUDIENCE` | `customer_registration` | `CUSTOMER` |

The test default audience values match the existing app IDs:

- Customer: `com.atulmolders.customer`
- Owner: `com.atulmolders.shop`

Refresh tokens do not exist in the current implementation, so no refresh token contract was introduced.

## 4. Creation changes

`create_access_token()` now requires:

- `token_type`
- `audience`

It adds both claims to every generated token. Customer, owner and MFA challenge generation paths pass explicit values.

## 5. Validation changes

`decode_access_token()` now requires explicit:

- `expected_audience`
- `expected_token_type`
- `expected_role`

It rejects:

- Missing, incorrect or empty audiences.
- Missing or unknown token types.
- Missing required claims.
- Wrong roles.
- Wrong issuers.
- Invalid signatures.
- Unsupported algorithms.
- Expired or future `nbf` tokens.
- Invalid subjects.

Only HS256 is permitted. Issuer and expected audience must be configured; missing values fail closed. Configuration failures return a generic service-unavailable response to API callers and do not expose secret values.

## 6. Backward compatibility

Existing custom JWTs that lack `aud` or `token_type` are no longer valid after this change. They must be reissued through customer OTP or owner password/TOTP authentication.

No production sessions or credentials were modified.

## 7. Tests

Executed:

```text
python -m pytest tests/phase1/test_phase1_backend.py -q
14 passed
```

The new controlled JWT test covers:

- Valid customer access token.
- Valid owner access token.
- Missing audience.
- Incorrect audience.
- Empty audience.
- Invalid issuer.
- Expiration.
- Invalid signature.
- Unsupported HS384 algorithm.
- Missing token type.
- Unknown token type.
- Customer token used as an owner token.
- Owner token used as a customer token.
- MFA challenge token used as an owner access token.
- Missing audience configuration.
- Missing issuer configuration.
- Newly generated claims.
- Future `nbf` when present.

The existing suite also passed cross-app, customer isolation, owner MFA, OTP and storage behavior tests.

## 8. Remaining risks

- Refresh-token functionality is absent and remains UNVERIFIED as a future feature.
- Secret rotation and old-session invalidation procedures remain UNVERIFIED.
- Live PostgreSQL RLS and database role enforcement remain UNVERIFIED.
- Staff authentication remains not implemented.
- Customer and owner account status is still reloaded in FastAPI and is not yet backed by the proposed PostgreSQL identity context.
- Live token issuer/audience configuration must be confirmed in deployment secret configuration.
