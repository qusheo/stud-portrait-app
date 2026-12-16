"""Классы темы, работы и результата для предварительного просмотра проекта."""
from .activity import CONTENT, VIDEO
from .catalog import INTEREST_CATEGORIES
from .topic_model import TOPIC_THRESHOLD
from .lexicon import ACTIVITY_NAMES, AUDIO_POSTPRODUCTION_PHRASES, DOCUMENT_PHRASES, PRODUCT_GROUPS, PRODUCT_PHRASES

BOARD_GAMES = frozenset(PRODUCT_GROUPS["teaching"]["Настольная игра"])
GAME_COMPONENTS = frozenset(PRODUCT_GROUPS[CONTENT]["Правила игры"]) | {"разработка правил игры", "разработка содержания игры"}
SPECIFIC_APPS = {"Веб-приложение", "Мобильное приложение"}
SURVEY = "Результаты опроса"
RESEARCH = "Результаты исследования"
GENERAL_RESEARCH = "результаты исследования"


def topic_classes(interests, subjects, product_topics):
    """Если назначение результата известно, одной связи с работой для темы недостаточно."""
    has_purpose = any(score >= TOPIC_THRESHOLD for score in product_topics.values())
    scores = subjects if has_purpose else interests
    return [
        category for category, codes in INTEREST_CATEGORIES.items()
        if any(scores.get(code, 0) >= TOPIC_THRESHOLD for code in codes)
    ]


def _survey(phrases):
    return any(word.startswith(("опрос", "анкетир", "анкетн")) for phrase in phrases for word in phrase.split())


def activity_labels(phrases_by_code):
    """Формы одного действия дают одну подпись. У документов и материалов разные назначения."""
    labels = []
    for code, phrases in sorted(phrases_by_code.items()):
        if code == CONTENT:
            if phrases & DOCUMENT_PHRASES:
                labels.append("Подготовка документов")
                phrases = phrases - DOCUMENT_PHRASES
            if phrases & BOARD_GAMES:
                labels.append("Создание настольных игр")
                phrases = phrases - BOARD_GAMES - GAME_COMPONENTS
            if not phrases:
                continue
        if code == "research_methods" and _survey(phrases):
            labels.append("Проведение опроса")
        elif code == VIDEO and phrases <= AUDIO_POSTPRODUCTION_PHRASES:
            labels.append("Работа со звуком")
        else:
            labels.append(ACTIVITY_NAMES[code])
    return labels


def product_labels(phrases_by_code, alternatives=()):
    """Сохраняем разные результаты одного вида работы, объединяем их синонимы."""
    labels = {}
    for code, phrases in sorted(phrases_by_code.items()):
        for phrase in phrases:
            label = PRODUCT_PHRASES[code][phrase]
            labels.setdefault(label, set()).add(phrase)
    if SURVEY in labels and labels.get(RESEARCH) == {GENERAL_RESEARCH} and RESEARCH not in alternatives:
        del labels[RESEARCH]
    desktop_app = labels.get("Программа", set()) & {"настольное приложение", "десктопное приложение"}
    if (desktop_app or labels.keys() & SPECIFIC_APPS) and "Приложение" not in alternatives:
        labels.pop("Приложение", None)
    if "Настольная игра" in labels and "Правила игры" not in alternatives:
        labels.pop("Правила игры", None)
    return list(labels)
