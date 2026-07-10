import os
import datetime
from datetime import date

from dotenv import load_dotenv
from supabase import create_client


load_dotenv()

supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_KEY"],
)


def save_metrics_to_supabase(metrics: dict):
    """
    Сохраняет данные за сегодняшний день в таблицу user_metrics.

    upsert означает:
    если запись за сегодня уже есть — обновить;
    если записи нет — создать.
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


def save_manual_metrics(metric_date, weight_kg=None, calories_burned=None, steps=None):
    """
    Saves metrics entered manually from the Dashboard.
    If a row for this date already exists, Supabase updates it.
    """

    payload = {
        "metric_date": metric_date.isoformat(),
    }

    if weight_kg is not None:
        payload["weight_kg"] = weight_kg

    if calories_burned is not None:
        payload["calories_burned"] = calories_burned

    if steps is not None:
        payload["steps"] = steps

    result = (
        supabase.table("user_metrics")
        .upsert(payload, on_conflict="metric_date")
        .execute()
    )

    return result


def load_all_metrics():
    """
    Загружает всю историю из Supabase для Dashboard.
    """

    result = (
        supabase.table("user_metrics")
        .select("*")
        .order("metric_date", desc=False)
        .execute()
    )

    return result.data


def get_previous_week_average_weight():
    """
    Считает средний вес за последние 7 дней, не включая сегодняшний день.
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
