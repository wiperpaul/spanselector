# Roadmap

spanselector should remain a compact reference implementation for local human review. The next
increments are ordered by how directly they improve trust in the annotation loop.

## Next

- Add import/export round-trip validation and an explicit export summary.
- Add project-level shortcut remapping beyond the current focus-scoped defaults and enable switch.
- Move UI state into a per-client session before supporting more than one browser client.
- Add a lightweight persistence adapter interface, with local SQLite as the first optional backend.
- Expand browser-level coverage from selection to navigation prompts and downloads.

## Later, if evidence supports it

- Pluggable candidate spans or model suggestions with accept/reject feedback.
- Review queues and annotation status filters.
- Schema version identifiers in exported records.
- Side-by-side reviewer disagreement and adjudication.

## Non-goals for the alpha

- Replacing full annotation platforms.
- Bundling model training or inference frameworks.
- Authentication, roles, billing, or hosted multi-tenancy.
- Recreating React design-system components inside NiceGUI.

The UI direction favors restrained transitions, semantic state, flat surfaces, and a clear primary
action. Motion should explain state changes, never slow down repetitive labeling, and always honor
the user's reduced-motion preference.
