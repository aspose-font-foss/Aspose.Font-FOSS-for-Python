# Changelog

All notable public changes to Aspose.Font FOSS for Python are recorded here.

## Unreleased


- FontQaReporter CFF CharString and FDSelect Integrity Audit.
- Integrated CFF and CFF2 CharString and FDSelect integrity checks into FontQaReporter


- CFF and CFF2 CharString Count and FDSelect Auditor.
- Added CFF and CFF2 CharString count and FDSelect integrity auditor










- Pure-Python Subsetting Impact and Glyph Retention Estimator.
- Add subsetting impact estimator to calculate glyph retention ratio.
- Integrate Vertical Metrics and VVAR Consistency Audit into FontQaReporter.
- Pure-Python vhea, vmtx, and VVAR Vertical Metrics Auditor.
- Implemented Pure-Python Vertical Metrics Auditor for vhea, vmtx, and VVAR tables.
- Added FontQaReporter vertical metrics and VVAR consistency audit.
- FontQaReporter name Table Compliance and PostScript Name Audit.
- CLI name-audit Name Table Compliance Diagnostics Subcommand.
- OpenType name Table Compliance and PostScript Name Auditor.
- Added CLI `name-audit` subcommand for OpenType name table compliance diagnostics.
- Added OpenType `name` table compliance auditor with PostScript name verification.
- Integrated name table compliance diagnostics into FontQaReporter reports.
- FontQaReporter TrueType Composite Glyph Integrity Audit.
- Pure-Python TrueType Composite Glyph Recursion and Bounds Auditor.
- Added TrueType composite glyph recursion detection and bounds auditing.
- Added TrueType composite glyph integrity audit to FontQaReporter.










- FontQaReporter cmap Encoding Hygiene and Subtable Parity Audit.
- Pure-Python cmap Hygiene and Subtable Consistency Analyzer.
- Pure-Python GPOS Lookup Integrity and Bounds Analyzer.
- Pure-Python GPOS Lookup Integrity & Bounds Analyzer.
- Glyph Contact Sheet Generator.
- OpenType CSS Feature Utility Generator.
- Glyph Contact Sheet SVG & HTML Exporter (core engine)
- Embedding Rights and Subsetting Permission Audit.
- CLI license-info Embedding Rights Inspection Subcommand.
- WebFontOptimizer Pre-Subset Text Coverage Verification.
- OS/2 fsType Licensing and Embedding Rights Analyzer core module (FsTypeAnalyzer).
- Integrated OS/2 `fsType` licensing and embedding rights audit into FontQaReporter reports.
- Pure-Python COLR Paint Tree and Layer Depth Analyzer.
- Added pure-Python text sample and locale coverage checker.
- Added WebFontOptimizer pre‑subset text coverage verification.
- Axis Extreme Bounds Sampler Core Logic.
- Added Variable Axis Extreme Interpolation Audit to FontQaReporter.
- Added CLI license‑info Embedding Rights Inspection Subcommand.
- CLI gsub-audit OpenType Substitution Diagnostics Subcommand.
- CLI cmap-audit Encoding Hygiene Diagnostics Subcommand.
- FontQaReporter now includes cmap hygiene and subtable parity audit.








- CLI cff-hints CFF Hinting Inspection Subcommand.
- Pure-Python CFF and CFF2 Private Dict Hinting Analyzer.
- WebFontOptimizer Automated CLS Fallback Override Integration.
- CLI fallback-css CLS Prevention Descriptor Subcommand.
- Pure-Python CSS Fallback Metrics Override Generator.
- Added CSS fallback metrics override generator for web fonts.
- Integrated WebFontOptimizer Automated CLS Fallback Override.
- Added CLI subcommand to generate CLS‑prevention CSS descriptors using fallback metrics.
- CLI hvar-audit Variable Metrics Consistency Subcommand.
- Added `hvar-audit` CLI subcommand to audit HVAR metric consistency.
- FontQaReporter STAT AxisValue Coverage and Elidable Flag Audit.
- CLI stat-edit AxisValue Management Subcommand.
- FontQaReporter now reports STAT AxisValue coverage and elidable flag warnings.
- Implemented a pure-Python STAT AxisValue Builder and Editor Engine
- Added CLI `stat-edit` Subcommand for AxisValue Management
- CLI cff-hints Subcommand for CFF/CFF2 hint inspection








