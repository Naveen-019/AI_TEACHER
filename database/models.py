"""Python classes that match MySQL tables. More are added in later phases."""
from datetime import datetime
from sqlalchemy import ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "students"

    student_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    document_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.student_id"))
    document_name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    file_type: Mapped[str] = mapped_column(String(10))
    upload_date: Mapped[datetime] = mapped_column(server_default=func.now())
    processing_status: Mapped[str] = mapped_column(String(20))

    @property
    def unit(self) -> str:
        return "slide" if self.file_type in ("ppt", "pptx") else "page"


class DocumentPage(Base):
    __tablename__ = "document_pages"

    page_id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("uploaded_documents.document_id"))
    page_number: Mapped[int]
    extracted_text: Mapped[str] = mapped_column(Text)
    extraction_method: Mapped[str] = mapped_column(String(20))
class DocumentTopic(Base):
    __tablename__ = "document_topics"

    topic_id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("uploaded_documents.document_id"))
    topic_name: Mapped[str] = mapped_column(String(255))
    topic_order: Mapped[int]
    page_references: Mapped[str | None] = mapped_column(String(255))


class TopicExplanation(Base):
    __tablename__ = "topic_explanations"

    explanation_id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("document_topics.topic_id"))
    language: Mapped[str] = mapped_column(String(5))
    explanation: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
class ChatMessage(Base):
    __tablename__ = "chat_history"

    chat_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.student_id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("uploaded_documents.document_id"))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    question_id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("document_topics.topic_id"))
    language: Mapped[str] = mapped_column(String(5))
    question: Mapped[str] = mapped_column(Text)
    option_a: Mapped[str] = mapped_column(String(500))
    option_b: Mapped[str] = mapped_column(String(500))
    option_c: Mapped[str] = mapped_column(String(500))
    option_d: Mapped[str] = mapped_column(String(500))
    correct_option: Mapped[str] = mapped_column(String(1))
    explanation: Mapped[str | None] = mapped_column(Text)


class QuizResult(Base):
    __tablename__ = "quiz_results"

    result_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.student_id"))
    topic_id: Mapped[int] = mapped_column(ForeignKey("document_topics.topic_id"))
    score: Mapped[float] = mapped_column(Numeric(5, 2))
    attempt_date: Mapped[datetime] = mapped_column(server_default=func.now())
class LearningProgress(Base):
    __tablename__ = "learning_progress"

    progress_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.student_id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("uploaded_documents.document_id"))
    topic_id: Mapped[int] = mapped_column(ForeignKey("document_topics.topic_id"))
    is_completed: Mapped[bool] = mapped_column(default=False)
    last_studied: Mapped[datetime | None] = mapped_column()