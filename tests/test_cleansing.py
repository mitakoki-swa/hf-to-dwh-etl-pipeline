import pytest

from src.utils.cleansing import (
    clean_decorative_pipes,
    clean_special_placeholders,
    clean_text_unescape,
    filter_by_japanese_rate,
    prepend_title,
    strip_wikitext,
    truncate_wikitext_footers,
)


class TestCleanTextUnescape:
    def test_clean_text_unescape_entities(self):
        """HTMLエンティティが正しく変換されるか確認"""
        assert clean_text_unescape("&lt;hello&gt;") == "<hello>"
        assert clean_text_unescape("A &amp; B") == "A & B"
        assert clean_text_unescape("&quot;quoted&quot;") == '"quoted"'

    def test_clean_text_unescape_strip(self):
        """前後の空白や改行が削除されるか確認"""
        assert clean_text_unescape("  hello  ") == "hello"
        assert clean_text_unescape("\nnewline\t") == "newline"

    def test_clean_text_unescape_complex(self):
        """複合パターンの確認"""
        input_text = "   &quot;Hello&quot; &amp; Welcome!   "
        expected = '"Hello" & Welcome!'
        assert clean_text_unescape(input_text) == expected

    def test_clean_text_unescape_empty(self):
        """空文字や空白のみの場合の挙動"""
        assert clean_text_unescape("") == ""
        assert clean_text_unescape("   ") == ""


class TestStripWikitext:
    def test_strip_wikitext_basic(self):
        """プレーンテキストはそのまま返るか確認"""
        assert strip_wikitext("これは普通の文章です。") == "これは普通の文章です。"

    def test_strip_wikitext_links(self):
        """内部リンクの記法が除去され、表示文字だけが残るか確認"""
        assert strip_wikitext("[[日本|Japan]]の首都") == "Japanの首都"
        assert strip_wikitext("[[東京都]]") == "東京都"

    def test_strip_wikitext_formatting(self):
        """強調（太字・斜体）のクォートが除去されるか確認"""
        assert strip_wikitext("'''太字'''と''斜体''") == "太字と斜体"

    def test_strip_wikitext_templates(self):
        """テンプレート（{{...}}）が除去されるか確認"""
        assert strip_wikitext("こんにちは{{Cite|url=...}}。") == "こんにちは。"

    def test_strip_wikitext_headings(self):
        """見出し記号（==）が除去されるか確認"""
        assert strip_wikitext("== 概要 ==") == "概要"

    def test_strip_wikitext_complex(self):
        """複数の記法が混在していても正しく処理されるか確認"""
        input_text = "== 歴史 ==\n[[日本]]は'''島国'''である。{{Ref|...}}"
        expected = "歴史\n日本は島国である。"
        assert strip_wikitext(input_text).strip() == expected

    def test_strip_wikitext_empty(self):
        """空文字や None の場合の挙動（実装の if not raw_text に対応）"""
        assert strip_wikitext("") == ""
        assert strip_wikitext(None) == ""


class TestTruncateWikitextFooters:
    @pytest.mark.parametrize(
        ["input_text", "expected"],
        [
            # 1. 基本：改行2個の後にキーワードがあるパターン
            ("生物学は科学です。\n\n脚注\n1. hoge\n2. fuga", "生物学は科学です。"),
            # 2. 空白混じり
            (
                "ピラミッドの歴史。\n  参考文献  \n* 書籍A\n* 書籍B",
                "ピラミッドの歴史。",
            ),
            # 3. 偽陽性チェック
            (
                "この出典によると、エジプトは乾燥している。",
                "この出典によると、エジプトは乾燥している。",
            ),
            # 4. 複数キーワード
            ("本文です。\n\n関連項目\nリンクなど\n\n脚注\n1. ref", "本文です。"),
            # 5. 境界値：先頭にある場合
            ("外部リンク\nhttp://example.com", ""),
            # 6. 改行が1つの場合
            ("一行目\n出典\n二行目（ここは消えるべき）", "一行目"),
            # 7. 空文字
            ("", ""),
            # 8. 実データに近いケース
            (
                "同じ意味に使われる。\n\n脚注\n\n注釈\n\n出典\n\n参考文献 \n J. メイナード=スミス",
                "同じ意味に使われる。",
            ),
        ],
    )
    def test_truncate_wikitext_footers(self, input_text, expected):
        assert truncate_wikitext_footers(input_text) == expected


class TestCleanSpecialPlaceholders:
    @pytest.mark.parametrize(
        ["input_text", "expected"],
        [
            # 1. カッコ内のゴミ（空カッコ等）の削除
            ("ピラミッド（ ; ）は（）。", "ピラミッドは。"),
            # 2. 閉じカッコ直前の読点削除（画像にある「パリ市 (パリし、)」のケース）
            # ※現状のコードの挙動確認用
            (
                "パリ市 (パリし、) はフランスの都市。",
                "パリ市 (パリし) はフランスの都市。",
            ),
            # 3. 半角カンマとスペース（画像にある「アンパサンド (&, )」のケース）
            ("アンパサンド (&, ) は記号。", "アンパサンド (&) は記号。"),
            # 4. 句点直前の読点削除
            ("テストです、。終わり", "テストです。終わり"),
            # 5. 連続する句読点の凝縮
            ("あ、、い。。", "あ、い。"),
            # 6. ドットや中黒の三点リーダー化（画像にある「ポルトガル語・」の関連）
            ("これ...とこれ・・・", "これ…とこれ…"),
            # 7. 複合パターン
            ("（、）生物学（せいぶつがく、）。", "生物学（せいぶつがく）。"),
            # 8. 「」が存在している
            (
                "古代ギリシアの自然学「」にその源がある。",
                "古代ギリシアの自然学にその源がある。",
            ),
        ],
    )
    def test_clean_special_placeholders(self, input_text, expected):
        assert clean_special_placeholders(input_text) == expected


