# Design notes

The pack's own look, "blueprint": an engineering drawing of the estate. It is calm, precise and light, with red kept for the systems that matter most. The app and the landing page share it.

| Element | Choice |
| --- | --- |
| Ground | Warm paper (`#F7F5EE`) with a faint cobalt grid on the hosted example and landing page; deep navy (`#0E1626`) in dark mode |
| Text | Graphite `#2B2F36` (light), `#E6E9F0` (dark) |
| Primary | Cobalt: `#2350D8` on light, `#7FA0F5` on dark (both AA on their backgrounds). Routes, bars and buttons. |
| Crown jewels | Red `#C8102E` (light) / `#FF6B7F` (dark), used only for crown jewels and for "Reachable" status |
| Sidebar | Pale blue-grey `#EEF1F8` with a cobalt active bar |
| Type | System sans for text; monospace for hostnames, IDs and the wordmark's "ANALYSIS" |
| Shape | Square-ish 2–3 px radius and thin borders, like a technical drawing. Assets are rectangles, identities dashed pills, the internet a circle, crown jewels heavy red boxes. |
| Wordmark | A cobalt route of three nodes ending at a red square, in `app/assets/` and `docs/try/` |
| Motion | Short fade between pages; staged steps and skeleton lines while an explanation is "written" (4–8 s in Sample mode). Motion is turned off when the reader asks for reduced motion. |

- **Streamlit theme:** `.streamlit/config.toml`, with `[theme.light]`, `[theme.dark]` and sidebar sections.
- **Diagrams:** the route diagram uses `st.mermaid_chart`, which follows the app theme. The hosted example draws its own SVG.
- **Stylesheets:** `docs/try/try.css` and `docs/site.css` both have `prefers-color-scheme` variants.
