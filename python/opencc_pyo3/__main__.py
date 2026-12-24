from __future__ import print_function

import argparse
import codecs
import os
import tempfile
import sys

from pathlib import Path
from opencc_pyo3 import OpenCC, OpenccConfig, CustomDictFileSpec, detect_cjk_encoding

CONFIG_HELP = "Configuration: " + "|".join(OpenCC.supported_configs())
SLOT_HELP = "Available slots: " + "|".join(OpenCC.available_slots())


def resolve_config(config, *, quiet=False):
    if config is None:
        if not quiet:
            print("ℹ️  Config not set. Use default: s2t", file=sys.stderr)
        return "s2t"

    try:
        return OpenccConfig.parse(config).to_canonical_name()
    except ValueError:
        print(f"❌  Invalid OpenCC config: {config}", file=sys.stderr)
        print(
            f"   Supported configs: {' | '.join(OpenCC.supported_configs())}",
            file=sys.stderr,
        )
        return None


def resolve_slot(slot):
    slot_key = slot.strip().casefold()
    for available_slot in OpenCC.available_slots():
        if available_slot.casefold() == slot_key:
            return available_slot

    raise ValueError(
        f"Invalid custom dictionary slot: {slot}. "
        f"Expected one of: {' | '.join(OpenCC.available_slots())}",
    )


def parse_custom_dict_spec(spec: str) -> CustomDictFileSpec:
    """
    Parse one ``--custom-dict`` value into a ``CustomDictFileSpec``.

    ``spec`` must use ``slot:mode:path`` syntax, for example
    ``"STPhrases:append:./UserDict.txt"``.

    The path is validated as an existing file here. Splitting is limited to two
    separators so Windows paths such as ``R:\\dicts\\UserDict.txt`` remain
    supported.
    """
    parts = spec.split(":", 2)
    if len(parts) != 3:
        raise ValueError(
            "Invalid --custom-dict spec {!r}. Expected slot:mode:path".format(spec),
        )

    slot, mode, path = (part.strip() for part in parts)

    if not slot:
        raise ValueError(
            "Invalid --custom-dict spec {!r}: slot is empty".format(spec),
        )

    mode = mode.lower()
    if mode not in ("append", "override"):
        raise ValueError(
            "Invalid --custom-dict mode {!r}. Expected append or override".format(
                mode,
            ),
        )

    if not path:
        raise ValueError(
            "Invalid --custom-dict spec {!r}: path is empty".format(spec),
        )

    if not Path(path).is_file():
        raise ValueError(
            "Custom dictionary file not found: {}".format(path),
        )

    return {
        "slot": resolve_slot(slot),
        "mode": mode,
        "files": [path],
    }


def custom_dict_specs_from_args(args):
    return [parse_custom_dict_spec(s) for s in
        (getattr(args, "custom_dict", None) or [])]


def paths_refer_to_same_file(input_path: str, output_path: str) -> bool:
    """Return whether input and output refer to the same filesystem path."""
    import os

    return os.path.normcase(os.path.abspath(input_path)) == os.path.normcase(
        os.path.abspath(output_path),
    )


def validate_detofu_args(args) -> bool:
    """Validate shared DeTofu CLI argument dependencies."""
    if getattr(args, "detofu_file", None) and not getattr(args, "detofu", None):
        print("❌  --detofu-file requires --detofu", file=sys.stderr)
        return False
    return True


def make_text_converter(opencc: OpenCC, args):
    """Build normalize -> OpenCC convert -> DeTofu text pipeline."""
    from typing import Optional

    norm_extended = getattr(args, "norm_compat_extended", False)
    norm_compat = getattr(args, "norm_compat", False)
    punct = getattr(args, "punct", False)
    detofu: Optional[str] = getattr(args, "detofu", None)
    detofu_file: Optional[str] = getattr(args, "detofu_file", None)

    def convert_text(text: str) -> str:
        if norm_extended:
            text = opencc.normalize_compat_extended(text)
        elif norm_compat:
            text = opencc.normalize_compat(text)

        text = opencc.convert(text, punct)

        if detofu:
            if detofu_file:
                text = opencc.detofu_with_custom_file(text, detofu, detofu_file)
            else:
                text = opencc.detofu(text, detofu)

        return text

    return convert_text


