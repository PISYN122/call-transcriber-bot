from __future__ import annotations

import io
from pathlib import Path
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload


AUDIO_MIME_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".webm"}


class DriveClient:
    def __init__(self, drive_service):
        self.drive = drive_service

    def list_audio_files(self, folder_id: str) -> list[dict]:
        query = f"'{folder_id}' in parents and trashed=false"
        result = self.drive.files().list(
            q=query,
            fields="files(id, name, mimeType, parents)",
            pageSize=1000,
        ).execute()

        files = []
        for item in result.get("files", []):
            if Path(item["name"]).suffix.lower() in AUDIO_MIME_EXTENSIONS:
                files.append(item)
        return files

    def copy_to_folder(self, file_id: str, name: str, target_folder_id: str) -> dict:
        body = {
            "name": name,
            "parents": [target_folder_id],
        }
        return self.drive.files().copy(
            fileId=file_id,
            body=body,
            fields="id, name",
        ).execute()

    def download_file(self, file_id: str, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        request = self.drive.files().get_media(fileId=file_id)
        with output_path.open("wb") as fh:
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _status, done = downloader.next_chunk()
        return output_path

    def upload_text(self, folder_id: str, name: str, text: str) -> dict:
        tmp_path = Path("data/work") / name
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(text, encoding="utf-8")

        media = MediaFileUpload(str(tmp_path), mimetype="text/plain", resumable=False)
        body = {
            "name": name,
            "parents": [folder_id],
            "mimeType": "text/plain",
        }
        return self.drive.files().create(
            body=body,
            media_body=media,
            fields="id, name, webViewLink",
        ).execute()

    def copy_spreadsheet(self, spreadsheet_id: str, name: str, target_folder_id: str) -> dict:
        body = {
            "name": name,
            "parents": [target_folder_id],
        }
        return self.drive.files().copy(
            fileId=spreadsheet_id,
            body=body,
            fields="id, name, webViewLink",
        ).execute()
