from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from analytics import calculate_activity_ratio
from database import load_all_metrics, save_manual_metrics


PAGE_TITLE = "Fitness Dashboard"
DEFAULT_STEP_GOAL = 8000
DEFAULT_ACTIVITY_GOAL = 25
DEFAULT_CALORIE_GOAL = 2200

# Можно заменить на локальный путь, например:
# HERO_IMAGE = "assets/fitness-hero.jpg"
HERO_IMAGE = "https://images.unsplash.com/photo-1517838277536-f5f99be501cd?auto=format&fit=crop&w=1600&q=80"


def prepare_dataframe(rows):
    df = pd.DataFrame(rows)

    if df.empty:
        return df

    df["metric_date"] = pd.to_datetime(df["metric_date"])

    for column in ["weight_kg", "calories_burned", "steps"]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.sort_values("metric_date")

    df["activity_ratio"] = df.apply(
        lambda row: calculate_activity_ratio(
            row.get("calories_burned"),
            row.get("weight_kg"),
        ),
        axis=1,
    )

    return df


def filter_by_period(df, period_label):
    if df.empty or not period_label[0].isdigit():
        return df

    days = int(period_label.split()[0])
    max_date = df["metric_date"].max()
    min_date = max_date - pd.Timedelta(days=days - 1)

    return df[df["metric_date"] >= min_date]


def value_delta(current_value, previous_value):
    if previous_value is None:
        return None

    if pd.isna(current_value) or pd.isna(previous_value):
        return None

    return round(current_value - previous_value, 2)


def latest_and_previous(df):
    latest = df.iloc[-1]
    previous = df.iloc[-2] if len(df) >= 2 else None

    return latest, previous


def calculate_period_trend(df):
    if len(df) < 4:
        return {
            "steps_trend": None,
            "calories_trend": None,
            "weight_trend": None,
        }

    midpoint = len(df) // 2
    first_half = df.iloc[:midpoint]
    second_half = df.iloc[midpoint:]

    def mean_delta(column):
        first = first_half[column].mean()
        second = second_half[column].mean()

        if pd.isna(first) or pd.isna(second):
            return None

        return round(second - first, 2)

    return {
        "steps_trend": mean_delta("steps"),
        "calories_trend": mean_delta("calories_burned"),
        "weight_trend": mean_delta("weight_kg"),
    }


def generate_period_insight(df, step_goal, activity_goal):
    if df.empty:
        return "Пока нет данных для анализа."

    latest = df.iloc[-1]
    latest_steps = latest.get("steps")
    latest_ratio = latest.get("activity_ratio")
    weights = df["weight_kg"].dropna()
    trend = calculate_period_trend(df)

    if pd.isna(latest.get("weight_kg")) or pd.isna(latest.get("calories_burned")):
        return "Данные по активности есть, но для полноценной аналитики не хватает веса или калорий. Добавь их вручную в боковой панели."

    if latest_steps >= step_goal and latest_ratio is not None and latest_ratio >= activity_goal:
        if trend["weight_trend"] is not None and trend["weight_trend"] < 0:
            return "Отличный период: цель по шагам выполнена, активность сильная, вес постепенно снижается."

        return "Активность выглядит уверенно: цель по шагам выполнена, расход энергии относительно веса хороший."

    if latest_steps < step_goal * 0.6:
        return "Последний день заметно ниже цели по шагам. Добавь короткую прогулку или легкую тренировку."

    if len(weights) >= 2:
        weight_change = round(weights.iloc[-1] - weights.iloc[0], 2)

        if weight_change > 0.5 and latest_steps < step_goal:
            return "Вес за период вырос, а шаги ниже цели. Стоит проверить питание и вернуть дневную активность к плану."

    if trend["steps_trend"] is not None and trend["steps_trend"] > 500:
        return "Хороший сдвиг: во второй половине периода средняя активность стала выше."

    return "Период выглядит спокойно. Продолжай копить данные, так тренды будут точнее."


def format_metric(value, suffix="", empty="Нет данных", digits=1):
    if value is None or pd.isna(value):
        return empty

    if digits == 0:
        return f"{int(round(value))}{suffix}"

    return f"{round(value, digits)}{suffix}"