def read_convert_input(args):
    label = args.in_enc.strip()
    auto = label.lower() == "auto"
    aliases = {
        "utf16le": "utf-16le",
        "utf16be": "utf-16be",
        "utf32le": "utf-32le",
        "utf32be": "utf-32be",
    }
    codec = "utf-8" if auto else codecs.lookup(aliases.get(label.lower(), label)).name
    data = Path(args.input).read_bytes() if args.input else sys.stdin.buffer.read()

    detect_file = auto and bool(args.input) and bool(data)
    detected_codec, name, bom_size, _ = detect_cjk_encoding(
        data if detect_file else data[:4],
    )
    if detect_file and detected_codec is None:
        raise UnicodeError(
            "Could not determine the input encoding. Specify it with --in-enc "
            "<encoding>.",
        )
    if detected_codec is not None and (detect_file or bom_size):
        codec = detected_codec

    text = data[bom_size:].decode(codec)
    if detect_file and not args.quiet:
        print(f"Detected input encoding: {name}.", file=sys.stderr)

    # Match the universal newline handling of the previous text-mode reader.
    return text.replace("\r\n", "\n").replace("\r", "\n")


def subcommand_convert(args):
    import io

    config = resolve_config(args.config, quiet=args.quiet)
    if config is None:
        return 1
    args.config = config

    # Validate inexpensive CLI inputs before constructing the native OpenCC runtime.
    if args.input and not Path(args.input).is_file():
        print(f"Error: Input file not found: {args.input}", file=sys.stderr)
        return 1

    if args.input and args.output and paths_refer_to_same_file(args.input, args.output):
        print("❌ Input and output files must be different.", file=sys.stderr)
        return 1

    # Optional DeTofu display-safe fallback
    if not validate_detofu_args(args):
        return 1

    # Parse custom dictionary specifications and construct the converter only
    # after inexpensive argument validation has completed.
    try:
        specs = custom_dict_specs_from_args(args)
    except ValueError as ex:
        print(f"❌ Invalid --custom-dict: {ex}", file=sys.stderr)
        return 1

    try:
        opencc = OpenCC.from_dict_files(config, specs) if specs else OpenCC(config)
    except (OSError, RuntimeError, ValueError) as ex:
        print(f"❌ Failed to initialize OpenCC: {ex}", file=sys.stderr)
        return 1

    # Prompt user if input is from terminal
    if args.input is None and sys.stdin.isatty():
        print("Input text to convert, <Ctrl+Z>/<Ctrl+D> to submit:", file=sys.stderr)

    try:
        input_str = read_convert_input(args)
    except LookupError as ex:
        print(f"❌ Invalid input encoding '{args.in_enc}': {ex}", file=sys.stderr)
        return 1
    except (OSError, UnicodeError) as ex:
        source = args.input or "<stdin>"
        print(f"❌ Failed to read input '{source}': {ex}", file=sys.stderr)
        return 1

    try:
        text_converter = make_text_converter(opencc, args)
        output_str = text_converter(input_str)
    except ValueError as ex:
        print("❌  Conversion failed: {}".format(ex), file=sys.stderr)
        return 1

    # Write converted text to a file, an interactive console, or redirected stdout.
    # Validate the requested output encoding explicitly. Interactive Windows
    # consoles bypass normal codec lookup, so this provides consistent
    # fail-fast behavior for invalid codec names.
    try:
        codecs.lookup(args.out_enc)
    except LookupError as ex:
        print(
            f"❌ Invalid output encoding '{args.out_enc}': {ex}",
            file=sys.stderr,
        )
        return 1

    try:
        if args.output:
            with io.open(args.output, "w", encoding=args.out_enc) as f:
                f.write(output_str)
        elif sys.stdout.isatty():
            # Interactive Windows consoles write Unicode directly through the
            # terminal stream instead of re-encoding through --out-enc.
            sys.stdout.write(output_str)
            sys.stdout.flush()
        else:
            # Redirected stdout or pipeline: honor --out-enc.
            encoded = output_str.encode(args.out_enc)
            sys.stdout.buffer.write(encoded)
            sys.stdout.buffer.flush()
    except (OSError, UnicodeError) as ex:
        target = args.output or "<stdout>"
        print(f"❌ Failed to write output '{target}': {ex}", file=sys.stderr)
        return 1

    in_from = args.input if args.input else "<stdin>"
    out_to = args.output if args.output else "stdout"
    if sys.stderr.isatty():
        if not args.output and output_str and not output_str.endswith("\n"):
            sys.stdout.write("\n")
            sys.stdout.flush()
    if not args.quiet and sys.stderr.isatty():
        status = f"Conversion completed ({args.config}"
        if args.detofu:
            status += f", detofu: {args.detofu}"
        if args.norm_compat_extended:
            status += ", norm-compat: extended"
        elif args.norm_compat:
            status += ", norm-compat"
        if specs:
            custom_status = ",".join(
                f"{spec['slot']}:{spec.get('mode', 'append')}"
                    for spec in specs
            )
            status += f", custom:{custom_status}"
        status += f"): {in_from} -> {out_to}"
        print(status, file=sys.stderr)

    return 0


