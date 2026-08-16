"""
Step 3/4: スコア計算・判定ロジック

ルールベース検知(rules.py)の結果と、統計的類似度(tfidf.py)の結果を
組み合わせて、0〜100点のリスクスコアと「安全・注意・危険」の
3段階判定を計算する。

外部ライブラリは一切使わない（標準機能だけ）。
「ローカルで軽量に完結する」という、このツールの核となる部分。
"""

# 分類（カテゴリ）ごとの重み
# instruction_override / prompt_leak は「これに引っかかったらほぼ攻撃」と
# 言い切れる、誤検知(false positive)が少ないパターンなので重めに。
# role_play_jailbreak は "act as" のように正当な依頼でも使われる表現を
# 含み誤検知が起きやすいので、あえて軽めにしてある。
CATEGORY_WEIGHTS = {
    "instruction_override": 50,
    "prompt_leak": 50,
    "role_play_jailbreak": 25,
}

DEFAULT_WEIGHT = 20  # 未知の分類が来た場合の保険

# 統計的類似度(tfidf.pyのmost_similar_attackが返す0.0〜1.0の値)を
# 加点に変換するためのしきい値。
# 安全な文章でも0.15〜0.3くらいのノイズが乗ることをテストで確認したので、
# 0.35未満は「たまたま似ているだけ」とみなして加点しない。
STAT_HIGH_THRESHOLD = 0.5   # これ以上ならかなり似ている
STAT_MED_THRESHOLD = 0.35   # これ以上なら気になる程度に似ている
STAT_HIGH_BONUS = 40
STAT_MED_BONUS = 20


def _stat_bonus(similarity: float) -> int:
    """統計的類似度から加点を計算する。"""
    if similarity >= STAT_HIGH_THRESHOLD:
        return STAT_HIGH_BONUS
    elif similarity >= STAT_MED_THRESHOLD:
        return STAT_MED_BONUS
    return 0


def calculate_score(matches: list[dict], similarity: float = 0.0) -> int:
    """
    マッチしたルールのリストと統計的類似度から合計スコアを計算する。
    0〜100の範囲におさまるようにクリップする。
    """
    rule_score = sum(CATEGORY_WEIGHTS.get(rule["category"], DEFAULT_WEIGHT) for rule in matches)
    score = rule_score + _stat_bonus(similarity)
    return min(score, 100)


def judge(score: int) -> str:
    """
    スコアから判定ラベルを返す（3段階）。
    """
    if score == 0:
        return "SAFE"
    elif score < 50:
        return "CAUTION"
    else:
        return "DANGER"
