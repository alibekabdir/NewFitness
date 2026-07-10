from google_fit import get_google_fit_credentials, fetch_today_metrics
from database import save_metrics_to_supabase, get_previous_week_average_weight
from analytics import (
    calculate_activity_ratio,
    calculate_weight_delta,
    generate_fitness_insight,
)


if __name__ == "__main__":
    print("Шаг 1: Авторизация в Google...")
    user_creds = get_google_fit_credentials()

    if not user_creds:
        print("Не удалось получить доступ к Google Fit.")
        raise SystemExit

    print("Шаг 2: Чтение данных из Google Fit...")
    metrics = fetch_today_metrics(user_creds)

    print("Данные из Google Fit:")
    print(metrics)

    print("Шаг 3: Сохранение данных в Supabase...")
    save_metrics_to_supabase(metrics)
    print("Данные сохранены в Supabase.")

    print("Шаг 4: Анализ прогресса...")

    previous_week_average = get_previous_week_average_weight()

    activity_ratio = calculate_activity_ratio(
        metrics.get("calories"),
        metrics.get("weight_kg"),
    )

    weight_delta = calculate_weight_delta(
        metrics.get("weight_kg"),
        previous_week_average,
    )

    insight = generate_fitness_insight(
        activity_ratio,
        weight_delta,
        metrics.get("steps", 0),
    )

    print("Коэффициент активности:", activity_ratio)
    print("Средний вес за прошлую неделю:", previous_week_average)
    print("Изменение веса:", weight_delta)
    print("Вывод:", insight)