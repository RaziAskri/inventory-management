---
name: saas-sidebar-redesign
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface - replace the top navigation bar with a fixed vertical sidebar on the left, introduce design tokens for consistent spacing/typography/color, and polish cards, tables, and controls. Use when asked to modernize the app layout, move navigation to a sidebar, or make the UI look more polished and professional.
---

# SaaS Sidebar Redesign (Vue 3)

Turn a top-nav Vue 3 app into a modern SaaS layout: a left sidebar for navigation, a slim top bar for page-level controls, and a token-driven visual system. This is a **visual and layout change only**. Routes, data loading, API calls, i18n, and component behaviour must work exactly as before.

## Ground rules

- **No behaviour changes.** Don't touch `api.js`, composables, route paths, or business logic. If a fix looks tempting, note it for the user instead of making it.
- **Delegate `.vue` work to the `vue-expert` subagent** (this project's CLAUDE.md requires it). Give it this skill's spec, the token list below, and the exact files. Small mechanical edits (renaming one class) can be done directly.
- **Keep the existing design language.** Reuse the project's palette and fonts (here: slate `#0f172a` / `#64748b` / `#e2e8f0`, blue accent `#2563eb`, status green/blue/yellow/red, Inter). Polishing is not rebranding.
- **No emojis in UI.** Icons are inline SVG (stroke-based, 18-20px, `currentColor`, `aria-hidden="true"`).
- **Don't break i18n.** Every label stays a `t('...')` call. Any new visible string needs a key in every locale file (here: `client/src/locales/en.js` and `ja.js`). Japanese labels run long, so the sidebar must handle them without overflowing.
- Keep the project's component style: `export default { setup() }`, scoped styles in views, global layout styles in `App.vue`.

## Step 1 - Inventory the current UI (read-only)

Before editing, find:
1. **The app shell**: usually `App.vue`. Note the header, logo, nav links, and any global controls (filters, language switcher, profile menu) plus where `<router-view>` sits.
2. **All nav destinations**: from `main.js` / router config and the nav markup. Flag mismatches, e.g. routes with no link, or links with hardcoded labels instead of `t()`.
3. **Global CSS**: the shared classes views rely on (`.card`, `.stat-card`, `.stats-grid`, `.page-header`, tables, `.badge`, buttons). These are the leverage points: polishing them updates every view at once.
4. **Spacing drift**: grep scoped styles for ad-hoc padding/margin/gap/radius values (`rem`, `px`). Group them so you know what to normalise.

Take a "before" screenshot of each main route with the Playwright MCP (1440px wide) for comparison.

## Step 2 - Introduce design tokens

Add CSS custom properties on `:root` in the global stylesheet (`App.vue` `<style>`). Use them in everything you touch from here on.

```css
:root {
  /* Spacing: 4px base scale */
  --space-1: 0.25rem;  --space-2: 0.5rem;  --space-3: 0.75rem;
  --space-4: 1rem;     --space-5: 1.25rem; --space-6: 1.5rem;
  --space-8: 2rem;     --space-10: 2.5rem;

  /* Radius & elevation */
  --radius-sm: 6px; --radius-md: 8px; --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, 0.06);

  /* Color (map to the project's existing palette) */
  --color-bg: #f8fafc;  --color-surface: #ffffff;
  --color-border: #e2e8f0; --color-border-strong: #cbd5e1;
  --color-text: #0f172a; --color-text-muted: #64748b; --color-text-subtle: #94a3b8;
  --color-accent: #2563eb; --color-accent-soft: #eff6ff;
  --color-sidebar-bg: #0f172a; --color-sidebar-text: #94a3b8;
  --color-sidebar-hover: #1e293b; --color-sidebar-active: #ffffff;

  /* Layout */
  --sidebar-width: 248px;
  --sidebar-width-collapsed: 72px;
  --topbar-height: 60px;
  --content-max-width: 1440px;
}
```

Use the scale for spacing. Off-scale values (`0.813rem`, `0.875rem` gaps) are the "inconsistent spacing" to remove. Font sizes can stay as they are, but limit them to a small set: 12, 13, 14, 16, 20, 24 and 30 px.

## Step 3 - Build the layout shell

Target structure in `App.vue`:

```html
<div class="app-shell">
  <aside class="sidebar" :class="{ open: sidebarOpen }" aria-label="Primary">
    <div class="sidebar-brand"><!-- logo mark + company name + subtitle --></div>
    <nav class="sidebar-nav">
      <router-link v-for="item in navItems" :key="item.to" :to="item.to"
                   class="sidebar-link" :class="{ active: isActive(item.to) }">
        <svg ... aria-hidden="true"><!-- icon --></svg>
        <span>{{ t(item.labelKey) }}</span>
      </router-link>
    </nav>
    <div class="sidebar-footer"><!-- optional: profile / language --></div>
  </aside>
  <div class="sidebar-backdrop" v-if="sidebarOpen" @click="sidebarOpen = false"></div>

  <div class="app-main">
    <header class="topbar">
      <button class="sidebar-toggle" aria-label="..." @click="sidebarOpen = !sidebarOpen"><!-- mobile only --></button>
      <!-- page-level controls: filters, language switcher, profile menu -->
    </header>
    <main class="main-content"><router-view /></main>
  </div>
  <!-- modals unchanged -->
</div>
```

Requirements:
- **Drive nav from an array** (`navItems: [{ to, labelKey, icon }]`) rather than repeated markup. Keep the same order and destinations as the old nav. If a link used a hardcoded label (like "Reports"), add an i18n key for it.
- **Active state**: `/` must match exactly, and other items match by prefix (`$route.path.startsWith(to)`). The active link gets `aria-current="page"`; router-link adds this automatically when it's exact-active, so verify it.
- **Sidebar**: `position: fixed`, full height, `width: var(--sidebar-width)`, dark slate background, and its own scroll if the nav overflows. `.app-main` gets `margin-left: var(--sidebar-width)`.
- **Links**: 40px tall, `var(--radius-md)` corners, `gap: var(--space-3)` between icon and label. Hover uses the sidebar hover color. Active gets a light/white text, a subtly lighter background, and a 3px accent bar on the left edge. Long labels truncate with an ellipsis instead of wrapping.
- **Top bar**: sticky, `height: var(--topbar-height)`, white with a bottom border. Move global controls here (filters, language switcher, profile menu). If the filter bar is too wide, it can sit directly below the top bar as its own sticky row. Keep it visible and working either way.
- **Responsive (three modes)**: derive the mode from two `matchMedia` listeners (`(min-width: 1280px)` and `(min-width: 768px)`), not a resize handler; add the listeners in `onMounted` and remove them in `onUnmounted`. Put `mode-wide|medium|small` on the shell and comment the logic.
  - **Wide (>= 1280px)**: full sidebar (icons and labels) by default. A chevron button in the sidebar footer toggles an icons-only rail (`--sidebar-width-collapsed`). Persist the choice in `localStorage` under `sidebar-collapsed`, the same way `useI18n` persists `app-locale`. `.app-main` margin-left is `--sidebar-width`, or `--sidebar-width-collapsed` when collapsed.
  - **Medium (768-1279px)**: rail by default and `.app-main` margin-left stays at the rail width. The toggle expands the full sidebar as an overlay above the content (it must not push the content) with the backdrop. A route change, the backdrop or `Escape` collapses it. This state is transient and not persisted.
  - **Small (< 768px)**: off-canvas drawer, hidden by default and opened by a hamburger in the top bar; closed by the backdrop, a route change and `Escape`. The main area takes the full width. Reset the transient open state whenever the mode changes.
  - **Rail rules**: centre the icons in an icon-sized link so the active item shows the accent bar plus a highlighted icon background. Hide labels visually (clip, not `display: none`) and keep `aria-label` (the `t()` label) and a `title` tooltip on every link. The brand shrinks to a monogram square. The toggle has `aria-expanded` and a localized `aria-label` (add `nav.collapseSidebar` / `nav.expandSidebar` to every locale). Animate sidebar width and content margin for about 200ms and disable the transition under `prefers-reduced-motion: reduce`.
- **Content**: `.main-content` gets `max-width: var(--content-max-width)` and padding `var(--space-8)`, or `var(--space-4)` on mobile.
- **Dropdowns and modals**: check that menus such as the profile and language dropdowns still open above the content and are not clipped by the new containers. Adjust `z-index` or `overflow` as needed: sidebar 200, top bar 100, backdrop 190, modals above all of these.

## Step 4 - Polish shared components (global CSS)

Update the shared classes so every view benefits without per-view edits:
- **`.page-header`**: title 24-30px, weight 700, tight letter-spacing. Description in muted color. `margin-bottom: var(--space-6)`.
- **`.card` / `.stat-card`**: `var(--radius-lg)`, 1px border, `var(--shadow-sm)`, padding `var(--space-6)`. Stronger border and `--shadow-md` on hover only for clickable cards.
- **`.stats-grid`**: `gap: var(--space-5)`, `minmax(220px, 1fr)` so four cards fit on a laptop screen.
- **Stat cards**: label 12-13px uppercase muted, value 26-30px weight 700. Keep the existing status color modifiers.
- **Tables**: uppercase 12px muted headers on a light background, 12-14px row padding, a subtle row hover, `tabular-nums` for numeric columns, and no heavy borders between columns.
- **Badges**: pill shape and 12px weight-600 text. Keep the semantic color mapping (success/warning/danger/info, increasing/stable/decreasing, high/medium/low).
- **Buttons and inputs**: if the app has no shared button classes, add `.btn`, `.btn-primary` and `.btn-secondary` with a consistent height (36px), radius and focus ring (`outline: 2px solid var(--color-accent); outline-offset: 2px`). Don't refactor views onto them unless asked; this keeps the diff small.
- **Focus**: every interactive element has a visible `:focus-visible` style.

## Step 5 - Normalise view-level spacing

Go through each view and component's scoped styles:
- Replace off-scale spacing values with the tokens.
- Remove per-view rules that duplicate or fight the new global styles, such as a view re-declaring the card padding.
- Don't change markup structure or logic. Leave view-specific layouts (charts, grids) alone except for spacing tokens.

## Step 6 - Verify

1. `cd client && npx vite build` must succeed.
2. Use the Playwright MCP against the running dev server:
   - **Desktop (1440x900)**: visit every route. Check that the sidebar shows every destination, the correct item is highlighted, content isn't hidden under the sidebar or top bar, and nothing scrolls sideways (`document.documentElement.scrollWidth <= innerWidth`).
   - **Collapse modes**: at 1440px collapse to the rail, reload and confirm it persists, then expand. At 1024px the rail shows by default, the toggle overlays the full sidebar and a nav click collapses it. At 390px the drawer opens from the hamburger and closes via backdrop and nav click. With the second locale, labels must not overflow in the rail or the full sidebar. Tables scroll inside their container instead of the page.
   - **Global controls**: change a filter and confirm the data updates. Switch the language to the second locale and confirm the sidebar labels fit. Open the profile menu and each modal.
   - **Console**: no new errors. Compare against the errors that existed before.
3. Take "after" screenshots of the main routes and present them to the user next to the "before" shots.
4. Run the `code-reviewer` subagent on the diff.

## Report back

Tell the user:
- Which files changed.
- The token set.
- Any nav or i18n mismatches you fixed, such as a hardcoded label.
- Anything you deliberately left alone.
- Any regressions you could not resolve.