- Implement Pure-Python Optical Size and Fluid Typography CSS Generator (Core Logic).
- CLI var-tokens Design Tokens and CSS Generator Subcommand.
- Added pure-Python Optical Size and Fluid Typography CSS Generator core logic.
- Pure-Python Variable Axis Design Tokens and CSS Generator.
- Added Pure-Python HVAR and gvar Phantom Point Consistency Analyzer.
- Add CLI format-bench Subcommand.
- Pure-Python Web Format Compression Comparator Engine.
- CLI format-bench subcommand for web format compression comparison.
- FontQaReporter PANOSE and Monospace Consistency Audit.
- Pure-Python Kerning Pair Extractor and Parity Analyzer (FONT-637)
- FontQaReporter Kerning Parity Audit (FONT-639)
- CLI panose-info and panose-fix Subcommands.
- Unreachable Glyph & Orphan Bloat Analyzer Core Engine (FONT-624)
- Added Web format compression comparator engine (SFNT, WOFF1, WOFF2) with size and savings reporting.
- Added CLI `panose-info` and `panose-fix` commands for PANOSE classification inspection and normalization
- FontQaReporter PANOSE audit and monospace consistency check










- Pure-Python CSS font-face Family Bundle Generator.
- Added variable axis design tokens and CSS utility generator.
- CLI `var-tokens` subcommand to generate CSS custom‑property blocks and JSON design‑token files from variable fonts.
- FontQaReporter head and maxp Bounds Accuracy Audit.
- Pure-Python head Bounding Box and maxp Profile Recalculator.
- Added FontQaReporter audit for head and maxp bounds accuracy.
- Integrate hmtx/hhea audit into FontQaReporter.
- CLI hmtx-audit Horizontal Metrics Inspection and Repair Command.
- FontQaReporter SFNT Directory Ordering & Checksum Audit.
- Added hmtx and hhea auditor engine.
- Added CLI `hmtx-audit` command for horizontal metrics inspection and repair.
- Integrated horizontal metrics (hmtx/hhea) audit into FontQaReporter, adding JSON payload and HTML report section.
- FontQaReporter fvar Named Instance Duplicate & Alignment Audit.
- Added SFNT directory ordering and checksum audit to FontQaReporter.
- Delivered CLI sfnt-repair Binary Table Integrity Subcommand (FONT-613)
- FontQaReporter OS/2 UnicodeRange & CodePageRange Audit.
- CLI os2-recalc Bitfield & Metrics Repair Subcommand.
- Added CLI os2-recalc subcommand to recalculate OS/2 bitfields and average character width
- Added head table bounding box recalculation capability
- Added FontQaReporter audit for OS/2 UnicodeRange and CodePageRange correctness
- Added FontQaReporter audit for fvar named instance duplicate detection and coordinate alignment








- Pure-Python OS/2 Unicode & Codepage Range Recalculator.
- WebFontOptimizer post v3.0 Stripping & Payload Telemetry.
- CLI post-info and post-strip Subcommands.
- Added OS/2 Unicode & Codepage Range Recalculator capability.
- Pure-Python post Table Glyph Name & Stripper Engine.
- CLI `post-info` and `post-strip` Subcommands for OpenType post table inspection and glyph name stripping.
- FontQaReporter Style-Linking & RIBBI Consistency Audit.
- OpenType `post` Table Glyph Name & Stripper Engine (core logic)
- CLI cmap-info and cmap-remap Subcommands.
- WebFontOptimizer now supports post‑table stripping to version 3.0 with telemetry reporting of size reductions.
- Pure-Python cmap Subtable Inspector & Remapper Engine.
- Added a pure-Python vertical metrics normalizer engine for fonts
- Added FontQaReporter Cross-Platform Vertical Metrics Audit
- Added FontQaReporter style‑linking and RIBBI consistency audit
- Added OpenType cmap subtable inspector and remapper engine
- Added OpenType cmap hygiene and subtable consistency analyzer
- Added CLI `cmap-info` and `cmap-remap` subcommands for OpenType cmap inspection and remapping



