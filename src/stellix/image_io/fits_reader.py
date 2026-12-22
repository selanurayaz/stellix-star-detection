"""Safe reading of astronomical FITS images.

The reader never modifies the source file (it is opened read-only) and never
converts pixel values: the science array keeps its original floating point or
integer precision and is returned as a read-only NumPy array.
"""

import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from astropy.wcs.utils import proj_plane_pixel_scales

#: Header keywords extracted into :class:`FitsMetadata`.
METADATA_KEYS: tuple[str, ...] = (
    "TELESCOP",
    "INSTRUME",
    "DETECTOR",
    "FILTER",
    "FILTER1",
    "FILTER2",
    "TARGNAME",
    "EXPTIME",
    "DATE-OBS",
    "BUNIT",
)

#: Short explanations of the usual HST/drizzle extension names.
EXTENSION_ROLES: dict[str, str] = {
    "SCI": "science image (flux per pixel, in BUNIT)",
    "WHT": "weight map (inverse-variance weight of each pixel; 0 = no data)",
    "CTX": "context image (bit mask of the input exposures that contributed to each pixel)",
    "ERR": "per-pixel uncertainty",
    "DQ": "data quality flags",
}

FITS_BLOCK_SIZE = 2880


class FitsReadError(Exception):
    """Base class for all errors raised while reading a FITS file."""


class FitsFileNotFoundError(FitsReadError, FileNotFoundError):
    """The given path does not point to an existing file."""


class UnsupportedImageError(FitsReadError):
    """The file has no usable two-dimensional image extension."""


@dataclass(frozen=True)
class HduSummary:
    """Short description of one HDU, obtained without loading its data."""

    index: int
    name: str
    ver: int
    hdu_type: str
    shape: tuple[int, ...] | None
    bitpix: int | None

    @property
    def role(self) -> str | None:
        """Return the usual meaning of this extension name, if known."""
        return EXTENSION_ROLES.get(self.name.upper())


@dataclass(frozen=True)
class WcsInfo:
    """Celestial WCS summary of the science extension."""

    ctype: tuple[str, str]
    crval: tuple[float, float]
    crpix: tuple[float, float]
    pixel_scale_arcsec: tuple[float, float]


@dataclass(frozen=True)
class FitsMetadata:
    """Metadata of a science image; missing keywords are stored as ``None``."""

    keywords: dict[str, Any]
    wcs: WcsInfo | None

    def get(self, key: str) -> Any:
        """Return one keyword value, or ``None`` if it is missing."""
        return self.keywords.get(key)

    @property
    def effective_filter(self) -> str | None:
        """Return the real filter name, ignoring ``CLEAR*`` placeholders."""
        for key in ("FILTER", "FILTER1", "FILTER2"):
            value = self.keywords.get(key)
            if isinstance(value, str) and value and not value.upper().startswith("CLEAR"):
                return value
        return None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        wcs = None
        if self.wcs is not None:
            wcs = {
                "ctype": list(self.wcs.ctype),
                "crval": list(self.wcs.crval),
                "crpix": list(self.wcs.crpix),
                "pixel_scale_arcsec": list(self.wcs.pixel_scale_arcsec),
            }
        return {
            "keywords": dict(self.keywords),
            "effective_filter": self.effective_filter,
            "wcs": wcs,
        }


@dataclass(frozen=True)
class FitsImage:
    """A science image together with its provenance."""

    data: np.ndarray
    metadata: FitsMetadata
    path: Path
    hdu_index: int
    hdu_name: str
    hdus: tuple[HduSummary, ...]
    warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def height(self) -> int:
        """Image height in pixels (number of rows)."""
        return int(self.data.shape[0])

    @property
    def width(self) -> int:
        """Image width in pixels (number of columns)."""
        return int(self.data.shape[1])


@dataclass(frozen=True)
class IntegrityReport:
    """Result of :func:`check_integrity`."""

    path: Path
    file_size: int
    n_hdus: int
    trailing_bytes: int
    size_is_block_multiple: bool
    checksums: dict[int, str]
    warnings: tuple[str, ...]
    problems: tuple[str, ...]

    @property
    def ok(self) -> bool:
        """``True`` if no problem was detected."""
        return not self.problems

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "path": str(self.path),
            "file_size_bytes": self.file_size,
            "n_hdus_parsed": self.n_hdus,
            "trailing_unparsed_bytes": self.trailing_bytes,
            "size_is_multiple_of_2880": self.size_is_block_multiple,
            "checksums": {str(k): v for k, v in self.checksums.items()},
            "warnings": list(self.warnings),
            "problems": list(self.problems),
            "ok": self.ok,
        }


