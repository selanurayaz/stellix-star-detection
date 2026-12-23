"""Synthetic image generation for controlled evaluation."""

from stellix.synthetic.generator import (
    NOISE_LEVELS,
    SyntheticConfig,
    SyntheticImage,
    generate_synthetic_image,
    render_stars,
    save_synthetic,
)

__all__ = [
    "NOISE_LEVELS",
    "SyntheticConfig",
    "SyntheticImage",
    "generate_synthetic_image",
    "render_stars",
    "save_synthetic",
]
