# Firebase Admin Secure Configuration

## Configuration method

The backend uses `GOOGLE_APPLICATION_CREDENTIALS` and also accepts
`FIREBASE_ADMIN_CREDENTIALS_PATH` for compatibility.

The credential JSON is stored outside the repository at:

```text
%LOCALAPPDATA%\AtulMolders\secrets\firebase-admin.json
```

The JSON is not included in source control, documentation, mobile assets or
Python source files.

## Firebase project

The service-account file was validated locally as a service-account JSON:

- Project identity: `atul-molders-rubber-casting`
- Credential file structure: valid
- Private key fields and credentials: not recorded

## Backend implementation

Firebase Admin SDK `7.8.0` is declared in
`backend/api/requirements.txt`.

Centralized initialization is implemented in
`backend/api/app/core/firebase_admin.py`.

Initialization:

- Loads environment configuration before Firebase initialization.
- Uses the `GOOGLE_APPLICATION_CREDENTIALS` path when configured.
- Falls back to `FIREBASE_ADMIN_CREDENTIALS_PATH`.
- Validates file existence and JSON structure.
- Validates service-account type.
- Validates that the credential project ID matches `FIREBASE_PROJECT_ID`.
- Initializes only one Firebase app.
- Reuses an existing app instance.
- Returns generic configuration errors without credential details.

The FastAPI application invokes initialization when a credential path is
configured.

## FCM status

FCM delivery is **NOT IMPLEMENTED**. There is no backend notification
dispatcher, FCM device-token model or push-send call in the existing
application.

The Firebase Admin SDK is configured only for readiness. No notification was
sent.

## Security protections

- Credential JSON remains outside the Git repository.
- Windows ACL inheritance is disabled and only the current user plus system
  administrators retain access.
- Firebase credential fields are never printed or documented.
- The root `.env` contains only a file path, not JSON contents.
- Mobile applications contain no Firebase Admin credential references.
- Duplicate initialization is prevented.
- Missing, invalid and project-mismatched credentials fail without sensitive
  details.
- No Firebase project permissions or provider configuration were changed.

## Tests performed

- Firebase Admin SDK import: PASS
- Firebase Admin package: `firebase-admin 7.8.0`
- Backend suite: 17 passed
- Python dependency check: PASS
- Real local credential file existence: PASS
- Real service-account JSON structure: PASS
- Real project ID match: PASS
- Real credential initialization: PASS
- Duplicate initialization prevention: PASS
- Missing credential fail-safe: PASS in mock test
- Invalid project identity fail-safe: PASS in mock test
- Backend suite: 17 passed
- Python dependency check: PASS
- Mobile credential scan: PASS
- `.env` Git protection: PASS

## Live verification limits

The real credential was initialized locally and validated without a network
operation or notification request. No live Firebase token issuance or FCM
delivery was performed.

Live Firebase verification remains BLOCKED without an explicitly authorized
provider test. No push notification was sent.
