import math
import shutil
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai import llm
from config import settings
from database import models
from documents import audio, extract, service

EN_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
TE_FONT = "/usr/share/fonts/truetype/lohit-telugu/Lohit-Telugu.ttf"


def make_png(path: Path, text: str, font_path: str, rotate=0, blur=False):
    image = Image.new("RGB", (1400, 250), "white")
    font = ImageFont.truetype(font_path, 60)
    ImageDraw.Draw(image).text((30, 60), text, fill="black", font=font)
    if blur:
        image = image.filter(ImageFilter.GaussianBlur(0.8))
    if rotate:
        image = image.rotate(rotate, expand=True)
    image.save(path)


def make_wav(path: Path, seconds: float):
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        frames = (int(1000 * math.sin(2 * math.pi * 440 * i / 16000))
                  for i in range(int(seconds * 16000)))
        handle.writeframes(b"".join(struct.pack("<h", sample) for sample in frames))


class DocxTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "lesson.docx"

    def tearDown(self):
        self.folder.cleanup()

    def test_headings_paragraphs_and_tables_in_order(self):
        from docx import Document
        doc = Document()
        doc.add_heading("Photosynthesis", level=0)
        doc.add_paragraph("Plants make their own food using sunlight.")
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Input"
        table.cell(0, 1).text = "Output"
        table.cell(1, 0).text = "Sunlight"
        table.cell(1, 1).text = "Glucose"
        doc.add_heading("Steps", level=1)
        doc.add_paragraph("Leaves absorb carbon dioxide.")
        doc.save(self.path)

        pages = extract.read_docx(self.path, [])
        self.assertEqual(len(pages), 1)
        text, method = pages[0]
        self.assertEqual(method, "text")
        self.assertLess(text.index("## Photosynthesis"), text.index("Plants make"))
        self.assertIn("Input | Output", text)
        self.assertIn("Sunlight | Glucose", text)
        self.assertLess(text.index("Sunlight | Glucose"), text.index("## Steps"))
        self.assertTrue(text.endswith("Leaves absorb carbon dioxide."))

    def test_empty_docx_is_handled(self):
        from docx import Document
        Document().save(self.path)
        self.assertEqual(extract.read_docx(self.path, []), [("", "none")])

    def test_corrupt_docx_gives_friendly_error(self):
        self.path.write_bytes(b"PK\x03\x04not-a-real-docx")
        with patch.object(service, "SessionLocal", MagicMock()), \
             patch.object(service, "ROOT", Path(self.folder.name)):
            with self.assertRaisesRegex(ValueError, "Could not read this file"):
                service.add_document(1, "broken.docx", self.path.read_bytes())


class DocTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "legacy.doc"
        self.path.write_bytes(b"\xd0\xcf\x11\xe0" + b"\x00" * 100)

    def tearDown(self):
        self.folder.cleanup()

    def test_doc_uses_libreoffice_conversion(self):
        from docx import Document
        source = Path(self.folder.name) / "legacy.docx"
        doc = Document()
        doc.add_heading("Old format", level=1)
        doc.add_paragraph("Converted by LibreOffice.")
        doc.save(source)

        def fake_run(cmd, **kwargs):
            outdir = Path(cmd[cmd.index("--outdir") + 1])
            shutil.copyfile(source, outdir / "legacy.docx")
            return MagicMock(returncode=0)

        with patch("documents.extract.subprocess.run", side_effect=fake_run):
            pages = extract.read_doc(self.path, [])
        self.assertEqual(len(pages), 1)
        self.assertIn("## Old format", pages[0][0])
        self.assertIn("Converted by LibreOffice.", pages[0][0])
        self.assertEqual(pages[0][1], "text")

    def test_missing_libreoffice_gives_clear_message(self):
        with patch("documents.extract.shutil.which", return_value=None), \
             patch("documents.extract.Path.exists", return_value=False):
            with self.assertRaisesRegex(ValueError, "LibreOffice"):
                extract.read_doc(self.path, [])


class PngOcrTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "page.png"

    def tearDown(self):
        self.folder.cleanup()

    @unittest.skipUnless(Path(EN_FONT).exists(), "English font not installed")
    def test_english_ocr(self):
        make_png(self.path, "Photosynthesis uses sunlight", EN_FONT)
        pages = extract.read_png(self.path, [])
        self.assertEqual(pages[0][1], "ocr")
        self.assertIn("Photosynthesis", pages[0][0])

    @unittest.skipUnless(Path(TE_FONT).exists(), "Telugu font not installed")
    def test_telugu_ocr(self):
        make_png(self.path, "సూర్యకాంతి మొక్కలకు అవసరం", TE_FONT)
        with patch.object(settings, "OCR_LANGS", "tel"):
            pages = extract.read_png(self.path, [])
        self.assertEqual(pages[0][1], "ocr")
        self.assertTrue(any("\u0c00" <= c <= "\u0c7f" for c in pages[0][0]))

    @unittest.skipUnless(Path(EN_FONT).exists(), "English font not installed")
    def test_rotated_and_blurry_low_resolution_image(self):
        image = Image.new("RGB", (420, 80), "white")
        ImageDraw.Draw(image).text((8, 15), "Photosynthesis uses sunlight",
                                   fill="black", font=ImageFont.truetype(EN_FONT, 18))
        image = image.filter(ImageFilter.GaussianBlur(0.8)).rotate(90, expand=True)
        image.save(self.path)
        notes = []
        pages = extract.read_png(self.path, notes)
        self.assertEqual(pages[0][1], "ocr")
        self.assertIn("Photosynthesis", pages[0][0])
        self.assertTrue(any("blurry" in note for note in notes))

    def test_blank_image_is_handled_gracefully(self):
        Image.new("RGB", (400, 200), "white").save(self.path)
        notes = []
        self.assertEqual(extract.read_png(self.path, notes), [("", "none")])
        self.assertEqual(notes, ["This image is empty."])


