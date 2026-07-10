import os
import datetime
from datetime import date

import requests
from dotenv import load_dotenv
from supabase import create_client

from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import google.oauth2.credentials


# 1. Загружаем переменные из .env
load_dotenv()

# 2. Подключаемся к Supabase
supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_KEY"],
)

# 3. Права доступа к Google Fit
# activity.read нужен для шагов и калорий
# body.read нужен для веса
SCOPES = [
    "https://www.googleapis.com/auth/fitness.activity.read",
    "https://www.googleapis.com/auth/fitness.body.read",
]


def get_google_fit_credentials():
    """
    Получаем доступ к Google Fit.

    Если token.json уже есть, используем его.
    Если токен устарел, обновляем.
    Если токена нет, открываем браузер и просим пользователя войти в Google.
    """

    creds = None

    if os.path.exists("token.json"):
        creds = google.oauth2.credentials.Credentials.from_authorized_user_file(
            "token.json",
            SCOPES,
        )

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists("credentials.json"):
                print("❌ Ошибка: файл credentials.json не найден в корне проекта!")
                return None

            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json",
                SCOPES,
            )

            creds = flow.run_local_server(port=0)

        with open("token.json", "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return creds


def get_today_time_range_millis():
    """
    Считаем начало сегодняшнего дня и текущий момент.

    Google Fit API ждет время в миллисекундах.
    Поэтому timestamp умножаем на 1000.
    """

    now = datetime.datetime.now()
    today_start = datetime.datetime(
        year=now.year,
        month=now.month,
        day=now.day,
        hour=0,
        minute=0,
        second=0,
    )

    start_time_millis = int(today_start.timestamp() * 1000)
    end_time_millis = int(now.timestamp() * 1000)

    return start_time_millis, end_time_millis


def fetch_today_metrics(creds):
    """
    Забираем данные за сегодня из Google Fit.

    Возвращаем словарь:
    {
        "steps": 1234,
        "calories": 450.5,
        "weight_kg": 78.2
    }
    """

    start_time_millis, end_time_millis = get_today_time_range_millis()

    url = "https://www.googleapis.com/fitness/v1/users/me/dataset:aggregate"

    headers = {
        "Authorization": f"Bearer {creds.token}",
        "Content-Type": "application/json",
    }

    body = {
        "aggregateBy": [
            {"dataTypeName": "com.google.step_count.delta"},
            {"dataTypeName": "com.google.calories.expended"},
            {"dataTypeName": "com.google.weight"},
        ],
        "bucketByTime": {
            "durationMillis": 86400000,
        },
        "startTimeMillis": start_time_millis,
        "endTimeMillis": end_time_millis,
    }

    response = requests.post(
        url,
        headers=headers,
        json=body,
        timeout=30,
    )

    metrics = {
        "steps": 0,
        "calories": 0.0,
        "weight_kg": None,
    }

    if response.status_code != 200:
        print(f"❌ Ошибка запроса к Google Fit API: {response.status_code}")
        print(response.text)
        return metrics

    data = response.json()

    for bucket in data.get("bucket", []):
        for dataset in bucket.get("dataset", []):
            data_source_id = dataset.get("dataSourceId", "")

            for point in dataset.get("point", []):
                values = point.get("value", [])

                if not values:
                    continue

                value = values[0]

                if "step_count" in data_source_id:
                    metrics["steps"] += value.get("intVal", 0)

                elif "calories" in data_source_id:
                    metrics["calories"] += value.get("fpVal", 0.0)

                elif "weight" in data_source_id:
                    metrics["weight_kg"] = value.get("fpVal")

    return metrics


def save_metrics_to_supabase(metrics: dict):
    """
    Сохраняем данные в Supabase.

    upsert означает:
    - если строки за сегодня еще нет, Supabase создаст ее;
    - если строка за сегодня уже есть, Supabase обновит ее.
    """

    payload = {
        "metric_date": date.today().isoformat(),
        "weight_kg": metrics.get("weight_kg"),
        "calories_burned": metrics.get("calories"),
        "steps": metrics.get("steps"),
    }

    result = (
        supabase.table("user_metrics")
        .upsert(payload, on_conflict="metric_date")
        .execute()
    )

    return result

def calculate_activity_ratio(calories_burned, weight_kg):
    """
    Коэффициент активности = сожженные калории / вес.

    Пример:
    2400 калорий / 80 кг = 30
    """

    if not calories_burned or not weight_kg:
        return None

    return round(calories_burned / weight_kg, 2)


def calculate_weight_delta(current_weight, previous_week_average):
    """
    Сравниваем текущий вес со средним весом за прошлую неделю.
    """

    if current_weight is None or previous_week_average is None:
        return None

    return round(current_weight - previous_week_average, 2)


def generate_fitness_insight(activity_ratio, weight_delta, steps):
    """
    Генерируем текстовый вывод на основе правил.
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


def get_previous_week_average_weight():
    """
    Берем записи за последние 7 дней до сегодняшнего дня
    и считаем средний вес.
    """

    today = date.today()
    week_ago = today - datetime.timedelta(days=7)

    result = (
        supabase.table("user_metrics")
        .select("weight_kg")
        .gte("metric_date", week_ago.isoformat())
        .lt("metric_date", today.isoformat())
        .not_.is_("weight_kg", "null")
        .execute()
    )

    rows = result.data

    if not rows:
        return None

    weights = [
        float(row["weight_kg"])
        for row in rows
        if row.get("weight_kg") is not None
    ]

    if not weights:
        return None

    return round(sum(weights) / len(weights), 2)


if __name__ == "__main__":
    print("🔄 Шаг 1: Авторизация в Google...")
    user_creds = get_google_fit_credentials()

    if user_creds:
        print("📡 Шаг 2: Чтение данных из Google Fit...")
        metrics = fetch_today_metrics(user_creds)

        print("Данные из Google Fit:")
        print(metrics)

        print("💾 Шаг 3: Сохранение данных в Supabase...")
        save_metrics_to_supabase(metrics)
        print("✅ Данные сохранены в Supabase.")

        print("🧠 Шаг 4: Анализ прогресса...")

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