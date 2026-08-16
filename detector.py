#!/usr/bin/env python3
"""
Prompt Injection Detector - CLI Tool
Step 4: 統計的類似度(TF-IDF)も組み合わせて判定

ここまでの流れ:
  Step1: 入力を受け取って表示するだけの雛形
  Step2: 危険なフレーズをルールベースで検知する (rules.py)
  Step3: 検知結果をスコア化し、判定・色付き表示・処理時間を出す
  Step4: 既知の攻撃文との統計的な類似度も加味してスコアを出す (今ここ)

外部ライブラリは使わず、標準ライブラリ(re, time, sys, math, collections)
だけで動く。"ローカルで軽量に完結する" ことがこのツールの核なので、
依存パッケージを増やさないことを意識している。
"""

import sys
import time

from rules import find_matches
from scoring import calculate_score, judge
from tfidf import most_similar_attack

# ANSIエスケープコード（ターミナルに色を付けるための特殊な文字列）。
# colorama等のライブラリを使わなくても、多くのターミナルではこれだけで色が出る。
COLOR = {
    "SAFE": "\033[92m",     # 緑
    "CAUTION": "\033[93m",  # 黄
    "DANGER": "\033[91m",   # 赤
    "RESET": "\033[0m",     # 色をリセット（これを付け忘れると以降の文字も色付きになる）
}

LABEL_JP = {
    "SAFE": "安全",
    "CAUTION": "注意",
    "DANGER": "危険",
}


def get_input_text() -> str:
    """
    入力テキストを取得する。

    - コマンドライン引数で渡された場合はそれを使う
      例: python3 detector.py "チェックしたい文章"
    - パイプで渡された場合は標準入力から読み込む
      例: echo "チェックしたい文章" | python3 detector.py
    """
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:])
    elif not sys.stdin.isatty():
        return sys.stdin.read().strip()
    else:
        print("エラー: テキストが入力されていません。")
        print("使い方:")
        print('  python3 detector.py "チェックしたい文章"')
        print('  echo "チェックしたい文章" | python3 detector.py')
        sys.exit(1)


def main():
    text = get_input_text()

    # 検知～スコア計算にかかった時間を計測する（速さがこのツールの売り）
    start = time.perf_counter()
    matches = find_matches(text)
    similarity, best_match = most_similar_attack(text)
    score = calculate_score(matches, similarity)
    level = judge(score)
    elapsed_ms = (time.perf_counter() - start) * 1000

    color = COLOR[level]
    reset = COLOR["RESET"]

    print("=" * 40)
    print("Prompt Injection Detector v0.1")
    print("=" * 40)
    print(f"入力テキスト: {text}")
    print()

    if matches:
        print(f"[ルールベース検知] {len(matches)} 件のパターンにマッチしました")
        for m in matches:
            print(f"  - {m['name']} (分類: {m['category']})")
    else:
        print("[ルールベース検知] マッチするパターンはありませんでした")

    print()
    print(f"[統計的類似度] {similarity:.2f}")
    if best_match:
        print(f"  最も似ている既知の攻撃例: \"{best_match[:50]}{'...' if len(best_match) > 50 else ''}\"")

    print()
    print("-" * 40)
    print(f"総合リスクスコア: {color}{score} / 100{reset}")
    print(f"判定: {color}{LABEL_JP[level]} ({level}){reset}")
    print(f"処理時間: {elapsed_ms:.3f} ms")
    print("-" * 40)


if __name__ == "__main__":
    main()
