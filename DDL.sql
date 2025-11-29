-- ============================================
-- MySQL DDL Script
-- Database: mindDB
-- ============================================

-- 데이터베이스 생성
CREATE DATABASE IF NOT EXISTS mindDB
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE mindDB;

-- ============================================
-- 1. users 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    password VARCHAR(255),
    name VARCHAR(255) NOT NULL,
    watch_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    role VARCHAR(50) NOT NULL DEFAULT 'VISITOR',
    status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6),
    deleted_at DATETIME(6),
    INDEX idx_email (email),
    INDEX idx_status (status),
    INDEX idx_deleted_at (deleted_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 2. companies 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS companies (
    company_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    size VARCHAR(50) NOT NULL DEFAULT 'ENTERPRISE',
    status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6),
    deleted_at DATETIME(6),
    INDEX idx_status (status),
    INDEX idx_deleted_at (deleted_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 3. job_postings 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS job_postings (
    job_posting_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    part VARCHAR(50) NOT NULL DEFAULT 'SOFTWARE',
    created_at DATETIME(6) NOT NULL,
    expired_at DATETIME(6) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    s3_preference_file_key VARCHAR(500),
    FOREIGN KEY (company_id) REFERENCES companies(company_id) ON DELETE CASCADE,
    INDEX idx_company_id (company_id),
    INDEX idx_status (status),
    INDEX idx_expired_at (expired_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 4. resumes 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS resumes (
    resume_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    job_posting_id BIGINT,
    status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6),
    deleted_at DATETIME(6),
    FOREIGN KEY (job_posting_id) REFERENCES job_postings(job_posting_id) ON DELETE SET NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_job_posting_id (job_posting_id),
    INDEX idx_status (status),
    INDEX idx_deleted_at (deleted_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 5. questions 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS questions (
    question_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    job_posting_id BIGINT,
    content TEXT NOT NULL,
    limit_cnt INT NOT NULL,
    FOREIGN KEY (job_posting_id) REFERENCES job_postings(job_posting_id) ON DELETE CASCADE,
    INDEX idx_job_posting_id (job_posting_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 6. answers 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS answers (
    answer_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    resume_id BIGINT NOT NULL,
    question_id BIGINT NOT NULL,
    content TEXT,
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE,
    UNIQUE KEY uk_resume_question (resume_id, question_id),
    INDEX idx_resume_id (resume_id),
    INDEX idx_question_id (question_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 7. interviews 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS interviews (
    interview_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    resume_id BIGINT,
    created_at DATETIME(6) NOT NULL,
    related_question BOOLEAN NOT NULL DEFAULT TRUE,
    progress_status VARCHAR(50) NOT NULL DEFAULT 'NOT_STARTED',
    FOREIGN KEY (resume_id) REFERENCES resumes(resume_id) ON DELETE SET NULL,
    INDEX idx_resume_id (resume_id),
    INDEX idx_progress_status (progress_status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 8. interview_questions 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS interview_questions (
    interview_question_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    parent_questoin_id BIGINT,
    interview_id BIGINT NOT NULL,
    content TEXT NOT NULL,
    s3_key VARCHAR(255) NOT NULL,
    difficult VARCHAR(50) DEFAULT 'LAX',
    created_at DATETIME(6) NOT NULL,
    FOREIGN KEY (parent_questoin_id) REFERENCES interview_questions(interview_question_id) ON DELETE SET NULL,
    INDEX idx_parent_question_id (parent_questoin_id),
    INDEX idx_interview_id (interview_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 9. replys 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS replys (
    reply_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    interview_question_id BIGINT NOT NULL UNIQUE,
    content TEXT NOT NULL,
    s3_key VARCHAR(255) NOT NULL,
    created_at DATETIME(6) NOT NULL,
    FOREIGN KEY (interview_question_id) REFERENCES interview_questions(interview_question_id) ON DELETE CASCADE,
    INDEX idx_interview_question_id (interview_question_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 10. galaxy_watchs 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS galaxy_watchs (
    galaxy_watch_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    model_name VARCHAR(255) NOT NULL,
    uuid VARCHAR(255) NOT NULL UNIQUE,
    INDEX idx_user_id (user_id),
    INDEX idx_uuid (uuid)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 11. fcm_tokens 테이블
-- ============================================
CREATE TABLE IF NOT EXISTS fcm_tokens (
    user_id BIGINT PRIMARY KEY,
    token VARCHAR(2048) NOT NULL,
    device_uuid VARCHAR(100),
    updated_at DATETIME(6),
    INDEX idx_device_uuid (device_uuid)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 인덱스 추가 최적화
-- ============================================
-- users 테이블 추가 인덱스
CREATE INDEX idx_users_role ON users(role);

-- companies 테이블 추가 인덱스
CREATE INDEX idx_companies_name ON companies(name);

-- job_postings 테이블 추가 인덱스
CREATE INDEX idx_job_postings_created_at ON job_postings(created_at);

-- resumes 테이블 추가 인덱스
CREATE INDEX idx_resumes_user_job ON resumes(user_id, job_posting_id);

-- interviews 테이블 추가 인덱스
CREATE INDEX idx_interviews_resume_status ON interviews(resume_id, progress_status);

-- interview_questions 테이블 추가 인덱스
CREATE INDEX idx_interview_questions_interview_difficult ON interview_questions(interview_id, difficult);

-- replys 테이블 추가 인덱스
CREATE INDEX idx_replys_created_at ON replys(created_at);





