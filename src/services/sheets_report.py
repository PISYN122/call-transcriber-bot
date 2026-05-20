from __future__ import annotations

from pathlib import Path
from src.services.analyzer import CallAnalysis
from src.services.excel_report import parse_call_filename


class SheetsReportWriter:
    """
    Google Sheets-звіт у структурі A:V.
    Останній стовпчик V — Бали.
    Коментар у T фарбується червоним, якщо call_ok=0.
    """

    def __init__(self, sheets_service, spreadsheet_id: str, sheet_name: str = "Лист1"):
        self.sheets = sheets_service
        self.spreadsheet_id = spreadsheet_id
        self.sheet_name = sheet_name
        self._sheet_id_cache: int | None = None

    def append_result(self, audio_path: Path, analysis: CallAnalysis, transcript_link: str = "") -> None:
        meta = parse_call_filename(audio_path.name)
        values = [[
            str(meta["date"] or ""),
            analysis.request_type,
            meta["phone"],
            analysis.branch,
            analysis.manager,
            analysis.intro,
            analysis.body_known,
            analysis.year_known,
            analysis.mileage_known,
            analysis.offered_diagnostics,
            analysis.asked_previous_works,
            analysis.service_date,
            analysis.goodbye,
            analysis.work_type,
            analysis.followed_top100,
            analysis.missing_recommendations,
            analysis.result,
            analysis.manager_score,
            analysis.parts,
            analysis.comment,
            transcript_link,
            "",  # V заповнимо формулою після append
        ]]

        response = self.sheets.spreadsheets().values().append(
            spreadsheetId=self.spreadsheet_id,
            range=f"{self.sheet_name}!A:V",
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body={"values": values},
        ).execute()

        updated_range = response.get("updates", {}).get("updatedRange", "")
        row_number = self._extract_row_number(updated_range)
        if row_number:
            self.sheets.spreadsheets().values().update(
                spreadsheetId=self.spreadsheet_id,
                range=f"{self.sheet_name}!V{row_number}",
                valueInputOption="USER_ENTERED",
                body={"values": [[f"=SUM(F{row_number}:K{row_number},M{row_number},O{row_number})"]]},
            ).execute()
            self._format_row(row_number, bad=(analysis.call_ok == 0))

    def ensure_extra_headers(self) -> None:
        values = [[
            "Дата", "Тип звернення", "Телефон", "Філія", "Менеджер",
            "Привітання / представлення", "Дізнався кузов авто", "Дізнався рік авто",
            "Дізнався пробіг", "Запропонував діагностику", "Уточнив попередні роботи",
            "Дата/час запису", "Коректне прощання", "Тип робіт", "Дотримано рекомендацій",
            "Що не дотримано", "Результат", "Оцінка менеджера, %", "Запчастини",
            "Коментар", "Файл транскрибації", "Бали"
        ]]
        self.sheets.spreadsheets().values().update(
            spreadsheetId=self.spreadsheet_id,
            range=f"{self.sheet_name}!A2:V2",
            valueInputOption="USER_ENTERED",
            body={"values": values},
        ).execute()

    def _extract_row_number(self, updated_range: str) -> int | None:
        import re
        match = re.search(r"![A-Z]+(\d+):", updated_range)
        return int(match.group(1)) if match else None

    def _format_row(self, row_number: int, bad: bool) -> None:
        sheet_id = self._get_sheet_id()
        red = {"red": 1.0, "green": 0.78, "blue": 0.80}
        green = {"red": 0.78, "green": 0.94, "blue": 0.78}
        yellow = {"red": 1.0, "green": 0.95, "blue": 0.80}

        requests = []
        # T comment red/green
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": row_number - 1, "endRowIndex": row_number, "startColumnIndex": 19, "endColumnIndex": 20},
                "cell": {"userEnteredFormat": {"backgroundColor": red if bad else green, "wrapStrategy": "WRAP", "textFormat": {"bold": bad}}},
                "fields": "userEnteredFormat(backgroundColor,wrapStrategy,textFormat)",
            }
        })
        # V points yellow
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": row_number - 1, "endRowIndex": row_number, "startColumnIndex": 21, "endColumnIndex": 22},
                "cell": {"userEnteredFormat": {"backgroundColor": yellow, "textFormat": {"bold": True}}},
                "fields": "userEnteredFormat(backgroundColor,textFormat)",
            }
        })
        # binary columns F:K, M, O
        for col_index in [5, 6, 7, 8, 9, 10, 12, 14]:
            requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": row_number - 1, "endRowIndex": row_number, "startColumnIndex": col_index, "endColumnIndex": col_index + 1},
                    "cell": {"userEnteredFormat": {"horizontalAlignment": "CENTER"}},
                    "fields": "userEnteredFormat(horizontalAlignment)",
                }
            })
        self.sheets.spreadsheets().batchUpdate(spreadsheetId=self.spreadsheet_id, body={"requests": requests}).execute()

    def _get_sheet_id(self) -> int:
        if self._sheet_id_cache is not None:
            return self._sheet_id_cache
        meta = self.sheets.spreadsheets().get(
            spreadsheetId=self.spreadsheet_id,
            fields="sheets(properties(sheetId,title))",
        ).execute()
        for sheet in meta.get("sheets", []):
            props = sheet["properties"]
            if props["title"] == self.sheet_name:
                self._sheet_id_cache = props["sheetId"]
                return self._sheet_id_cache
        raise ValueError(f"Sheet not found: {self.sheet_name}")
