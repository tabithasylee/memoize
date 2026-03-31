# Phase 5: HUD Window — Design Spec
**Date:** 2026-03-17
**Status:** Approved for implementation

---

## Shape & Size

Square floating widget. **210×80px** at rest, **210×164px** on hover (expanded). No border, no chrome — just content against dark background `#0f1315`.

---

## States

### 1. Idle (`210×80`)
- ASCII texture fills the frame: `#0d2830` (dim teal), 7.5px JetBrains Mono
- Bottom-right of texture contains `█_░░` — a hidden cursor, barely visible
- Status bar pinned to bottom: `~/term.` (dim teal) · `JUST RELAXING...` (very dim, `#1A4050`)
- After level-up settle: punchline returns in warm green `#2A3A18` — intentional thermal echo

### 2. Tip — Collapsed (`210×80`)
- **Top-right badge**: `[~]` amber `#BC9400` or `[!]` red `#EB4739`, 11px JetBrains Mono — sole type signal
- **Line 1**: Raw command user typed, 9px, dim (`#5A5228` abbrev / `#5A3028` mistake)
- **Line 2**: Better command, **15px bold**, green `#83BB68` — the hero element
- **Bottom fade**: gradient to bg, status bar beneath
- **Status bar**: `~/term.` dim · punchline in accent color

**Punchlines:**
- Abbreviation: `YOU CAN DO BETTER.` — amber `#BC9400`
- Mistake: `SURE THIS IS RIGHT?` — red `#EB4739`

### 3. Tip — Hover Expanded (`210×164`)
- Same layout, card expands downward
- Sections separated by `1px solid #1E2E30`
- Section labels: `instead of` (dim) / `do` (accent color), 7.5px uppercase mono
- Full commands untruncated, wrap allowed
- Explanation line: 10px Space Grotesk, `#3E6040` — the *why*
- Status bar remains at absolute bottom

**Long commands:** Collapsed state clips with `text-overflow: ellipsis`, `white-space: nowrap`. Hover reveals full content with wrapping.

### 4. Level-Up Peak (`210×80`, transient ~400ms)
- ASCII texture brightens to amber `#6B5500`, weight 700 — texture "surges"
- `▲` symbols saturate the ASCII field — directional upward energy
- Huge level number: **52px Syne 800**, amber `#BC9400`, bleeds out of frame vertically
- `LEVEL` label: 9px JetBrains Mono beside the number, baseline-aligned
- Punchline: `SKILL GAINED.` amber

### 5. Level-Up Settle (`210×80`, ~1400ms after peak)
- ASCII dims back: `#1A2010` (warm green, slightly warmer than normal idle)
- Residual amber wash: `rgba(188,148,0,0.02)`
- `LVL 4` in top-left: 18px Syne 800, `#6B5000` — the echo
- Punchline returns: `JUST RELAXING...` in warm green `#2A3A18`
- Fades fully to normal idle over ~600ms

---

## Animation Timeline (Level-Up)

| Time | Event |
|------|-------|
| 0ms | User clicks tip card. Card fades out. |
| 200ms | ASCII field begins warming from teal → amber |
| 400ms | **Peak frame**: Big number drops in (ease-out-expo), "SKILL GAINED." |
| 400–1400ms | Hold peak |
| 1400ms | Number fades up, ASCII dims back to warm green |
| 2000ms | Settle state — "LVL 4" ghosts, "JUST RELAXING..." returns |
| 2800ms | Full idle — thermal echo fades to normal |

All transitions: `transform` + `opacity` only. `ease-out-expo` for entrances. Respect `prefers-reduced-motion` — skip to settle state directly.

---

## Typography

| Role | Font | Size | Weight | Color |
|------|------|------|--------|-------|
| Level number | Syne | 52px | 800 | `#BC9400` |
| DO: command | JetBrains Mono | 15px | 700 | `#83BB68` |
| LVL echo | Syne | 18px | 800 | `#6B5000` |
| Raw command | JetBrains Mono | 9px | 400 | `#5A5228` / `#5A3028` |
| Section labels | JetBrains Mono | 7.5px | 400 | dim |
| Punchlines | Space Grotesk | 9px | 700 | accent |
| Explanation | Space Grotesk | 10px | 400 | `#3E6040` |
| ASCII texture | JetBrains Mono | 7.5px | 400/700 | state-dependent |
| Dir path | JetBrains Mono | 9px | 400 | `#1A4050` |

---

## Color Tokens

| Token | Value | Role |
|-------|-------|------|
| `bg` | `#0f1315` | Widget background |
| `bg-idle` | `#090e10` | Idle (slightly darker) |
| `amber` | `#BC9400` | Abbreviation accent |
| `red` | `#EB4739` | Mistake accent |
| `green-do` | `#83BB68` | DO: command text |
| `ascii-idle` | `#0d2830` | Idle ASCII |
| `ascii-peak` | `#6B5500` | Level-up ASCII |
| `ascii-settle` | `#1A2010` | Settle ASCII |
| `dim-path` | `#1A4050` | ~/term. label |

---

## WebSocket Integration

Tip cards are driven by the Phase 4 WebSocket payload:
```json
{
  "type": "scored_commands",
  "context_tags": ["git"],
  "items": [{ "command": "grep error file.txt", "reason": "idle 38d", "score": 0.71 }]
}
```

**Trigger**: `chpwd` event or `command` event → scorer runs → if top result score > threshold, show tip.
**Mark learned**: Click tip → send `{ "type": "mark_learned", "command": "..." }` → backend re-pushes → tip disappears.
**Level-up trigger**: Client-side — track learned count per session, fire animation at milestones (3, 7, 15...).

---

## Delight Details

- **Hidden cursor**: `█_` embedded bottom-right of idle ASCII texture. Not announced.
- **ASCII surge**: `▲` symbols fill peak frame texture — directional energy matching the level number.
- **Thermal echo**: Settle punchline returns in warm green (not original teal) — the widget "remembers" what just happened.
- **Punchline variation**: Rotate between variants on repeated tips to avoid staleness. Examples:
  - `YOU CAN DO BETTER.` / `THERE'S A FASTER WAY.` / `COME ON.`
  - `SURE THIS IS RIGHT?` / `REALLY?` / `INTERESTING CHOICE.`