- OpenType name Table Editor & Rebrander.
- Pure-Python Variable Font Designspace & avar Mapping Validator.
- Delivered Variable Font Designspace & `avar` Mapping Validator


- Unicode Script & Language Support Analyzer.
- Added OpenType name table editor (NameEditor) for bulk name modifications.
- Delivered OpenType Font Diff & Structural Regression Engine (FONT-575)
- Added Glyph Outline Complexity Analyzer (FONT-593)
- Delivered Font QA Reporter before/after diff integration (FONT-577)
- Delivered Font QA Reporter Outline Complexity & Heavyweight Glyph Audit (FONT-595)
- Added Unicode script and language coverage analysis for fonts





- WebFontOptimizer Axis Clamping & Payload Budgeting Integration.
- CLI axis-clamp Subcommand.
- Pure-Python Variable Font Axis Range Clamper Engine.
- Implemented Variable Font Axis Range Clamping Engine.
- Pure-Python OpenType Font Feature Baker Core Engine.
- Implemented OpenType Feature Baker core engine for baking GSUB features into static cmap and hmtx tables.
- Added CLI `axis-clamp` subcommand for clamping variable font axes.
- WebFontOptimizer now supports axis clamping and payload budgeting for optimized web font exports.









- CLI gvar-optimize Subcommand.
- Pure-Python Variable Font gvar Delta Compactor Core Engine.
- Web Font Preload & Performance Budget Generator Engine.
- Variable Font Named Instance Batch Exporter (FONT-557)
- WebFontPerformanceAdvisor: generates HTML preload tags and evaluates performance budgets for web fonts.
- Hinting Instruction Complexity & Profile Telemetry in FontQaReporter.
- CLI waterfall-export Subcommand.
- Added CLI web-budget subcommand for performance budgeting and preload tag generation.
- WebFontOptimizer Automated gasp Modernization for Web Exports.
- Added Pure-Python gasp Table Synthesizer (Core Engine) (FONT-544)
- Added CLI gasp-fix Subcommand to synthesize or repair gasp tables
- Added Variable Font gvar Delta Compactor Core Engine
- Added CLI `gvar-optimize` subcommand for gvar table optimization
- Enhanced WebFontOptimizer to automatically modernize gasp tables for web exports
- Added Pure-Python TrueType Bytecode Disassembler core engine
- Added CLI `disasm-hints` subcommand for TrueType bytecode hinting inspection (FONT-553)
- CLI instance-export Subcommand for batch exporting named instances to static fonts with optional CSS (FONT-558)
- Added hinting instruction complexity and profile telemetry to FontQaReporter.

- TTC Deduplication & Space Efficiency Telemetry in FontQaReporter.
- CLI ttc-info and ttc-extract Subcommands.
- Added CLI ttc-info and ttc-extract commands for TrueType Collection inspection and face extraction
- Added Pure-Python TrueType Collection Builder (FONT-541)
- Added CLI ttc-build subcommand to merge fonts into a TrueType Collection (TTC)
- Added TTC deduplication telemetry to FontQaReporter
- Added Multi-Axis Variation Waterfall Specimen Generator
- Added waterfall export CLI command for multi‑axis variation specimen generation







- Pure-Python TrueType Hinting Tables (fpgm, prep, cvt) Parsers.
- Pure-Python TrueType Hinting Tables (cvt, fpgm, prep) parser added.
- Variable Color Font Animation Support.
- CLI palette-info Inspection & CSS @font-palette-values Generation.
- Support for variable color font animation export and inspection via CLI (COLR/CPAL).
- Font Integrity & Checksum Audit in FontQaReporter.
- OpenType DSIG Table Parser & Checksum Verifier.
- WebFontOptimizer CFF/CFF2 Subroutine Compression Telemetry.
- Added CFF/CFF2 subroutine compression telemetry to WebFontOptimizer manifest.







