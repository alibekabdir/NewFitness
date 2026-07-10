import os
import datetime

import requests
import google.oauth2.credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request


SCOPES = [
    "https://www.googleapis.com/auth/fitness.activity.read",
    "https://www.googleapis.com/auth/fitness.body.read",
]


def get_google_fit_credentials():
    """
    Получаем доступ к Google Fit.

    credentials.json — это файл OAuth-клиента из Google Cloud.
    token.json — это сохраненный доступ твоего аккаунта после входа через браузер.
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
                print("Ошибка: файл credentials.json не найден.")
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
    Возвращает начало сегодняшнего дня и текущий момент в миллисекундах.

    Google Fit API принимает время именно в миллисекундах.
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
    Забирает из Google Fit данные за сегодня.

    Возвращает обычный словарь:
    {
        "steps": 8000,
        "calories": 2200.5,
        "weight_kg": 78.4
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
        print(f"Ошибка запроса к Google Fit API: {response.status_code}")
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