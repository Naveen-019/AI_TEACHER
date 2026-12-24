CREATE DATABASE IF NOT EXISTS ai_tutor CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ai_tutor;

CREATE TABLE IF NOT EXISTS students (
  student_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255),
  google_sub VARCHAR(255) UNIQUE,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS uploaded_documents (
  document_id INT AUTO_INCREMENT PRIMARY KEY,
  student_id INT NOT NULL,
  document_name VARCHAR(255) NOT NULL,
  file_path VARCHAR(500) NOT NULL,
  file_type VARCHAR(10) NOT NULL,
  upload_date DATETIME DEFAULT CURRENT_TIMESTAMP,
  processing_status VARCHAR(20) DEFAULT 'uploaded',
  FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS document_pages (
  page_id INT AUTO_INCREMENT PRIMARY KEY,
  document_id INT NOT NULL,
  page_number INT NOT NULL,
  extracted_text MEDIUMTEXT,
  extraction_method VARCHAR(20),
  UNIQUE (document_id, page_number),
  FOREIGN KEY (document_id) REFERENCES uploaded_documents(document_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS document_topics (
  topic_id INT AUTO_INCREMENT PRIMARY KEY,
  document_id INT NOT NULL,
  topic_name VARCHAR(255) NOT NULL,
  topic_order INT NOT NULL,
  page_references VARCHAR(255),
  INDEX (document_id, topic_order),
  FOREIGN KEY (document_id) REFERENCES uploaded_documents(document_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS topic_explanations (
  explanation_id INT AUTO_INCREMENT PRIMARY KEY,
  topic_id INT NOT NULL,
  language VARCHAR(5) NOT NULL,
  explanation MEDIUMTEXT,
  summary TEXT,
  UNIQUE (topic_id, language),
  FOREIGN KEY (topic_id) REFERENCES document_topics(topic_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS learning_progress (
  progress_id INT AUTO_INCREMENT PRIMARY KEY,
  student_id INT NOT NULL,
  document_id INT NOT NULL,
  topic_id INT NOT NULL,
  is_completed BOOLEAN DEFAULT FALSE,
  last_studied DATETIME,
  UNIQUE (student_id, topic_id),
  FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
  FOREIGN KEY (document_id) REFERENCES uploaded_documents(document_id) ON DELETE CASCADE,
  FOREIGN KEY (topic_id) REFERENCES document_topics(topic_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_questions (
  question_id INT AUTO_INCREMENT PRIMARY KEY,
  topic_id INT NOT NULL,
  language VARCHAR(5) NOT NULL,
  question TEXT NOT NULL,
  option_a VARCHAR(500) NOT NULL,
  option_b VARCHAR(500) NOT NULL,
  option_c VARCHAR(500) NOT NULL,
  option_d VARCHAR(500) NOT NULL,
  correct_option CHAR(1) NOT NULL,
  explanation TEXT,
  FOREIGN KEY (topic_id) REFERENCES document_topics(topic_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_results (
  result_id INT AUTO_INCREMENT PRIMARY KEY,
  student_id INT NOT NULL,
  topic_id INT NOT NULL,
  score DECIMAL(5,2) NOT NULL,
  attempt_date DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX (student_id, attempt_date),
  FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
  FOREIGN KEY (topic_id) REFERENCES document_topics(topic_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_history (
  chat_id INT AUTO_INCREMENT PRIMARY KEY,
  student_id INT NOT NULL,
  document_id INT NOT NULL,
  question TEXT NOT NULL,
  answer MEDIUMTEXT NOT NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX (student_id, document_id, created_at),
  FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
  FOREIGN KEY (document_id) REFERENCES uploaded_documents(document_id) ON DELETE CASCADE
);