def subcommand_office(args):
    """Convert an Office or EPUB document using OpenCC.

    Reuse the shared Norm -> OpenCC -> DeToFu pipeline for document
    contents and optionally for the generated output filename.

    Custom OpenCC dictionaries are applied before conversion.
    Explicit output filenames are never converted by -F.
    """
    import os
    from .office_helper import OFFICE_FORMATS, convert_office_doc

    config = resolve_config(args.config)
    if config is None:
        return 1
    args.config = config

    input_file = args.input
    output_file = args.output
    office_format = args.format.lower() if args.format else None
    keep_font = getattr(args, "keep_font", False)
    convert_filename = getattr(args, "convert_filename", False)

    # Validate input file.
    if not input_file or not Path(input_file).is_file():
        print(
            f"❌ Input file not found: {input_file}",
            file=sys.stderr,
        )
        return 1

    input_path = Path(input_file)

    # Resolve Office format from -f or the input extension.
    if office_format is None:
        office_format = input_path.suffix.lower().lstrip(".")

    if office_format not in OFFICE_FORMATS:
        print(
            f"❌ Unsupported Office format: {office_format or '(none)'}",
            file=sys.stderr,
        )
        print(
            f"   Supported formats: {', '.join(OFFICE_FORMATS)}",
            file=sys.stderr,
        )
        return 1

    # Validate DeToFu argument dependencies.
    if not validate_detofu_args(args):
        return 1

    # Validate custom dictionary specifications.
    try:
        specs = custom_dict_specs_from_args(args)
    except ValueError as ex:
        print(
            f"❌ Invalid --custom-dict: {ex}",
            file=sys.stderr,
        )
        return 1

    # Construct OpenCC with optional custom dictionaries.
    try:
        opencc = (
            OpenCC.from_dict_files(config, specs)
            if specs
            else OpenCC(config)
        )
    except (OSError, RuntimeError, ValueError) as ex:
        print(
            f"❌ Failed to initialize OpenCC: {ex}",
            file=sys.stderr,
        )
        return 1

    # Shared transformation pipeline:
    # Norm -> OpenCC conversion -> DeToFu.
    office_text_converter = make_text_converter(opencc, args)

    # Generate the default output filename.
    if not output_file:
        stem = input_path.stem

        if convert_filename:
            try:
                stem = office_text_converter(stem)
            except (OSError, RuntimeError, ValueError) as ex:
                print(
                    f"❌ Filename conversion failed: {ex}",
                    file=sys.stderr,
                )
                return 1

            # The converted stem must remain one valid filename component.
            if (
                    not stem
                    or stem in (".", "..")
                    or "/" in stem
                    or "\\" in stem
                    or "\x00" in stem
            ):
                print(
                    "❌ Filename conversion produced an invalid filename.",
                    file=sys.stderr,
                )
                return 1

        output_path = input_path.with_name(
            f"{stem}_converted.{office_format}",
        )
        output_file = str(output_path)

        print(
            f"ℹ️ Output file not specified. Using: {output_file}",
            file=sys.stderr,
        )

    # Append the format extension to an explicit extensionless output.
    elif not Path(output_file).suffix:
        output_file += f".{office_format}"
        print(
            f"ℹ️ Auto-extension applied: {output_file}",
            file=sys.stderr,
        )

    # Prevent accidental source-file overwrite.
    if paths_refer_to_same_file(input_file, output_file):
        print(
            "❌ Input and output files must be different.",
            file=sys.stderr,
        )
        return 1

    # Convert the document using the existing Office helper.
    try:
        success, message = convert_office_doc(
            input_file,
            output_file,
            office_format,
            office_text_converter,
            keep_font,
        )
    except Exception as ex:
        print(
            f"❌ Error during Office document conversion: {ex}",
            file=sys.stderr,
        )
        return 1

    if not success:
        print(
            f"❌ Conversion failed: {message}",
            file=sys.stderr,
        )
        return 1

    print(
        f"{message}\n"
        f"📁 Output saved to: {os.path.abspath(output_file)}",
        file=sys.stderr,
    )
    return 0


