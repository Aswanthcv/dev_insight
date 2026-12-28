# UI and visual direction

Build a restrained, desktop-first engineering workspace with responsive mobile layouts. It should feel like a maintained developer product, not a promotional AI landing page. Use a neutral light palette, optional dark theme, one muted blue accent, thin borders, small radii, modest typography and consistent spacing. Use system sans-serif and monospace for code. Avoid gradients, glassmorphism, glowing buttons, oversized rounded cards, decorative blobs, excessive badges, emoji icons, generic welcome copy and fabricated analytics. Use local SVG icons with accessible labels.

## Layout
Persistent sidebar on desktop, collapsible navigation on mobile, compact top bar with project selector and snapshot status. Main content has clear page title, contextual actions and useful data. Use CSS custom properties, Grid/Flexbox and reusable template includes. Use semantic landmarks, visible keyboard focus, adequate contrast and reduced-motion support. Do not rely on color alone. Use vanilla JS modules and progressive enhancement.

## Pages
- Login/register: simple form, validation errors, no marketing clutter.
- Projects: list real projects, language, status, updated date; create project form with upload or URL. Show limits and external AI privacy notice.
- Ingestion: real stage progress, status polling, sanitized errors, retry.
- Overview: compact metrics for files, languages, symbols and dependencies; language breakdown, recent commits if available, processing status and quick links. Show unavailable data explicitly.
- Explorer: folder tree, line-numbered code viewer, symbol list, explain action and source references. Lazy load large trees/files. Escape code before highlighting.
- Digital Twin: searchable entity and relationship tables, node detail inspector, snapshot metadata, unresolved references and parser coverage.
- Documentation Centre: module navigation, readable Markdown, source links, generate/regenerate and download actions.
- Architecture: interactive D3 graph with zoom, pan, search, edge filters, legend and selected node details. Limit initial graph size and provide an accessible relationship table. Use actual graph data.
- Impact: target selector, proposed-change textarea, submit, report with direct/transitive impacts, evidence, uncertainty and suggested tests.
- Chat: conversation history, plain message layout, source citations opening Explorer at relevant lines, loading/error states, no decorative AI avatars required.
- Memory: searchable decision list, tag filters, detail view and create/edit/archive forms.
- Settings: project metadata, re-index, snapshot information and confirmed deletion.

Use real empty states and contextual guidance. Keep layouts consistent without making every section a card. Use tables for dense technical information. All navigation and buttons must work. Test at 360px, 768px and 1440px widths, keyboard-only navigation and long filenames. Do not create a separate frontend app.
