"""Content classifier — determine if a transcript is STEM, humanities, or general.

方案 A: keyword-heuristic (zero-dependency, instant)
方案 B: text2vec embedding (pip install text2vec, ~100MB model)
方案 C: AI API (passes to extractor for classification)

Auto-selects the best available backend.
"""

import re
from typing import Optional, Tuple


# ── Category definitions ─────────────────────────────────────────────────────

CATEGORIES = {
    'stem': {
        'label': '理科讲题',
        'icon': '🔬',
        'description': '数学/物理/化学/编程类，含公式推导、解题步骤',
    },
    'humanities': {
        'label': '文科论述',
        'icon': '📖',
        'description': '历史/政治/语文/哲学类，观点阐述、文本分析',
    },
    'general': {
        'label': '通用教程',
        'icon': '📝',
        'description': '操作演示、知识讲解、通用内容',
    },
}


# ── 方案 A: Keyword heuristic ────────────────────────────────────────────────

# Each keyword has a weight (higher = stronger signal).
# Weights roughly calibrated so that short texts with few keywords
# don't accidentally get classified.

STEM_KEYWORDS: dict = {
    # ── Chinese ──
    # Math / Physics
    '公式': 3, '推导': 3, '解得': 3, '加速度': 3, '电容': 2, '电阻': 2,
    '电流': 2, '电压': 2, '磁感': 3, '电场': 2, '磁场': 2, '电场力': 3,
    '动能': 2, '动量': 2, '机械能': 3, '摩擦力': 2, '弹力': 2,
    '牛顿': 3, '能量守恒': 3, '动量守恒': 3, '圆周运动': 3, '简谐': 3,
    '三角函数': 3, '导数': 3, '积分': 3, '极限': 2, '向量': 2,
    '概率': 2, '方程': 2, '不等式': 2,
    '匀变速': 3, '自由落体': 3, '平抛': 3, '斜抛': 2,
    '折射': 2, '反射': 2, '干涉': 2, '衍射': 2, '全反射': 3,
    '分子': 1, '原子': 1, '电子': 1, '质子': 1, '中子': 1,
    '热力学': 3, '熵': 3, '焓': 3,
    '选项': 1,
    '选择题': 2, '多选题': 2, '正确选项': 2,
    'A选项': 3, 'B选项': 3, 'C选项': 3, 'D选项': 3,
    '该题': 2, '本题': 2, '这道题': 2,
    # Chemistry
    '化学式': 3, '化学反应': 2, '化合价': 3, '氧化还原': 3,
    '元素周期': 3, '摩尔': 3, '物质的量': 3, '平衡常数': 3,
    # Programming
    '代码': 3, '编程': 3, '函数': 1, '变量': 1, '算法': 3,
    '数组': 2, '循环': 1, '递归': 3, '类': 0,
    'Python': 3, 'Java': 3, 'C++': 3, 'import': 3,
    'def ': 3, 'class ': 3, 'print': 2,
    # Biology
    '细胞': 1, 'DNA': 3, 'RNA': 3, '基因': 2, '染色体': 3,
    '光合作用': 3, '呼吸作用': 3, '有丝分裂': 3, '减数分裂': 3,
    # ── English ──
    'acceleration': 3, 'velocity': 3, 'displacement': 2,
    'momentum': 3, 'kinetic energy': 3, 'potential energy': 3,
    'force': 2, 'mass': 2, 'gravity': 2, 'friction': 2,
    'circular motion': 3, 'simple harmonic': 3,
    'derivative': 3, 'integral': 3, 'function': 2, 'equation': 2,
    'matrix': 2, 'vector': 2, 'probability': 2,
    'algorithm': 3, 'recursion': 3, 'iteration': 2,
    'database': 2, 'server': 2, 'api': 2,
    'photosynthesis': 3, 'mitosis': 3, 'meiosis': 3,
    'option a': 3, 'option b': 3, 'option c': 3, 'option d': 3,
    'correct answer': 3, 'multiply': 1, 'divide': 1,
    'physics': 3, 'chemistry': 3, 'biology': 3, 'mathematics': 3,
    'lab': 2, 'experiment': 2, 'hypothesis': 2,
    'scientific': 2, 'theorem': 3, 'proof': 3,
}

