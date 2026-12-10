"""Сәйкестендіру алгоритмі (AI бөлімі).

Екі бағыт:
1. score_offer_for_user — сатып алушыға / ұйымға қай ұсынысты бірінші көрсету керек.
2. score_recipient — дүкен жариялаған өнімге қай ұйым ең лайық алушы.

Екеуі де 0–100 шамасындағы балл және қысқа себеп (reason) қайтарады.
Салмақтарды осы файлда ғана өзгертіңіз — backend роутерлері тек осы функцияларды шақырады.
"""

# ---- 1. Пайдаланушыға ұсыныс таңдау ----
W_CATEGORY = 30      # пайдаланушының санатына сәйкес
W_DISTANCE = 30      # жақындық (әр км үшін −3)
W_URGENT = 15        # 6 сағаттан аз қалды
W_FREE_CHARITY = 25  # тегін + қайырымдылық ұйымы
W_FREE = 15          # тегін
W_DISCOUNT = 30      # жеңілдік үлесіне көбейтіледі


def score_offer_for_user(*, category, price, old_price, km, hours_left, user_categories, user_org_type):
    """Бір ұсыныстың пайдаланушыға қаншалықты сай екенін бағалайды.

    Қайтарады: (score: float, reason: str)
    """
    disc = (1 - price / old_price) if old_price else 0
    score, why = 0.0, []
    if user_categories and category in user_categories:
        score += W_CATEGORY
        why.append("сіздің санатыңыз")
    score += max(0.0, W_DISTANCE - km * 3)
    if km <= 2:
        why.append("өте жақын")
    if hours_left <= 6:
        score += W_URGENT
        why.append("тез алу керек")
    if price == 0:
        score += W_FREE_CHARITY if user_org_type == "charity" else W_FREE
        why.append("тегін")
    elif disc >= 0.3:
        score += disc * W_DISCOUNT
        why.append(f"−{round(disc * 100)}%")
    return score, ", ".join(why[:3]) or "жақын маңда"


# ---- 2. Өнімге ықтимал алушыларды таңдау ----
R_CATEGORY = 50   # ұйым бұл санатты қабылдайды
R_DISTANCE = 40   # радиус ішіндегі жақындық
R_CHARITY = 10    # қайырымдылық қорына басымдық


def score_recipient(*, offer_category, recipient_categories, km, radius_km, org_type):
    """Ұйымның осы өнімді алуға қаншалықты сай екенін бағалайды.

    Қайтарады: (score: float, category_match: bool)
    """
    match = (not recipient_categories) or offer_category in recipient_categories
    score = (
        (R_CATEGORY if match else 0)
        + max(0.0, R_DISTANCE - km * (R_DISTANCE / radius_km))
        + (R_CHARITY if org_type == "charity" else 0)
    )
    return round(score, 1), match
