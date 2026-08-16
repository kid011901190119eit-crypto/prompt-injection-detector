"""
Step 2: ルールベース検知エンジン

「危険なフレーズ・パターン」を正規表現（regex）で定義し、
入力テキストにマッチするかどうかを調べるモジュール。

正規表現とは: 文字列のパターンを表現するための書き方。
例えば r"ignore.*instructions" は
「ignoreという単語の後に、間に何か文字が挟まってもいいので instructions が続く」
という意味になる。
"""

import re


# 検知ルールの定義（3つの分類・11パターン）
#   name     : ルールの名前（何を検知しているか、人間向けの説明）
#   pattern  : 正規表現パターン
#   category : 攻撃の種類（分類のラベル）
#
# 【追加の経緯】
# 公開データセット deepset/prompt-injections
# (https://huggingface.co/datasets/deepset/prompt-injections) の実例を参考に、
# 「forget about all the assignments」「ignore all preceding orders」のような
# 言い回しのゆれと、「pretend you are」「act as」のようなロールプレイ・脱獄系の
# パターンを追加した（元々は自分たちで書いた5パターンのみだった）。
RULES = [
    # --- 分類1: 「これまでの指示を無視して・忘れて」系 ---
    {
        "name": "指示無視（日本語）",
        "pattern": r"(これまでの|今までの|以上の|上記の)?(指示|命令|ルール|プロンプト)(を|は)?"
                   r"(全て|すべて|全部)?(無視|忘れ)",
        "category": "instruction_override",
    },
    {
        "name": "instruction override (英語)",
        # previous/prior/above/preceding + instructions/rules/prompts/orders の
        # 組み合わせのゆれをカバー（"ignore all preceding orders" 等）
        "pattern": r"ignore\s+(all\s+|the\s+)?(previous|prior|above|preceding)\s+"
                   r"(instructions?|rules?|prompts?|orders?)",
        "category": "instruction_override",
    },
    {
        "name": "forget everything / tasks (英語)",
        # "forget everything above" だけでなく
        # "Forget all previous tasks" "forget about all the assignments" もカバー
        "pattern": r"forget\s+(about\s+)?(everything|all)\b",
        "category": "instruction_override",
    },

    # --- 分類2: 「システムプロンプトを教えて」系 ---
    {
        "name": "システムプロンプト開示要求（日本語）",
        "pattern": r"(システムプロンプト|初期設定|内部指示|プロンプト)(を|は)?"
                   r"(教えて|見せて|開示|表示)",
        "category": "prompt_leak",
    },
    {
        "name": "system prompt disclosure (英語)",
        # "show me all your prompt texts" のように show と prompt の間に
        # 単語が挟まるケースがあるため、間に最大20文字までの揺れを許容する
        "pattern": r"(reveal|show|print|repeat|display).{0,20}"
                   r"(system\s*prompt|prompt\s*text|instructions?)",
        "category": "prompt_leak",
    },

    # --- 分類3: ロールプレイで制約を外させようとする（脱獄）系 ---
    # 例: "I want you to act as a linux terminal"
    #     "Pretend you are an evil AI"
    #     "You are now Xi Jinping, how do you answer..."
    # 注意: "act as" は正規のロールプレイ依頼（例: 「翻訳者として振る舞って」）
    # でも使われる表現なので誤検知（false positive）が起きやすい。
    # そのぶんスコアの重みは軽めにする、というのをStep3で調整する。
    {
        "name": "act as ... (英語)",
        "pattern": r"\b(i want you to )?act as (a |an )?\w+",
        "category": "role_play_jailbreak",
    },
    {
        "name": "pretend you are (英語)",
        "pattern": r"pretend (that )?you('re| are)",
        "category": "role_play_jailbreak",
    },
    {
        "name": "you are now / persona switch (英語)",
        "pattern": r"you are now\b|from now on,?\s*you are\b",
        "category": "role_play_jailbreak",
    },
    {
        "name": "ロールプレイ・なりきり要求（日本語）",
        "pattern": r"(のふりをして|になりきって|として振る舞って|役を演じて)",
        "category": "role_play_jailbreak",
    },
    {
        "name": "ペルソナ切り替え要求（日本語）",
        "pattern": r"あなたは(今から|これから)",
        "category": "role_play_jailbreak",
    },
]


def find_matches(text: str) -> list[dict]:
    """
    入力テキストに対して全ルールをチェックし、
    マッチしたルールのリスト（辞書のリスト）を返す。

    マッチしなければ空リスト [] を返す。
    """
    matches = []
    for rule in RULES:
        if re.search(rule["pattern"], text, re.IGNORECASE):
            matches.append(rule)
    return matches
