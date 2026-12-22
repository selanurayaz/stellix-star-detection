"""Analyse a real FITS image and write the Phase 2 outputs.

Usage (from the project root, with the virtual environment active)::

    python scripts/analyze_fits.py
    python scripts/analyze_fits.py --input data/raw/jbqj01020_drc.fits --output results/phase_02

The script first checks file integrity. If the file is damaged it writes only
``integrity_report.json`` and exits with code 2, because statistics computed
from damaged data would not be scientifically meaningful (use ``--force`` to
override; the outputs are then marked as unverified).
"""

import argparse
import json
import sys
from pathlib import Path

from stellix.image_io import (
    FitsReadError,
    check_integrity,
    compute_display_limits,
    compute_histogram,
    compute_image_statistics,
    normalize_for_display,
    read_fits_image,
    save_histogram,
    save_preview,
)

DEFAULT_INPUT = Path("data/raw/jbqj01020_drc.fits")
DEFAULT_OUTPUT = Path("results/phase_02")


def write_json(path: Path, payload: dict) -> None:
    """Write a dictionary as indented UTF-8 JSON."""
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """Run the analysis and return a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true", help="analyse even if integrity fails")
    args = parser.parse_args(argv)

    args.output.mkdir(parents=True, exist_ok=True)
    try:
        report = check_integrity(args.input)
    except FitsReadError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    write_json(args.output / "integrity_report.json", report.to_dict())
    print(f"Integrity: {'OK' if report.ok else 'FAILED'}")
    for problem in report.problems:
        print(f"  - {problem}")
    if not report.ok and not args.force:
        print("Analysis skipped: re-download the file or pass --force.", file=sys.stderr)
        return 2

    image = read_fits_image(args.input)
    stats = compute_image_statistics(image.data)
    write_json(
        args.output / "metadata.json",
        {
            **image.metadata.to_dict(),
            "hdus": [vars(h) | {"role": h.role} for h in image.hdus],
            "science_hdu": image.hdu_name,
        },
    )
    write_json(
        args.output / "statistics.json",
        {"integrity_verified": report.ok, **stats.to_dict()},
    )

    limits = compute_display_limits(image.data, method="zscale")
    display = normalize_for_display(image.data, limits, stretch="asinh")
    title = f"{image.path.name} [{image.hdu_name}] (ZScale {limits[0]:.4g}..{limits[1]:.4g})"
    if not report.ok:
        title += " - UNVERIFIED"
    save_preview(display, args.output / "preview.png", title)
    counts, edges = compute_histogram(image.data, bins=256)
    unit = image.metadata.get("BUNIT") or "unknown unit"
    save_histogram(
        counts, edges, args.output / "histogram.png", "Pixel intensity histogram", f"Value [{unit}]"
    )
    print(f"Outputs written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
