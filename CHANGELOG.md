# Changelog

All notable changes to this project will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) and uses
the [Keep a Changelog](https://keepachangelog.com/en/1.0.0/) format.

---

## [0.12.5] - Unreleased

### Changed

- Stream unchanged Office and EPUB entries and validate sibling temporary archives before atomic replacement.
- Preserve the original processing error during ZIP cleanup and reject EPUB output paths that alias source files or lie inside the source tree.
- With `--keep-font`, use document-specific markers and reject missing, duplicated or reordered markers.

- Updated opencc-fmmseg to v0.13.4 (b97890b)

---
## [0.12.4] - 2026-12-18

### Changed

- Updated opencc-fmmseg to v0.13.4 (860e32b)

---

## [0.12.3] - 2026-12-09

### Added

- CLI: added CJK text encoding auto-detect for subcommand convert input file.

### Changed 

- Updated dictionary data.
- Update `opencc-fmmseg` to v0.13.3

---

## [0.12.2] - 2026-11-30

### Changed

- Updated native `opencc-fmmseg` to v0.13.2

---

## [0.12.1] - 2026-11-06

### Added

- Added `office -F` / `--convert-filename` for Office and EPUB conversion. It applies the document's text
  conversion settings to the filename stem when generating the default output path.
- Enabled `pip install` from the GitHub repository or source archive. The PEP 517 backend stages the
  target PDFium library before building a wheel with maturin.

### Changed

- Updated `opencc-fmmseg` to 0.13.1 and refreshed the reflow dependencies.
- Updated the Rust reflow engine to support optional custom heading detection internally. The Python
  helper continues to use the built-in heading rules.
- Updated wheel CI to use Python 3.12 for additional targets and pass the PDFium target explicitly.
- Expanded the source installation and wheel build guides and clarified the public Python API documentation.

### Performance

- Restored font placeholders in a single pass during Office and EPUB conversion with `--keep-font`,
  avoiding repeated scans of XML and XHTML in font-heavy documents.

### Tests

- Added PDF regression tests for Windows architecture detection, PDFium cleanup and decoding,
  unreadable page handles, and transactional CLI output.
- Added a Rust test for custom heading detection in CJK reflow.

---

## [0.12.0] - 2026-10-10

### Added

- Added four Seal conversion configurations: `s2seal`, `t2seal`, `seal2s`, and `seal2t`.
- Documented all Seal configurations in the Python type stub.
- Added regression tests for PDFium resource cleanup, Windows architecture detection, Unicode decoding, and
  transactional PDF output.
- Expanded Seal regression tests to cover all four conversion directions and custom dictionary mappings through all four
  Seal dictionary slots.

### Changed

- Updated native `opencc-fmmseg` to v0.13.0.
- Refined CJK PDF reflow helpers to address Clippy warnings without changing existing reflow behavior.

### Fixed

- Ensured PDFium library, document, page, and text-page resources are properly released on extraction failures and
  callback exceptions.
- Fixed PDFium library selection for native Windows ARM64 Python while preserving x86 and x64 support.
- Made PDF CLI output transactional using unique temporary sibling files and atomic replacement. Filesystem errors now
  return exit code `1` without overwriting existing output or leaving temporary files behind.
- Corrected PDFium decoder documentation to clarify that trailing NUL terminators are removed while embedded NUL
  characters are preserved.

---

## [0.11.0] - 2026-09-23

### Added

- Added `OpenCC.normalize_compat_extended()` for extended Unicode compatibility normalization, including the existing
  CJK Compatibility Ideograph normalization.
- CLI: Added `-E` / `--norm-compat-extended` to `convert`, `office` and `pdf` for extended Unicode compatibility
  normalization
  before conversion.

### Changed

- CLI: Optimized argument validation handling.
- Optimized `office_helper`.
- Updated `opencc-fmmseg` to v0.12.1

---

## [0.10.3] - 2026-08-01

### Added

- Added `OpenCC.available_slots()`, returning the 21 active canonical custom dictionary slot names from
  `DictSlot::ALL`, including `JPSCharactersRev`.
- Added CLI custom dictionary slot validation, case-insensitive canonicalization, `-D` shorthand, generated slot help,
  and regression tests for slot parsing and enumeration.

### Changed

- Updated `opencc-fmmseg` to v0.11.5.
- Replaced the duplicated Python-binding slot normalization table with
  `DictSlot::from_name_ignore_ascii_case()` as the single source of truth.
- Tightened Python 3.8-compatible custom dictionary `TypedDict` definitions so `slot` and `pairs`/`files` are required
  while `mode` remains optional.
- Aligned public Python return annotations and native type stubs.
- PDF conversion now fails with an error for invalid custom dictionaries, matching the `convert` and `office`
  commands instead of silently using embedded dictionaries.

### Removed

- Removed retired `JPShinjitai*` and `JPVariants` names from the active public slot list. Custom dictionary callers
  should use `JPSCharacters`, `JPSCharactersRev`, or `JPSPhrases`. This may require changes for callers using the
  retired names.
- Removed the unsupported PyPy package classifier.

---

## [0.10.2] - 2026-07-13

### Added

- Added phrase-aware Traditional ↔ Hong Kong conversion configs `t2hkp` and `hk2tp` across the Rust-backed Python API,
  `OpenccConfig` enum, CLI config validation/help, type stubs, docstrings, and README usage examples.

- Documented CLI support for `--norm-compat`, DeTofu fallback options, and validated `--custom-dict` token strings in
  the README CLI section.

### Fixed

- Fixed direct Python calls to CLI subcommand handlers so missing optional argparse attributes such as `custom_dict` are
  treated the same as omitted command-line options while still validating provided `--custom-dict` tokens.

### Changed

- Refactored CJK PDF reflow newline finalization so dialog-start and dialog-closer lines are handled before generic
  strong-sentence flushing, preserving complete single-line dialogs and allowing dialog closers to reach the dedicated
  finalizer path.
- PDF text reflow: Allow commas in title headings when they appear within the first 20 characters.
- Update `opencc-fmmseg` native to v0.11.4

---

## [0.10.1] - 2026-06-27

### Added

- Added the optional `preserve_ids` parameter to `OpenCC` for preserving characters inside Unicode IDS structures during
  conversion.
- CLI: Added custom dictionary usage feature `--custom-dict` for `opencc-pyo3 convert`, `opencc-pyo3 office` and
  `opencc-pyo3 pdf`.

### Changed

- CLI: Optimized subcommand `office`
- Update `opencc-fmmseg` core to v0.11.1

---

## [0.10.0] - 2026-06-17

### Changed

- Standardized DeTofu custom API positional order to `text, level, custom source`:
  `detofu(text, level="all")`, `detofu_with_custom_file(text, level="all", path)`, and
  `detofu_with_custom_pairs(text, level="all", pairs)`.
- Updated the CLI DeTofu path to accept `all` directly, require `--detofu` when `--detofu-file` is used, and call custom
  file fallback with the canonical argument order.
- Update `opencc-fmmseg` to v0.11.0

---

## [0.9.0] - 2026-05-25

### Added

- Added `OpenCC.from_dicts()` for creating OpenCC instances with in-memory custom dictionaries.
- Added `OpenCC.from_dict_files()` for loading external custom dictionary files during OpenCC construction.
- Added Python `CustomDictSpec` and `CustomDictFileSpec` typed dictionary helpers for IDE typing and auto-completion.
- Added support for OpenCC custom dictionary merge modes:
    - `append`
    - `override`
- Added support for canonical OpenCC dictionary slots such as:
    - `STPhrases`
    - `TWPhrases`
    - `HKVariantsRevPhrases`
    - `JPVariants`
- Added strict `DictSlot::try_from(&str)` parsing support in the Rust backend.
- Added unit tests for:
    - in-memory custom dictionary injection
    - file-based custom dictionary injection
    - custom ST phrase conversion (`帕兰蒂尔` → `柏蘭蒂爾`)

### Changed

- Refactored backend configuration parsing to use centralized helper logic.
- Native PyO3 methods now expose Python default signatures directly via `#[pyo3(signature = ...)]`.
- Improved Python typing hints and documentation for custom dictionary APIs.
- Improved compatibility between Python frontend wrappers and native PyO3-returned OpenCC instances.
- Simplified PDF support architecture by standardizing on Python-side PDFium loading/runtime integration.
- Reduced dependency graph size and MSRV pressure by removing deprecated fallback PDF extraction dependencies.

### Removed

- Removed deprecated Rust `pdf-extract` fallback PDF extraction support.
- Removed deprecated `lopdf`-based PDF extraction path.
- Removed legacy fallback PDF extraction APIs and helper modules.
- Removed transitive dependency chain related to:
    - `pdf-extract`
    - `lopdf`
    - `flate2`
    - `rangemap`
    - `indexmap`
    - `time`
- Removed deprecated fallback PDF extraction test/helper scripts.

---

## [0.8.12] - 2026-04-29

### Fixed

- Fix Python 3.8 compatibility issue in `pdfium_loader` (`TypeError: 'type' object is not subscriptable`)
    - Replace `list[Path]` / `set[str]` with `typing.List` / `typing.Set`
- Fix runtime error when importing `opencc_pyo3.pdfium_helper` on older Python versions
- Improve `_MEIPASS` handling for frozen environments (PyInstaller / Nuitka)
    - Avoid incorrect string conversion (`str(None)`)
    - Add safe type check with `isinstance(meipass, str)`

### Improved

- Harden runtime asset path detection logic for bundled PDFium
- Ensure consistent behavior across:
    - Standard Python environments
    - Virtual environments
    - PyInstaller builds (onefile / onedir)
    - Nuitka builds

---

## [0.8.11] - 2026-04-26

### Changed

- Update `opencc-fmmseg` to v0.9.2 with conversion dictionary data update.

### Fixed

- Refactored `office_helper.convert_office_doc()` to accept a null output path and auto-generate a sibling
  `*_converted.<ext>` file for direct Python callers, matching the CLI `office` subcommand behavior.
- Made `pdfium_loader` more tolerant in frozen apps by preserving the current `_MEIPASS/opencc_pyo3` lookup first, then
  falling back to module-relative and flatter extracted layouts for PyInstaller/Nuitka packaging.

---

## [0.8.10] - 2026-04-10

### Added

- Add `has_unclosed_dialog_quote()` in `reflow_helper`
- Added `py.typed` in module

### Changed

- Optimized `reflow_helper`
- Optimized Python Type Checking
- Update Rust backend to use `OpenccConfig` Enum
- Optimized CLI subcommand `office` and `pdf` for handling commandline `config`

### Fixed

- Fixed XLSX conversion to also process worksheet inline strings (`t="inlineStr"`), preventing missed text conversion in
  hybrid workbooks that contain both shared strings and inline strings.

---

## [0.8.9] - 2026-03-03

### Added

- Added `Windows ARM64` wheel.
- Added `add_page_header` option for PDF text extraction.

### Changed

- Improved CLI `office` subcommand conversion performance.
- Improved native library loading on Windows.
- Updated ZIP path guard to prevent zip-slip in Office and EPUB conversion.

### Build

- Added Linux wheels built with `manylinux2014` for improved compatibility.

### Fixed

- Fixed PDF conversion progress display in older Windows consoles.

---

## [0.8.8] - 2026-02-12

### Added

- Added additional platform wheel artifacts in CI workflow:
    - Linux ARM64 (native runner)
    - Windows Win7 x86 / x64 (nightly build-std)
- Added `extract_pdf_text_pages_pdfium()` helper returning `List[str]` (one entry per page).

### Changed

- PDFium is now the single source of truth for all PDF-related features.
- Improved Pdfium native synchronization logic for wheel packaging.

### Fixed

- Fixed `pdfium_loader` path resolution to avoid `Path.resolve()` WinError 1 on:
    - Windows 7
    - Python 3.8 (especially 32-bit)
    - RAM disks / subst drives
    - PyInstaller and Nuitka environments
- Improved loader robustness for frozen application builds.

---

## [0.8.7] - 2026-01-26

### Changed

- **Lazy-load PDFium native backend**: PDFium is now imported and loaded only when the `pdf` subcommand is executed (and
  when `--engine auto|pdfium` is selected). This avoids eager native loading during normal library import and keeps
  `convert` / `office` workflows unaffected.

---

## [0.8.6] - 2026-01-26

### Fixed

- **macOS native loading path**: corrected the platform folder name from `osx-*` to `macos-*`, ensuring the PDFium
  native library is loaded from the correct directory on macOS systems.
- **Linux wheel packaging**: fixed an issue where `libpdfium.so` was not included in Linux wheels due to an imprecise
  packaging include pattern. The wheel build now explicitly includes all PDFium native files on Linux.

---

## [0.8.5] - 2026-01-25

> Note: `Version 0.8.5` has been **yanked** due to PDFium native loading issues. Please use `0.8.6` or later.

### Added

- Added separate prebuilt wheels for **macOS x86_64 (Intel)** and **macOS arm64 (Apple Silicon)** to improve
  installation compatibility on macOS platforms.

### Changed

- Updated `opencc-fmmseg` dependency to **v0.8.5**.

### Packaging

- Refined macOS wheel packaging to provide architecture-specific builds instead of a single arm64-only wheel.
- Continued bundling of platform-specific PDFium native libraries in all wheel distributions.

---

## [0.8.4] - 2026-01-12

### Added

- PDF support in the `opencc-pyo3` CLI (`pdf` subcommand), enabling direct PDF text extraction and conversion.

### Changed

- Updated `opencc-fmmseg` to v0.8.4.

### Packaging

- Bundled platform-specific PDFium native libraries into the generated wheel files.

---

## [0.8.3] - 2025-10-22

- Update `opencc-fmmseg` to v0.8.3

---

## [0.8.2] - 2025-10-05

- Update opencc-fmmseg to v0.8.2

---

## [0.8.1] - 2025-08-31

### Changed

- Update opencc-fmmseg to v0.8.1

### Planed

- Add artifacts for Windows 7 x86_64/x86_32

---

## [0.8.0] - 2025-08-19

### Changed

- Update opencc-fmmseg to v0.8.0

---

## [0.7.0] - 2025-07-14

### Added

- Add Office and Epub documents support in Chinese text conversion to CLI.

### Changed

- Code optimized.
- Dictionary optimization from Rust opencc-fmmseg repository.
- Optimized Chinese text code detection.
- Update opencc-fmmseg to v0.7.0
- Changed opencc-pyo3 CLI text conversion to subcommand convert.

---

## [0.6.2] - 2025-06-19

### Added

- Add set_config (), get_config () and supported_configs ().
- Add opencc_py03 executable script.

### Changed

- Code optimized.
- Fixed type runtimes warnings in Python 3.8.
- Improved CLI argument parsing, help message formatting, and file encoding handling.

---

## [0.6.1] - 2025-06-12

### Added

- Initial release of `opencc-pyo3` on PyPI.
- Python bindings for Rust-powered OpenCC conversion using PyO3.
- Support for standard OpenCC conversion configs:
    - `s2t`, `s2tw`, `s2twp`, `s2hk`, `t2s`, `tw2s`, `tw2sp`, `hk2s`, `jp2t`, `t2jp`
- CLI tool: `python -m opencc_pyo3` with options for text conversion.
- Binary wheels for Linux, macOS, and Windows via `maturin`.
- UTF-8 encoding handling with fallback for BOM detection.

---

<!-- Version comparison links -->

[0.12.1]: https://github.com/laisuk/opencc_pyo3/compare/v0.12.0...HEAD
[0.12.0]: https://github.com/laisuk/opencc_pyo3/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/laisuk/opencc_pyo3/compare/v0.10.3...v0.11.0
[0.10.3]: https://github.com/laisuk/opencc_pyo3/compare/v0.10.2...v0.10.3
[0.10.2]: https://github.com/laisuk/opencc_pyo3/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/laisuk/opencc_pyo3/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/laisuk/opencc_pyo3/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.12...v0.9.0
[0.8.12]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.11...v0.8.12
[0.8.11]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.10...v0.8.11
[0.8.10]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.9...v0.8.10
[0.8.9]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.8...v0.8.9
[0.8.8]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.7...v0.8.8
[0.8.7]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.6...v0.8.7
[0.8.6]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.5...v0.8.6
[0.8.5]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.4...v0.8.5
[0.8.4]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.3...v0.8.4
[0.8.3]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.2...v0.8.3
[0.8.2]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.1...v0.8.2
[0.8.1]: https://github.com/laisuk/opencc_pyo3/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/laisuk/opencc_pyo3/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/laisuk/opencc_pyo3/compare/v0.6.2...v0.7.0
[0.6.2]: https://github.com/laisuk/opencc_pyo3/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/laisuk/opencc_pyo3/releases/tag/v0.6.1
