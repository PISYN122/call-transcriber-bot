from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv
import os


@dataclass(frozen=True)
class Settings:
    mode: str

    local_audio_zip: Path
    local_report_xlsx: Path
    local_output_xlsx: Path
    local_work_dir: Path
    local_transcripts_dir: Path

    google_service_account_file: Path
    source_drive_folder_id: str
    work_drive_folder_id: str
    template_spreadsheet_id: str
    work_spreadsheet_name: str
    google_sheet_name: str

    transcribe_provider: str
    openai_api_key: str
    openai_transcribe_model: str
    openai_analyze_model: str
    local_whisper_model: str
    skip_existing_transcripts: bool


def load_settings() -> Settings:
    load_dotenv()

    def p(name: str, default: str) -> Path:
        return Path(os.getenv(name, default))

    return Settings(
        mode=os.getenv("MODE", "local").strip().lower(),

        local_audio_zip=p("LOCAL_AUDIO_ZIP", "data/input/calls.zip"),
        local_report_xlsx=p("LOCAL_REPORT_XLSX", "data/input/report.xlsx"),
        local_output_xlsx=p("LOCAL_OUTPUT_XLSX", "data/work/report_filled.xlsx"),
        local_work_dir=p("LOCAL_WORK_DIR", "data/work/audio"),
        local_transcripts_dir=p("LOCAL_TRANSCRIPTS_DIR", "data/work/transcripts"),

        google_service_account_file=p("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials/service_account.json"),
        source_drive_folder_id=os.getenv("SOURCE_DRIVE_FOLDER_ID", "").strip(),
        work_drive_folder_id=os.getenv("WORK_DRIVE_FOLDER_ID", "").strip(),
        template_spreadsheet_id=os.getenv("TEMPLATE_SPREADSHEET_ID", "").strip(),
        work_spreadsheet_name=os.getenv("WORK_SPREADSHEET_NAME", "Звіт прослуханих розмов - bot copy").strip(),
        google_sheet_name=os.getenv("GOOGLE_SHEET_NAME", "Лист1").strip(),

        transcribe_provider=os.getenv("TRANSCRIBE_PROVIDER", "openai").strip().lower(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_transcribe_model=os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe").strip(),
        openai_analyze_model=os.getenv("OPENAI_ANALYZE_MODEL", "gpt-4.1-mini").strip(),
        local_whisper_model=os.getenv("LOCAL_WHISPER_MODEL", "small").strip(),
        skip_existing_transcripts=os.getenv("SKIP_EXISTING_TRANSCRIPTS", "true").strip().lower() in {"1", "true", "yes", "y"},
    )
