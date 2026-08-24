---
name: spanselector
description: A technical, fast, utilitarian evidence-review workbench.
colors:
  canvas: "#0c0c0f"
  surface: "#151519"
  surface-raised: "#1b1b21"
  field: "#101014"
  border: "#2b2b33"
  border-strong: "#3b3b46"
  text: "#f5f5f7"
  text-muted: "#9c9ca8"
  review-blue: "#5f8df6"
  secondary-teal: "#2dd4bf"
  accent-blue: "#7ca5ff"
  positive: "#22c55e"
  negative: "#fb7185"
  info: "#38bdf8"
  warning: "#f59e0b"
  focus: "#8bb0ff"
typography:
  display:
    fontFamily: "Roboto, -apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "clamp(2rem, 5vw, 3rem)"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "-0.035em"
  title:
    fontFamily: "Roboto, -apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 600
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Roboto, -apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Roboto, -apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    letterSpacing: "-0.005em"
  metadata:
    fontFamily: "Roboto, -apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    letterSpacing: "0.04em"
  source-data:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.6
rounded:
  annotation: "5px"
  keycap: "6px"
  control: "7px"
  field: "8px"
  panel: "12px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  "2xl": "24px"
  "3xl": "32px"
  "4xl": "40px"
components:
  button-primary:
    backgroundColor: "{colors.review-blue}"
    textColor: "{colors.canvas}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "4px 18px"
    height: "42px"
  button-flat:
    backgroundColor: "transparent"
    textColor: "{colors.text-muted}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "4px 8px"
  workbench-panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.panel}"
    padding: "20px"
  text-field:
    backgroundColor: "{colors.field}"
    textColor: "{colors.text}"
    typography: "{typography.source-data}"
    rounded: "{rounded.field}"
    padding: "18px"
  status-badge:
    backgroundColor: "transparent"
    textColor: "{colors.text-muted}"
    typography: "{typography.metadata}"
    rounded: "{rounded.pill}"
    padding: "5px 9px"
  keycap:
    backgroundColor: "{colors.field}"
    textColor: "{colors.text}"
    typography: "{typography.source-data}"
    rounded: "{rounded.keycap}"
    padding: "3px 7px"
---

# Design System: spanselector

## Overview

**Creative North Star: "The Evidence Desk"**

The Evidence Desk treats annotation as operational evidence work: records, conclusions, and next actions stay visible without ornamental interference. Its near-black surfaces and cool Review Blue create concentration, while borders and tonal steps make hierarchy legible at speed.

The system is technical, fast, and utilitarian. Density is compact but not cramped; labels remain readable, controls are direct, and state changes use color only when it carries meaning. Monospace isolates source material and machine-facing details from the Roboto interface voice.

**Key Characteristics:**

- Near-black layered canvas with cool blue focus.
- Flat bordered surfaces with no resting shadow.
- Compact, direct controls with readable labels.
- Monospace for evidence and data; Roboto for operations.
- Semantic color states and restrained motion.

## Colors

The palette keeps the work surface nearly achromatic so evidence and state color remain immediately legible.

### Primary

- **Review Blue** (`colors.review-blue`): Marks the primary completion action, active selection, focus-adjacent emphasis, and the small status signal.

### Secondary

- **Secondary Teal** (`colors.secondary-teal`): Supports secondary confirmation and distinct positive operational emphasis; it is not general decoration.

### Tertiary

- **Accent Blue** (`colors.accent-blue`): Extends the primary family for related highlights without competing with the primary action.

### Neutral

- **Canvas Black** (`colors.canvas`): The page-level field around the workbench.
- **Work Surface** (`colors.surface`): The default panel layer.
- **Raised Surface** (`colors.surface-raised`): Dialog and overlay cards.
- **Evidence Field** (`colors.field`): Source text, previews, trays, keys, and inset regions.
- **Quiet Border** (`colors.border`): Default separation between surfaces and rows.
- **Strong Border** (`colors.border-strong`): Controls, keycaps, badges, and emphasized boundaries.
- **Primary Text** (`colors.text`): Headings and high-priority content.
- **Muted Text** (`colors.text-muted`): Help, metadata, counts, and supporting copy.

### Semantic

- **Positive Green** (`colors.positive`): Completed or labelled outcomes.
- **Negative Rose** (`colors.negative`): Destructive and error outcomes.
- **Information Sky** (`colors.info`): Informational schema state.
- **Warning Amber** (`colors.warning`): Unable-to-label and caution states.
- **Focus Blue** (`colors.focus`): Keyboard focus outlines.

**The Review Blue Rule.** Review Blue is reserved for active work, focus, and the primary next action; its scarcity preserves priority.

**The Semantic Color Rule.** Teal, green, sky, amber, and rose carry state meaning before they carry personality.

## Typography

**Display Font:** Roboto with the system sans-serif fallback stack

**Body Font:** Roboto with the system sans-serif fallback stack

**Label/Mono Font:** UI monospace with SFMono, Menlo, Consolas, and Liberation Mono fallbacks

**Character:** The UI voice is neutral and operational, with compact weights and restrained tracking. Monospace creates a separate evidentiary layer for source text, offsets, IDs, color values, and keyboard notation.

