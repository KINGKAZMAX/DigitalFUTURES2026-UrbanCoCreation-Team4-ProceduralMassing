# Team 4 Procedural Massing · v1 Report (SDF baseline)

**Course**: DigitalFUTURES 2026 · Urban Co-Creation
**Site**: team4 = Rhino layer `site A` — a wedge plot on the Huangpu River, Shanghai (apex pointing east, south edge against the dense old city).
**Scope**: massing / silhouette only (no facade, fenestration, or materials). Team 4 only.

## 1. Method
A **boundary-driven signed-distance field (SDF)** is used as the single base field, avoiding the distortion a bilinear four-corner grid-morph produces at the wedge's sharp tip:

1. **Boundary** — team4 is tiled by 50 plots; a boolean union of their closed edges yields one outer outline (138,945 m², perimeter 1799 m).
2. **Setback** — offset inward 8 m → buildable area (124,793 m², 89.8% retained).
3. **Distance field** — sample the SDF over the buildable region (positive inside, large deep inside, → 0 at edges), plus a principal longitudinal axis (u) and a transverse profile (centerline / half-width).
4. **Prototypes** — each type is a scalar field `min(SDF, void-function)`; its zero iso-contour is the footprint; terraced extrusion by height band yields closed solids.
5. **Height** — SDF-driven gradient: tall deep inside / at the core, low at edges and the tip.

## 2. Four switchable massing types
| Type | Form | Void logic |
|---|---|---|
| **A double-slab** | two separate slabs along the long edges + central slit, trimmed at both ends | remove central longitudinal strip |
| **B courtyard (donut)** | perimeter ring with a hollow central court | remove deep central region |
| **C eccentric court** | court pushed to one side, asymmetric depth | remove central region on one side only |
| **D L-setback** | one outer corner carved to an L, stepped terraces | remove one outer corner quadrant |

**Area-ratio parameter `ratio` (A:B)**: at 0.5/0.5 the silhouette shows a pronounced concave notch; at 0.2/0.75 the void shrinks and the mass approaches a solid rectangle.

## 3. Transition (continuous family)
The `transition` parameter (0→1) sweeps the "type front" along the apex→outer axis, linearly blending the four scalar fields per grid point — producing **one continuously evolving massing family** (double-slab near the tip, filling solid toward the outer edge) rather than four collaged buildings. A t = 0.15 / 0.5 / 0.85 triptych shows the continuous, visible change.

## 4. Results & acceptance
- Input: a single team4 boundary curve → output: 4 types + transition family = **35 solids, all closed**.
- **No self-intersection, no degeneracy, no empty geometry** (invalid = 0).
- `ratio` / `transition` / type selection are all adjustable; changing `transition` yields continuous, visible change.
- **Reusable**: a different boundary (validated with an ellipse) runs the same 4 types.

## 5. Discussion / next steps
- v1 is the **baseline**, establishing a controllable, reproducible pipeline and a type vocabulary.
- After the instructor picks a direction, further versions can tune setback / height / terracing, lock a single type across the site, or compose specific schemes via different `ratio` / `transition` settings.

*Figures: `*.png` in this folder and `docs/process/` in the repo; parameters in `params.json`; script in `team4_massing.py`.*
