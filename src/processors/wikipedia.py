import logging

from datasets import load_dataset

from src.processors.base import BaseProcessor
from src.utils import (
    clean_special_placeholders,
    is_sufficient_length,
    prepend_title,
    strip_wikitext,
    truncate_wikitext_footers,
)

logger = logging.getLogger(__name__)


class WikipediaProcessor(BaseProcessor):
    """Wikipediaプロセッサ：ELTアプローチに基づき、マークアップ除去やタイトル補完等による文脈復元を重視"""

    TARGET_NAME: str = "wikipedia"
    MIN_CONTENT_LENGTH: int = 500

    def fetch(self):
        """HuggingFace Datasets APIを使用したストリーミング形式でのデータフェッチ"""
        logger.info("====== START fetch wikipedia dataset ======")
        return load_dataset(
            "wikimedia/wikipedia", "20231101.ja", split="train", streaming=True
        )

    def _logic(self, row):
        """Wiki特有の記法削除とフッター切捨てを含む、多段クレンジングパイプラインの実装"""
        raw_text = row.get("text", "")
        title = row.get("title", "")

        clean_text = strip_wikitext(raw_text)
        clean_text = truncate_wikitext_footers(clean_text)
        clean_text = clean_special_placeholders(clean_text)
        clean_text = prepend_title(clean_text, title)

        is_anomaly = False
        anomaly_reason = None

        if not clean_text:
            is_anomaly = True
            anomaly_reason = "empty_content"
        elif not is_sufficient_length(clean_text, self.MIN_CONTENT_LENGTH):
            is_anomaly = True
            anomaly_reason = "too_short"

        return clean_text, is_anomaly, anomaly_reason

    @property
    def view_query(self):
        """ソース単位のSilverビュー生成クエリ：アノマリーデータを除外した高品質セットの提供"""
        meta_col = self._generate_metadata_columns()
        return f"""
            SELECT
                uid,
                cleansed_text AS text,
                created_at
                {meta_col}
            FROM
                raw_contents
            WHERE
                source = '{self.TARGET_NAME}'
            AND
                is_anomaly = False
        """

    @property
    def metadata_fields(self) -> list[tuple[str, ...]]:
        """Wikipediaメタデータの投影定義"""
        return [
            ("title", "VARCHAR"),
            ("url", "VARCHAR"),
            ("source_id", "VARCHAR", "id"),
        ]
