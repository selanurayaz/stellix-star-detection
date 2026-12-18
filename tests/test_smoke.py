import importlib

import pytest

LIBRARIES = [
    "numpy",
    "cv2",
    "astropy",
    "photutils",
    "scipy",
    "pandas",
    "matplotlib",
    "plotly",
    "streamlit",
]

SUBPACKAGES = [
    "image_io",
    "preprocessing",
    "detection",
    "photometry",
    "synthetic",
    "evaluation",
    "ui",
]


@pytest.mark.parametrize("name", LIBRARIES)
def test_library_import(name: str) -> None:
    assert importlib.import_module(name) is not None


def test_package_version() -> None:
    import stellix

    assert stellix.__version__


@pytest.mark.parametrize("name", SUBPACKAGES)
def test_subpackage_import(name: str) -> None:
    assert importlib.import_module(f"stellix.{name}") is not None
