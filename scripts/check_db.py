import logging

import duckdb

from src.processors import PROCESSOR_REGISTRY

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def inspect():
    db_path = "data/pipeline.db"
    con = duckdb.connect(db_path, read_only=True)

    total_count = con.execute("SELECT COUNT(*) FROM raw_contents").fetchone()[0]
    logger.info(f"====== 合計レコード数: {total_count} 件 ======")
    logger.info("====== raw_contents テーブルの中身確認 ======")
    res = con.execute("SELECT * FROM raw_contents LIMIT 10").fetchdf()
    logger.info(res.to_string(index=False, max_colwidth=20))

    logger.info("====== View 確認 ======")
    valid_targets = list(PROCESSOR_REGISTRY.keys())
    for target in valid_targets:
        try:
            logger.info(f"====== target view: {target} ======")
            res_view = con.execute(f"SELECT * FROM {target} LIMIT 5").fetchdf()
            logger.info(res_view.to_string(index=False, max_colwidth=20))
        except Exception as e:
            logger.warning(f"View の確認に失敗しました: {e}")

    con.close()


if __name__ == "__main__":
    inspect()