- CLI meta-info Inspection Diagnostics Command.
- Design & Supported Language Integration in FontCapabilityDiscovery.
- Added CLI `meta-info` inspection diagnostics command for OpenType `meta` table.
- Hinting & Rasterization Policy Advisor in FontQaReporter.
- Subset sbix and cbdt Color Bitmap Tables in Font Subsetter.
- OpenType CPAL Color Palette Management & CSS Export.
- CLI palette-info command for CPAL inspection and CSS @font-palette-values generation.
- Added pure-Python Font Subsetting Auditor for validating subsetted variable fonts.
- Integrated Font Subsetting Auditor into WebFontOptimizer manifest (FONT-509).
- Palette injection and dark/light theme CSS export via WebFontOptimizer (FONT-500)
- TextRenderer kern fallback integration.
- CLI cff-subr-info Inspection Diagnostics Command.
- Pure-Python OpenType kern Table Format 0 & Format 2 Parser.
- Integrated legacy kern table fallback kerning into TextRenderer
- Added WOFF2 metadata validation against licensing standards (FONT-494).
- Hinting bytecode stripping in FontCleaner & WebFontOptimizer.
- Added CLI `woff2-meta` inspection and packaging command (FONT-493).
- Added metadata injection and licensing embedding in WebFontOptimizer (FONT-492).
- Added CLI `vorg-info` inspection diagnostics command for VORG table (FONT-490).
- Added OpenType Device Metrics (hdmx & vdmx) parser (FONT-526).
- Added CLI `device-metrics` inspection diagnostics command (FONT-513).
- Added vertical text layout and glyph origin offsets in TextRenderer (FONT-489).
- Added pure-Python OpenType VORG Table Parser (FONT-488).
- Added OpenType meta table parser with design and supported language extraction (FONT-517).
- Added design and supported language extraction to FontCapabilityDiscovery.
- Added CLI `gasp-info` inspection diagnostics command (FONT-516).
- Added OpenType kern table parser supporting formats 0 and 2
- OpenType ltag Table Parser
- Added CLI `jstf-info` inspection diagnostics command for JSTF table (FONT-503)
- Added CLI `kern-info` inspection diagnostics command for kern table (FONT-496)
- Added CLI `math-info` inspection diagnostics command for MATH tables (FONT-487).
- Added math glyph variant selection and stretchable delimiter assembly in TextRenderer (FONT-486).
- Added pure-Python OpenType MATH Table Parser (FONT-485).
- Added CLI `ltag-info` inspection diagnostics command (FONT-505).
- Added multilingual font metadata localization in FontQaReporter (FONT-506).
- Added CLI `feature-matrix` command (FONT-484).
- Added Feature Matrix integration in WebFontOptimizer and QA Reports (FONT-483).
- OpenType JSTF Table Parser & Layout (FONT-499).
- TextRenderer justification alignment & Kashida points support.
- Implemented pure-Python OpenType JSTF table parser for justification support.
- Added Font Feature Discovery Matrix core engine (FONT-482).
- Added CLI `base-info` inspection diagnostics (FONT-481).
- Delivered Pure-Python OpenType gasp and LTSH Table Parsers (FONT-514).
- Added Hinting & Rasterization Policy Advisor to FontQaReporter.
- Added CBDT emoji preview extraction and CLI dump command (`cbdt-dump`) (FONT-478).
- Added pure-Python OpenType CBLC & CBDT table parser for color emoji fonts (FONT-476).
- Added support for subsetting sbix and CBDT color bitmap tables.
- Delivered CFF/CFF2 Subroutine Analyzer & Call‑Depth Inspector (FONT-520)
- Added OpenType DSIG table parser and checksum verification.
- Added font integrity and checksum audit to FontQaReporter.
- Added CLI integrity-check Inspection Diagnostics Command.
- Added Variable Font Named Instance Editor core engine (FONT-609).

