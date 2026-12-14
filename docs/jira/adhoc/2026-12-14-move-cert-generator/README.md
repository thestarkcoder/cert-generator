# Move the Certificate Generator project

## Task
- **Request:** Move the project to `C:\git\others\cert-generator` and update its documentation.
- **Scope:** Move the full repository, including Git metadata and the preserved stash; update project path references and the canonical Obsidian note.
- **Environment:** Windows; `C:\git` maps into OneDrive.
- **Ticket:** n/a
- **Status:** Done.

## Analysis
- **2026-12-14 PHT:** Francis manually moved the project from
  `C:\git\validate\other_projects\cert-generator` to `C:\git\others\cert-generator`.
- The old directory is absent; the new directory contains the Git checkout on branch `init`.
- The existing local stash is preserved.
- Project and canonical knowledgebase documentation now use the new path.

## Root cause
- n/a

## Plan
1. Update project documentation and the canonical knowledgebase note.
2. Move the repository to the confirmed destination.
3. Verify the moved checkout and search for stale path references.

## Implementation
- Updated project docs and the canonical Obsidian note before the move.
- After the initial move attempts were blocked by Windows file locks, Francis manually moved the folder.
- Verified that the new Git root is `C:\git\others\cert-generator`, branch `init` remains checked out, and the previous path is absent.
- Confirmed that the only remaining old-path references in project documentation are this task's historical source-path record.

## Issues
- n/a

## Decisions
- **2026-12-14, Francis:** Confirmed `C:\git\others\cert-generator` as the destination.

## Next steps
- n/a

## References
- Repository: `thestarkcoder/cert-generator`
- Previous path: `C:\git\validate\other_projects\cert-generator`
- New path: `C:\git\others\cert-generator`
