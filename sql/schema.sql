-- ============================================================
-- LOCKIN - Schema Database
-- Peringatan: script ini MENGHAPUS tabel lama (DROP TABLE).
-- Aman dijalankan saat development, jangan di server produksi.
-- ============================================================

CREATE DATABASE IF NOT EXISTS lockin_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE lockin_db;

DROP TABLE IF EXISTS tasks;
DROP TABLE IF EXISTS users;

-- ------------------------------------------------------------
-- Tabel users
-- ------------------------------------------------------------
CREATE TABLE users (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    email         VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- Tabel tasks
-- ------------------------------------------------------------
CREATE TABLE tasks (
    id                 INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id            INT UNSIGNED NOT NULL,
    title              VARCHAR(200) NOT NULL,
    course_name        VARCHAR(150) NULL,
    deadline_at        DATETIME     NOT NULL,
    priority           ENUM('LOW', 'MEDIUM', 'HIGH') NOT NULL DEFAULT 'MEDIUM',
    is_completed       BOOLEAN      NOT NULL DEFAULT FALSE,
    is_lock_enabled    BOOLEAN      NOT NULL DEFAULT FALSE,
    spam_interval_mins INT          NOT NULL DEFAULT 60,
    next_unlock_until  DATETIME     NULL,       -- masa tenggang setelah buka kunci
    morning_reminder   BOOLEAN      NOT NULL DEFAULT FALSE,
    notes              TEXT         NULL,
    created_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
                                    ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_tasks_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,

    CONSTRAINT chk_spam_interval
        CHECK (spam_interval_mins IN (5, 15, 30, 60, 180, 360)),

    INDEX idx_tasks_user_deadline (user_id, deadline_at)
) ENGINE=InnoDB;