## 26.11.3 - 2026-11-06

- Maintenance release: mirror synchronization.

## 26.11.2 - 2026-11-06

- Maintenance release: mirror synchronization.

## 26.11.1 - 2026-11-05

- Maintenance release: mirror synchronization.

## 26.10.8 - 2026-10-28

- Added CLI `sbix-dump` command to extract embedded color bitmap emoji PNGs and generate manifest (FONT-475).
- Added color bitmap glyph extraction to `FontPreviewBuilder` for `sbix` emoji preview (FONT-474).
- Added pure-Python OpenType GDEF table parser supporting versions 1.0, 1.2, and 1.3 (FONT-473, FONT-465).
- Added GDEF inspection diagnostics CLI command (`aspose-font gdef-info`) (FONT-472).
- Added color bitmap emoji (`sbix`) table extraction and preview support (FONT-468).
- Integrated GDEF glyph classification and ligature caret positioning in `TextRenderer` (FONT-466).
- Automated end-to-end PyPI release pipeline via GitLab CI with version synchronization.

## 26.10.7 - 2026-10-27

- Adjusted WebFontOptimizer CI performance benchmark thresholds and added best-of-2 sampling to absorb cold-start overhead.

## 26.10.6 - 2026-10-27

- Added GSUB inspection diagnostics CLI command (`aspose-font gsub-info`) (FONT-464, FONT-445).
- Added SVG glyph rasterization preview to PNG via `FontPreviewBuilder.render_svg_glyph_to_png` and CLI `svg-preview` (FONT-462).
- Added CLI `svg-dump` command to extract embedded SVG glyphs from the `SVG ` table into standalone files (FONT-458, FONT-451).
- Added pure-Python OpenType SVG table parser supporting uncompressed and gzip-compressed SVG documents (FONT-453, FONT-449).
- Added GPOS inspection diagnostics CLI command (`aspose-font gpos-info`) (FONT-448).
- Added GPOS pair adjustment and kerning integration in `TextRenderer` (FONT-447).
- Added pure-Python OpenType GPOS table parser with Lookup Type 2 Pair Adjustment (FONT-454, FONT-446).
- Added ligature and feature substitution in `TextRenderer` using GSUB lookups (FONT-444).
- Added pure-Python OpenType GSUB table parser (FONT-443).

## 26.10.5 - 2026-10-22

- Added self-contained interactive HTML specimen playground for variable fonts with live slider sweeps (FONT-406, FONT-442).
- Added `aspose-font specimen-playground` CLI command for generating standalone interactive HTML specimens (FONT-407).
- Added STAT table consistency validator to `FontQaReporter` (FONT-408).
- Added `stat-fix` CLI command to repair or synthesize STAT tables from fvar axes and named instances (FONT-399, FONT-397).
- Implemented Unicode-range chunking for variable WOFF2 web font exports (FONT-400).
- Added composite `@font-face` CSS generator for chunked variable web fonts (FONT-401).
- Added `--split-ranges` flag to `WebFontOptimizer` CLI (FONT-402).
- Added color glyph rasterization preview support to `FontPreviewBuilder` (FONT-413).
- Added color font inspection diagnostics to `var-info` CLI command for COLRv1 and CPAL tables (FONT-405, FONT-404).
- Implemented `gvar` tuple delta pruning and `HVAR` horizontal metrics variation store compaction during subsetting (FONT-394, FONT-395).
- Added `--prune-deltas` flag to `subset` CLI command (FONT-396).

## 2026.5.1 - 2026-05-21

- Published the first calendar-versioned GitHub clean mirror release.
- Added generated README visual assets for variable-font and workflow previews.
- Added release automation that creates `YEAR.MONTH.ITERATION` tags and GitHub Releases from GitLab scheduled deployments.
