def is_sufficient_length(text: str, min_len: int) -> bool:
    """テキストが指定された最小長を満たしているか判定する"""
    return len(text) >= min_len