def _check_path(path: str | Path) -> Path:
    """Validate that ``path`` is an existing regular file."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FitsFileNotFoundError(f"FITS file not found: {file_path}")
    return file_path


def _json_safe(value: Any) -> Any:
    """Convert a header value to a plain Python type (``None`` for undefined)."""
    if isinstance(value, bool | int | float | str):
        return value
    return None if isinstance(value, fits.card.Undefined) else str(value)


def _summarize_hdus(hdul: fits.HDUList) -> tuple[HduSummary, ...]:
    """Describe every HDU using headers only (no pixel data is loaded)."""
    summaries = []
    for index, hdu in enumerate(hdul):
        is_image = isinstance(hdu, fits.PrimaryHDU | fits.ImageHDU | fits.CompImageHDU)
        shape = tuple(int(n) for n in hdu.shape) if is_image else None
        bitpix = hdu.header.get("BITPIX") if is_image else None
        summaries.append(
            HduSummary(
                index=index,
                name=hdu.name,
                ver=int(hdu.ver),
                hdu_type=type(hdu).__name__,
                shape=shape,
                bitpix=int(bitpix) if bitpix is not None else None,
            )
        )
    return tuple(summaries)


def _resolve_extension(
    hdus: tuple[HduSummary, ...], extension: int | str | tuple[str, int] | None
) -> HduSummary:
    """Pick the science HDU: the requested one, else ``SCI`` 1, else the first 2-D image."""

    def is_2d(summary: HduSummary) -> bool:
        return summary.shape is not None and len(summary.shape) == 2 and 0 not in summary.shape

    if extension is not None:
        name, ver = extension if isinstance(extension, tuple) else (extension, None)
        for summary in hdus:
            if isinstance(name, int):
                matches = summary.index == name
            else:
                matches = summary.name.upper() == name.upper() and ver in (None, summary.ver)
            if matches:
                if not is_2d(summary):
                    raise UnsupportedImageError(
                        f"HDU {extension!r} is not a non-empty 2-D image (shape={summary.shape})"
                    )
                return summary
        raise UnsupportedImageError(f"HDU {extension!r} not found in file")

    for summary in hdus:
        if summary.name.upper() == "SCI" and summary.ver == 1 and is_2d(summary):
            return summary
    for summary in hdus:
        if is_2d(summary):
            return summary
    raise UnsupportedImageError("No non-empty 2-D image HDU found (cubes are not supported)")


def _extract_wcs(header: fits.Header) -> WcsInfo | None:
    """Build a :class:`WcsInfo` from a header, or ``None`` if no celestial WCS exists."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            wcs = WCS(header)
            if not wcs.has_celestial:
                return None
            scales = proj_plane_pixel_scales(wcs.celestial) * 3600.0
            return WcsInfo(
                ctype=(str(wcs.wcs.ctype[0]), str(wcs.wcs.ctype[1])),
                crval=(float(wcs.wcs.crval[0]), float(wcs.wcs.crval[1])),
                crpix=(float(wcs.wcs.crpix[0]), float(wcs.wcs.crpix[1])),
                pixel_scale_arcsec=(float(scales[0]), float(scales[1])),
            )
    except Exception:  # noqa: BLE001 - a broken WCS must not prevent reading the image
        return None


def extract_metadata(primary: fits.Header, image: fits.Header) -> FitsMetadata:
    """Collect :data:`METADATA_KEYS` (image header first, then primary) and the WCS."""
    keywords = {}
    for key in METADATA_KEYS:
        value = image.get(key, primary.get(key))
        keywords[key] = None if value is None else _json_safe(value)
    return FitsMetadata(keywords=keywords, wcs=_extract_wcs(image))


def list_hdus(path: str | Path) -> tuple[HduSummary, ...]:
    """Return the HDU structure of a FITS file without loading pixel data."""
    file_path = _check_path(path)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with fits.open(file_path, mode="readonly", memmap=True) as hdul:
                return _summarize_hdus(hdul)
    except (OSError, ValueError, TypeError, fits.VerifyError) as exc:
        raise FitsReadError(f"Cannot read FITS file {file_path}: {exc}") from exc


