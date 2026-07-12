import logging
from itertools import islice
from typing import Optional

from src import db
from src.processors import PROCESSOR_REGISTRY

logger = logging.getLogger(__name__)


def run_pipeline_for_target(name: str, db_path: str, limit: Optional[int] = None):
    """メイン処理：将来的な分散処理等への移行を考慮して分離"""
    processor = PROCESSOR_REGISTRY.get(name)
    # mypy対策でNoneチェック
    if processor is None:
        logger.error(f"Processor not found for target: {name}")
        return

    with db.get_connection(db_path) as con:
        # Fetch -> Transform -> Load のオーケストレーション
        dataset = processor.fetch()
        if limit:
            dataset = islice(dataset, limit)

        con.execute("BEGIN")

        db.delete_source_data(con, name)
        db.create_view(con, processor.view_name, processor.view_query)

        count = 0
        for row in dataset:
            processed_row = processor.transform(row)
            if processed_row:
                db.insert_row(con, processed_row)
                count += 1

                if count % 1000 == 0:
                    logger.info(
                        f"====== [{name}] Progress: {count} rows processed... ======"
                    )
        con.execute("COMMIT")
        logger.info(f"====== Finished {name}: {count} rows processed ======")