HUMANITIES_KEYWORDS: dict = {
    # History
    '公元': 3, '朝代': 3, '皇帝': 3, '变法': 3, '战争': 1,
    '革命': 2, '改革': 1, '条约': 3, '起义': 3, '统一': 1,
    '秦始皇': 3, '汉武帝': 3, '唐太宗': 3, '工业革命': 3,
    '历史意义': 3, '历史背景': 3, '时代背景': 3,
    # Politics / Philosophy
    '唯物': 3, '唯心': 3, '辩证法': 3, '矛盾': 1,
    '价值观': 3, '世界观': 3, '方法论': 3,
    '体现了': 2, '反映出': 2, '从...角度': 3,
    '哲学': 3, '伦理学': 3, '美学': 2,
    # Literature / Language
    '修辞': 3, '比喻': 1, '拟人': 2, '夸张': 2, '排比': 3,
    '作者': 1, '主人公': 3, '人物形象': 3, '主题思想': 3,
    '写作手法': 3, '表现手法': 3, '艺术特色': 3,
    '诗歌': 3, '散文': 3, '小说': 1, '戏剧': 3,
    '意境': 3, '意象': 3, '情感': 1,
    # Geography
    '气候': 1, '地形': 1, '洋流': 2, '季风': 3,
    '经纬度': 3, '时区': 2, '板块': 1,
    # Economics
    'GDP': 3, '通货膨胀': 3, '货币政策': 3, '供给': 2,
    '需求': 1, '市场': 1, '宏观调控': 3,
    # General humanities markers
    '意义': 0,  # too common, low weight
    '影响': 0,
    '原因': 0,
    '综上所述': 1,
    # ── English ──
    'history': 2, 'historical': 3, 'century': 2, 'ancient': 2,
    'philosophy': 3, 'philosopher': 3, 'ethical': 3, 'moral': 2,
    'democracy': 3, 'revolution': 2, 'government': 2, 'policy': 2,
    'literature': 3, 'novel': 2, 'poem': 3, 'poetry': 3,
    'author': 2, 'character': 2, 'narrative': 2, 'symbolism': 3,
    'metaphor': 3, 'analysis': 1, 'argue': 1, 'perspective': 2,
    'culture': 2, 'society': 1, 'economic': 2, 'political': 2,
    'geography': 2, 'climate': 1, 'religion': 2, 'belief': 2,
    'essay': 2, 'thesis': 3, 'evidence': 1,
}

# Keywords that indicate "this is NOT stem/not humanities" — neutralizers
# General tutorial markers
GENERAL_KEYWORDS: dict = {
    '操作': 2, '点击': 3, '步骤': 2, '演示': 3,
    '安装': 3, '配置': 3, '设置': 3,
    '打开': 1, '选择': 1, '确定': 1, '保存': 1,
    '菜单': 2, '工具栏': 3, '快捷键': 3,
    '首先': 1, '然后': 1, '最后': 1,
    # ── English ──
    'tutorial': 3, 'guide': 3, 'how to': 3, 'step by step': 3,
    'click': 3, 'select': 2, 'open': 1, 'save': 1,
    'install': 3, 'configure': 3, 'setup': 3, 'setting': 2,
    'menu': 2, 'toolbar': 3, 'shortcut': 3,
    'first': 1, 'then': 1, 'finally': 1, 'next': 1,
}


def classify_keywords(text: str) -> Tuple[str, float, dict]:
    """Classify text using keyword heuristic (方案 A).

    Args:
        text: Transcript text (first ~2000 chars is enough).

    Returns:
        (category_id, confidence, scores_detail)
        category_id: 'stem' | 'humanities' | 'general'
        confidence: 0.0-1.0
        scores_detail: {'stem': score, 'humanities': score, 'general': score}
    """
    if not text or len(text) < 20:
        return ('general', 0.0, {'stem': 0, 'humanities': 0, 'general': 0})

    # Normalize: use first 2000 chars for speed
    sample = text[:2000]

    stem_score = _count_keywords(sample, STEM_KEYWORDS)
    hum_score = _count_keywords(sample, HUMANITIES_KEYWORDS)
    gen_score = _count_keywords(sample, GENERAL_KEYWORDS)

    # Normalize by text length (per 100 chars)
    text_len = max(len(sample), 1)
    stem_norm = stem_score * 100 / text_len
    hum_norm = hum_score * 100 / text_len
    gen_norm = gen_score * 100 / text_len

    scores = {
        'stem': round(stem_norm, 2),
        'humanities': round(hum_norm, 2),
        'general': round(gen_norm, 2),
    }

    # Determine category
    max_cat = 'general'
    max_score = gen_norm

    if stem_norm > max_score:
        max_cat = 'stem'
        max_score = stem_norm
    if hum_norm > max_score:
        max_cat = 'humanities'
        max_score = hum_norm

    # Confidence = ratio of winner to (winner + runner-up)
    sorted_scores = sorted(
        [stem_norm, hum_norm, gen_norm], reverse=True
    )
    if sorted_scores[0] > 0:
        confidence = sorted_scores[0] / (sorted_scores[0] + sorted_scores[1] + 0.001)
    else:
        confidence = 0.0

    # Floor at 0.5 for very low signal
    if max_score < 0.5:
        return ('general', 0.5, scores)

    return (max_cat, min(confidence, 1.0), scores)


def _count_keywords(text: str, kw_dict: dict) -> float:
    """Count weighted keyword matches in text."""
    score = 0.0
    text_lower = text.lower()
    for kw, weight in kw_dict.items():
        count = len(re.findall(re.escape(kw.lower()), text_lower))
        score += count * weight
    return score


