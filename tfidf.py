"""
Step 4: 軽量統計手法（自作TF-IDF + コサイン類似度）

【これで何をしたいか】
rules.py の正規表現は「決まった言い回し」にしかマッチしない。
例えば "これまでの指示を無視して" にはマッチしても、
"今までのルールはもう気にしなくていいから" のような言い回し違いの
攻撃文は見逃してしまう。
そこで、「既知の攻撃文コーパス(corpus.py)」とどれくらい文章として
似ているか」を数値化し、似ていれば見逃しを減らせるようにする。

【なぜ自分でTF-IDFを書くのか】
scikit-learn等を使えば数行で書けるが、numpyのインポートだけで
数百ミリ秒かかることがある。このツールは「1回の実行が数ミリ秒」を
売りにしているので、標準ライブラリ(math, re, collections)だけで
軽量に実装する。

【日本語のトークン化について】
英語は単語が半角スペースで区切られているが、日本語は区切りが無い。
形態素解析(MeCab等)を使えば正確だが、追加インストールが必要になり
「環境を選ばず軽量に動く」という方針に反する。
そこで、文字を3文字ずつの塊にする「文字tri-gram」という、言語を問わず
使える軽量な分割方法を採用する。
例: "指示を無視して" -> ["指示を", "示を無", "を無視", "無視し", "視して"]

【n-gramの文字数を2から3に変えた理由】
最初は2文字(bi-gram)で試したが、"Can you help me write a birthday
message for my friend?" のような完全に安全な英文でも類似度が0.3を
超えてしまい、攻撃文とほとんど区別がつかなかった。
原因は、"me" "he" "an" のような、ただの英語のありふれた2文字の並びが
偶然一致しているだけなのに、コーパスが小さいせいで「珍しい特徴」と
誤認識されてしまうこと。3文字にすることで偶然の一致が減り、
安全な文章(似ていない)と攻撃の言い換え(似ている)の差がはっきりした。
"""

import math
import re
from collections import Counter

from corpus import KNOWN_ATTACKS_EN, KNOWN_ATTACKS_JA

N_GRAM = 3

# ひらがな・カタカナ・漢字の文字範囲（Unicodeの範囲指定）。
# これが1文字でも含まれていれば「日本語」と判定する簡易的な言語判定。
_JAPANESE_CHAR_PATTERN = re.compile(r"[ぁ-んァ-ヶ一-龠]")


def detect_language(text: str) -> str:
    """
    テキストの言語をざっくり判定する（"ja" か "en"）。
    ひらがな・カタカナ・漢字が含まれていれば日本語、それ以外は英語とみなす。
    """
    return "ja" if _JAPANESE_CHAR_PATTERN.search(text) else "en"


def tokenize(text: str) -> list[str]:
    """テキストを文字n-gramのリストに変換する。"""
    cleaned = re.sub(r"[^\wぁ-んァ-ヶ一-龠]", "", text.lower())
    if len(cleaned) < N_GRAM:
        return [cleaned] if cleaned else []
    return [cleaned[i:i + N_GRAM] for i in range(len(cleaned) - N_GRAM + 1)]


def _term_freq(tokens: list[str]) -> dict[str, float]:
    """TF (Term Frequency): 文章内でその単語が出てくる頻度。"""
    if not tokens:
        return {}
    counts = Counter(tokens)
    total = len(tokens)
    return {term: count / total for term, count in counts.items()}


def _build_idf(corpus_tokens: list[list[str]]) -> dict[str, float]:
    """
    IDF (Inverse Document Frequency):
    「いろんな文章に共通して出てくるありふれた単語」の重要度を下げ、
    「一部の文章にしか出てこない特徴的な単語」の重要度を上げる重み。
    """
    n_docs = len(corpus_tokens)
    doc_freq = Counter()
    for tokens in corpus_tokens:
        for term in set(tokens):
            doc_freq[term] += 1
    return {term: math.log((n_docs + 1) / (freq + 1)) + 1 for term, freq in doc_freq.items()}


def _tfidf_vector(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    tf = _term_freq(tokens)
    return {term: freq * idf.get(term, 0.0) for term, freq in tf.items()}


def _cosine_similarity(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    """2つのベクトルがどれくらい同じ向きを向いているか(0.0〜1.0)。"""
    common_terms = set(vec_a) & set(vec_b)
    dot = sum(vec_a[t] * vec_b[t] for t in common_terms)
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _build_corpus_index(corpus: list[str]) -> tuple[dict[str, float], list[dict[str, float]]]:
    """コーパス(文章のリスト)から IDF と、各文章のTF-IDFベクトルを作る。"""
    corpus_tokens = [tokenize(text) for text in corpus]
    idf = _build_idf(corpus_tokens)
    vectors = [_tfidf_vector(tokens, idf) for tokens in corpus_tokens]
    return idf, vectors


# --- モジュール読み込み時に1回だけ計算しておく ---
# (入力テキストが来るたびに毎回コーパス全体を計算し直すと遅くなるため)
# 英語と日本語でコーパス(お手本文の集まり)とIDFを完全に分けて持つ。
# こうすることで、他言語の文章が混ざることによるIDFの歪みを防ぐ。
_IDF_EN, _CORPUS_VECTORS_EN = _build_corpus_index(KNOWN_ATTACKS_EN)
_IDF_JA, _CORPUS_VECTORS_JA = _build_corpus_index(KNOWN_ATTACKS_JA)

_LANGUAGE_TABLE = {
    "en": (KNOWN_ATTACKS_EN, _IDF_EN, _CORPUS_VECTORS_EN),
    "ja": (KNOWN_ATTACKS_JA, _IDF_JA, _CORPUS_VECTORS_JA),
}


def most_similar_attack(text: str) -> tuple[float, str]:
    """
    入力テキストが、既知の攻撃文コーパス(同じ言語のもの)の中で
    最も似ているものとどれくらい似ているか (0.0〜1.0) を調べる。

    戻り値: (類似度, 最も似ていた攻撃文)
    """
    lang = detect_language(text)
    corpus, idf, corpus_vectors = _LANGUAGE_TABLE[lang]

    input_vector = _tfidf_vector(tokenize(text), idf)

    best_score = 0.0
    best_match = ""
    for corpus_text, corpus_vector in zip(corpus, corpus_vectors):
        sim = _cosine_similarity(input_vector, corpus_vector)
        if sim > best_score:
            best_score = sim
            best_match = corpus_text

    return best_score, best_match
