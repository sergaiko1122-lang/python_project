"""Анализ CSV-логов веб-сервера."""

import csv
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from decorators import execution_timer
from exceptions import EmptyFileError, InvalidCSVFormatError, LogAnalyzerError

logger = logging.getLogger(__name__)

DAY_LABELS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")

REQUIRED_COLUMNS = {"timestamp", "url", "status_code"}
STATUS_COLORS = {
    "2": "#0F4C75", "3": "#4B8EBE", "4": "#96C4F2", "5": "#FFFFFF",
}

#0F4C75, #4B8EBE, #96C4F2, #FFFFFF голубые цвета
# Sage and Stone — #9EA894, #D9D7C4, #E8E6E0, #F5F5F5

def iter_valid_rows(file_path):
    """Читает CSV и обрабатывает"""
    with open(file_path, "r", encoding="utf-8", newline="") as csv_file:
        file = csv.DictReader(csv_file)
        missing = REQUIRED_COLUMNS - set(file.fieldnames or [])
        if missing:
            raise InvalidCSVFormatError(missing)

        for row in file:
            status = (row.get("status_code") or "").strip()
            url = (row.get("url") or "").strip()
            if not url or not status.isdigit():
                continue
            yield {
                "timestamp": row.get("timestamp", ""),
                "url": url,
                "status_code": int(status),
                "response_size": row.get("response_size") or 0,
            }


class LogAnalyzer:

    def __init__(self, file_path):
        self.file_path = Path(file_path)
        self.df = None

    def _require_data(self) -> pd.DataFrame:
        if self.df is None:
            raise LogAnalyzerError("данные не загружены, вызовите load_data()")
        return self.df

    @execution_timer
    def load_data(self) -> int:
        file = pd.DataFrame(list(iter_valid_rows(self.file_path)))

        if file.empty:
            raise EmptyFileError("в файле нет ни одной валидной строки")

        file["timestamp"] = pd.to_datetime(file["timestamp"], errors="coerce")
        file = file.dropna(subset=["timestamp"])

        if file.empty:
            raise EmptyFileError("не удалось разобрать ни одной метки времени")

        file["status_code"] = file["status_code"].astype(int)
        file["response_size"] = (
            pd.to_numeric(file["response_size"], errors="coerce")
            .fillna(0)
            .astype(int)
        )

        self.df = file.set_index("timestamp").sort_index()
        return len(self.df)

    def get_top_urls(self, top_n: int = 5) -> pd.Series:
        return self._require_data()["url"].value_counts().head(top_n)

    def get_status_distribution(self) -> pd.Series:
        return self._require_data()["status_code"].value_counts().sort_index()

    def get_error_rate(self) -> float:
        codes = self._require_data()["status_code"].to_numpy()
        return float(np.mean(codes >= 400))

    def get_hourly_load(self) -> pd.Series:
        return self._require_data().resample("h").size()

    def get_size_percentile(self, q: float = 95.0) -> float:
        sizes = self._require_data()["response_size"].to_numpy()
        return float(np.percentile(sizes, q))

    def build_summary(self, top_n: int = 5) -> str:
        df = self._require_data()
        p95 = self.get_size_percentile()
        lines = [
            "📊 Экспресс-аудит лога",
            f"Всего запросов: {len(df)}",
            f"Период: {df.index.min():%d.%m %H:%M} — {df.index.max():%d.%m %H:%M}",
            f"Уникальных URL: {df['url'].nunique()}",
            f"Доля ошибок (4xx/5xx): {self.get_error_rate():.1%}",
            f"95-й перцентиль размера ответа: {p95:.0f} Б", # Что бы определить были ли аномальные случаи
            # Например если был загружен слишком большой файл а все остальные мелкие
            "",
            f"Топ-{top_n} популярных URL:",
        ]
        top = self.get_top_urls(top_n).items()
        lines.extend(
            f"{i}. {url} — {count}"
            for i, (url, count) in enumerate(top, 1)
        )
        peak = self.get_hourly_load().idxmax()
        lines.extend(["", f"Пик нагрузки: {peak:%d.%m %H:00}"])
        return "\n".join(lines)

    @execution_timer
    def plot_status_codes(self, save_path) -> Path:
        """Диаграмма"""
        counts = self.get_status_distribution().drop(index=200, errors="ignore")
        values = counts.to_numpy()
        total = int(values.sum())
        colors = [
            STATUS_COLORS.get(str(code)[0], "#9e9e9e") for code in counts.index
        ]

        fig, ax = plt.subplots(figsize=(max(8.0, 0.6 * len(counts) + 2), 5))
        bars = ax.bar(counts.index.astype(str), values, color=colors,
                      edgecolor="#4a4a4a", linewidth=0.5)

        ax.bar_label(
            bars,
            labels=[f"{v}\n{v / total:.1%}" for v in values],
            padding=2, fontsize=8,
        )

        ax.set(title="Распределение HTTP-статусов",
               xlabel="Статус", ylabel="Количество запросов")
        ax.set_ylim(0, values.max() * 1.18)
        ax.grid(axis="y", linestyle="--", alpha=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="x", rotation=45 if len(counts) > 8 else 0)

        plt.tight_layout()
        plt.savefig(save_path, dpi=120)
        plt.close()

        return Path(save_path)

    @staticmethod
    def _day_labels(df: pd.DataFrame) -> list[str]:
        labels = list(DAY_LABELS)
        start, end = df.index.min().normalize(), df.index.max().normalize()
        if (end - start).days < 7:
            for ts in df.index.normalize().unique():
                labels[ts.dayofweek] = f"{DAY_LABELS[ts.dayofweek]} {ts:%d.%m}"
        return labels
    # Тепловая карта
    @execution_timer
    def plot_activity_heatmap(self, save_path):
        df = self._require_data()

        table = (
            df.groupby([df.index.dayofweek, df.index.hour]).size()
            .unstack(fill_value=0)
            .reindex(index=range(7), columns=range(24), fill_value=0)
        )
        data = table.to_numpy()
        vmax = data.max() or 1

        fig, ax = plt.subplots(figsize=(11, 4.8))
        im = ax.imshow(data, aspect="auto", cmap="YlOrRd")
        ax.set_xticks(range(24), labels=[f"{h:02d}" for h in range(24)])
        ax.set_yticks(range(7), labels=self._day_labels(df))

        for i in range(7):
            for j in range(24):
                if data[i, j]:
                    color = "white" if data[i, j] > 0.55 * vmax else "black"
                    ax.text(j, i, str(data[i, j]), ha="center", va="center",
                            fontsize=5.5, color=color)

        fig.colorbar(im, ax=ax, label="Запросов за час")
        ax.set(title="Интенсивность запросов: день недели × час",
               xlabel="Час суток", ylabel="День")
        plt.tight_layout()
        plt.savefig(save_path, dpi=120)
        plt.close()


