# Push the certificate generator project

## Task
- **Request:** Push the project to branch `init`.
- **Scope:** Publish source, tests, documentation, and templates; exclude generated certificates and real attendee data.
- **Environment:** `thestarkcoder/cert-generator`
- **Ticket:** n/a
- **Status:** In progress; project files restored and validated.

## Analysis
- **2026-12-14 PHT:** The project snapshot was recovered from the local Git stash.
- The sample attendee CSV has five rows and uses reserved email domains.
- No generated certificate-output paths or high-confidence credential files are present in the project change set.

## Root cause
- **Confirmed:** Project source and documentation were saved in the local Git stash, not present in the working tree.

## Plan
1. Run the project test suite and review the publishable file set.
2. Commit and push the project to `init`.
3. Verify the remote branch.

## Implementation
- Restored project files without dropping the stash.
- Full test suite passed: 129 tests.

## Issues
- n/a

## Decisions
- **2026-12-14, Francis:** Explicitly requested that the project be pushed to branch `init`.

## Next steps
- Commit the reviewed project files, push `init`, and verify the remote ref.

## References
- Repository: `thestarkcoder/cert-generator`
- Branch: `init`
