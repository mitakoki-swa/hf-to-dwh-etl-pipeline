import duckdb


def analyze():
    con = duckdb.connect()
    # 調査対象のURL
    parquet_url = (
        "hf://datasets/HuggingFaceFW/fineweb-2/data/jpn_Jpan/train/000_00000.parquet"
    )

    print(f"分析開始: {parquet_url}")

    # 1. 最初の1万件を一時テーブルにロード
    con.execute(f"""
        CREATE TEMPORARY TABLE sample_data AS
        SELECT * FROM read_parquet('{parquet_url}')
        LIMIT 10000
    """)

    # 2. 統計の取得
    stats = con.execute("""
        SELECT
            count(*) as total,
            count(*) FILTER (WHERE language IN ('jpn', 'jp', 'ja')) as lang_ok,
            count(*) FILTER (WHERE language_score >= 0.999) as score_ok,
            count(*) FILTER (WHERE length(text) >= 500) as length_ok,
            count(*) FILTER (WHERE text LIKE '%。%') as has_period,
            count(*) FILTER (
                WHERE language IN ('jpn', 'jp', 'ja')
                AND language_score >= 0.99
                AND length(text) >= 500
                AND text LIKE '%。%'
            ) as all_passed
        FROM sample_data
    """).df()

    total = stats["total"][0]
    passed = stats["all_passed"][0]
    dropped = total - passed
    drop_rate = (dropped / total) * 100

    # 3. 結果の表示
    print("\n" + "=" * 40)
    print(f"フィルタリング分析結果 (n={total:,})")
    print("=" * 40)
    print(f"言語判定クリア    : {stats['lang_ok'][0]:>6,} 件")
    print(f"スコア           : {stats['score_ok'][0]:>6,} 件")
    print(f"文字数           : {stats['length_ok'][0]:>6,} 件")
    print("-" * 40)
    print(f"最終通過         : {passed:>6,} 件")
    print(f"ドロップ件数     : {dropped:>6,} 件")
    print(f"ドロップ率       : {drop_rate:>6.2f} %")
    print("=" * 40)


if __name__ == "__main__":
    analyze()
