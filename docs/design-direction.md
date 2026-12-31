# Veritas Research — Visual & Interaction Direction

> **Mode:** Operate & Read (scholarly research workbench, not generic SaaS or marketing hype)  
> **Skills consulted:** `design-taste-frontend`, `impeccable`, `emil-design-eng`

## 1. Visual Aesthetic

**Archival Editorial Research Workbench** — calm, legible, high-contrast, evidence-first.

- **No violet/lavender gradients, no glowing neon AI accents, no fake dashboard chrome.**
- Paper-inspired light ground (`#F8F7F4`), crisp white reading surfaces (`#FFFFFF`), muted stone panels (`#F1EFEA`), subtle hairline dividers (`#E2DFD7`).
- Deep graphite primary ink (`#171715`) and warm slate secondary ink (`#57544D`).
- **Primary brand accent:** Prussian Slate Blue (`#1D3B53`) — authoritative, academic, quiet.

## 2. Typography

| Role | Family | Rationale |
|---|---|---|
| Headings & long-form report / passages | `Newsreader` (serif) | Editorial authority and relaxed reading rhythm |
| UI controls, labels, navigation, metadata | `Inter` (sans) | Crisp scannability, tabular numerals for counts |
| IDs, locators, DOIs, endpoints | `JetBrains Mono` (mono) | Exact, unambiguous identifiers |

## 3. Semantic Evidence Palette (Always Icon + Text + Color)

Color is never the sole indicator of verification status:

| Status | Ink | Surface | Border |
|---|---|---|---|
| `supported` / `supports` | `#15623E` | `#EBF5EF` | `#B7DCC6` |
| `contradicted` / `contradicts` | `#962A24` | `#FBECEB` | `#EBC2BF` |
| `disputed` | `#8C520A` | `#FDF4E6` | `#EBD2A7` |
| `unsupported` / `mentions_only` | `#4F4D47` | `#F1EFEA` | `#D5D1C8` |
| `needs_review` / `unclear` | `#244E6B` | `#EDF3F7` | `#C0D4E2` |

## 4. Motion & Interaction Rules

Following `emil-design-eng`:
- Custom easing tokens:
  - `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` (entrances/feedback)
  - `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)` (morphs/repositioning)
  - `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)` (evidence inspector drawer)
- Tactile press feedback (`scale(0.97)` on `:active`) on buttons.
- No `scale(0)` entrances (minimum `scale(0.95)` + opacity).
- UI transitions stay under `300ms` (drawer/sheet transitions up to `400ms`).
- Never animate keyboard-initiated actions or high-frequency list traversal.
- Honor `prefers-reduced-motion: reduce` globally.
