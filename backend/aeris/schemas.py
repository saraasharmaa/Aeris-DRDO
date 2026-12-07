"""Validated API / experiment schemas."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class ExperimentConfig(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    modalities: list[Literal["rgb", "thermal"]] = ["thermal", "rgb"]
    losses: list[Literal["mse", "gaussian_nll"]] = ["mse", "gaussian_nll"]
    epochs: int = Field(12, ge=1, le=100)
    batch_size: int = Field(64, ge=8, le=512)
    lr: float = Field(2e-3, gt=0, le=1.0)
    weight_decay: float = Field(1e-4, ge=0, le=1.0)
    seed: int = Field(42, ge=0, le=2**31 - 1)
    img_size: Literal[64, 96, 128] = 128
    width: int = Field(24, ge=8, le=64)
    max_train: Optional[int] = Field(None, ge=100)
    nll_warmup_epochs: int = Field(2, ge=0, le=20)
    degrade_prob: float = Field(0.3, ge=0, le=1)
    cls_threshold_count: int = Field(5, ge=1, le=100)
    run_fusion: bool = True
    fog_severity: float = Field(0.6, ge=0, le=1)

    @field_validator("modalities", "losses")
    @classmethod
    def _nonempty_unique(cls, v):
        if not v or len(set(v)) != len(v):
            raise ValueError("must be a non-empty list without duplicates")
        return v

    @model_validator(mode="after")
    def _fusion_needs_both(self):
        if self.run_fusion and (set(self.modalities) != {"rgb", "thermal"} or "gaussian_nll" not in self.losses):
            self.run_fusion = False
        return self


class ObservationIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    mean: float
    variance: float = Field(gt=0)
    available: bool = True


class FuseRequest(BaseModel):
    observations: list[ObservationIn] = Field(max_length=16)
    prior_mean: Optional[float] = None
    prior_variance: Optional[float] = Field(None, gt=0)


class SimulateRequest(BaseModel):
    true_value: float = 0.0
    variances: list[float] = Field(min_length=1, max_length=16)
    available: list[bool]
    n_trials: int = Field(5000, ge=10, le=200000)
    seed: int = 0

    @model_validator(mode="after")
    def _chk(self):
        if len(self.variances) != len(self.available):
            raise ValueError("variances and available must have equal length")
        if any(v <= 0 for v in self.variances):
            raise ValueError("all variances must be > 0")
        return self


class ImportedResult(BaseModel):
    """Schema 'aeris.result.v1' for importing external, legitimate civilian benchmark artifacts."""
    schema_version: Literal["aeris.result.v1"] = "aeris.result.v1"
    title: str = Field(min_length=1, max_length=160)
    model_name: str = Field(min_length=1, max_length=80)
    model_version: str = Field(min_length=1, max_length=40)
    dataset: str = Field(min_length=1)
    dataset_split: str = Field(min_length=1)
    task: str = Field(min_length=1)
    source: str = Field(min_length=3, description="Where the numbers come from (paper, run id, URL, person)")
    config: dict = {}
    metrics: dict[str, float]
    calibration_bins: Optional[list[dict]] = None
    latency_ms: Optional[dict[str, float]] = None
    uncertainty_samples: Optional[list[float]] = Field(None, max_length=20000)

    @field_validator("metrics")
    @classmethod
    def _metrics_nonempty(cls, v):
        if not v:
            raise ValueError("metrics must not be empty")
        return v


class SettingsUpdate(BaseModel):
    data_dir: Optional[str] = None
    default_seed: Optional[int] = Field(None, ge=0)
    thumb_size: Optional[Literal[64, 96, 128]] = None
