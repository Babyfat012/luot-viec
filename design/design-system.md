---
name: "Lướt Việc — Design System"
description: "Dark-first, high-contrast mobile design system for Lướt Việc, a swipeable IT job feed for Vietnamese students and junior developers."
---

## Overview

Lướt Việc is a mobile-first, swipeable IT job discovery app built for Vietnamese university students and junior developers (0–2 years of experience) browsing on their phones in spare minutes. The interface feels modern, energetic, honest, and effortless to scan—never corporate, never cluttered, and never reliant on color alone to communicate status.

The visual direction pairs deep neutral-charcoal surfaces with a single vivid Electric Mint accent (`#00E599`) for primary actions and match highlights, supported by amber (`#FCBA5B`) for honest "Để ý" warnings and soft coral (`#FFB4AB`) for missing skills or destructive states. Large, bold Vietnamese-ready typography, generous breathing room, and pill-shaped chips keep every job card readable in under three seconds.

## Colors

The palette is dark-theme-only, anchored on deep green-charcoal neutrals (`#0D1510` to `#2E3731`) rather than pure `#000000` to prevent text halation on OLED Android screens. A single vivid Electric Mint (`#00E599`) drives primary CTAs, active tabs, and positive skill matches. Every status color is always paired with an icon or explicit Vietnamese label.

- **Primary (`#00E599`):** Vivid Electric Mint for primary buttons, active bottom-nav indicators, and high-signal match badges.
- **Secondary (`#92D5AF`):** Muted sage-mint for secondary chips, metadata highlights, and subtle interactive accents.
- **Warning (`#FCBA5B`):** Warm amber reserved strictly for "Để ý" honesty callouts, expiring deadlines, and caution states.
- **Error (`#FFB4AB`):** Soft coral reserved strictly for missing skills ("Còn thiếu"), error states, and destructive account actions.

```yaml
colors:
  primary: "#00E599"
  on-primary: "#002112"
  primary-container: "#005234"
  on-primary-container: "#BFFFD9"
  secondary: "#92D5AF"
  on-secondary: "#003822"
  secondary-container: "#0B5437"
  on-secondary-container: "#AEF1CA"
  tertiary: "#FCBA5B"
  on-tertiary: "#291800"
  tertiary-container: "#633F00"
  on-tertiary-container: "#FFDDB3"
  error: "#FFB4AB"
  on-error: "#690005"
  error-container: "#93000A"
  on-error-container: "#FFDAD6"
  background: "#0D1510"
  on-background: "#DBE5DC"
  surface: "#0D1510"
  surface-dim: "#08100B"
  surface-bright: "#323B35"
  surface-container-lowest: "#08100B"
  surface-container-low: "#151D18"
  surface-container: "#19221C"
  surface-container-high: "#232C26"
  surface-container-highest: "#2E3731"
  on-surface: "#DBE5DC"
  on-surface-variant: "#BACBBE"
  outline: "#849589"
  outline-variant: "#3B4A41"
  inverse-surface: "#DBE5DC"
  inverse-on-surface: "#151D18"
```

## Typography

All text uses Google Fonts with full Vietnamese diacritic support. **Instrument Sans** delivers crisp, geometric authority for job titles, salary figures, and screen headers. **Alata** provides warm, open-counter legibility for Vietnamese body copy, summaries, and chips. **Spline Sans Mono** handles match ratios (`4/6`), deadlines, and technical metadata with `tabular-nums`.

```yaml
typography:
  display-lg:
    fontFamily: "Instrument Sans"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Instrument Sans"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Instrument Sans"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Instrument Sans"
    fontSize: 20px
    fontWeight: 700
    lineHeight: 26px
    letterSpacing: -0.2px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-md:
    fontFamily: "Alata"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Alata"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 19px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

Designed for a `390px` Android mobile viewport using a fluid single-column grid with generous `20px` outer page margins and `16px` card padding. All spacing values derive from a strict `4px` base grid (`4px`, `8px`, `12px`, `16px`, `20px`, `24px`, `32px`). Full-screen swipe cards leave clear vertical breathing room between the salary/title hero, skill match chips, 3-line summary, honesty callout, and bottom action dock.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 20px
```

## Elevation & Depth

Hierarchy relies on **tonal surface layering** rather than heavy drop shadows. The app background sits at `surface` (`#0D1510`), primary job cards sit at `surface-container` (`#19221C`), and nested callouts or bottom sheets step up to `surface-container-high` (`#232C26`) and `surface-container-highest` (`#2E3731`). Subtle `1px` `outline-variant` borders (`#3B4A41`) define card edges and chip boundaries cleanly without visual noise.

## Shapes

Generous, friendly corner radii soften technical job data and make touch targets inviting. Interactive filter chips and status pills use `full` (`9999px`), primary action buttons use `lg` (`16px`), and full-screen job cards and bottom sheets use `xl` (`24px`).

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 14px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is snappy and tactile, matching thumb-driven mobile gestures. Chip selections and button presses respond in `100ms`, while swipe cards and bottom sheets decelerate smoothly in `240ms`. All animations animate `transform` and `opacity` only, honoring `prefers-reduced-motion`.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 240ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 160ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Direct, honest, peer-to-peer—like a helpful senior dev friend texting you job leads. No HR fluff, no buzzwords.
- **Language:** Natural Vietnamese with accurate diacritics for all UI copy, labels, and summaries; standard IT terms (`Python`, `React`, `Docker`, `Machine Learning`, `Remote`, `Fresher`, `Junior`, `Intern`) remain in English.
- **Honesty & clarity:** Always surface missing salary explicitly (`Không ghi lương`) and highlight mismatches in `"Để ý"` (e.g., `"Ghi fresher nhưng đòi 2 năm kinh nghiệm"`).
- **Action labels:** Short verb phrases (`Bắt đầu lướt`, `Bỏ qua`, `Lưu`, `Xem chi tiết`, `Ứng tuyển ở trang công ty`, `Nới bộ lọc`).
- **Numbers & time:** Use `tabular-nums` for salaries (`8 - 12 triệu`), skill ratios (`4/6`), and relative dates (`Đăng 2 ngày trước`, `Còn 5 ngày`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Chip** → `@components/chip.html` — `chip-action`, `chip-input`, `chip-with-icon`
- **Skeleton** → `@components/skeleton.html` — `skeleton-text`, `skeleton-card`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
