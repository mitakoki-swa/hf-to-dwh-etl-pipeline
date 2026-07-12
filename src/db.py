import logging
import os

import duckdb

logger = logging.getLogger(__name__)


def get_connection(db_path="data/pipeline.db"):
    """DB接続：保存先ディレクトリの自動生成を伴うDuckDBコネクションの確立"""
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir)
    return duckdb.connect(db_path)


def init_db(con):
    """物理テーブル初期化：異なるスキーマをJSONで許容するスキーマオンリードの採用"""
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw_contents (
            uid VARCHAR PRIMARY KEY,
            source VARCHAR,
            cleansed_text TEXT,
            is_anomaly BOOLEAN,
            anomaly_reason VARCHAR,
            metadata JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    con.execute("CREATE INDEX IF NOT EXISTS idx_source ON raw_contents(source)")


def delete_source_data(con, source_name: str):
    """データ削除：再実行時の冪等性を担保するためのソース単位の物理削除"""
    logger.info(f"====== Deleting existing data for source: {source_name} ======")
    con.execute("DELETE FROM raw_contents WHERE source = ?", [source_name])


def insert_row(con, data: dict):
    """データ挿入：重複時は最新データで上書きするUPSERT処理の実装"""
    keys = data.keys()

    columns = ", ".join(keys)
    placeholders = ", ".join(["?" for _ in keys])
    sql = f"INSERT OR REPLACE INTO raw_contents ({columns}) VALUES ({placeholders})"

    con.execute(sql, list(data.values()))


def create_view(con, view_name: str, query: str):
    """論理ビュー作成：Bronze層からソースごとのクレンジング済みデータを抽出するSilver層の定義"""
    logger.info(f"Creating view: {view_name}")
    con.execute(f"CREATE OR REPLACE VIEW {view_name} AS {query}")
