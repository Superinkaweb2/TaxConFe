import json
from pathlib import Path
from typing import Optional
import torch
from torch import nn
from torch.utils.checkpoint import checkpoint
from ai_model_core.architecture.attention import GroupedQueryAttention
from ai_model_core.architecture.mlp import SwiGLUMLP
from ai_model_core.architecture.norm import RMSNorm
from ai_model_core.architecture.rope import RotaryEmbedding
from ai_model_core.config import ModelArchitectureConfig


class TransformerBlock(nn.Module):
    def __init__(self, config: ModelArchitectureConfig) -> None:
        super().__init__()
        self.self_attn = GroupedQueryAttention(config)
        self.mlp = SwiGLUMLP(config)
        self.input_layernorm = RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
        self.post_attention_layernorm = RMSNorm(config.hidden_size, eps=config.rms_norm_eps)

    def forward(
        self,
        hidden_states: torch.Tensor,
        cos: torch.Tensor,
        sin: torch.Tensor,
        attention_mask: Optional[torch.Tensor] = None,
        past_key_value: Optional[tuple[torch.Tensor, torch.Tensor]] = None,
    ) -> tuple[torch.Tensor, Optional[tuple[torch.Tensor, torch.Tensor]]]:
        residual = hidden_states
        hidden_states = self.input_layernorm(hidden_states)
        attn_output, present_key_value = self.self_attn(
            hidden_states=hidden_states,
            cos=cos,
            sin=sin,
            attention_mask=attention_mask,
            past_key_value=past_key_value,
        )
        hidden_states = residual + attn_output

        residual = hidden_states
        hidden_states = self.post_attention_layernorm(hidden_states)
        hidden_states = residual + self.mlp(hidden_states)
        return hidden_states, present_key_value


class TaxConFeTransformer(nn.Module):
    def __init__(self, config: ModelArchitectureConfig) -> None:
        super().__init__()
        self.config = config
        self.gradient_checkpointing = False
        self.embed_tokens = nn.Embedding(config.vocab_size, config.hidden_size)
        self.rotary_emb = RotaryEmbedding(
            head_dim=config.head_dim,
            max_position_embeddings=config.max_position_embeddings,
            base=config.rope_theta,
        )
        self.layers = nn.ModuleList([TransformerBlock(config) for _ in range(config.num_hidden_layers)])
        self.norm = RMSNorm(config.hidden_size, eps=config.rms_norm_eps)
        self.lm_head = nn.Linear(config.hidden_size, config.vocab_size, bias=False)
        if config.tie_word_embeddings:
            self.lm_head.weight = self.embed_tokens.weight

    @classmethod
    def config_from_checkpoint_dir(cls, weights_dir: Path) -> ModelArchitectureConfig:
        config_path = weights_dir / "config.json"
        if not config_path.exists():
            return ModelArchitectureConfig()
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        hidden_size = int(raw.get("hidden_size", 2048))
        num_attention_heads = int(raw.get("num_attention_heads", 16))
        head_dim = int(raw.get("head_dim", hidden_size // num_attention_heads))
        model_family = "qwen3-4b" if int(raw.get("num_hidden_layers", 28)) >= 36 else "qwen3-1.7b"
        return ModelArchitectureConfig(
            model_family=model_family,
            vocab_size=int(raw.get("vocab_size", 151936)),
            hidden_size=hidden_size,
            intermediate_size=int(raw.get("intermediate_size", 6144)),
            num_hidden_layers=int(raw.get("num_hidden_layers", 28)),
            num_attention_heads=num_attention_heads,
            num_key_value_heads=int(raw.get("num_key_value_heads", 8)),
            head_dim=head_dim,
            max_position_embeddings=int(raw.get("max_position_embeddings", 32768)),
            rms_norm_eps=float(raw.get("rms_norm_eps", 1e-6)),
            rope_theta=float(raw.get("rope_theta", 1000000.0)),
            tie_word_embeddings=bool(raw.get("tie_word_embeddings", True)),
        )

    def _build_causal_mask(
        self,
        attention_mask: Optional[torch.Tensor],
        seq_len: int,
        past_len: int,
        dtype: torch.dtype,
        device: torch.device,
    ) -> Optional[torch.Tensor]:
        if attention_mask is None and past_len == 0:
            return None
        total_len = past_len + seq_len
        min_val = torch.finfo(dtype).min
        causal = torch.zeros((seq_len, total_len), dtype=dtype, device=device)
        if seq_len > 1:
            upper = torch.triu(torch.ones((seq_len, total_len), dtype=torch.bool, device=device), diagonal=past_len + 1)
            causal = causal.masked_fill(upper, min_val)
        mask = causal[None, None, :, :]
        if attention_mask is not None:
            pad_mask = (1.0 - attention_mask[:, None, None, :].to(dtype)) * min_val
            mask = mask + pad_mask
        return mask

    def forward(
        self,
        input_ids: torch.Tensor,
        attention_mask: Optional[torch.Tensor] = None,
        position_ids: Optional[torch.Tensor] = None,
        past_key_values: Optional[list[tuple[torch.Tensor, torch.Tensor]]] = None,
        use_cache: bool = False,
    ) -> torch.Tensor | tuple[torch.Tensor, list[tuple[torch.Tensor, torch.Tensor]]]:
        batch_size, seq_len = input_ids.shape
        past_len = past_key_values[0][0].shape[2] if past_key_values else 0

        if position_ids is None:
            position_ids = torch.arange(past_len, past_len + seq_len, device=input_ids.device, dtype=torch.long)
            position_ids = position_ids.unsqueeze(0).expand(batch_size, -1)

        hidden_states = self.embed_tokens(input_ids)
        cos, sin = self.rotary_emb(hidden_states, position_ids)
        causal_mask = self._build_causal_mask(
            attention_mask=attention_mask,
            seq_len=seq_len,
            past_len=past_len,
            dtype=hidden_states.dtype,
            device=hidden_states.device,
        )

        next_cache: list[tuple[torch.Tensor, torch.Tensor]] = []
        for idx, layer in enumerate(self.layers):
            past_kv = past_key_values[idx] if past_key_values is not None else None
            if self.gradient_checkpointing and self.training and not use_cache:
                hidden_states, present_kv = checkpoint(
                    layer,
                    hidden_states,
                    cos,
                    sin,
                    causal_mask,
                    None,
                    use_reentrant=False,
                )
            else:
                hidden_states, present_kv = layer(
                    hidden_states=hidden_states,
                    cos=cos,
                    sin=sin,
                    attention_mask=causal_mask,
                    past_key_value=past_kv,
                )
            if use_cache and present_kv is not None:
                next_cache.append(present_kv)

        hidden_states = self.norm(hidden_states)
        logits = self.lm_head(hidden_states)
        if use_cache:
            return logits, next_cache
        return logits
