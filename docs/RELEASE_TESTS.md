# 0.3.0 release gate

Do not publish `0.3.0` until every automated and live item is checked. Never use
a production font for these tests, and never edit a `.glyphs` file directly
while it is open in Glyphs.

## Automated

- [x] Complete unit-test suite, including fixed-coordinate policy and preset coverage
- [x] Invalid-input, non-finite, future-schema, and unknown-field preservation coverage
- [x] Numeric deterministic snapshots and unchanged-y geometry invariants
- [x] Injected Glyphs/AppKit adapter and context-menu tests
- [x] Core import isolation and Python bytecode compilation
- [x] Bundle/plist validation at version `0.3.0`, build `5`
- [x] Universal x86_64/arm64 wrapper validation
- [x] Static validation with `--target both`
- [x] Parameter-fixture coverage matches all supported parameters
- [x] Update plist, release notes, version, build, ZIP, and checksum agree
- [x] Static Pages build, links, screenshots, accessibility, and responsive rules
- [x] Release contract passes for tag `v0.3.0`
- [x] Glyphs MCP fixed-center tools, schemas, audit registration, and mirrors pass

## Glyphs 3.5

- [ ] Record the tested Glyphs build, Python runtime, MCP version, and macOS version
- [ ] Open only disposable fixture copies
- [ ] Reporter appears as **View → Show Icon Grid** and redraws cleanly
- [ ] Regular and Bold inherit their 84- and 135-unit H stems
- [ ] A Mid Height of `353` centers the complete construction system at `y=353`
- [ ] Odd/even phase, all nine origins, and representative glyph widths remain correct
- [ ] Grid overflow, rings, spokes, keylines, and alignment feedback remain correct
- [ ] Text, hand, zoom, Annotation, and passive Edit exclusions remain correct
- [ ] The **Icon Grid** contextual submenu appears only while the reporter is active
- [ ] **Center on Selected Paths** snapshots the finite selected-path union midpoint
- [ ] **Center on Layer Content** includes paths and components and ignores selection and roles
- [ ] **Center in Advance Width** snapshots the current midpoint and works on empty layers
- [ ] **Reset Horizontal Center** restores configured-origin placement
- [ ] Set, Reset, Undo, and Redo each refresh without changing artwork or path attributes
- [ ] Artwork, component, role, and advance-width changes never update a stored x
- [ ] Valid policy feedback is compact blue text without a background
- [ ] Invalid policy data shows the amber configured-position fallback
- [ ] A disposable save/reopen preserves `com.litsquare.icongrid.centerX.x`
- [ ] MCP dry runs are pure; Set/Reset verify readback, audit, redraw, and `fontSaved: false`
- [ ] MCP fingerprints ignore artwork changes and Set accepts only a finite explicit x
- [ ] Inspect the Macro Panel after the complete interaction matrix

## Glyphs 4

- [ ] Record the tested Glyphs build, Python runtime, MCP version, and macOS version
- [ ] Open only disposable fixture copies
- [ ] Reporter appears as **View → Show Icon Grid** and redraws cleanly
- [ ] Regular and Bold inherit their 84- and 135-unit H stems
- [ ] A Mid Height of `353` centers the complete construction system at `y=353`
- [ ] Odd/even phase, all nine origins, and representative glyph widths remain correct
- [ ] Grid overflow, rings, spokes, keylines, and alignment feedback remain correct
- [ ] Text, hand, zoom, Annotation, and passive Edit exclusions remain correct
- [ ] The **Icon Grid** contextual submenu appears only while the reporter is active
- [ ] **Center on Selected Paths** snapshots the finite selected-path union midpoint
- [ ] **Center on Layer Content** includes paths and components and ignores selection and roles
- [ ] **Center in Advance Width** snapshots the current midpoint and works on empty layers
- [ ] **Reset Horizontal Center** restores configured-origin placement
- [ ] Set, Reset, Undo, and Redo each refresh without changing artwork or path attributes
- [ ] Artwork, component, role, and advance-width changes never update a stored x
- [ ] Valid policy feedback is compact blue text without a background
- [ ] Invalid policy data shows the amber configured-position fallback
- [ ] A disposable save/reopen preserves `com.litsquare.icongrid.centerX.x`
- [ ] MCP dry runs are pure; Set/Reset verify readback, audit, redraw, and `fontSaved: false`
- [ ] MCP fingerprints ignore artwork changes and Set accepts only a finite explicit x
- [ ] Inspect the Macro Panel after the complete interaction matrix

## Evidence

Record the exact environment, fixture results, screenshots, artifact hashes,
and final release decision in `docs/releases/0.3.0-test-report.md`. Historical
release reports remain unchanged.
