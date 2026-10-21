---
name: "Ilm AI"
description: "A source-grounded learning companion that turns one document into answers, practice, plans, and group understanding."
colors:
  paper: "#eef4ff"
  paper-deep: "#dfe9fb"
  ink: "#071a4a"
  ink-soft: "#44577f"
  source: "#2de4f3"
  source-strong: "#06bdd7"
  signal: "#1d5fd1"
  night: "#02072d"
  night-soft: "#0a1a55"
  chalk: "#f5f7ff"
  white: "#ffffff"
  dark-paper: "#07113c"
  dark-paper-deep: "#0c1c50"
  dark-ink: "#f3f7ff"
  dark-ink-soft: "#b8c8ef"
typography:
  display:
    fontFamily: "Jost Variable, Jost, sans-serif"
    fontSize: "clamp(62px, 6.2vw, 96px)"
    fontWeight: 670
    lineHeight: 0.88
    letterSpacing: "-0.055em"
  headline:
    fontFamily: "Jost Variable, Jost, sans-serif"
    fontSize: "clamp(54px, 8vw, 118px)"
    fontWeight: 500
    lineHeight: 0.9
    letterSpacing: "-0.04em"
  title:
    fontFamily: "Jost Variable, Jost, sans-serif"
    fontSize: "clamp(36px, 3.5vw, 58px)"
    fontWeight: 500
    lineHeight: 0.98
    letterSpacing: "-0.04em"
  body:
    fontFamily: "Jost Variable, Jost, sans-serif"
    fontSize: "clamp(17px, 1.45vw, 21px)"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "normal"
  label:
    fontFamily: "Jost Variable, Jost, sans-serif"
    fontSize: "13px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.1em"
  source-document:
    fontFamily: "Bodoni Moda, Bodoni 72, serif"
    fontSize: "clamp(18px, 1.8vw, 25px)"
    fontWeight: 500
    lineHeight: 1.55
    letterSpacing: "normal"
rounded:
  square: "0px"
spacing:
  page-gutter: "clamp(18px, 3.1vw, 52px)"
components:
  button-primary:
    backgroundColor: "{colors.signal}"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.square}"
    padding: "0 20px"
    height: "46px"
  button-night:
    backgroundColor: "{colors.night}"
    textColor: "{colors.chalk}"
    typography: "{typography.body}"
    rounded: "{rounded.square}"
    padding: "0 28px"
    height: "58px"
  mode-tab:
    backgroundColor: "{colors.paper-deep}"
    textColor: "{colors.ink-soft}"
    typography: "{typography.label}"
    rounded: "{rounded.square}"
    padding: "16px"
    height: "94px"
  mode-tab-active:
    backgroundColor: "{colors.source}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.square}"
    padding: "16px"
    height: "94px"
---

# Design System: Ilm AI

## Overview

**Creative North Star: "The AI Learning Companion"**

Ilm AI makes source-grounded learning feel active and visible. A deep navy field establishes focus; electric blue marks actions; cyan marks evidence, citations, and transformation. Large Jost statements create confident momentum while continuous sections and edge-to-edge tonal fields keep the experience from collapsing into a generic dashboard grid.

The system's signature is interactive source transformation: one highlighted document reorganizes into an answer, quiz, plan, or group exchange without losing its citation trail. Square controls, clipped imagery, drawn connections, and flat color adjacency make the product feel engineered and contemporary. Bodoni Moda is intentionally confined to source-document simulation, where it signals the authored material rather than the product interface.

**Key Characteristics:**

- Deep navy, electric blue, and cyan carry focus, action, and source evidence.
- Oversized Jost typography drives hierarchy; Bodoni Moda appears only inside source-document simulation.
- Square edges and clipped geometry replace soft, floating SaaS cards.
- Long, continuous sections and adjacent tonal fields create depth without decorative elevation.
- Motion explains source-to-output transformation and yields to reduced-motion preferences.

## Colors

The palette treats cyan as visible evidence, electric blue as action, and navy as the focused learning environment; pale blue paper tones keep source material readable in both themes.

### Primary

- **Electric Signal** (`signal`): primary actions, focus outlines, active rails, and state emphasis.
- **Source Cyan** (`source`): selected source text, active learning modes, evidence surfaces, and the strongest transformation moments.
- **Strong Source Cyan** (`source-strong`): connectors, annotations, and compact evidence accents.

### Secondary

- **Deep Study Night** (`night`): immersive proof areas, tool sections, and final navigation fields.
- **Soft Study Night** (`night-soft`): supporting dark-theme depth when a second navy plane is required.

### Neutral

- **Learning Paper** (`paper`): default page canvas.
- **Deep Learning Paper** (`paper-deep`): adjacent controls, messages, and process rails.
- **Academic Ink** (`ink`): primary text and dark-on-cyan content.
- **Soft Academic Ink** (`ink-soft`): explanatory copy and secondary controls.
- **Chalk White** (`chalk`): text and marks on night surfaces.
- **Pure Action White** (`white`): high-contrast text inside electric-blue actions.
- **Dark Learning Paper / Deep Dark Learning Paper** (`dark-paper`, `dark-paper-deep`): dark-theme canvas pair.
- **Dark Academic Ink / Soft Dark Academic Ink** (`dark-ink`, `dark-ink-soft`): dark-theme text pair.

### Named Rules

**The Evidence Is Cyan Rule.** Reserve cyan for source highlights, citations, selected modes, connectors, and moments where input visibly becomes learning output.

**The Action Is Blue Rule.** Use electric blue for primary action and focus; do not let it compete with cyan's evidence role.

## Typography

**Display Font:** Jost Variable (with Jost and sans-serif fallbacks)

