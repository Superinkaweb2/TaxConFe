import math
from typing import Iterable
import torch
from torch import nn


class LoRALinear(nn.Module):
    def __init__(
        self,
        base_layer: nn.Module,
        r: int = 8,
        lora_alpha: int = 16,
        lora_dropout: float = 0.05,
    ) -> None:
        super().__init__()
        self.base_layer = base_layer
        self.r = r
        self.lora_alpha = lora_alpha
        self.scaling = lora_alpha / float(r)
        self.in_features = int(getattr(base_layer, "in_features"))
        self.out_features = int(getattr(base_layer, "out_features"))
        self.dropout = nn.Dropout(p=lora_dropout) if lora_dropout > 0.0 else nn.Identity()
        self.lora_a = nn.Parameter(torch.empty(r, self.in_features))
        self.lora_b = nn.Parameter(torch.zeros(self.out_features, r))
        nn.init.kaiming_uniform_(self.lora_a, a=math.sqrt(5))
        for param in self.base_layer.parameters():
            param.requires_grad = False

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        base_out = self.base_layer(x)
        lora_x = self.dropout(x).to(self.lora_a.dtype)
        lora_out = (lora_x @ self.lora_a.t()) @ self.lora_b.t()
        return base_out + (lora_out * self.scaling).to(base_out.dtype)


def freeze_base_parameters(model: nn.Module) -> None:
    for name, param in model.named_parameters():
        if "lora_a" not in name and "lora_b" not in name:
            param.requires_grad = False


def inject_lora_adapters(
    model: nn.Module,
    target_modules: Iterable[str],
    r: int = 8,
    lora_alpha: int = 16,
    lora_dropout: float = 0.05,
) -> nn.Module:
    target_set = set(target_modules)
    for parent_name, parent_module in list(model.named_modules()):
        for child_name, child_module in list(parent_module.named_children()):
            if child_name in target_set and not isinstance(child_module, LoRALinear):
                if hasattr(child_module, "in_features") and hasattr(child_module, "out_features"):
                    lora_layer = LoRALinear(
                        base_layer=child_module,
                        r=r,
                        lora_alpha=lora_alpha,
                        lora_dropout=lora_dropout,
                    )
                    device = next(child_module.parameters()).device
                    lora_layer.lora_a.data = lora_layer.lora_a.data.to(device=device, dtype=torch.float32)
                    lora_layer.lora_b.data = lora_layer.lora_b.data.to(device=device, dtype=torch.float32)
                    setattr(parent_module, child_name, lora_layer)
    freeze_base_parameters(model)
    return model


def extract_lora_state_dict(model: nn.Module) -> dict[str, torch.Tensor]:
    return {
        name: tensor.detach().cpu().contiguous()
        for name, tensor in model.state_dict().items()
        if "lora_a" in name or "lora_b" in name
    }


def load_lora_state_dict(model: nn.Module, state_dict: dict[str, torch.Tensor]) -> None:
    model_state = model.state_dict()
    for name, tensor in state_dict.items():
        if name in model_state:
            model_state[name].copy_(tensor.to(device=model_state[name].device, dtype=model_state[name].dtype))
