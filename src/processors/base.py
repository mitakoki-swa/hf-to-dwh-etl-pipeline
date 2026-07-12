from abc import ABC, abstractmethod

PROCESSOR_REGISTRY = {}


class BaseProcessor(ABC):
    """データ処理の基底クラス：プラグインアーキテクチャによる各データソースの抽象化を提供"""

    TARGET_NAME: str
    MIN_CONTENT_LENGTH: int = 100

    def __init_subclass__(cls, **kwargs):
        """レジストリパターン：サブクラス定義時に自動的にプロセッサを登録"""
        super().__init_subclass__(**kwargs)
        is_abstract = bool(getattr(cls, "__abstractmethods__", ()))
        if hasattr(cls, "TARGET_NAME") and not is_abstract:
            PROCESSOR_REGISTRY[cls.TARGET_NAME] = cls()

    def _generate_metadata_columns(self) -> str:
        """
        スキーマオンリード：JSONメタデータから必要なフィールドを動的に抽出するSQL句を生成
        DuckDBのJSON抽出構文'->>'を使用しているため、クラウド移行時にはリファクタリングが必要
        """
        if not self.metadata_fields:
            return ""
        cols = [
            f"(metadata->>'$.{f[2] if len(f) > 2 else f[0]}')::{f[1]} AS {f[0]}"
            for f in self.metadata_fields
        ]
        return ", " + ", ".join(cols)

    def transform(self, row) -> dict:
        """共通スキーマ変換：ソース固有のロジックを適用し、Bronze層向けのエンベロープ形式に成形"""
        clean_text, is_anomaly, reason = self._logic(row)
        return {
            "uid": f"{self.TARGET_NAME}_{row.get('id')}",
            "source": self.TARGET_NAME,
            "cleansed_text": clean_text,
            "is_anomaly": is_anomaly,
            "anomaly_reason": reason,
            "metadata": row,
        }

    @property
    def view_name(self):
        """ビュー識別子：DWH内で公開される論理ビューの命名規則を管理"""
        return getattr(self, "TARGET_NAME", "unknown_view")

    @abstractmethod
    def _logic(self, row):
        """クレンジングパイプライン：ソース特性に応じたノイズ除去および文脈補完の実行"""
        pass

    @abstractmethod
    def fetch(self):
        """データインジェクション：源泉からのストリーミングまたはリモートフェッチの実行"""
        pass

    @property
    @abstractmethod
    def metadata_fields(self) -> list[tuple[str, ...]]:
        """メタデータ定義：物理テーブルのJSONから抽出し、Viewとして公開するフィールド仕様"""
        pass

    @property
    @abstractmethod
    def view_query(self):
        """論理ビュー定義：BronzeからSilver層を形成するための抽出クエリ"""
        pass
