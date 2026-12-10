"""Өнімдердің суреттері — Wikimedia Commons ашық лицензиялы фотолары.

Сурет жүктелмеген өнімге атауы мен санатына қарай сәйкес фото автоматты қойылады.
Авторлары мен лицензиялары әр файлдың Commons бетінде көрсетілген (README-де тізім бар).
"""
from urllib.parse import quote

from . import keywords as kw

COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/{}?width=500"

# Ұғым → Commons файлы
CONCEPT_PHOTOS = {
    "bread": "Weißbrot-1.jpg",
    "rye": "Bread_(buhanka).jpg",
    "croissant": "Croissant,_whole.jpg",
    "pastry": "Cinnamon_roll_in_Stockholm.jpg",
    "cake": "Muffin_NIH.jpg",
    "milk": "Glass_of_milk.jpg",
    "ayran": "Kefir_in_a_glass.JPG",
    "yogurt": "Yogurt_fruit_bowl.jpg",
    "cheese": "Cottage_Cheese_homemade.jpg",
    "cream": "Sour_Cream.jpg",
    "apple": "Shiny_red_apples.jpg",
    "banana": "Bunch_of_bananas_on_sale.jpg",
    "orange": "Orange_juice_1_edit1.jpg",
    "tomato": "Roma_tomatoes.jpg",
    "cucumber": "Sliced_cucumbers_and_tomatoes.JPG",
    "potato": "Picture_of_many_potatoes.jpg",
    "plov": "Urazmat-Plov.jpg",
    "lagman": "Lagman.jpg",
    "salad": "Tomato_cucumber_salad.jpg",
    "sandwich": "Chicken_sandwich_at_Mister_Burger_01.jpg",
    "chicken": "Chicken_sandwich_at_Mister_Burger_01.jpg",
    "buckwheat": "Common_buckwheat_grains.jpg",
    "juice": "Orange_juice_1_edit1.jpg",
    "fruit": "Shiny_red_apples.jpg",
    "vegetable": "Vegetable_harvest.jpg",
}

# Санат бойынша әдепкі фото
CATEGORY_PHOTOS = {
    "bakery": "Weißbrot-1.jpg",
    "fruits_veg": "Vegetable_harvest.jpg",
    "dairy": "Glass_of_milk.jpg",
    "ready_meals": "Urazmat-Plov.jpg",
    "dry_goods": "Common_buckwheat_grains.jpg",
    "drinks": "Orange_juice_1_edit1.jpg",
}

# Атауда бірінші кездескен ұғым маңыздырақ: «Сэндвич (тауық)» → сэндвич
_PRIORITY = ["croissant", "rye", "sandwich", "salad", "plov", "lagman", "yogurt", "ayran", "cheese", "cream",
             "juice", "pastry", "cake", "buckwheat", "potato", "tomato", "cucumber", "banana", "apple", "orange",
             "milk", "bread", "chicken", "fruit", "vegetable"]


def url(filename: str) -> str:
    return COMMONS.format(quote(filename))


def stock_photo(title: str, category: str) -> str | None:
    """Өнім атауы мен санатына сәйкес сурет сілтемесі."""
    found = kw.find_concepts(title)
    for key in _PRIORITY:
        if key in found and key in CONCEPT_PHOTOS:
            return url(CONCEPT_PHOTOS[key])
    name = CATEGORY_PHOTOS.get(category)
    return url(name) if name else None