def render_css():
    st.markdown(
        """
        <style>
        .stApp {
            background: #f8fafc;
        }

        [data-testid="stHeader"] {
            background: rgba(255, 255, 255, 0);
        }

        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid rgba(148, 163, 184, 0.28);
            border-radius: 8px;
            padding: 16px;
            box-shadow: 0 12px 30px rgba(15, 23, 42, 0.06);
        }

        div[data-testid="stMetricValue"] {
            font-size: 30px;
            font-weight: 760;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero():
    st.image(HERO_IMAGE, width="stretch")
    st.title(PAGE_TITLE)
    st.caption("Твой личный центр управления формой: активность, вес, калории, цели и тренды в одном месте.")


def render_kpi_cards(latest, deltas):
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Шаги",
            format_metric(latest.get("steps"), digits=0),
            None if deltas["steps"] is None else f"{deltas['steps']:+.0f}",
        )

    with col2:
        st.metric(
            "Калории",
            format_metric(latest.get("calories_burned"), digits=1),
            None if deltas["calories"] is None else f"{deltas['calories']:+.1f}",
        )

    with col3:
        st.metric(
            "Вес",
            format_metric(latest.get("weight_kg"), suffix=" кг", digits=1),
            None if deltas["weight"] is None else f"{deltas['weight']:+.1f} кг",
            delta_color="inverse",
        )

    with col4:
        st.metric(
            "Активность / кг",
            format_metric(latest.get("activity_ratio"), digits=2),
            None if deltas["ratio"] is None else f"{deltas['ratio']:+.2f}",
        )


def render_goal_status(latest, step_goal, calorie_goal, activity_goal):
    steps = latest.get("steps")
    calories = latest.get("calories_burned")
    ratio = latest.get("activity_ratio")

    st.subheader("Сегодня против цели")

    goal_col1, goal_col2, goal_col3 = st.columns(3)

    with goal_col1:
        progress = min(float(steps or 0) / float(step_goal), 1.0) if pd.notna(steps) else 0
        st.metric("Шаги", f"{progress * 100:.0f}%")
        st.progress(progress)

    with goal_col2:
        progress = min(float(calories or 0) / float(calorie_goal), 1.0) if pd.notna(calories) else 0
        st.metric("Калории", f"{progress * 100:.0f}%")
        st.progress(progress)

    with goal_col3:
        progress = min(float(ratio or 0) / float(activity_goal), 1.0) if pd.notna(ratio) else 0
        st.metric("Активность / кг", f"{progress * 100:.0f}%")
        st.progress(progress)


def render_manual_input():
    with st.sidebar:
        st.divider()
        st.subheader("Ручной ввод")

        with st.form("manual_metrics_form"):
            metric_date = st.date_input("Дата", value=date.today())
            weight_kg = st.number_input("Вес, кг", min_value=0.0, max_value=300.0, value=0.0, step=0.1)
            calories_burned = st.number_input("Калории", min_value=0.0, max_value=10000.0, value=0.0, step=50.0)
            steps = st.number_input("Шаги", min_value=0, max_value=100000, value=0, step=100)
            submitted = st.form_submit_button("Сохранить")

        if submitted:
            manual_weight = weight_kg if weight_kg > 0 else None
            manual_calories = calories_burned if calories_burned > 0 else None
            manual_steps = steps if steps > 0 else None

            if manual_weight is None and manual_calories is None and manual_steps is None:
                st.warning("Заполни хотя бы одно поле: вес, калории или шаги.")
            else:
                save_manual_metrics(
                    metric_date=metric_date,
                    weight_kg=manual_weight,
                    calories_burned=manual_calories,
                    steps=manual_steps,
                )
                st.success("Данные сохранены.")
                st.rerun()


def draw_line_chart(df, y_column, title, label, color, goal_value=None, goal_label=None):
    chart = px.line(
        df,
        x="metric_date",
        y=y_column,
        markers=True,
        title=title,
        labels={
            "metric_date": "Дата",
            y_column: label,
        },
    )

    chart.update_traces(line_color=color, marker_color=color, line_width=3)

    if goal_value is not None:
        chart.add_hline(
            y=goal_value,
            line_dash="dash",
            line_color="#64748b",
            annotation_text=goal_label,
            annotation_position="top left",
        )

    chart.update_layout(
        height=370,
        margin=dict(l=20, r=20, t=55, b=20),
        paper_bgcolor="rgba(255,255,255,0)",
        plot_bgcolor="rgba(255,255,255,0)",
    )

    st.plotly_chart(chart, width="stretch")


def draw_bar_chart(df, y_column, title, label, color, goal_value=None, goal_label=None):
    chart = px.bar(
        df,
        x="metric_date",
        y=y_column,
        title=title,
        labels={
            "metric_date": "Дата",
            y_column: label,
        },
    )

    chart.update_traces(marker_color=color)

    if goal_value is not None:
        chart.add_hline(
            y=goal_value,
            line_dash="dash",
            line_color="#64748b",
            annotation_text=goal_label,
            annotation_position="top left",
        )

    chart.update_layout(
        height=370,
        margin=dict(l=20, r=20, t=55, b=20),
        paper_bgcolor="rgba(255,255,255,0)",
        plot_bgcolor="rgba(255,255,255,0)",
    )

    st.plotly_chart(chart, width="stretch")


st.set_page_config(
    page_title=PAGE_TITLE,
    page_icon="📊",
    layout="wide",
)

render_css()
render_hero()

with st.sidebar:
    st.header("Настройки")
    period = st.radio(
        "Период",
        options=["7 дней", "30 дней", "90 дней", "Все данные"],
        index=1,
    )

    st.divider()
    st.caption("Цели")
    step_goal = st.number_input(
        "Шаги в день",
        min_value=1000,
        max_value=30000,
        value=DEFAULT_STEP_GOAL,
        step=500,
    )
    calorie_goal = st.number_input(
        "Калории в день",
        min_value=500,
        max_value=6000,
        value=DEFAULT_CALORIE_GOAL,
        step=100,
    )
    activity_goal = st.number_input(
        "Активность / кг",
        min_value=5,
        max_value=80,
        value=DEFAULT_ACTIVITY_GOAL,
        step=1,
    )

render_manual_input()

rows = load_all_metrics()
df = prepare_dataframe(rows)

if df.empty:
    st.warning("В Supabase пока нет данных. Сначала запусти sync_today.py или добавь данные вручную в боковой панели.")
    st.stop()

filtered_df = filter_by_period(df, period)

if filtered_df.empty:
    st.warning("За выбранный период нет данных.")
    st.stop()

latest, previous = latest_and_previous(filtered_df)

previous_steps = previous.get("steps") if previous is not None else None
previous_calories = previous.get("calories_burned") if previous is not None else None
previous_weight = previous.get("weight_kg") if previous is not None else None
previous_ratio = previous.get("activity_ratio") if previous is not None else None

deltas = {
    "steps": value_delta(latest.get("steps"), previous_steps),
    "calories": value_delta(latest.get("calories_burned"), previous_calories),
    "weight": value_delta(latest.get("weight_kg"), previous_weight),
    "ratio": value_delta(latest.get("activity_ratio"), previous_ratio),
}

render_kpi_cards(latest, deltas)
render_goal_status(latest, step_goal, calorie_goal, activity_goal)

st.subheader("Вывод по периоду")
st.info(generate_period_insight(filtered_df, step_goal, activity_goal))

trend = calculate_period_trend(filtered_df)

st.subheader("Тренд периода")

trend_col1, trend_col2, trend_col3 = st.columns(3)

with trend_col1:
    st.metric(
        "Шаги: Вторая половина периода",
        "Недостаточно данных" if trend["steps_trend"] is None else f"{trend['steps_trend']:+.0f}",
    )

with trend_col2:
    st.metric(
        "Калории: вторая половина периода",
        "Недостаточно данных" if trend["calories_trend"] is None else f"{trend['calories_trend']:+.1f}",
    )

with trend_col3:
    st.metric(
        "Вес: вторая половина периода",
        "Недостаточно данных" if trend["weight_trend"] is None else f"{trend['weight_trend']:+.2f} кг",
        delta_color="inverse",
    )

left_column, right_column = st.columns(2)

with left_column:
    st.subheader("Вес")
    if filtered_df["weight_kg"].notna().any():
        draw_line_chart(filtered_df, "weight_kg", "Вес по дням", "Вес, кг", "#2563eb")
    else:
        st.warning("Пока нет данных по весу.")

with right_column:
    st.subheader("Активность / кг")
    if filtered_df["activity_ratio"].notna().any():
        draw_line_chart(
            filtered_df,
            "activity_ratio",
            "Сожженные калории на 1 кг веса",
            "Калории / кг",
            "#16a34a",
            goal_value=activity_goal,
            goal_label="Цель",
        )
    else:
        st.warning("Пока не хватает данных для коэффициента активности.")

left_column, right_column = st.columns(2)

with left_column:
    st.subheader("Калории")
    if filtered_df["calories_burned"].notna().any():
        draw_bar_chart(
            filtered_df,
            "calories_burned",
            "Сожженные калории по дням",
            "Калории",
            "#f97316",
            goal_value=calorie_goal,
            goal_label="Цель",
        )
    else:
        st.warning("Пока нет данных по калориям.")

with right_column:
    st.subheader("Шаги")
    if filtered_df["steps"].notna().any():
        draw_bar_chart(
            filtered_df,
            "steps",
            "Шаги по дням",
            "Шаги",
            "#0f766e",
            goal_value=step_goal,
            goal_label="Цель",
        )
    else:
        st.warning("Пока нет данных по шагам.")

st.subheader("Средние значения")

avg_col1, avg_col2, avg_col3, avg_col4 = st.columns(4)

with avg_col1:
    st.metric(
        label="Средние шаги",
        value=round(filtered_df["steps"].mean())
        if filtered_df["steps"].notna().any()
        else 0,
    )

with avg_col2:
    st.metric(
        label="Средние калории",
        value=round(filtered_df["calories_burned"].mean(), 1)
        if filtered_df["calories_burned"].notna().any()
        else 0,
    )

with avg_col3:
    st.metric(
        label="Средний вес",
        value=round(filtered_df["weight_kg"].mean(), 1)
        if filtered_df["weight_kg"].notna().any()
        else "Нет данных",
    )

with avg_col4:
    st.metric(
        label="Средняя активность / кг",
        value=round(filtered_df["activity_ratio"].mean(), 2)
        if filtered_df["activity_ratio"].notna().any()
        else "Нет данных",
    )

with st.expander("Показать таблицу данных"):
    st.dataframe(filtered_df, width="stretch")
