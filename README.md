# Call Transcriber Bot

Python-проєкт для автоматичної обробки дзвінків:

1. бере аудіофайли з Google Drive-папки або локального ZIP;
2. копіює аудіо в робочу папку;
3. транскрибує аудіо;
4. кладе `.txt` транскрибацію поряд з аудіо;
5. аналізує розмову з клієнтом;
6. заповнює Excel або Google Sheets за шаблоном;
7. виділяє червоним коментарі, де дзвінок **не ОК**;
8. додає останній стовпчик **Бали** з підрахунком 1/0 критеріїв.

## 1. Встановлення

```bash
python -m venv .venv

# Windows:
.venv\Scripts\activate

# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Для локальної Whisper-транскрибації без OpenAI API можна додатково встановити:

```bash
pip install -r requirements-local-whisper.txt
```

Також для `faster-whisper` потрібен встановлений `ffmpeg`.

## 2. Налаштування

Скопіюйте `.env.example` у `.env`:

```bash
copy .env.example .env
```

або:

```bash
cp .env.example .env
```

### Варіант A: локальний запуск по ZIP + Excel

Покладіть файли сюди:

```text
data/input/calls.zip
data/input/report.xlsx
```

У `.env` поставте:

```env
MODE=local
LOCAL_AUDIO_ZIP=data/input/calls.zip
LOCAL_REPORT_XLSX=data/input/report.xlsx
LOCAL_OUTPUT_XLSX=data/work/report_filled.xlsx
```

Запуск:

```bash
python -m src.main
```

### Варіант B: Google Drive + Google Sheets

1. Створіть Google Cloud service account.
2. Увімкніть Google Drive API та Google Sheets API.
3. Завантажте JSON-ключ і покладіть як `credentials/service_account.json`.
4. Надайте service account доступ до папки з дзвінками, робочої папки та таблиці.
5. Заповніть `.env`:

```env
MODE=google
GOOGLE_SERVICE_ACCOUNT_FILE=credentials/service_account.json
SOURCE_DRIVE_FOLDER_ID=...
WORK_DRIVE_FOLDER_ID=...
TEMPLATE_SPREADSHEET_ID=...
WORK_SPREADSHEET_NAME=Звіт прослуханих розмов - bot copy
```

Запуск:

```bash
python -m src.main
```

## 3. OpenAI транскрибація та аналіз

Для найкращої якості поставте в `.env`:

```env
OPENAI_API_KEY=sk-...
TRANSCRIBE_PROVIDER=openai
OPENAI_TRANSCRIBE_MODEL=gpt-4o-mini-transcribe
OPENAI_ANALYZE_MODEL=gpt-4.1-mini
```

Якщо ключа немає, можна використати локальну модель:

```env
TRANSCRIBE_PROVIDER=local
LOCAL_WHISPER_MODEL=small
```

## 4. Структура проєкту

```text
call_transcriber_project/
├─ src/
│  ├─ main.py
│  ├─ config.py
│  └─ services/
│     ├─ analyzer.py
│     ├─ drive_client.py
│     ├─ excel_report.py
│     ├─ google_auth.py
│     ├─ sheets_report.py
│     └─ transcriber.py
├─ data/
│  ├─ input/
│  ├─ work/
│  └─ transcripts/
├─ credentials/
├─ requirements.txt
├─ requirements-local-whisper.txt
├─ .env.example
└─ README.md
```

## 5. Що саме оцінює бот

Бот ставить 1 або 0 за такими критеріями:

- представлення менеджера;
- чи дізнався кузов авто;
- чи дізнався рік авто;
- чи дізнався пробіг;
- чи запропонував комплексну діагностику;
- чи спитав, які роботи робили раніше;
- завершення розмови/прощання;
- чи дотримувався рекомендацій з топ-100 робіт.

Останній стовпчик **Бали** рахує суму цих критеріїв.

## 6. GitHub

Після перевірки можна залити в репозиторій:

```bash
git init
git add .
git commit -m "Initial call transcription bot"
git branch -M main
git remote add origin https://github.com/YOUR_LOGIN/call-transcriber-bot.git
git push -u origin main
```

## 7. Щоденний прогрес для замовника

Приклад повідомлення:

```text
День 1:
- налаштована структура проєкту;
- додано читання аудіо з Google Drive / локального ZIP;
- додано копіювання у робочу папку;
- додано транскрибацію;
- додано заповнення Excel;
- у тесті перевірено 16 mp3-файлів із ZIP;
- наступний крок: перевірка якості аналізу розмов і Google Sheets форматування.
```

## Оновлення оцінювання

Звіт генерується у структурі A:V. Колонки F:K, M, O — це оцінки менеджера 1/0. Остання колонка V — `Бали`, формула: `SUM(F:K, M, O)`. Якщо дзвінок не ОК, коментар у колонці T виділяється червоним.