class AudioTests(unittest.TestCase):
    def test_signature_validation(self):
        self.assertTrue(audio.matches_signature("mp3", b"ID3\x03\x00\x00\x00data"))
        self.assertTrue(audio.matches_signature("mp3", b"\xff\xfb\x90\x00data"))
        self.assertTrue(audio.matches_signature("wav", b"RIFF\x00\x00\x00\x00WAVEfmt "))
        self.assertTrue(audio.matches_signature("m4a", b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00"))
        self.assertFalse(audio.matches_signature("mp3", b"\x00\x00\x00\x18ftypM4A "))
        self.assertFalse(audio.matches_signature("wav", b"not a wav file at all"))
        self.assertFalse(audio.matches_signature("m4a", b"RIFF\x00\x00\x00\x00WAVEfmt "))

    def test_transcribe_audio_uses_groq_whisper_settings(self):
        client = MagicMock()
        client.audio.transcriptions.create.return_value = MagicMock(text="  Hello class.  ")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "example.wav"
            make_wav(path, 0.1)
            with patch.object(llm, "OpenAI", return_value=client) as constructor:
                result = llm.transcribe_audio(path, language="te")
        self.assertEqual(result, "Hello class.")
        self.assertEqual(constructor.call_args.kwargs["base_url"], settings.LLM_BASE_URL)
        self.assertEqual(constructor.call_args.kwargs["api_key"], settings.LLM_API_KEY)
        kwargs = client.audio.transcriptions.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "whisper-large-v3")
        self.assertEqual(kwargs["language"], "te")

    def test_transcribe_error_messages(self):
        from openai import APIStatusError

        def raise_status(code):
            response = MagicMock(status_code=code, text="error")
            return APIStatusError("failed", response=response, body=None)

        client = MagicMock()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "example.wav"
            make_wav(path, 0.1)
            with patch.object(llm, "OpenAI", return_value=client):
                for code, expected in ((401, "API key"), (404, "LLM_BASE_URL"), (429, "limit")):
                    client.audio.transcriptions.create.side_effect = raise_status(code)
                    with self.assertRaisesRegex(llm.AiError, expected):
                        llm.transcribe_audio(path)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
    def test_long_audio_is_chunked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "long.wav"
            make_wav(path, 0.7)
            seen = []

            def fake_transcribe(chunk, language=None):
                seen.append((Path(chunk).name, language))
                return f"text from {Path(chunk).name}"

            with patch.object(audio, "CHUNK_SECONDS", 0.2), \
                 patch.object(audio.llm, "transcribe_audio", side_effect=fake_transcribe):
                notes, progress = [], []
                pages = audio.read_audio(path, notes, lambda i, n: progress.append((i, n)), language="en")
            self.assertGreaterEqual(len(seen), 3)
            self.assertTrue(all(lang == "en" for _, lang in seen))
            self.assertEqual(progress[-1], (len(seen), len(seen)))
            self.assertTrue(any("split into" in note for note in notes))
            self.assertEqual(pages[0][1], "transcript")
            for name, _ in seen:
                self.assertIn(f"text from {name}", pages[0][0])

    def test_transcription_failure_gives_useful_message(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "short.wav"
            make_wav(path, 0.1)
            with patch.object(audio, "duration_seconds", return_value=0.1), \
                 patch.object(audio.llm, "transcribe_audio",
                              side_effect=llm.AiError("Check your quota.")):
                with self.assertRaisesRegex(ValueError, "Check your quota."):
                    audio.read_audio(path, [])


class ServiceIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.engine = create_engine("sqlite:///:memory:")
        models.Base.metadata.create_all(self.engine)
        session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.patches = [
            patch.object(service, "SessionLocal", session),
            patch.object(service, "ROOT", Path(self.folder.name)),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.engine.dispose()
        self.folder.cleanup()

    def test_new_formats_save_metadata_content_and_isolate_students(self):
        from docx import Document

        docx_path = Path(self.folder.name) / "notes.docx"
        doc = Document()
        doc.add_heading("Gravity", level=1)
        doc.add_paragraph("Objects fall towards the Earth.")
        doc.save(docx_path)

        png_path = Path(self.folder.name) / "board.png"
        make_png(png_path, "Photosynthesis uses sunlight", EN_FONT)

        wav_path = Path(self.folder.name) / "voice.wav"
        make_wav(wav_path, 0.1)

        with patch.object(audio, "duration_seconds", return_value=0.1), \
             patch.object(audio.llm, "transcribe_audio", return_value="Welcome to biology class."):
            cases = [
                ("notes.docx", docx_path.read_bytes(), "Gravity"),
                ("board.png", png_path.read_bytes(), "Photosynthesis"),
                ("voice.wav", wav_path.read_bytes(), "Welcome to biology class."),
                ("song.mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00", "Welcome to biology class."),
                ("lecture.m4a", b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00", "Welcome to biology class."),
            ]
            for name, data, expected in cases:
                with self.subTest(name=name):
                    status, _ = service.add_document(7, name, data)
                    self.assertEqual(status, "ready")
                    docs = service.list_documents(7)
                    self.assertEqual(docs[0].student_id, 7)
                    self.assertEqual(docs[0].file_type, Path(name).suffix.lstrip(".").lower())
                    pages = service.get_pages(7, docs[0].document_id)
                    self.assertIn(expected, pages[0].extracted_text)
                    self.assertEqual(service.get_file_bytes(7, docs[0].document_id), data)
                    self.assertEqual(service.get_pages(8, docs[0].document_id), [])
                    self.assertIsNone(service.get_file_bytes(8, docs[0].document_id))

    def test_rejects_unsupported_empty_and_damaged_files(self):
        for name, data, message in [
            ("notes.txt", b"hello", "Upload a PDF"),
            ("empty.png", b"", "empty"),
            ("fake.png", b"not a png", "damaged"),
            ("fake.wav", b"not a wav", "damaged"),
            ("huge.mp3", b"ID3" + b"x" * (service.MAX_BYTES + 1), "20 MB"),
        ]:
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, message):
                    service.add_document(1, name, data)
        self.assertEqual(service.list_documents(1), [])

    def test_existing_formats_still_accepted(self):
        reader = MagicMock(return_value=[("PDF text content here", "text")])
        with patch.dict(service.READERS, {"pdf": reader}):
            status, _ = service.add_document(1, "old.pdf", b"%PDF-1.7 test")
        self.assertEqual(status, "ready")
        reader.assert_called_once()
        self.assertEqual(service.get_pages(1, service.list_documents(1)[0].document_id)[0].extracted_text,
                         "PDF text content here")


if __name__ == "__main__":
    unittest.main()
