from pathlib import Path
from ai_model_core.config import QLoRATrainingConfig
from ai_model_core.training.qlora_trainer import QLoRATrainer, TrainingMetrics


class ColabTrainingEntrypoint:
    def __init__(self, trainer: QLoRATrainer) -> None:
        self.trainer = trainer

    def build_t4_config(self, dataset_path: Path, adapter_version: str) -> QLoRATrainingConfig:
        return QLoRATrainingConfig(
            profile="colab_t4",
            dataset_path=dataset_path,
            output_adapter_dir=Path("artifacts/adapters") / adapter_version,
            lora_r=16,
            lora_alpha=32,
            max_seq_len=2048,
            per_device_batch_size=2,
            gradient_accumulation_steps=8,
        )

    def run(self, dataset_path: Path, adapter_version: str) -> TrainingMetrics:
        config = self.build_t4_config(dataset_path=dataset_path, adapter_version=adapter_version)
        return self.trainer.train(config)
