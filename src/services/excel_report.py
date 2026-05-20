from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from src.services.analyzer import CallAnalysis


RED_FILL = PatternFill(fill_type="solid", fgColor="FFC7CE")
GREEN_FILL = PatternFill(fill_type="solid", fgColor="C6EFCE")
HEADER_FILL = PatternFill(fill_type="solid", fgColor="D9EAF7")
GROUP_FILL = PatternFill(fill_type="solid", fgColor="1F4E78")
YELLOW_FILL = PatternFill(fill_type="solid", fgColor="FFF2CC")
WHITE_FONT = Font(color="FFFFFF", bold=True)
RED_FONT = Font(color="9C0006", bold=True)


def parse_call_filename(file_name: str) -> dict:
    name = Path(file_name).name
    pattern = r"(?P<date>\d{4}-\d{2}-\d{2})[_\s-]?(?P<time>\d{2}[-:]\d{2})?[_\s-]?(?P<phone>\+?\d{9,13})?"
    match = re.search(pattern, name)
    if not match:
        return {"date": "", "time": "", "phone": "", "direction": ""}

    date_value = match.group("date") or ""
    try:
        date_value = datetime.strptime(date_value, "%Y-%m-%d").date()
    except Exception:
        pass

    phone = match.group("phone") or ""
    if phone.startswith("0") and len(phone) == 10:
        phone = "38" + phone

    return {
        "date": date_value,
        "time": (match.group("time") or "").replace("-", ":"),
        "phone": phone,
        "direction": "",
    }


class ExcelReportWriter:
    """
    Генерує новий звіт, схожий на вихідну таблицю.
    Оцінки 1/0 видно окремими колонками, коментар проблемного дзвінка червоний,
    останній стовпчик — Бали.
    """

    def __init__(self, template_path: Path, output_path: Path, sheet_name: str = "Лист1"):
        self.template_path = Path(template_path)
        self.output_path = Path(output_path)
        self.sheet_name = sheet_name

    def append_results(self, rows: Iterable[tuple[Path, CallAnalysis, Path]]) -> Path:
        rows = list(rows)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        wb = Workbook()
        ws = wb.active
        ws.title = "Звіт розмов"

        self._build_header(ws)

        start_row = 3
        for idx, (audio_path, analysis, transcript_path) in enumerate(rows, start=start_row):
            meta = parse_call_filename(audio_path.name)

            values = [
                meta["date"],                    # A Дата
                analysis.request_type,            # B Тип звернення
                meta["phone"],                   # C Телефон
                analysis.branch,                  # D Філія
                analysis.manager,                 # E Менеджер
                analysis.intro,                   # F 1/0
                analysis.body_known,              # G 1/0
                analysis.year_known,              # H 1/0
                analysis.mileage_known,           # I 1/0
                analysis.offered_diagnostics,     # J 1/0
                analysis.asked_previous_works,    # K 1/0
                analysis.service_date,            # L Дата/час запису
                analysis.goodbye,                 # M 1/0
                analysis.work_type,               # N Тип робіт
                analysis.followed_top100,         # O 1/0
                analysis.missing_recommendations, # P Не дотримано
                analysis.result,                  # Q Результат
                analysis.manager_score,           # R Оцінка менеджера 0-100
                analysis.parts,                   # S Запчастини
                analysis.comment,                 # T Коментар
                str(transcript_path),             # U Файл транскрибації
                f"=SUM(F{idx}:K{idx},M{idx},O{idx})",  # V Бали — останній стовпчик
            ]

            for col_idx, value in enumerate(values, start=1):
                cell = ws.cell(row=idx, column=col_idx, value=value)
                cell.border = self._border()
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

            ws[f"A{idx}"].number_format = "yyyy-mm-dd"
            ws[f"T{idx}"].alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            ws[f"U{idx}"].alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

            # Виділяємо оцінки 1/0
            for col in [6, 7, 8, 9, 10, 11, 13, 15]:
                score_cell = ws.cell(row=idx, column=col)
                score_cell.fill = GREEN_FILL if score_cell.value == 1 else RED_FILL
                score_cell.font = Font(bold=True)

            # Коментар червоний, якщо дзвінок не ОК
            comment_cell = ws[f"T{idx}"]
            if analysis.call_ok == 0:
                comment_cell.fill = RED_FILL
                comment_cell.font = RED_FONT
            else:
                comment_cell.fill = GREEN_FILL

            ws[f"V{idx}"].fill = YELLOW_FILL
            ws[f"V{idx}"].font = Font(bold=True)

        self._format_sheet(ws, total_rows=len(rows) + 2)
        wb.save(self.output_path)
        return self.output_path

    def _build_header(self, ws) -> None:
        ws.merge_cells("A1:E1")
        ws["A1"] = "Основна інформація"
        ws.merge_cells("F1:O1")
        ws["F1"] = "Оцінки менеджера 1/0"
        ws.merge_cells("P1:V1")
        ws["P1"] = "Результат, коментар і підрахунок"

        for cell_addr in ["A1", "F1", "P1"]:
            cell = ws[cell_addr]
            cell.fill = GROUP_FILL
            cell.font = WHITE_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = self._border()

        headers = [
            "Дата",
            "Тип звернення",
            "Телефон",
            "Філія",
            "Менеджер",
            "Привітання / представлення",
            "Дізнався кузов авто",
            "Дізнався рік авто",
            "Дізнався пробіг",
            "Запропонував діагностику",
            "Уточнив попередні роботи",
            "Дата/час запису",
            "Коректне прощання",
            "Тип робіт",
            "Дотримано рекомендацій",
            "Що не дотримано",
            "Результат",
            "Оцінка менеджера, %",
            "Запчастини",
            "Коментар",
            "Файл транскрибації",
            "Бали",
        ]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=2, column=col_idx, value=header)
            cell.fill = HEADER_FILL
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = self._border()

    def _format_sheet(self, ws, total_rows: int) -> None:
        ws.freeze_panes = "A3"
        ws.auto_filter.ref = f"A2:V{max(total_rows, 3)}"
        ws.row_dimensions[1].height = 26
        ws.row_dimensions[2].height = 55

        widths = {
            "A": 13, "B": 24, "C": 18, "D": 16, "E": 18,
            "F": 18, "G": 18, "H": 18, "I": 16, "J": 22, "K": 24,
            "L": 20, "M": 18, "N": 30, "O": 22, "P": 40,
            "Q": 18, "R": 18, "S": 16, "T": 60, "U": 45, "V": 12,
        }
        for col, width in widths.items():
            ws.column_dimensions[col].width = width

        for row in range(3, total_rows + 1):
            ws.row_dimensions[row].height = 60

        for col in range(1, 23):
            ws.cell(row=2, column=col).border = self._border()

    @staticmethod
    def _border() -> Border:
        thin = Side(style="thin", color="B7B7B7")
        return Border(left=thin, right=thin, top=thin, bottom=thin)
