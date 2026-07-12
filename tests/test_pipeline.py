import duckdb
import pytest

from src import db
from src.pipeline import run_pipeline_for_target


class TestPipelineUnit:
    """run_pipeline_for_target の原子性と永続性を検証"""

    def test_run_pipeline_for_target_success(self, mocker, tmp_path):
        """正常終了時にデータが正しく永続化されていることを確認"""
        # 一時的なDBファイルを作成
        db_path = str(tmp_path / "test_success.db")
        target = "wikipedia"

        with duckdb.connect(db_path) as con:
            db.init_db(con)

        # モックデータ
        mock_data = [
            {"id": "wiki_1", "title": "Test", "text": "Content", "url": "http"}
        ]
        mocker.patch(
            "src.processors.WikipediaProcessor.fetch", return_value=iter(mock_data)
        )

        # 実行
        run_pipeline_for_target(target, db_path, limit=1)

        # 【Assertion】: 実際にDBを繋ぎ直して中身を確認
        with duckdb.connect(db_path) as con:
            res = con.execute(
                "SELECT count(*) FROM raw_contents WHERE source='wikipedia'"
            ).fetchone()
            assert res[0] == 1, "データが1件登録されていること"

            # Viewが作成されているかも確認
            view_exists = con.execute(
                "SELECT count(*) FROM information_schema.views WHERE table_name = 'wikipedia'"
            ).fetchone()
            assert view_exists[0] == 1, "Viewが作成されていること"

    def test_run_pipeline_rollback_on_failure(self, mocker, tmp_path):
        """エラー発生時にトランザクションがロールバックされ、中身が空のままであることを確認"""
        db_path = str(tmp_path / "test_rollback.db")
        target = "wikipedia"

        # 1. 最初にDBを初期化しておく（src.db.init_db がある想定）
        with duckdb.connect(db_path) as con:
            db.init_db(con)

        # 2. transform で意図的に例外を投げるようにモック
        mocker.patch(
            "src.processors.WikipediaProcessor.transform",
            side_effect=RuntimeError("Simulated DB Error"),
        )
        mocker.patch(
            "src.processors.WikipediaProcessor.fetch",
            return_value=iter([{"id": "err", "text": "error"}]),
        )

        # 3. 実行
        with pytest.raises(RuntimeError):
            run_pipeline_for_target(target, db_path)

        # 【Assertion】: ロールバックされてデータが0件であることを確認
        with duckdb.connect(db_path) as con:
            count = con.execute("SELECT count(*) FROM raw_contents").fetchone()[0]
            assert count == 0, (
                "エラー発生時はロールバックされ、データが登録されていないこと"
            )