class TestPrependTitle:
    @pytest.mark.parametrize(
        ["title", "text", "expected"],
        [
            # 1. 基本：タイトルが欠落しており、「は、」で始まるケース
            (
                "物理学",
                "は、自然科学の一分野である。",
                "物理学は、自然科学の一分野である。",
            ),
            # 2. 基本：タイトルが欠落しており、「（」で始まるケース
            (
                "生物学",
                "（せいぶつがく）とは、生命を研究する学問。",
                "生物学（せいぶつがく）とは、生命を研究する学問。",
            ),
            # 3. 二重付与防止：すでにタイトルで始まっている場合は何もしない
            (
                "物理学",
                "物理学は、自然科学の一分野である。",
                "物理学は、自然科学の一分野である。",
            ),
            # 4. 包含チェック：タイトルの後に少し文字があっても、タイトルが含まれていれば付与しない
            # 「 '''物理学''' は」のようなケースを想定
            ("物理学", "物理学（physics）は、...", "物理学（physics）は、..."),
            # 5. タイトルが全く含まれていないケース
            (
                "エジプト",
                "ピラミッドが建設された時期は...",
                "エジプトピラミッドが建設された時期は...",
            ),
            # 6. 境界値：空文字の場合（そのまま返る）
            ("物理学", "", ""),
            ("", "は、自然科学の一分野である。", "は、自然科学の一分野である。"),
            # 7. 特殊ケース：半角スペースの「は 」
            (
                "Chemistry",
                "is the scientific study...",
                "Chemistryis the scientific study...",  # title not in text なので結合される
            ),
            ("化学", "は 物質の性質を...", "化学は 物質の性質を..."),
        ],
    )
    def test_prepend_title(self, title, text, expected):
        assert prepend_title(text, title) == expected


class TestCleanDecorativePipes:
    @pytest.mark.parametrize(
        ["input_text", "expected"],
        [
            # 1. 基本：タイトルがパイプで囲まれている
            ("|発売のねらい|", "発売のねらい"),
            # 2. 複数行：行頭にパイプが並んでいる
            ("|1.\n||株式会社リーメントは、", "1.\n株式会社リーメントは、"),
            # 3. 文中の連続パイプ：スペースに置換
            ("重要項目||詳細内容", "重要項目 詳細内容"),
            # 4. 複雑なテンプレートタグ：行頭・行末のパイプのみ削除
            ("| {ALM_YMD} | {ALM_COMMENT} |", "{ALM_YMD} | {ALM_COMMENT}"),
            # 5. 空白混じりの装飾
            ("| \t |  スペースがある行  | |", "スペースがある行"),
            # 6. 境界値：パイプのみの行や文字列
            ("|||", ""),
            (" | | \n | | ", ""),
            # 7. 特殊ケース：複数行にまたがる複雑な装飾
            ("|タイトル|\n||本文1\n||本文2|", "タイトル\n本文1\n本文2"),
            # 8. 空文字
            ("", ""),
        ],
    )
    def test_clean_decorative_pipes(self, input_text, expected):
        assert clean_decorative_pipes(input_text) == expected


class TestFilterByJapaneseRate:
    @pytest.mark.parametrize(
        ["text", "threshold", "expected"],
        [
            # 1. 全て日本語：改行区切りでもそのまま返るべき
            (
                "日本語の文章です。\nこれはテスト用のデータです。",
                0.8,
                "日本語の文章です。\nこれはテスト用のデータです。",
            ),
            # 2. 全て記号/英字：行全体が判定され、空文字になるべき
            ("|| {ALM_YMD}Y/m/d{/ALM_YMD} | {ALM_COMMENT} ||", 0.8, ""),
            # 3. 行単位の検証：1行目が日本語、2行目がゴミ
            # チャンク制とは異なり、行末までを1単位として判定する
            ("こんにちは。\n1234567890", 0.8, "こんにちは。"),
            # 4. 境界値：1行の中で日本語率がちょうど0.5
            # 「あaいb」は 2/4 = 0.5
            ("あaいb", 0.5, "あaいb"),
            # 5. 境界値：しきい値をわずかに下回る行
            (
                "あabc",  # 1/4 = 0.25
                0.3,
                "",
            ),
            # 6. 実践的ケース：行単位処理により、前後の行が完全に残る
            # 以前のエラー（巻き添え）が発生せず、期待値が「あ」50個と「い」50個になる
            (
                "あ" * 50 + "\n <DELETED_TAG_DATA_THAT_IS_LONG> \n" + "い" * 50,
                0.8,
                "あ" * 50 + "\n" + "い" * 50,
            ),
            # 7. 空文字入力
            ("", 0.8, ""),
            # 8. パイプ装飾を含む実践的な行（画像3枚目想定）
            # パイプがあっても日本語率がしきい値を超えていれば残る
            (
                "||株式会社リーメントは、個人情報を遵守いたします。\n| {ALM_LOOP} |",
                0.5,
                "||株式会社リーメントは、個人情報を遵守いたします。",
            ),
        ],
    )
    def test_filter_by_japanese_rate(self, text, threshold, expected):
        assert filter_by_japanese_rate(text, threshold) == expected
