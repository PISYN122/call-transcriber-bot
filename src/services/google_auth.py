from pathlib import Path
from google.oauth2 import service_account
from googleapiclient.discovery import build


SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]


def build_google_services(service_account_file: Path):
    if not service_account_file.exists():
        raise FileNotFoundError(f"Google credentials not found: {service_account_file}")

    creds = service_account.Credentials.from_service_account_file(
        str(service_account_file),
        scopes=SCOPES,
    )
    drive = build("drive", "v3", credentials=creds)
    sheets = build("sheets", "v4", credentials=creds)
    return drive, sheets