def _load(
    file_path: Path, extension: int | str | tuple[str, int] | None, memmap: bool
) -> tuple[np.ndarray, FitsMetadata, tuple[HduSummary, ...], HduSummary, list]:
    """Open the file, copy the selected HDU's pixels, and collect reader warnings."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with fits.open(file_path, mode="readonly", memmap=memmap) as hdul:
            hdus = _summarize_hdus(hdul)
            selected = _resolve_extension(hdus, extension)
            hdu = hdul[selected.index]
            raw = hdu.data
            if raw is None:
                raise UnsupportedImageError(f"HDU {selected.index} contains no data")
            data = np.array(raw, dtype=raw.dtype.newbyteorder("="), copy=True)
            metadata = extract_metadata(hdul[0].header, hdu.header)
    return data, metadata, hdus, selected, caught


def read_fits_image(
    path: str | Path,
    extension: int | str | tuple[str, int] | None = None,
    *,
    memmap: bool = True,
) -> FitsImage:
    """Read the science image of a FITS file.

    Only the selected HDU is read from disk (other extensions stay untouched),
    so large multi-extension files do not cost extra memory. Pixel values keep
    their original precision; the array is converted only to native byte order
    and marked read-only so that later processing cannot alter it by accident.

    Args:
        path: FITS file path.
        extension: HDU index, name, or ``(name, version)``. By default the
            ``SCI`` extension is used, else the first 2-D image HDU.
        memmap: Use memory mapping while reading.

    Returns:
        The image with metadata, HDU summaries, and any reader warnings.

    Raises:
        FitsFileNotFoundError: The path does not exist.
        FitsReadError: The file is not a readable FITS file.
        UnsupportedImageError: No usable 2-D image extension.

    """
    file_path = _check_path(path)
    try:
        try:
            data, metadata, hdus, selected, caught = _load(file_path, extension, memmap)
        except ValueError as exc:
            if not (memmap and "memory-mapped" in str(exc)):
                raise
            # Scaled data (BZERO/BSCALE/BLANK) cannot be memory-mapped by astropy.
            data, metadata, hdus, selected, caught = _load(file_path, extension, False)
    except FitsReadError:
        raise
    except (OSError, ValueError, TypeError, fits.VerifyError) as exc:
        raise FitsReadError(f"Cannot read FITS file {file_path}: {exc}") from exc

    data.flags.writeable = False
    messages = tuple(dict.fromkeys(str(w.message) for w in caught))
    return FitsImage(
        data=data,
        metadata=metadata,
        path=file_path,
        hdu_index=selected.index,
        hdu_name=selected.name,
        hdus=hdus,
        warnings=messages,
    )


def check_integrity(path: str | Path, *, verify_checksums: bool = True) -> IntegrityReport:
    """Check whether a FITS file is structurally sound.

    Detected problems: unparsable file, parser warnings (malformed headers),
    bytes after the last parsed HDU, a size that is not a multiple of 2880,
    and (when present) failed ``CHECKSUM``/``DATASUM`` keywords. Missing
    checksum keywords are reported as ``"missing"`` and are not a problem.

    Raises:
        FitsFileNotFoundError: The path does not exist.
        FitsReadError: The file cannot be opened as FITS at all.

    """
    file_path = _check_path(path)
    file_size = file_path.stat().st_size
    problems: list[str] = []
    checksums: dict[int, str] = {}
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            with fits.open(file_path, mode="readonly", memmap=True) as hdul:
                n_hdus = len(hdul)
                end = 0
                for index, hdu in enumerate(hdul):
                    info = hdu.fileinfo()
                    end = max(end, int(info["datLoc"] + info["datSpan"]))
                    if verify_checksums:
                        results = (hdu.verify_checksum(), hdu.verify_datasum())
                        if 0 in results:
                            checksums[index] = "failed"
                            problems.append(f"HDU {index} checksum/datasum mismatch")
                        elif 1 in results:
                            checksums[index] = "ok"
                        else:
                            checksums[index] = "missing"
    except (OSError, ValueError, TypeError, fits.VerifyError) as exc:
        raise FitsReadError(f"Cannot read FITS file {file_path}: {exc}") from exc

    messages = tuple(dict.fromkeys(str(w.message) for w in caught))
    trailing = max(file_size - end, 0)
    block_multiple = file_size % FITS_BLOCK_SIZE == 0
    if messages:
        problems.append(f"{len(messages)} parser warning(s) were raised while reading")
    if trailing:
        problems.append(f"{trailing} bytes after the last parsed HDU (truncated/corrupt content)")
    if not block_multiple:
        problems.append("file size is not a multiple of 2880 bytes")
    return IntegrityReport(
        path=file_path,
        file_size=file_size,
        n_hdus=n_hdus,
        trailing_bytes=trailing,
        size_is_block_multiple=block_multiple,
        checksums=checksums,
        warnings=messages,
        problems=tuple(problems),
    )