### Hierarchy

- **Display** (`typography.display`): Product identity only; responsive and tightly tracked.
- **Title** (`typography.title`): Panel and dialog titles that anchor scanning.
- **Body** (`typography.body`): Default controls, explanatory copy, and operational content.
- **Label** (`typography.label`): Section labels and compact field names.
- **Metadata** (`typography.metadata`): Badges, statuses, and terse uppercase metadata.
- **Source Data** (`typography.source-data`): Records, annotation previews, ranges, IDs, keycaps, and machine-readable values.

**The Data Has Its Own Voice Rule.** Use monospace only where exact characters, offsets, identifiers, or keyboard input matter; normal interface prose remains sans-serif.

## Layout

The workbench is centered in a fluid shell capped at 1440px. Desktop uses a two-column grid: the annotation workspace occupies the flexible column and setup remains a 300–360px sticky sidebar. Panels use a 20px grid gap and a compact internal rhythm drawn from the spacing scale.

At 900px and below, the grid collapses to one column, the setup panel returns to normal flow, and navigation actions consume the available width. At 600px and below, primary navigation becomes a two-column action grid with consequential actions spanning both columns; label choices remain two-up, schema previews become one column, and the persistent shortcut bar is removed from the constrained viewport.

## Elevation & Depth

Depth is flat and bordered. Canvas, panel, raised, and inset field tones establish hierarchy; quiet and strong borders clarify adjacency. Resting cards and controls use no shadow. Dialog backdrops may darken and lightly blur the world behind them, but the dialog itself remains a bordered tonal layer.

**The Flat Evidence Rule.** Do not add resting box shadows to workbench surfaces; create depth with tonal steps, borders, and temporary backdrops.

## Shapes

Shapes are compact and functional. Inline annotations use the tightest corner, keycaps and buttons are only slightly softened, fields use a consistent compact radius, and structural panels use the largest regular corner. Fully rounded pills are reserved for badges, status dots, swatches, progress tracks, switches, and other genuinely capsule-shaped elements.

**The Compact Corner Rule.** Use `rounded.control` or `rounded.field` for interactive controls, `rounded.panel` for structural containers, and `rounded.pill` only when the silhouette communicates status or mechanism.

## Components

### Buttons

- **Character:** Compact and direct, with clear action hierarchy and no lift effect.
- **Primary:** `components.button-primary` owns the main completion action and uses Review Blue with white text.
- **Secondary / Flat:** `components.button-flat` keeps navigation, deferral, export, and tertiary actions visually quiet.
- **Hover / Focus:** Hover changes background or border tone without translating the control. Keyboard focus uses the dedicated focus outline with a visible offset.

### Badges and Keycaps

- **Badges:** `components.status-badge` uses transparent fill, a strong border, terse metadata type, and a capsule silhouette.
- **Keycaps:** `components.keycap` uses an inset field fill, a strengthened lower border, and monospace notation.

### Cards / Containers

- **Corner Style:** Structural panels use `rounded.panel`; nested regions use `rounded.field`.
- **Background:** Default panels use Work Surface, dialogs use Raised Surface, and evidence regions use Evidence Field.
- **Shadow Strategy:** None at rest; refer to the flat elevation doctrine.
- **Border:** Every structural boundary uses Quiet Border, escalating to Strong Border only for controls or emphasis.
- **Internal Padding:** Major panels use the `spacing.xl` to `spacing.2xl` range; nested regions use `spacing.md` to `spacing.lg`.

### Inputs / Fields

- **Style:** `components.text-field` combines the inset field layer, compact corners, a visible quiet border, and source-data typography for readonly evidence.
- **Focus:** Focus is a two-pixel blue outline outside the control rather than a shadow.
- **Error / Disabled:** Semantic state colors communicate errors and disabled behavior without changing the core field geometry.

### Navigation

Navigation is a compact action row beneath the work area, paired with a thin progress track and a low-priority shortcut reference. On narrow screens, action priority is expressed through grid span rather than smaller controls or hidden primary actions.

### Selection Tray

The selection tray is the signature transition between evidence and classification. At rest it is a bordered inset region with instructional copy; with a pending selection it shifts to a soft Review Blue field, exposes the selected text and range, and presents schema-colored label actions.

### Annotated Evidence

Annotated spans use schema-defined fills with dark text and an inline label. The presentation preserves whitespace and wraps long source content rather than forcing horizontal scrolling.

## Do's and Don'ts

### Do:

- **Do** preserve the hierarchy of canvas, panel, raised, and inset field tones.
- **Do** reserve Review Blue for active work, keyboard focus, and the primary next action.
- **Do** keep operational labels readable at compact sizes rather than shrinking them into decoration.
- **Do** use semantic colors consistently for completion, information, warning, and error states.
- **Do** honor reduced-motion preferences and keep state transitions brief.

### Don't:

- **Don't** add resting shadows, glossy depth, or decorative glow to workbench surfaces.
- **Don't** turn every action into a filled or pill-shaped button.
- **Don't** use monospace for ordinary interface prose.
- **Don't** use semantic colors as interchangeable accents.
- **Don't** hide primary workflow actions to make narrow layouts fit; reorganize them by priority.
