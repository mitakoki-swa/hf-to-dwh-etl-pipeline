import duckdb
import pytest

from src.db import (
    create_view,
    delete_source_data,
    init_db,
    insert_row,
)
from src.main import PipelineConfig, main
from src.processors import (
    FinewebProcessor,
    WikipediaProcessor,
)


class TestDatabaseIntegration:
    """データベース層の結合テスト：DuckDBの永続化、冪等性、およびビュー定義の正確性を検証"""

    @pytest.fixture
    def con(self):
        """テストごとに独立したメモリ上のDB接続を提供するフィクスチャ"""
        # メモリ上で接続
        conn = duckdb.connect(":memory:")
        init_db(conn)
        yield conn
        conn.close()

    def test_init_db_creates_table(self, con):
        """init_db が正しいスキーマでテーブルを作成するか確認"""
        table_info = con.execute("PRAGMA table_info('raw_contents')").fetchall()
        column_names = [info[1] for info in table_info]

        expected_columns = [
            "uid",
            "source",
            "cleansed_text",
            "is_anomaly",
            "anomaly_reason",
            "metadata",
            "created_at",
        ]
        for col in expected_columns:
            assert col in column_names

    def test_insert_row_and_idempotency(self, con):
        """データ挿入と、重複UID時の『REPLACE』ロジックを確認"""
        test_data = {
            "uid": "wiki_001",
            "source": "wikipedia",
            "cleansed_text": "テストテキスト",
            "is_anomaly": False,
            "metadata": '{"id": "001"}',
        }

        # 1. 初回挿入
        insert_row(con, test_data)
        res = con.execute("SELECT count(*) FROM raw_contents").fetchone()[0]
        assert res == 1

        # 2. 同じUIDで内容を変えて挿入（REPLACEの確認）
        test_data["cleansed_text"] = "更新済みテキスト"
        insert_row(con, test_data)
        res_after = con.execute(
            "SELECT cleansed_text FROM raw_contents WHERE uid='wiki_001'"
        ).fetchone()[0]
        assert res_after == "更新済みテキスト"
        # 件数は増えていないはず
        assert con.execute("SELECT count(*) FROM raw_contents").fetchone()[0] == 1

    def test_delete_source_data(self, con):
        """指定したソースのデータのみが削除されるか確認"""
        insert_row(con, {"uid": "w1", "source": "wikipedia", "cleansed_text": "a"})
        insert_row(con, {"uid": "f1", "source": "fineweb", "cleansed_text": "b"})
        # 実行：wikipedia だけ消す
        delete_source_data(con, "wikipedia")

        wiki_count = con.execute(
            "SELECT count(*) FROM raw_contents WHERE source='wikipedia'"
        ).fetchone()[0]
        fine_count = con.execute(
            "SELECT count(*) FROM raw_contents WHERE source='fineweb'"
        ).fetchone()[0]
        # 他のソースは影響を受けないこと
        assert wiki_count == 0
        assert fine_count == 1

    def test_create_view(self, con):
        """Viewが正常に作成され、クエリが実行できるか確認"""
        insert_row(con, {"uid": "w1", "source": "wikipedia", "cleansed_text": "hello"})

        view_query = "SELECT uid, cleansed_text FROM raw_contents"
        create_view(con, "test_view", view_query)

        res = con.execute("SELECT * FROM test_view").fetchone()
        assert res[0] == "w1"
        assert res[1] == "hello"


class TestProcessorIntegration:
    """プロセッサ・DB統合テスト：クレンジングロジック適用後、メタデータが正しくJSONから各カラムへ投影されるか検証"""

    @pytest.fixture
    def con(self):
        """テストごとに独立したメモリ上のDB接続を提供するフィクスチャ"""
        import duckdb

        conn = duckdb.connect(":memory:")
        init_db(conn)
        yield conn
        conn.close()

    def test_wikipedia_processor_end_to_end(self, con):
        """Wikipedia E2Eテスト：マークアップ除去、タイトル補完、およびView経由のメタデータ抽出の整合性を確認"""
        processor = WikipediaProcessor()

        sample_row = {
            "id": "wiki_123",
            "title": "人工知能",
            "text": "人工知能（じんこうちのう）とは、コンピュータ... "
            + ("あ" * 550),  # 500文字以上のダミー
            "url": "https://ja.wikipedia.org/wiki/AI",
        }

        data = processor.transform(sample_row)
        insert_row(con, data)

        create_view(con, processor.view_name, processor.view_query)

        # 検証：Viewからメタデータが正しく抜けているか
        res = con.execute(
            f"SELECT text, title, url, source_id FROM {processor.view_name}"
        ).fetchone()

        assert "人工知能" in res[0]  # prepend_title の結果
        assert res[1] == "人工知能"  # metadata->>title
        assert res[2].startswith("https")  # metadata->>url
        assert res[3] == "wiki_123"  # metadata->>id (source_id)

    def test_fineweb_processor_end_to_end(self, con):
        """Fineweb E2Eテスト：メタデータの型キャスト（DOUBLE）や日本語純度フィルタ適用後の保存状態を確認"""
        processor = FinewebProcessor()

        sample_row = {
            "id": "fw_999",
            "text": "これはFineWebのテストデータです。",
            "language": "jpn",
            "language_score": 0.9995,
            "top_langs": "jpn,eng",
        }

        data = processor.transform(sample_row)
        insert_row(con, data)

        create_view(con, processor.view_name, processor.view_query)

        res = con.execute(
            f"SELECT language_score, language FROM {processor.view_name}"
        ).fetchone()

        assert isinstance(res[0], float)  # DOUBLE型として抽出されているか
        assert res[0] == 0.9995
        assert res[1] == "jpn"


class TestMainPipeline:
    """全体オーケストレーションテスト：外部ソースをモック化し、エントリーポイントからDBコミットまでの全ライフサイクルを確認"""

    def test_full_pipeline_run_all(self, mocker):
        """全ターゲット実行テスト：Registryを介した複数ソースの並行処理およびエラーハンドリングの正常性を検証"""
        mock_config = PipelineConfig(target="all", db_path=":memory:", limit=1)
        mocker.patch("src.main.parse_args", return_value=mock_config)

        mock_wiki_data = [
            {
                "id": "w_1",
                "title": "Test Wiki",
                "text": "Wiki content",
                "url": "http://w.com",
            }
        ]
        mocker.patch.object(
            WikipediaProcessor, "fetch", return_value=iter(mock_wiki_data)
        )

        mock_fw_data = [
            {
                "id": "f_1",
                "text": "Fine content",
                "language": "ja",
                "language_score": 1.0,
            }
        ]
        mocker.patch.object(FinewebProcessor, "fetch", return_value=iter(mock_fw_data))

        try:
            main()
        except Exception as e:
            pytest.fail(f"Pipeline crashed with error: {e}")
