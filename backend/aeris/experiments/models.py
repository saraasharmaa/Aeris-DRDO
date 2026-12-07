"""Probabilistic encoder: small CNN with a (mean, log-variance) head."""
from __future__ import annotations
import torch
from torch import nn


def _block(i, o):
    return nn.Sequential(nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                         nn.Conv2d(o, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                         nn.MaxPool2d(2))


class ProbEncoder(nn.Module):
    """Outputs (mu, logvar) of a Gaussian over y. ``probabilistic=False`` -> logvar is ignored (MSE baseline)."""
    def __init__(self, in_ch: int, width: int = 24, y_mean: float = 0.0):
        super().__init__()
        w = width
        self.features = nn.Sequential(_block(in_ch, w), _block(w, 2 * w), _block(2 * w, 4 * w), _block(4 * w, 4 * w))
        self.head = nn.Sequential(nn.Flatten(), nn.Dropout(0.2), nn.Linear(4 * w, 2))
        with torch.no_grad():
            self.head[2].bias.copy_(torch.tensor([y_mean, -1.0]))

    def forward(self, x):
        h = self.features(x).mean((2, 3))
        out = self.head[2](self.head[1](h))
        return out[:, 0], out[:, 1].clamp(-6.0, 4.0)


def n_params(m: nn.Module) -> int:
    return sum(p.numel() for p in m.parameters())


def degrade(x: torch.Tensor, kind: str, severity: float, gen: torch.Generator | None = None) -> torch.Tensor:
    """Synthetic degradations on float images in [0,1]  (the proposal's fog / noise / low-contrast)."""
    if kind == "none" or severity <= 0:
        return x
    if kind == "fog":
        return x * (1 - severity) + severity * 0.85
    if kind == "contrast":
        return 0.5 + (x - 0.5) * (1 - 0.8 * severity)
    if kind == "noise":
        n = torch.randn(x.shape, generator=gen, device=x.device) if gen is not None else torch.randn_like(x)
        return (x + 0.25 * severity * n).clamp(0, 1)
    raise ValueError(f"unknown degradation {kind}")
