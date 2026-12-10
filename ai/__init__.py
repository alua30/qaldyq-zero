"""Qaldyq Zero — AI бөлімі (Камила).

Backend осы пакетті былай қолданады:
    import ai                      -> ai.analyze_image(...), ai.parse_offer_text(...), ai.chat(...)
    from ai import keywords        -> іздеу синонимдері
    from ai import matching        -> сәйкестендіру алгоритмі
    from ai.photos import stock_photo
    from ai import router          -> /api/ai/* endpoint-тері
"""
from .core import analyze_image, chat, parse_offer_text  # noqa: F401
