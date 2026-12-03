# QFA–LTL desktop instrument

The QFA–LTL console is a digital optical comparator. The page is organized around the relationship between a measured metric and its adaptive anchor. The experiment settings are on the same plane as the dial. The source circuit is plotted on a full-width indigo field below, and returned evidence reads as a compact research record.

## What the references contributed

| Reference | Visual reading | Principle used in QFA–LTL |
| --- | --- | --- |
| Lando Norris | The asymmetric helmet cutaways and repeated fluorescent green unify the whole composition. Oversized silhouette and sparse edge controls make the hero legible in an instant. | Give one scientific object the entire visual lead. Use the same pin-point accent on the scale, brand mark, and run action. |
| Lusion | A quiet, typographic perimeter frames an expressive 3D composition. Dark and light materials make the render read at a distance, with scale and cropping doing more than decoration. | Divide the page into a pale comparator plane and a full-width dark plotting field. Let the functional diagram supply the detail. |
| Linear | Subtle differences in tone, rules, and selection borders create reliable hierarchy in a dense workspace. The type avoids competing with the work. | Place the experiment controls on clear rows and encode selection with position, text, and contrast. Preserve focus and context while changing fields. |
| IBM Quantum Composer | Qubit rails, gate glyphs, and tool framing expose the circuit as a real technical object. Distinct views answer distinct scientific questions. | Render source gate layers with explicit control dots, measurement destinations, and a layer inspector. Keep measurements separate from the source circuit. |

## Directions explored

- **Optical comparator.** An engraved radial scale becomes a two-marker instrument after a response. It offers a distinctive silhouette, clear thresholds, and a natural home for a real circuit plot. Selected.
- **Oscilloscope wall.** An edge-to-edge dark bench with a timeline of live channels. Its visual language suggests time-series measurements, while the current API returns aggregate counts in one response.
- **Quantum specimen atlas.** A rotated circuit lattice and index of circuit families. It would support exploration, but enlarges the role of circuit browsing and underplays the comparison that determines the verdict.

The generated desktop concept established the asymmetry, engraved dial, typography, and dark source trace before implementation. The live app uses SVG linework and source data. The concept’s fictional masthead details and implied optical hardware were omitted.

## Visual identity

- Quartz paper `#f1ede3`, midnight ink `#171e38`, and vermilion `#a9311e`. A circle denotes the measured value and a diamond denotes the adaptive anchor. The rail selection inherits a lighter signal color on indigo.
- Instrument Serif gives the title and dial their editorial character. Instrument Sans carries labels and controls. IBM Plex Mono carries formulas, coordinates, precision numbers, and circuit notation. All three fonts are served locally under SIL Open Font licenses.
- The top is deliberately asymmetric. The open dial owns the majority of the area. A single vertical rule aligns it with the experiment settings and the solid run action. The source circuit takes the full canvas width.

## Scientific interaction

- Phase estimation opens in parity mode, with both target states visible. In this project, parity is the share of shots across the chosen target states. The single-state probability and signed expectation modes remain available.
- The comparator shows scale markings at rest. Real measurements and an anchor appear only after the verifier responds. A bracket traces the gap between them. The probe reads an axis coordinate on hover and can also be moved with the keyboard.
- The selected circuit is a source diagram, not the transpiled or measured circuit. Layer snapshots are produced from the same four Qiskit fixtures used by the verifier. Measurements identify the classical destination. The randomized ansatz exposes its topology without claiming fixed angles.
- The noise control shows the requested injection for the next experiment. Existing results stay in place and are marked as previous when settings change. Pending messages reflect an outstanding HTTP request.
- On a result, marker movement settles onto the measured coordinates and the span draws between them. Circuit switches seat a new diagram, preserving the role of the trace. The noise thumb and value follow the input. Reduced motion keeps all geometry readable without a spatial reveal.
- Shot counts, targets, exact specification, backend, and the copyable response remain available in Run evidence.

## Implementation and review

The circuit and comparator use SVG with explicit geometry. D3’s arc and scale primitives were evaluated. This surface uses a linear value-to-angle mapping and a small set of fixed trace primitives, so native SVG keeps the rules inspectable. GSAP was evaluated for sequencing the marker reveal. CSS animations express the bounded reveal and reduced-motion behavior directly. Three.js and WebGL were considered for the visual object, but the circuit and angle-to-value mapping are planar. The motion direction draws on Codrops’ use of material-specific transitions.

The desktop critique focused on the dial's silhouette and typographic clearance, discoverability of circuit inspection, the visibility of both parity targets, and proximity of stale-run provenance to the verdict. The polish pass refined the scale span, control states, and gate connector layering.

- [D3 shape documentation](https://d3js.org/d3-shape)
- [GSAP documentation](https://gsap.com/docs/v3/)
- [Three.js documentation](https://threejs.org/docs/)
- [WebGL API documentation](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API)
- [Codrops](https://tympanus.net/codrops/)