**Body Font:** Jost Variable (with Jost and sans-serif fallbacks)
**Source-Document Font:** Bodoni Moda (with Bodoni 72 and serif fallbacks)

**Character:** Jost is direct, geometric, and contemporary enough to carry both oversized persuasion and compact interface labels. Bodoni adds authored-paper contrast only where the interface simulates the learner's source.

### Hierarchy

- **Display** (670, fluid 62–96px, 0.88): the two-line hero statement; on narrow phones it scales to a fluid 44–58px.
- **Headline** (500, fluid 54–118px, 0.9): major section statements and large index readouts.
- **Title** (500, fluid 36–58px, 0.98): transformed output titles and supporting feature statements.
- **Body** (400, fluid 17–21px, 1.5): explanatory copy, generally constrained to roughly 33–46 characters for fast scanning.
- **Label** (700, 13px, 0.1em, uppercase): output labels, metadata, message authors, and compact status language.
- **Source Document** (500, fluid 18–25px, 1.55): source excerpts only; source body copy may return to Jost for supporting explanation.

### Named Rules

**The Source Serif Rule.** Bodoni Moda never becomes brand display type, navigation type, or interface copy; it exists only inside source-document simulation.

**The Short-Line Rule.** Large headings use deliberately short measures, while explanatory copy stays compact enough to scan beside interactive proof.

## Layout

The page uses a fluid outer gutter (`page-gutter`) and full-width section fields rather than a centered card stack. Desktop compositions favor asymmetric two-column grids: hero copy beside clipped imagery, source material beside learning output, and large statements beside proof. Important sections reach a full viewport or more, creating a paced editorial sequence instead of a collection of boxed modules.

At 980px, navigation links collapse, hero and tool layouts become single-column, and source output moves beneath the source grid. At 700px, the mode dock becomes a horizontal four-tab strip, source output moves before the document, two-column process panels stack, and messages expand to full width. Fluid `clamp()` sizing carries the design between these breakpoints without abrupt typography jumps.

**The Continuous Field Rule.** Prefer adjacent color fields and edge-to-edge section changes; do not wrap every concept in an independently floating container.

## Elevation & Depth

This is a flat, layered system with no decorative box shadows on landing-page surfaces. Depth comes from light-to-dark tonal adjacency, clipped image geometry, overlap, sticky readouts, cyan highlights, and animated connector paths. The range track's long inset fill is functional progress visualization, not elevation.

**The Flat-by-Default Rule.** Shadows are absent from the landing visual language; use color, scale, position, and interaction state to establish hierarchy.

## Shapes

Controls and content fields are square (`square`) by default. The dominant silhouette is architectural: hard edges, full-width rectangles, vertical selection rails, square slider thumbs, and deliberate polygon clipping on the hero image. Small rotated cyan squares serve as separators, while source annotations can introduce a controlled hand-marked angle.

**The One Clip Rule.** Use clipping on a focal image or transition boundary to create authored geometry; do not apply arbitrary angled corners to every surface.

## Components

### Buttons

- **Shape:** square, with no border radius.
- **Primary:** electric-blue field, white Jost text, 46px minimum height, and an inline directional arrow.
- **Hover / Focus:** lift 3px on hover-capable devices; use a 3px electric-blue focus outline with a 4px offset. All motion collapses under reduced-motion preference.
- **Night CTA:** deep-night field with chalk text and a 58px minimum height for the final conversion moment.

### Cards / Containers

- **Corner Style:** square; large functional areas align edge-to-edge rather than floating.
- **Background:** use learning-paper, cyan, or night fields according to information role.
- **Shadow Strategy:** none; follow the flat tonal-layering doctrine.
- **Internal Padding:** fluid padding grows from compact mobile values to generous desktop values.

### Navigation

The desktop header uses a three-column grid with the logo at left, minimal anchor links centered, and language, theme, and registration actions at right. Links underline only on pointer hover; the primary registration action uses the electric-blue button. At 980px, anchor links disappear while identity and essential actions remain.

### Living Source Mode Dock

Four square tabs control one source-to-output stage. The selected tab becomes cyan and reveals an electric-blue rail; keyboard interaction supports arrow keys, Home, and End. On mobile, the rail moves from the left edge to the bottom edge.

### Source Document

The source simulation uses chalk paper, restrained uppercase metadata, a Bodoni title and excerpt, cyan inline highlighting, and a slightly rotated annotation. It is the only place where the system adopts an editorial serif voice.

### Learning Output

The output occupies an adjacent tonal plane and changes content in place for answer, quiz, plan, and group modes. Each state enters with a short upward fade, keeps its label anchored at the top, and ends with an underlined source link.

### Process Slider

The process control uses a square thumb and a filled track to expose the sequence from upload through repetition. Text labels remain direct buttons so users are not forced to manipulate a range input precisely.

### Tool Index

The dark tools section behaves like an oversized interactive index. Active rows shift right and turn cyan; their corresponding explanation occupies a sticky readout on wide screens and returns to document flow below 980px.

## Do's and Don'ts

### Do:

- **Do** use cyan to make source grounding and transformation visible.
- **Do** pair oversized, short-line Jost statements with compact explanatory copy.
- **Do** construct depth from adjacent tonal fields, scale, clipping, and state changes.
- **Do** keep stateful controls keyboard-operable and preserve reduced-motion behavior.
- **Do** let one source visibly produce multiple learning modes inside the same interaction.

### Don't:

- **Don't** turn the landing page into a dashboard grid of rounded, shadowed cards.
- **Don't** use Bodoni Moda outside the source-document simulation.
- **Don't** use cyan as a generic decorative accent when no evidence or transformation is being communicated.
- **Don't** round the signature buttons, tabs, range thumb, or content fields.
- **Don't** add invented testimonials, customer counts, university logos, or performance claims as visual proof.
