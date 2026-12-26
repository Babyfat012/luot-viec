---
name: "Lướt Việc (Light) — Design System"
description: "Calm, friendly, light-theme mobile design system for Lướt Việc with #FAFAF7 background, #008F5D accent, and Be Vietnam Pro typography."
---

## Overview

Lướt Việc (Light) is a calm, clean, friendly, and premium mobile web experience (`390x844`) for Vietnamese job seekers that feels like a modern dating app—effortless to scan, generous with white space, and focused on one clear decision per screen.

## Colors

Light theme anchored on warm off-white `#FAFAF7` with crisp `#FFFFFF` cards, near-black `#161816` primary text, and `#6B716C` secondary grey text. A single vivid green accent (`#008F5D`) highlights the primary save action, matched skills, and active navigation.

```yaml
colors:
  primary: "#008F5D"
  on-primary: "#FFFFFF"
  primary-container: "#E6F4EE"
  on-primary-container: "#005C3B"
  surface: "#FAFAF7"
  surface-container: "#FFFFFF"
  surface-container-high: "#F2F2ED"
  on-surface: "#161816"
  on-surface-variant: "#6B716C"
  outline: "#6B716C"
  outline-variant: "#E6E6E0"
```

## Typography

**Be Vietnam Pro** is used exclusively across all text roles for native Vietnamese diacritic harmony. Screens use strictly **3 text sizes** (`24px`, `16px`, `14px`) with a `14px` minimum and `16px` body size.

Icons: Material Symbols Rounded

```yaml
typography:
  headline-lg:
    fontFamily: "Be Vietnam Pro"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: -0.3px
  body-md:
    fontFamily: "Be Vietnam Pro"
    fontSize: 16px
    fontWeight: 500
    lineHeight: 24px
    letterSpacing: 0px
  label-md:
    fontFamily: "Be Vietnam Pro"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
```

## Layout & Spacing

Built for a `390x844` iPhone viewport with generous `24px` side padding (`page-margin`) and calm vertical rhythm.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  page-margin: 24px
```

## Elevation & Depth

Cards and floating action buttons rely on **very soft ambient shadows** and tonal contrast against `#FAFAF7`, with **no borders**.

## Shapes

Cards use a generous `28px` corner radius (`rounded-card`), and chips and floating action buttons use `full` (`9999px`).

```yaml
rounded:
  DEFAULT: 16px
  card: 28px
  full: 9999px
```

## Motion & Micro-interaction

Swipe gestures and button taps respond smoothly without visual clutter.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  card-swipe:
    duration: 240ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

All UI copy is in natural Vietnamese with accurate diacritics. Cards stay ultra-minimal—showing only the field illustration, job title, company and city, salary, and up to 3 skill/experience chips—with no descriptions, bullet lists, or dates.
