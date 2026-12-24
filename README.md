# AI TUTOR
Turning Study Documents into Simple, Spoken Explanations

AI TUTOR reads a student's PDF, PowerPoint, Word document, image or audio file, finds its
topics, and teaches each one in English or Telugu with a real-life example, a diagram, and
spoken narration with captions. It answers doubts from the document, makes summaries and
quizzes, and tracks progress.

## Features
- Email/password login and Google login, with hashed passwords and per-student data
- PDF, PPT, PPTX, DOC, DOCX, PNG, MP3, WAV and M4A upload (up to 20 MB)
- Scanned pages and PNG images are read with Tesseract OCR (English and Telugu); rotations,
  blur and low resolution are cleaned up automatically
- DOCX paragraphs, headings and tables in reading order; legacy DOC via LibreOffice
- MP3, WAV and M4A transcripts via Groq Whisper `whisper-large-v3`, with long audio
  chunked and the original audio playable
- Automatic topics, simple lessons, examples and Graphviz diagrams
- Voice (edge-tts) with Play, Pause, Resume, Stop, voice, speed, pitch and captions
- Doubt chatbot: document answers with page numbers, extra knowledge clearly labelled
- Summaries and 5-question quizzes; scores saved
- Dashboard with progress charts, weak topics and Continue Learning
- Profile page and document deletion

## Technology
Python, Streamlit, MySQL (SQLAlchemy, PyMySQL), PyMuPDF, python-pptx, python-docx, Tesseract,
OpenCV, an OpenAI-compatible AI service (Gemini for text, Groq Whisper for audio), edge-tts,
Plotly, ffmpeg.

## Setup (Windows, PowerShell, inside the project folder)
1. Install Python 3.11+, MySQL Server (not MariaDB), Tesseract OCR with Telugu language
   data (https://github.com/UB-Mannheim/tesseract/wiki). LibreOffice is needed for old .ppt
   and .doc files; ffmpeg (with ffprobe) is needed to split long audio files.
2. Create the environment and install:

       py -m venv venv
       venv\Scripts\Activate.ps1
       python -m pip install -r requirements.txt
       copy .env.example .env

3. Create the database (asks for the MySQL root password):

       Get-Content database\schema.sql | & "C:\Program Files\MySQL\MySQL Server 26.10\bin\mysql.exe" -u root -p

   Adjust the MySQL folder name to your version. Then create the app user in MySQL:

       CREATE USER 'ai_tutor_user'@'localhost' IDENTIFIED BY 'YourStrongPassword';
       GRANT SELECT, INSERT, UPDATE, DELETE ON ai_tutor.* TO 'ai_tutor_user'@'localhost';

4. Edit `.env`: set DB_PASSWORD, and LLM_API_KEY / LLM_MODEL from your AI provider
   (for Gemini: https://aistudio.google.com/apikey). Never share or commit this file.
   For audio transcription, set `LLM_BASE_URL=https://api.groq.com/openai/v1` and a Groq
   API key in `LLM_API_KEY` (the existing Groq configuration works as-is). Optional:
   `WHISPER_MODEL=whisper-large-v3` (default), `AUDIO_CHUNK_SECONDS=600` (default),
   `FFMPEG_CMD=ffmpeg` (default).
5. Run:

       python -m streamlit run app.py

## Google login (optional)
1. https://console.cloud.google.com: create a project, set up the OAuth consent screen
   (External) and add your email as a test user.
2. Create an OAuth client ID (Web application) with the redirect URI
   `http://localhost:8501/oauth2callback`.
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, fill it in. For
   `cookie_secret` use: `python -c "import secrets; print(secrets.token_hex(32))"`
4. Restart the app. "Sign in with Google" now appears on the login page.

## Tests
    python -m unittest discover -s tests -t . -v

## Folders
    app.py        entry point            ai/         topics, lessons, chat, summary and quiz
    auth/         accounts               ocr/        image cleanup and OCR
    config/       settings from .env     voice/      text to speech
    database/     models, schema.sql     progress/   progress tracking
    documents/    upload and extraction  ui/         Streamlit pages
    tests/        automatic tests

## Security notes
Passwords are hashed with bcrypt. Every query is limited to the signed-in student. Secrets
live in `.env` and `.streamlit/secrets.toml` (both git-ignored). Uploaded files get random
names and are validated by type, size and content. Five wrong passwords block an email for
five minutes. AI replies are cleaned before use and never rendered as raw HTML.

## Privacy
Lesson, quiz and chat requests send parts of the student's document to the AI provider.
Voice requests send lesson text to Microsoft's speech service. Use documents you are
comfortable sharing, and check your provider's terms (free tiers may use data to improve
their products). Students can delete a document and all its data under My documents.

## Troubleshooting
- `pip.exe` blocked: use `python -m pip ...` and `python -m streamlit ...`
- "DLL load failed ... Application Control": Windows Smart App Control is blocking a library
- "No module named X": activate the venv and run `python -m pip install -r requirements.txt`
- Cannot reach the database: check MySQL is running and `.env` matches the MySQL user
- AI error 400/401/404/429: check LLM_API_KEY, LLM_MODEL, LLM_BASE_URL, or your quota
- OCR "Tesseract is not installed": set TESSERACT_CMD in `.env`
- "Old .doc files need LibreOffice": install LibreOffice, or save as .docx
- "Long audio files need ffmpeg": install ffmpeg and ffprobe, or upload a shorter clip
- Audio transcription fails: use a Groq key with `LLM_BASE_URL=https://api.groq.com/openai/v1`

## Known limitations
- Email/password logins end when the browser page is refreshed (Google logins stay)
- Telugu OCR, Telugu transcription and the Telugu voice can make mistakes
- The doubt chatbot matches words, not meaning, and sees only the best-matching pages
- edge-tts is an unofficial service and could stop working