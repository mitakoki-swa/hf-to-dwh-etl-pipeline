import logging

import duckdb

from src.processors.base import BaseProcessor
from src.utils import (
    clean_decorative_pipes,
    clean_text_unescape,
    filter_by_japanese_rate,
)

logger = logging.getLogger(__name__)


class FinewebProcessor(BaseProcessor):
    """Finewebプロセッサ：大規模Parquetに対するプレディケートプッシュダウンを用いたETL最適化を実装"""

    TARGET_NAME: str = "fineweb"
    MIN_CONTENT_LENGTH: int = 500
    MIN_LANG_SCORE: float = 0.999
    CHANK_SIZE: int = 100

    def fetch(self):
        """DuckDB read_parquetによるリモートスキャン：ソース側での言語および品質フィルタリングの適用"""
        logger.info("====== START fetch fineweb dataset ======")
        con = duckdb.connect()
        parquet_url = (
            "hf://datasets/HuggingFaceFW/fineweb-2/data/jpn_Jpan/train/*.parquet"
        )
        # DuckDB特有のread_parquetを使用しているため、クラウド移行時にはリファクタリングが必要
        query = f"""
            SELECT
                *
            FROM
                read_parquet('{parquet_url}')
            WHERE
                language IN ('jpn', 'jp', 'ja')
            AND
                language_score >= {self.MIN_LANG_SCORE}
            AND
                length(text) >= {self.MIN_CONTENT_LENGTH}
        """
        result = con.execute(query)

        while True:
            chunk = result.fetch_df_chunk(self.CHANK_SIZE)
            if len(chunk) == 0:
                break
            for _, row in chunk.iterrows():
                yield row.to_dict()

    def _logic(self, row):
        """Webクロールデータ向けのノイズ除去：HTMLエンティティ変換および日本語占有率による品質ガード"""
        raw_text = row.get("text", "")

        is_anomaly = False
        anomaly_reason = None

        if not is_anomaly:
            clean_text = clean_text_unescape(raw_text)
            clean_text = clean_decorative_pipes(clean_text)
            clean_text = filter_by_japanese_rate(clean_text)
        else:
            clean_text = None

        return clean_text, is_anomaly, anomaly_reason

    @property
    def view_query(self):
        """Finewebソース向けの論理ビュー生成クエリ"""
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
        """Finewebメタデータの投影定義：言語スコア等の品質指標を保持"""
        return [
            ("source_id", "VARCHAR", "id"),
            ("language", "VARCHAR"),
            ("language_score", "DOUBLE"),
            ("top_langs", "VARCHAR"),
        ]
