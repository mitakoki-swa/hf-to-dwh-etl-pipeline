from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PipelineConfig:
    """実行時コンフィグ：イミュータブルなデータクラスによるパイプライン設定の保持"""

    target: str
    db_path: str = "data/pipeline.db"
    limit: Optional[int] = None