def subcommand_pdf(args) -> int:
    import time
    from typing import List, Optional

    t0_total: Optional[float] = None
    input_path = args.input
    input_path_str = str(input_path)

    p = Path(input_path_str)
    if not p.is_file():
        print("❌ PDF file not found.", file=sys.stderr)
        print(f"  Path : {input_path_str}", file=sys.stderr)
        return 1

    # Determine output filename
    if args.output:
        output_path = args.output
    else:
        stem = str(Path(input_path).with_suffix(""))
        suffix = "_extracted.txt" if args.extract else "_converted.txt"
        output_path = f"{stem}{suffix}"

    if paths_refer_to_same_file(input_path_str, output_path):
        print("❌ Input and output files must be different.", file=sys.stderr)
        return 1

    specs = []

    if not args.extract:
        if not validate_detofu_args(args):
            return 1
        try:
            specs = custom_dict_specs_from_args(args)
        except ValueError as ex:
            print(f"❌ Invalid --custom-dict: {ex}", file=sys.stderr)
            return 1

    try:
        from opencc_pyo3.pdfium_helper import (
            extract_pdf_pages_with_callback_pdfium,
        )
    except (ImportError, OSError, RuntimeError) as ex:
        print(f"❌ Failed to initialize PDFium: {ex}", file=sys.stderr)
        return 1

    if args.timing:
        t0_total = time.perf_counter()

    config = None if args.extract else resolve_config(args.config)
    if not args.extract and config is None:
        return 1
    if config is not None:
        args.config = config

    # ---------------------------------------------------------
    # PDFium extraction (single source of truth)
    # ---------------------------------------------------------
    pages: List[str] = []

    def _on_page(page: int, total: int, chunk: str) -> None:
        percent = page * 100 // total if total else 100
        msg = f"Loading [{page}/{total}] ({percent:3d}%) Extracted {len(chunk)} chars"
        width = 70  # safe for your 72-column Win7 console
        # Prevent wrapping
        msg = msg[:width]
        # Overwrite previous line
        print(msg.ljust(width), end="\r", flush=True)
        pages.append(chunk)

    def print_done(total: int) -> None:
        msg = f"Completed [{total}/{total}] (100%) ✓"
        width = 70
        if len(msg) < width:
            msg += " " * (width - len(msg))

        sys.stdout.write("\r" + msg + "\n")
        sys.stdout.flush()

    print(f"Extracting PDF page-by-page with PDFium: {p}")

    try:
        extract_pdf_pages_with_callback_pdfium(input_path_str, _on_page, args.header)
    except (OSError, RuntimeError, ValueError) as ex:
        print(f"❌ PDF extraction failed: {ex}", file=sys.stderr)
        return 1

    # print()  # newline after progress
    print_done(len(pages))

    text = "".join(pages)

    if args.timing and t0_total is not None:
        t1_extract = time.perf_counter()
        print(f"[timing] PDF extract: {(t1_extract - t0_total) * 1000:.1f} ms")

    # ---------------------------------------------------------
    # Reflow (optional)
    # ---------------------------------------------------------
    if args.reflow:
        from .opencc_pyo3 import reflow_cjk_paragraphs
        print("Reflowing CJK paragraphs...")
        text = reflow_cjk_paragraphs(
            text,
            add_pdf_page_header=args.header,
            compact=args.compact,
        )

    # ---------------------------------------------------------
    # OpenCC Conversion (optional)
    # ---------------------------------------------------------
    if not args.extract:
        # Construct OpenCC only when conversion is requested. Extract-only mode
        # intentionally avoids parsing custom dictionaries or creating a converter.
        config = str(config)

        try:
            opencc = OpenCC.from_dict_files(config, specs) if specs else OpenCC(config)
        except (OSError, RuntimeError, ValueError) as ex:
            print(f"❌ Failed to initialize OpenCC: {ex}", file=sys.stderr)
            return 1

        text_converter = make_text_converter(opencc, args)
        text = text_converter(text)
    else:
        if (
                args.config
                or args.punct
                or args.norm_compat
                or args.norm_compat_extended
                or args.detofu
                or args.detofu_file
                or args.custom_dict
        ):
            print(
                "ℹ️ --extract specified: ignoring OpenCC conversion options.",
                file=sys.stderr,
            )

    # ---------------------------------------------------------
    # Write Output
    # ---------------------------------------------------------
    temp_output = None
    try:
        destination = Path(output_path)
        with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n",
                prefix=f".{destination.name}.", suffix=".tmp",
                dir=str(destination.absolute().parent), delete=False,
        ) as f:
            temp_output = Path(f.name)
            f.write(text)
        os.replace(str(temp_output), str(destination))
    except OSError as ex:
        print(f"❌ Failed to write PDF output: {ex}", file=sys.stderr)
        return 1
    finally:
        if temp_output is not None:
            try:
                temp_output.unlink()
            except OSError:
                pass

    print(f"📄 Input : {p}")
    print(f"📁 Output: {output_path}")
    print("⚙️ Engine: pdfium")

    if args.extract:
        print("🧾 Mode  : extract-only (no OpenCC)")
    else:
        print(f"🧾 Config: {args.config} (punct: {'on' if args.punct else 'off'})")

    if args.reflow:
        options = []
        if args.compact:
            options.append("compact")
        if args.header:
            options.append("headers")

        suffix = f" ({', '.join(options)})" if options else ""
        print(f"📑 Reflow: on{suffix}")
    else:
        print("📑 Reflow: off")

    return 0


