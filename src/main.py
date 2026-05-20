from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from tqdm import tqdm

from src.config import load_settings
from src.services.analyzer import CallAnalyzer
from src.services.drive_client import DriveClient
from src.services.excel_report import ExcelReportWriter
from src.services.google_auth import build_google_services
from src.services.sheets_report import SheetsReportWriter
from src.services.transcriber import Transcriber


AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".webm"}


def main() -> None:
    settings = load_settings()

    transcriber = Transcriber(
        provider=settings.transcribe_provider,
        openai_api_key=settings.openai_api_key,
        openai_model=settings.openai_transcribe_model,
        local_model=settings.local_whisper_model,
    )
    analyzer = CallAnalyzer(
        openai_api_key=settings.openai_api_key,
        model=settings.openai_analyze_model,
    )

    if settings.mode == "local":
        run_local(settings, transcriber, analyzer)
    elif settings.mode == "google":
        run_google(settings, transcriber, analyzer)
    else:
        raise ValueError("MODE must be local або google")


def run_local(settings, transcriber: Transcriber, analyzer: CallAnalyzer) -> None:
    audio_files = prepare_local_audio(settings.local_audio_zip, settings.local_work_dir)
    results = []

    for audio_path in tqdm(audio_files, desc="Processing local calls"):
        transcript_path = settings.local_transcripts_dir / f"{audio_path.stem}.txt"
        transcript_path.parent.mkdir(parents=True, exist_ok=True)

        if settings.skip_existing_transcripts and transcript_path.exists():
            transcript = transcript_path.read_text(encoding="utf-8")
        else:
            transcript = transcriber.transcribe(audio_path)
            transcript_path.write_text(transcript, encoding="utf-8")

        analysis = analyzer.analyze(transcript, file_name=audio_path.name)
        results.append((audio_path, analysis, transcript_path))

    writer = ExcelReportWriter(
        template_path=settings.local_report_xlsx,
        output_path=settings.local_output_xlsx,
        sheet_name="Лист1",
    )
    output = writer.append_results(results)

    print(f"Done. Processed calls: {len(results)}")
    print(f"Output report: {output}")


def run_google(settings, transcriber: Transcriber, analyzer: CallAnalyzer) -> None:
    if not settings.source_drive_folder_id or not settings.work_drive_folder_id or not settings.template_spreadsheet_id:
        raise RuntimeError("Fill SOURCE_DRIVE_FOLDER_ID, WORK_DRIVE_FOLDER_ID, TEMPLATE_SPREADSHEET_ID in .env")

    drive_service, sheets_service = build_google_services(settings.google_service_account_file)
    drive = DriveClient(drive_service)

    spreadsheet_copy = drive.copy_spreadsheet(
        spreadsheet_id=settings.template_spreadsheet_id,
        name=settings.work_spreadsheet_name,
        target_folder_id=settings.work_drive_folder_id,
    )
    spreadsheet_id = spreadsheet_copy["id"]

    sheets_writer = SheetsReportWriter(
        sheets_service=sheets_service,
        spreadsheet_id=spreadsheet_id,
        sheet_name=settings.google_sheet_name,
    )
    sheets_writer.ensure_extra_headers()

    files = drive.list_audio_files(settings.source_drive_folder_id)

    for item in tqdm(files, desc="Processing Google Drive calls"):
        copied = drive.copy_to_folder(item["id"], item["name"], settings.work_drive_folder_id)
        local_audio_path = settings.local_work_dir / copied["name"]
        drive.download_file(copied["id"], local_audio_path)

        transcript = transcriber.transcribe(local_audio_path)
        transcript_name = f"{local_audio_path.stem}.txt"
        uploaded_transcript = drive.upload_text(settings.work_drive_folder_id, transcript_name, transcript)
        transcript_link = uploaded_transcript.get("webViewLink", "")

        analysis = analyzer.analyze(transcript, file_name=local_audio_path.name)
        sheets_writer.append_result(local_audio_path, analysis, transcript_link)

    print(f"Done. Processed Google Drive calls: {len(files)}")
    print(f"Spreadsheet copy: https://docs.google.com/spreadsheets/d/{spreadsheet_id}")


def prepare_local_audio(zip_path: Path, work_dir: Path) -> list[Path]:
    if not zip_path.exists():
        raise FileNotFoundError(f"Audio ZIP not found: {zip_path}")

    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as z:
        z.extractall(work_dir)

    audio_files = [
        p for p in work_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS
    ]
    audio_files.sort()
    return audio_files


if __name__ == "__main__":
    main()
