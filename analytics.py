import pandas as pd


def calculate_activity_ratio(calories_burned, weight_kg):
    """
    Коэффициент активности = сожженные калории / вес.
    """

    if calories_burned is None or weight_kg is None:
        return None

    if pd.isna(calories_burned) or pd.isna(weight_kg):
        return None

    if weight_kg == 0:
        return None

    return round(calories_burned / weight_kg, 2)


def calculate_weight_delta(current_weight, previous_week_average):
    """
    Разница между текущим весом и средним весом за прошлую неделю.
    """

    if current_weight is None or previous_week_average is None:
        return None

    return round(current_weight - previous_week_average, 2)


def generate_fitness_insight(activity_ratio, weight_delta, steps):
    """
    Генерирует простой текстовый вывод на основе правил.
    """

    if activity_ratio is None:
        return "Недостаточно данных для анализа: нет веса или калорий."

    if weight_delta is None:
        return "Активность рассчитана, но пока не хватает истории веса за прошлую неделю."

    if activity_ratio >= 30 and weight_delta < 0 and steps >= 8000:
        return "Отличный тренд: активность высокая, вес снижается, прогресс идет в нужную сторону."

    if activity_ratio >= 25 and weight_delta <= 0:
        return "Хороший тренд: активность достаточная, вес стабилен или немного снижается."

    if activity_ratio < 20 and weight_delta > 0:
        return "Активность просела, а вес вырос. Стоит добавить движения или пересмотреть питание."

    if steps < 5000:
        return "Сегодня мало шагов. Даже короткая прогулка поможет улучшить дневной баланс."

    if weight_delta > 0:
        return "Вес немного вырос. Это не обязательно плохо, но стоит посмотреть тренд за несколько дней."

    return "Данные выглядят стабильно. Продолжай наблюдать за трендом."