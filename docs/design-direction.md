# Veritas Research — Visual & Interaction Direction

> **Mode:** Operate & Read (dark obsidian scholarly research workbench — left-aligned, architectural, zero centered landing-page slop)  
> **Components referenced:** React Bits (`Galaxy`, `BlurText`, `AnimatedContent`)

## 1. Layout Rules

- **Left-aligned asymmetric 12-column workbench** — never a centered marketing hero or slogan in the middle of the screen.
- **Sharp architectural radii** (`rounded-[4px]` / `rounded-[6px]`) — no pill-shaped buttons or pill badges.
- Primary actions use crisp monochrome contrast (`#F5F7FA` bg, `#060709` ink) on deep obsidian `#060709`.
- Semantic colors (`supported` emerald, `contradicted` coral, `disputed` amber, `review` sky-slate) are reserved strictly for evidence verification states and always include icon + text + color.

## 2. React Bits-Modeled Components (`frontend/src/components/reactbits/`)

- **`Galaxy.tsx`** — official [Galaxy](https://reactbits.dev/c/backgrounds/galaxy) (`Galaxy-TS-TW`); WebGL2 deep-space starfield with twinkling, subtle flare, mouse repulsion, and click warp.
- **`BlurText.tsx`** — official [Blur Text](https://reactbits.dev/c/text-animations/blur-text) (`BlurText-TS-TW` + `motion`); word-by-word blur-to-sharp reveal with `focusOnHover`.
- **`AnimatedContent.tsx`** — modeled on [Animated Content](https://reactbits.dev/c/animations/animated-content); directional scroll/mount reveal wrapper.

## 3. Typography

| Role | Family | Rationale |
|---|---|---|
| Headings & long-form report / passages | `Newsreader` (serif) | Editorial authority and calm reading rhythm |
| UI controls, labels, navigation, metadata | `Inter` (sans) | Crisp scannability, tabular numerals for counts |
| IDs, locators, DOIs, endpoints | `JetBrains Mono` (mono) | Exact, unambiguous identifiers |
