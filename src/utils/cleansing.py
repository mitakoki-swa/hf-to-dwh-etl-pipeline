import html
import re

import wikitextparser as wtp


def clean_text_unescape(raw_text) -> str:
    """HTMLエンコードされた特殊文字を本来の文字に戻す関数"""
    clean_text = html.unescape(raw_text)
    return clean_text.strip()


def strip_wikitext(raw_text: str) -> str:
    """Wikipedia特有のマークアップを除去し、プレーンテキストを返す"""
    if not raw_text:
        return ""
    parsed = wtp.parse(raw_text)
    text = parsed.plain_text()
    # 上記でとり切れない「== 歴史 ==」などの「==」を除去
    text = text = re.sub(
        r"^={2,6}\s*(.*?)\s*={2,6}\s*$", r"\1", text, flags=re.MULTILINE
    )
    return text.strip()


def truncate_wikitext_footers(text: str) -> str:
    """Wikipediaのフッターを除去し、プレーンテキストを返す"""
    stop_keywords = [
        "著名な出身者",
        "関連項目",
        "脚注",
        "注釈",
        "出典",
        "参考文献",
        "外部リンク",
        "符号位置",
        "論理記号",
    ]
    pattern = r"(?m)^\s*(?:" + "|".join(stop_keywords) + r")\s*$[\s\S]*"
    return re.sub(pattern, "", text).strip()


def clean_special_placeholders(text: str) -> str:
    """カンマや句読点の繰り返し、空かっこをクレンジングし、プレーンテキストを返す"""
    if not text:
        return ""

    # 1. カッコ内のゴミ（ ( , , ) や ( ) ）を削除
    text = re.sub(r"[（\(\[「『][ \s,、，;；・]*[）\)\]」』]", "", text)

    # 2. 閉じカッコや句点の直前にある不要な記号（、 , ・）とスペースを削除
    text = re.sub(r"[、,・\s]+(?=[）\)]|。)", "", text)

    # 3. 連続する読点・句点を1つに凝縮
    text = re.sub(r"、{2,}", "、", text)
    text = re.sub(r"。{2,}", "。", text)

    # 4. 2個以上のドット（...）や中黒（・・・）を「…」に統合
    text = re.sub(r"\.{2,}", "…", text)
    text = re.sub(r"・{2,}", "…", text)

    return text.strip()


def prepend_title(text: str, title: str) -> str:
    """テキストの先頭にタイトルが欠落している場合タイトルを補完し、プレーンテキストを返す"""
    if not text or not title:
        return text

    if text.startswith(title):
        return text

    if (
        text.startswith(("は、", "は ", "（", "("))
        or title not in text[: len(title) + 5]
    ):
        return f"{title}{text}"

    return text


def clean_decorative_pipes(text: str) -> str:
    """不要なパイプを除去し、プレーンテキストを返す"""
    # 1. 行頭・行末のパイプと空白を削除
    text = re.sub(r"^[| \t]+|[| \t]+$", "", text, flags=re.MULTILINE)

    # 2. 連続するパイプをスペースに変換
    text = re.sub(r"\|{2,}", " ", text)

    return text.strip()


def filter_by_japanese_rate(text, threshold=0.8):
    """
    行単位で日本語含有率を計算、基準に満たない行を除去し、プレーンテキストを返す
    行単位にすることで、文の途中でのブツ切りを防ぐ
    """
    if not text:
        return ""

    jp_pattern = re.compile(r"[ぁ-んァ-ヶ一-龠々〆ヵヶ、。！？ー]")
    lines = text.splitlines()
    valid_lines = []

    for line in lines:
        clean_line = line.strip()
        if not clean_line:
            continue
        jp_chars = len(jp_pattern.findall(clean_line))
        rate = jp_chars / len(clean_line)

        if rate >= threshold:
            valid_lines.append(line)

    return "\n".join(valid_lines)