def main():
    parser = argparse.ArgumentParser(
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description="opencc_pyo3 – Rust/PyO3-based OpenCC CLI",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # -----------------
    # convert subcommand
    # -----------------
    parser_convert = subparsers.add_parser(
        "convert",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        help="Convert Chinese text using OpenCC",
    )
    parser_convert.add_argument(
        "-i",
        "--input",
        metavar="<file>",
        help="Read original text from <file>.",
    )
    parser_convert.add_argument(
        "-o",
        "--output",
        metavar="<file>",
        help="Write converted text to <file>.",
    )
    parser_convert.add_argument(
        "-c",
        "--config",
        metavar="<conversion>",
        help=CONFIG_HELP,
    )
    parser_convert.add_argument(
        "-p",
        "--punct",
        action="store_true",
        default=False,
        help="Enable punctuation conversion. (Default: False)",
    )
    parser_convert.add_argument(
        "-n",
        "--norm-compat",
        action="store_true",
        default=False,
        help="Normalize CJK Compatibility Ideographs before conversion. (Default: "
             "False)",
    )
    parser_convert.add_argument(
        "-E",
        "--norm-compat-extended",
        action="store_true",
        default=False,
        help=(
            "Normalize extended Unicode compatibility forms before conversion. "
            "(Default: False)"
        ),
    )
    parser_convert.add_argument(
        "--detofu",
        nargs="?",
        const="all",
        default=None,
        metavar="<level>",
        help=(
            "Apply tofu-safe fallback after conversion. "
            "Levels: all/ExtB, ExtC, ExtD, ExtE, ExtF, ExtG, ExtH, ExtI."
        ),
    )
    parser_convert.add_argument(
        "--detofu-file",
        metavar="<file>",
        help=(
            "Load additional detofu fallback mappings from a UTF-8 text file. "
            "Custom mappings override built-in mappings; requires --detofu."
        ),
    )
    parser_convert.add_argument(
        "-D",
        "--custom-dict",
        action="append",
        metavar="<slot:mode:path>",
        help=(
                "Load custom dictionary file. "
                "Format: slot:mode:path, e.g. STPhrases:append:custom.txt. "
                "Can be used multiple times. " + SLOT_HELP
        ),
    )
    encoding_examples = "Examples: utf-8, utf-8-sig, utf-16, gb18030, gbk, big5."
    parser_convert.add_argument(
        "--in-enc",
        metavar="<encoding>",
        default="auto",
        help=f"Input encoding (auto for files, UTF-8 for stdin). {encoding_examples}",
    )
    parser_convert.add_argument(
        "--out-enc",
        metavar="<encoding>",
        default="UTF-8",
        help=(
            "Encoding for output files and redirected stdout. "
            "Interactive console output uses the terminal's Unicode stream. "
            f"{encoding_examples} (Default: UTF-8)"
        ),
    )

    parser_convert.add_argument(
        "-q", "--quiet", action="store_true",
        help="Suppress detection and completion messages",
    )
    parser_convert.set_defaults(func=subcommand_convert)

    # -----------------
    # office subcommand
    # -----------------
    parser_office = subparsers.add_parser(
        "office",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        help="Convert Office document and EPUB Chinese text using OpenCC",
    )
    parser_office.add_argument(
        "-i",
        "--input",
        required=True,
        metavar="<file>",
        help="Input Office document from <file>.",
    )
    parser_office.add_argument(
        "-o",
        "--output",
        metavar="<file>",
        help="Output Office document to <file>.",
    )
    parser_office.add_argument(
        "-c",
        "--config",
        metavar="<conversion>",
        help=CONFIG_HELP,
    )
    parser_office.add_argument(
        "-p",
        "--punct",
        action="store_true",
        default=False,
        help="Enable punctuation conversion. (Default: False)",
    )
    parser_office.add_argument(
        "-F",
        "--convert-filename",
        action="store_true",
        help=(
            "Convert the input filename stem when generating the default "
            "output filename. Ignored when --output is specified."
        ),
    )
    parser_office.add_argument(
        "-n",
        "--norm-compat",
        action="store_true",
        default=False,
        help="Normalize CJK Compatibility Ideographs before conversion. (Default: "
             "False)",
    )
    parser_office.add_argument(
        "-E",
        "--norm-compat-extended",
        action="store_true",
        default=False,
        help=(
            "Normalize extended Unicode compatibility forms before conversion. "
            "(Default: False)"
        ),
    )
    parser_office.add_argument(
        "--detofu",
        nargs="?",
        const="all",
        default=None,
        metavar="<level>",
        help=(
            "Apply tofu-safe fallback after conversion. "
            "Levels: all/ExtB, ExtC, ExtD, ExtE, ExtF, ExtG, ExtH, ExtI."
        ),
    )
    parser_office.add_argument(
        "--detofu-file",
        metavar="<file>",
        help=(
            "Load additional detofu fallback mappings from a UTF-8 text file. "
            "Custom mappings override built-in mappings; requires --detofu."
        ),
    )
    parser_office.add_argument(
        "-f",
        "--format",
        metavar="<format>",
        help="Target Office format (e.g., docx, xlsx, pptx, odt, ods, odp, epub)",
    )
    parser_office.add_argument(
        "-k",
        "--keep-font",
        action="store_true",
        default=False,
        help="Preserve font-family information in Office content",
    )
    parser_office.add_argument(
        "-D",
        "--custom-dict",
        action="append",
        metavar="<slot:mode:path>",
        help=(
                "Load custom dictionary file. "
                "Format: slot:mode:path, e.g. STPhrases:append:custom.txt. "
                "Can be used multiple times. " + SLOT_HELP
        ),
    )

    parser_office.set_defaults(func=subcommand_office)

    # -------------
    # pdf subcommand
    # -------------
    parser_pdf = subparsers.add_parser(
        "pdf",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        help="Extract + convert Chinese text from a PDF using OpenCC",
    )
    parser_pdf.add_argument(
        "-i",
        "--input",
        metavar="<file>",
        required=True,
        help="Input PDF file.",
    )
    parser_pdf.add_argument(
        "-o",
        "--output",
        metavar="<file>",
        help=(
            "Output text file (UTF-8). "
            'If omitted, defaults to "<input>_converted.txt".'
        ),
    )
    parser_pdf.add_argument(
        "-c",
        "--config",
        metavar="<conversion>",
        help=CONFIG_HELP,
    )
    parser_pdf.add_argument(
        "-p",
        "--punct",
        action="store_true",
        default=False,
        help="Enable punctuation conversion. (Default: False)",
    )
    parser_pdf.add_argument(
        "-H",
        "--header",
        action="store_true",
        default=False,
        help=(
            "Preserve page-break-like gaps when reflowing CJK paragraphs "
            "(passed as add_pdf_page_header to reflow_cjk_paragraphs)."
        ),
    )
    parser_pdf.add_argument(
        "-r",
        "--reflow",
        action="store_true",
        default=False,
        help="Enable CJK-aware paragraph reflow before conversion.",
    )
    parser_pdf.add_argument(
        "-C",
        "--compact",
        action="store_true",
        default=False,
        help="Use compact paragraph mode (single newline between paragraphs).",
    )
    parser_pdf.add_argument(
        "--timing",
        action="store_true",
        default=False,
        help="Show time use for each process workflow.",
    )
    parser_pdf.add_argument(
        "-e",
        "--extract",
        action="store_true",
        default=False,
        help="Extract PDF text only (skip OpenCC conversion).",
    )
    parser_pdf.add_argument(
        "-n",
        "--norm-compat",
        action="store_true",
        default=False,
        help="Normalize CJK Compatibility Ideographs before conversion. (Default: "
             "False)",
    )
    parser_pdf.add_argument(
        "-E",
        "--norm-compat-extended",
        action="store_true",
        default=False,
        help=(
            "Normalize extended Unicode compatibility forms before conversion. "
            "(Default: False)"
        ),
    )
    parser_pdf.add_argument(
        "--detofu",
        nargs="?",
        const="all",
        default=None,
        metavar="<level>",
        help=(
            "Apply tofu-safe fallback after conversion. "
            "Levels: all/ExtB, ExtC, ExtD, ExtE, ExtF, ExtG, ExtH, ExtI."
        ),
    )
    parser_pdf.add_argument(
        "--detofu-file",
        metavar="<file>",
        help=(
            "Load additional detofu fallback mappings from a UTF-8 text file. "
            "Custom mappings override built-in mappings; requires --detofu."
        ),
    )
    parser_pdf.add_argument(
        "-D",
        "--custom-dict",
        action="append",
        metavar="<slot:mode:path>",
        help=(
                "Load custom dictionary file. "
                "Format: slot:mode:path, e.g. STPhrases:append:custom.txt. "
                "Can be used multiple times. " + SLOT_HELP
        ),
    )

    parser_pdf.set_defaults(func=subcommand_pdf)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
