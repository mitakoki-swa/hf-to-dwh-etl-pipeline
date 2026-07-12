import argparse
import logging

from src import db
from src.config import PipelineConfig
from src.pipeline import run_pipeline_for_target
from src.processors import PROCESSOR_REGISTRY

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> PipelineConfig:
    """CLI引数解析：レジストリから有効なターゲットを動的に取得し、実行時パラメータを検証"""
    valid_targets = list(PROCESSOR_REGISTRY.keys())

    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=valid_targets + ["all"], default="all")
    parser.add_argument("--db_path", default="data/pipeline.db")
    parser.add_argument("--limit", type=int, default=None)

    args = parser.parse_args()
    return PipelineConfig(target=args.target, db_path=args.db_path, limit=args.limit)


def main():
    """エントリポイント"""
    args = parse_args()
    target_names = (
        list(PROCESSOR_REGISTRY.keys()) if args.target == "all" else [args.target]
    )

    with db.get_connection(args.db_path) as con:
        db.init_db(con)

    for name in target_names:
        logger.info(f"====== START {name} pipeline ======")
        try:
            run_pipeline_for_target(name, args.db_path, args.limit)
        except Exception as e:
            logger.error(
                f"====== FAILED {name} pipeline: {e}. Data rolled back. ======"
            )
            continue


if __name__ == "__main__":
    main()
