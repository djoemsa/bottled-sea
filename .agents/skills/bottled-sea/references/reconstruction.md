# Using the reconstruction package

Use the design or app snapshot for this guide. When a separate runtime archive exists, compare its playback with the snapshot before matching individual effects. Flag differences in page version or state. Library detection alone cannot recover a GSAP timeline.

Start with REBUILD.md and reports/manifest.json. The width and state identify each view. For example, site/w390/s1.html corresponds to w390-s1 in the design and motion records. Preview from the root using the bundled helper. Open only the printed preview URL.

## Landing pages

Map section order and geometry from design/components.json. Use design/tokens.json for recurring computed values. Component families and cross-width matches are inferred. Match data-bs-design to the saved DOM, data-bs-motion-id to motion/timelines.json, and data-sm-control to documented journeys. Compare each section with its screenshot. CSS hover and focus references use forced pseudo-classes. Native browser controls can differ under a real pointer.

Use motion/ANIMATIONS.md and SCROLL.md to identify triggers, offsets and media frames. Distinguish extracted timings from sampled transforms. Frame timestamps are observations. Never invent hidden scene geometry, shader internals or exact easing curves. Treat reference-only effects as coverage gaps. Inspect the playback and key frames independently before promising fidelity. For inspiration, apply the observed principles to original content.

## Applications

Follow behavior/JOURNEYS.md from the initial state and read behavior/STATES.md for results. Scenario paths use view-local control IDs. Background requests may coincide with an action. Counts cannot prove causation. Avoid including secrets or account data in reports. Keep the entire archive private because screenshots and rendered views can contain personal information.

## Final checks

Check each viewport, close and reopen overlays and compare representative animation phases. Use the bundled CLI with verify against the relocated archive directory. This replays navigation and checks assets. Original screenshot baselines exist only during capture. Report any unsupported states, corrections and reference-only motion separately.