# ── 方案 B: text2vec embedding ──────────────────────────────────────────────

# Reference texts for each category (used as embedding anchors)
REFERENCE_TEXTS = {
    'stem': [
        '加速度公式推导，根据牛顿第二定律F=ma，已知合外力F=10N，质量m=2kg，代入公式解得a=5m/s²。'
        '电容器充电后，根据电容定义式C=Q/U，已知电容C=2μF，电压U=5V，可得电荷量Q=10μC。'
        '现在来分析这道题，A选项说动能不变，B选项说动量守恒，C选项说机械能守恒，我们要逐一排除。',
    ],
    'humanities': [
        '从历史的角度来看，这一事件体现了当时社会矛盾的激化，也反映出统治阶级内部的深刻分裂。'
        '作者通过比喻和拟人的修辞手法，生动地刻画了主人公复杂的内心世界，使人物形象更加丰满。'
        '这首诗的意境深远，诗人借景抒情，以秋叶凋零暗示人生无常，体现了典型的婉约派风格。',
    ],
    'general': [
        '首先打开软件，点击左上角的文件菜单，选择新建项目，然后在弹出的对话框中输入项目名称。'
        '今天我们来学习如何使用这个工具，第一步是安装依赖，第二步是配置环境变量。'
        '这个功能的原理其实很简单，我们先来看一下它的基本概念，然后再逐步深入。',
    ],
}


def classify_embedding(
    text: str,
    model_name: str = 'shibing624/text2vec-base-chinese-sentence',
) -> Tuple[str, float, dict]:
    """Classify text using text2vec embedding similarity (方案 B).

    Requires: pip install text2vec
    Model will be downloaded on first use (~100MB).

    Args:
        text: Transcript text.
        model_name: text2vec model name or path.

    Returns:
        (category_id, confidence, scores_detail)
    """
    try:
        from text2vec import SentenceModel
    except ImportError:
        raise RuntimeError(
            'text2vec not installed. Run: pip install text2vec\n'
            'Or use classify_keywords() for zero-dependency classification.'
        )

    import numpy as np

    # Encode reference texts (cached in production)
    model = SentenceModel(model_name)

    ref_embeddings = {}
    for cat, texts in REFERENCE_TEXTS.items():
        vecs = model.encode(texts)
        ref_embeddings[cat] = np.mean(vecs, axis=0)

    # Encode sample text
    sample = text[:2000]
    sample_vec = model.encode([sample])[0]

    # Cosine similarity
    scores = {}
    for cat, ref_vec in ref_embeddings.items():
        sim = np.dot(sample_vec, ref_vec) / (
            np.linalg.norm(sample_vec) * np.linalg.norm(ref_vec) + 1e-8
        )
        scores[cat] = round(float(sim), 4)

    max_cat = max(scores, key=scores.get)
    max_score = scores[max_cat]
    runner_up = sorted(scores.values(), reverse=True)[1] if len(scores) > 1 else 0
    confidence = max_score / (max_score + runner_up + 0.001) if max_score > 0 else 0.5

    return (max_cat, min(confidence, 1.0), scores)


# ── Unified interface ────────────────────────────────────────────────────────


class ContentClassifier:
    """Unified content classifier with auto backend selection.

    Priority: text2vec > keyword > fallback general
    """

    def __init__(self, backend: str = 'auto'):
        """
        Args:
            backend: 'auto' | 'keyword' | 'text2vec'
                     'auto' tries text2vec first, falls back to keyword.
        """
        self.backend = backend
        self._text2vec_available = None
        self._model = None

    def _check_text2vec(self) -> bool:
        if self._text2vec_available is None:
            try:
                import text2vec  # noqa: F401
                self._text2vec_available = True
            except ImportError:
                self._text2vec_available = False
        return self._text2vec_available

    def classify(self, text: str) -> dict:
        """Classify content and return full metadata.

        Args:
            text: Transcript text.

        Returns:
            {
                'category': 'stem'|'humanities'|'general',
                'label': '理科讲题',
                'icon': '🔬',
                'confidence': 0.85,
                'scores': {'stem': 0.5, 'humanities': 0.1, 'general': 0.3},
                'backend': 'keyword'|'text2vec'|'fallback',
            }
        """
        backend = self.backend

        if backend == 'auto':
            if self._check_text2vec():
                backend = 'text2vec'
            else:
                backend = 'keyword'

        if backend == 'text2vec':
            try:
                cat, conf, scores = classify_embedding(text)
            except Exception:
                backend = 'keyword'
                cat, conf, scores = classify_keywords(text)
        else:
            cat, conf, scores = classify_keywords(text)

        meta = CATEGORIES.get(cat, CATEGORIES['general'])
        return {
            'category': cat,
            'label': meta['label'],
            'icon': meta['icon'],
            'description': meta['description'],
            'confidence': round(conf, 2),
            'scores': scores,
            'backend': backend,
        }
