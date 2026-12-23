"""In-memory sources and analysis sessions for the API (no database, bounded size)."""

import tempfile
import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from astropy.io import fits

from stellix.image_io import FitsReadError, check_integrity, read_fits_image
from stellix.image_io.fits_reader import extract_metadata
from stellix.synthetic import SyntheticConfig, generate_synthetic_image
from stellix.ui.pipeline import AnalysisResult

MAX_UPLOAD_BYTES = 400 * 1024 * 1024
FITS_SUFFIXES = (".fits", ".fit", ".fts")
SYNTHETIC_DEMO_ID = "synthetic-demo"
MAX_SOURCES = 3
MAX_ANALYSES = 6
MAX_LABS = 6

# Heavy engine runs one at a time so concurrent requests cannot exhaust memory.
ENGINE_LOCK = threading.Lock()


@dataclass(frozen=True)
class Source:
    """An image ready for analysis; arrays are shared and never written to."""

    id: str
    label: str
    kind: str  # "real", "upload" or "synthetic"
    data: np.ndarray
    weight: np.ndarray | None
    metadata: list[dict[str, str]]
    default_fwhm: float
    pixel_scale: float | None


@dataclass
class StoredAnalysis:
    """A finished analysis and where it came from."""

    result: AnalysisResult
    source_id: str
    ys: slice
    xs: slice


class BoundedStore:
    """Thread-safe LRU mapping with a fixed capacity."""

    def __init__(self, capacity: int) -> None:
        """Create an empty store holding at most ``capacity`` items."""
        self._items: OrderedDict[str, object] = OrderedDict()
        self._capacity = capacity
        self._lock = threading.Lock()

    def get(self, key: str):
        """Return the item (marking it recently used) or ``None``."""
        with self._lock:
            item = self._items.get(key)
            if item is not None:
                self._items.move_to_end(key)
            return item

    def put(self, key: str, item: object) -> None:
        """Insert an item, evicting the least recently used one when full."""
        with self._lock:
            self._items[key] = item
            self._items.move_to_end(key)
            while len(self._items) > self._capacity:
                self._items.popitem(last=False)


sources = BoundedStore(MAX_SOURCES)
analyses = BoundedStore(MAX_ANALYSES)
labs = BoundedStore(MAX_LABS)


def new_id() -> str:
    """Return a short random identifier."""
    return uuid.uuid4().hex[:12]


def _metadata_rows(path: Path) -> tuple[list[dict[str, str]], float | None]:
    """Header keywords as display rows plus the pixel scale in arcsec (headers only)."""
    with fits.open(path, memmap=True) as hdul:
        index = 1 if len(hdul) > 1 and hdul[1].name == "SCI" else 0
        meta = extract_metadata(hdul[0].header, hdul[index].header)
    rows = {k: ("eksik" if v is None else str(v)) for k, v in meta.keywords.items()}
    rows["Etkin filtre"] = meta.effective_filter or "eksik"
    scale = meta.wcs.pixel_scale_arcsec[0] if meta.wcs else None
    if scale is not None:
        rows["Piksel ölçeği (″)"] = f"{scale:.4f}"
    return [{"key": k, "value": v} for k, v in rows.items()], scale


def read_source(path: Path, source_id: str, label: str, kind: str) -> Source:
    """Read the SCI image (and WHT when present) of a FITS file.

    Raises:
        FitsReadError: The file is not a readable FITS image.

    """
    image = read_fits_image(path)
    try:
        weight = read_fits_image(path, "WHT").data
    except FitsReadError:
        weight = None
    rows, scale = _metadata_rows(path)
    return Source(source_id, label, kind, image.data, weight, rows, 2.5, scale)


def synthetic_demo() -> Source:
    """Return the synthetic demonstration image (not real telescope data)."""
    cached = sources.get(SYNTHETIC_DEMO_ID)
    if isinstance(cached, Source):
        return cached
    res = generate_synthetic_image(SyntheticConfig(gaussian_sigma=8.0, seed=2024))
    src = Source(
        SYNTHETIC_DEMO_ID,
        "Sentetik demo (512×512, seed 2024)",
        "synthetic",
        res.image,
        None,
        [],
        3.0,
        None,
    )
    sources.put(SYNTHETIC_DEMO_ID, src)
    return src


def save_upload_and_read(chunks: list[bytes], filename: str) -> Source:
    """Validate an uploaded FITS payload on a temporary file and load it.

    Raises:
        FitsReadError: The upload is not a readable, intact FITS image.

    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "upload.fits"
        with path.open("wb") as handle:
            for chunk in chunks:
                handle.write(chunk)
        with path.open("rb") as handle:
            if not handle.read(9).startswith(b"SIMPLE"):
                raise FitsReadError("Dosya FITS başlığı ile başlamıyor.")
        report = check_integrity(path, verify_checksums=False)
        if not report.ok:
            raise FitsReadError("Dosya bütünlük denetimini geçemedi: " + "; ".join(report.problems))
        source = read_source(path, new_id(), Path(filename).name[:120], "upload")
    sources.put(source.id, source)
    return source
