"""Request models (bounds are enforced here so the engine only sees valid values)."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Method = Literal["opencv", "dao"]


class Region(BaseModel):
    """Analysed region: the full image or a square crop (full-frame y0/x0 start)."""

    mode: Literal["crop", "full"] = "crop"
    size: int = Field(1000, ge=64, le=4500)
    y0: int = Field(0, ge=0)
    x0: int = Field(0, ge=0)


class AnalysisRequest(BaseModel):
    """Parameters of one image analysis."""

    source_id: str = Field(min_length=1, max_length=64)
    methods: list[Method] = Field(default_factory=lambda: ["opencv", "dao"], min_length=1)
    n_sigma: float = Field(5.0, ge=2.0, le=10.0)
    fwhm: float = Field(2.5, ge=1.5, le=8.0)
    gaussian_sigma: float = Field(1.25, ge=0.5, le=4.0)
    box_size: Literal[32, 64, 128] = 64
    aperture_radius: float = Field(3.75, ge=1.0, le=30.0)
    annulus_inner: float = Field(6.25, ge=2.0, le=40.0)
    annulus_outer: float = Field(10.0, ge=3.0, le=60.0)
    region: Region = Field(default_factory=Region)

    @model_validator(mode="after")
    def _annulus_outside_aperture(self) -> "AnalysisRequest":
        if not (
            self.annulus_inner > self.aperture_radius and self.annulus_outer > self.annulus_inner
        ):
            raise ValueError("Annulus apertürün dışında olmalı (iç > apertür, dış > iç).")
        return self


class LabRequest(BaseModel):
    """Parameters of one synthetic laboratory experiment."""

    n_stars: int = Field(100, ge=5, le=500)
    size: int = Field(512, ge=128, le=1024)
    fwhm: float = Field(3.0, ge=2.0, le=6.0)
    noise_level: Literal["low", "medium", "high", "custom"] = "medium"
    custom_sigma: float = Field(8.0, ge=0.0, le=60.0)
    seed: int = Field(2024, ge=0, le=10_000_000)
    n_sigma: float = Field(5.0, ge=2.0, le=10.0)
