-- Library Management System schema for MySQL 8.
-- Load it with: mysql -u root -p < database/lms.sql
-- The API still creates the admin user on startup (Argon2 hash). This script
-- creates the database, tables, roles, the Main branch, and loan settings.

CREATE DATABASE IF NOT EXISTS lms CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE lms;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS fine_adjustments;
DROP TABLE IF EXISTS fine_payments;
DROP TABLE IF EXISTS fines;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS book_reservations;
DROP TABLE IF EXISTS book_renewals;
DROP TABLE IF EXISTS book_returns;
DROP TABLE IF EXISTS book_issues;
DROP TABLE IF EXISTS book_copies;
DROP TABLE IF EXISTS book_authors;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS authors;
DROP TABLE IF EXISTS publishers;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS library_branches;
DROP TABLE IF EXISTS password_reset_tokens;
DROP TABLE IF EXISTS refresh_tokens;
DROP TABLE IF EXISTS user_profiles;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS roles;
DROP TABLE IF EXISTS system_settings;

SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE roles (
  id INT NOT NULL AUTO_INCREMENT,
  name ENUM('admin', 'teacher', 'student') NOT NULL,
  description VARCHAR(255) NOT NULL DEFAULT '',
  PRIMARY KEY (id),
  UNIQUE KEY uq_roles_name (name)
) ENGINE=InnoDB;

CREATE TABLE users (
  id INT NOT NULL AUTO_INCREMENT,
  email VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role_id INT NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  failed_login_count INT NOT NULL DEFAULT 0,
  locked_until DATETIME NULL,
  last_login_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email),
  KEY ix_users_email (email),
  CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles (id)
) ENGINE=InnoDB;

CREATE TABLE user_profiles (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  full_name VARCHAR(200) NOT NULL,
  phone VARCHAR(30) NOT NULL DEFAULT '',
  member_code VARCHAR(40) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_user_profiles_user (user_id),
  UNIQUE KEY uq_user_profiles_member_code (member_code),
  CONSTRAINT fk_user_profiles_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE refresh_tokens (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  token_hash VARCHAR(64) NOT NULL,
  family_id VARCHAR(64) NOT NULL,
  expires_at DATETIME NOT NULL,
  revoked_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_refresh_tokens_hash (token_hash),
  KEY ix_refresh_tokens_user (user_id),
  KEY ix_refresh_tokens_family (family_id),
  CONSTRAINT fk_refresh_tokens_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE password_reset_tokens (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  token_hash VARCHAR(64) NOT NULL,
  expires_at DATETIME NOT NULL,
  used_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_password_reset_hash (token_hash),
  KEY ix_password_reset_user (user_id),
  CONSTRAINT fk_password_reset_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE authors (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(200) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_authors_name (name)
) ENGINE=InnoDB;

CREATE TABLE publishers (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(200) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_publishers_name (name)
) ENGINE=InnoDB;

CREATE TABLE categories (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(120) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_categories_name (name)
) ENGINE=InnoDB;

CREATE TABLE books (
  id INT NOT NULL AUTO_INCREMENT,
  isbn VARCHAR(20) NOT NULL,
  title VARCHAR(300) NOT NULL,
  subtitle VARCHAR(300) NOT NULL DEFAULT '',
  description TEXT NULL,
  publisher_id INT NULL,
  category_id INT NULL,
  edition VARCHAR(40) NOT NULL DEFAULT '',
  language VARCHAR(40) NOT NULL DEFAULT 'English',
  publication_year INT NULL,
  pages INT NULL,
  cover_image VARCHAR(500) NOT NULL DEFAULT '',
  replacement_cost DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_books_isbn (isbn),
  KEY ix_books_isbn (isbn),
  KEY ix_books_title (title),
  CONSTRAINT fk_books_publisher FOREIGN KEY (publisher_id) REFERENCES publishers (id),
  CONSTRAINT fk_books_category FOREIGN KEY (category_id) REFERENCES categories (id)
) ENGINE=InnoDB;

CREATE TABLE book_authors (
  book_id INT NOT NULL,
  author_id INT NOT NULL,
  position INT NOT NULL DEFAULT 1,
  PRIMARY KEY (book_id, author_id),
  CONSTRAINT fk_book_authors_book FOREIGN KEY (book_id) REFERENCES books (id),
  CONSTRAINT fk_book_authors_author FOREIGN KEY (author_id) REFERENCES authors (id)
) ENGINE=InnoDB;

CREATE TABLE library_branches (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(150) NOT NULL,
  code VARCHAR(30) NOT NULL,
  address VARCHAR(300) NOT NULL DEFAULT '',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_library_branches_code (code)
) ENGINE=InnoDB;

CREATE TABLE book_copies (
  id INT NOT NULL AUTO_INCREMENT,
  book_id INT NOT NULL,
  accession_number VARCHAR(40) NOT NULL,
  barcode VARCHAR(40) NOT NULL,
  branch_id INT NOT NULL,
  shelf_location VARCHAR(80) NOT NULL DEFAULT '',
  condition ENUM('good', 'fair', 'poor', 'damaged') NOT NULL DEFAULT 'good',
  status ENUM('available', 'issued', 'reserved', 'lost', 'damaged', 'retired') NOT NULL DEFAULT 'available',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_book_copies_accession (accession_number),
  UNIQUE KEY uq_book_copies_barcode (barcode),
  KEY ix_book_copies_book (book_id),
  KEY ix_book_copies_status (status),
  CONSTRAINT fk_book_copies_book FOREIGN KEY (book_id) REFERENCES books (id),
  CONSTRAINT fk_book_copies_branch FOREIGN KEY (branch_id) REFERENCES library_branches (id)
) ENGINE=InnoDB;

CREATE TABLE book_issues (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  book_id INT NOT NULL,
  copy_id INT NOT NULL,
  issued_by_id INT NOT NULL,
  issue_branch_id INT NOT NULL,
  issued_at DATETIME NOT NULL,
  due_at DATETIME NOT NULL,
  status ENUM('issued', 'returned', 'lost') NOT NULL DEFAULT 'issued',
  issue_condition ENUM('good', 'fair', 'poor', 'damaged') NOT NULL,
  remarks TEXT NULL,
  renewal_count INT NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_book_issues_user (user_id),
  KEY ix_book_issues_copy (copy_id),
  KEY ix_book_issues_due (due_at),
  KEY ix_book_issues_status (status),
  CONSTRAINT fk_book_issues_user FOREIGN KEY (user_id) REFERENCES users (id),
  CONSTRAINT fk_book_issues_book FOREIGN KEY (book_id) REFERENCES books (id),
  CONSTRAINT fk_book_issues_copy FOREIGN KEY (copy_id) REFERENCES book_copies (id),
  CONSTRAINT fk_book_issues_issued_by FOREIGN KEY (issued_by_id) REFERENCES users (id),
  CONSTRAINT fk_book_issues_branch FOREIGN KEY (issue_branch_id) REFERENCES library_branches (id)
) ENGINE=InnoDB;

CREATE TABLE book_returns (
  id INT NOT NULL AUTO_INCREMENT,
  issue_id INT NOT NULL,
  received_by_id INT NOT NULL,
  return_branch_id INT NOT NULL,
  returned_at DATETIME NOT NULL,
  return_condition ENUM('good', 'fair', 'poor', 'damaged') NOT NULL,
  remarks TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_book_returns_issue (issue_id),
  CONSTRAINT fk_book_returns_issue FOREIGN KEY (issue_id) REFERENCES book_issues (id),
  CONSTRAINT fk_book_returns_received_by FOREIGN KEY (received_by_id) REFERENCES users (id),
  CONSTRAINT fk_book_returns_branch FOREIGN KEY (return_branch_id) REFERENCES library_branches (id)
) ENGINE=InnoDB;

CREATE TABLE book_renewals (
  id INT NOT NULL AUTO_INCREMENT,
  issue_id INT NOT NULL,
  previous_due_at DATETIME NOT NULL,
  new_due_at DATETIME NOT NULL,
  renewed_by_id INT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_book_renewals_issue (issue_id),
  CONSTRAINT fk_book_renewals_issue FOREIGN KEY (issue_id) REFERENCES book_issues (id),
  CONSTRAINT fk_book_renewals_user FOREIGN KEY (renewed_by_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE book_reservations (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  book_id INT NOT NULL,
  copy_id INT NULL,
  status ENUM('pending', 'approved', 'ready', 'fulfilled', 'rejected', 'expired', 'cancelled') NOT NULL DEFAULT 'pending',
  reserved_at DATETIME NOT NULL,
  expires_at DATETIME NULL,
  decided_by_id INT NULL,
  decision_note TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_book_reservations_user (user_id),
  KEY ix_book_reservations_book (book_id),
  KEY ix_book_reservations_status (status),
  CONSTRAINT fk_book_reservations_user FOREIGN KEY (user_id) REFERENCES users (id),
  CONSTRAINT fk_book_reservations_book FOREIGN KEY (book_id) REFERENCES books (id),
  CONSTRAINT fk_book_reservations_copy FOREIGN KEY (copy_id) REFERENCES book_copies (id),
  CONSTRAINT fk_book_reservations_decided_by FOREIGN KEY (decided_by_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE fines (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  issue_id INT NULL,
  fine_type ENUM('overdue', 'lost', 'damage') NOT NULL,
  amount DECIMAL(10, 2) NOT NULL,
  charge_date DATE NOT NULL,
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_fine_accrual (issue_id, fine_type, charge_date),
  KEY ix_fines_user (user_id),
  KEY ix_fines_issue (issue_id),
  CONSTRAINT fk_fines_user FOREIGN KEY (user_id) REFERENCES users (id),
  CONSTRAINT fk_fines_issue FOREIGN KEY (issue_id) REFERENCES book_issues (id)
) ENGINE=InnoDB;

CREATE TABLE fine_payments (
  id INT NOT NULL AUTO_INCREMENT,
  fine_id INT NOT NULL,
  user_id INT NOT NULL,
  amount DECIMAL(10, 2) NOT NULL,
  method VARCHAR(40) NOT NULL DEFAULT 'cash',
  reference VARCHAR(80) NOT NULL DEFAULT '',
  received_by_id INT NOT NULL,
  paid_at DATETIME NOT NULL,
  notes TEXT NULL,
  PRIMARY KEY (id),
  KEY ix_fine_payments_fine (fine_id),
  CONSTRAINT fk_fine_payments_fine FOREIGN KEY (fine_id) REFERENCES fines (id),
  CONSTRAINT fk_fine_payments_user FOREIGN KEY (user_id) REFERENCES users (id),
  CONSTRAINT fk_fine_payments_received_by FOREIGN KEY (received_by_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE fine_adjustments (
  id INT NOT NULL AUTO_INCREMENT,
  fine_id INT NOT NULL,
  amount DECIMAL(10, 2) NOT NULL,
  reason TEXT NOT NULL,
  adjusted_by_id INT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_fine_adjustments_fine (fine_id),
  CONSTRAINT fk_fine_adjustments_fine FOREIGN KEY (fine_id) REFERENCES fines (id),
  CONSTRAINT fk_fine_adjustments_user FOREIGN KEY (adjusted_by_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE notifications (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  title VARCHAR(200) NOT NULL,
  body TEXT NOT NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_notifications_user (user_id),
  CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE audit_logs (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NULL,
  action VARCHAR(80) NOT NULL,
  entity_type VARCHAR(80) NOT NULL,
  entity_id VARCHAR(40) NOT NULL DEFAULT '',
  ip_address VARCHAR(64) NOT NULL DEFAULT '',
  changes JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_audit_logs_user (user_id),
  KEY ix_audit_logs_action (action),
  KEY ix_audit_logs_entity (entity_type),
  KEY ix_audit_logs_created (created_at),
  CONSTRAINT fk_audit_logs_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE system_settings (
  id INT NOT NULL AUTO_INCREMENT,
  `key` VARCHAR(80) NOT NULL,
  value JSON NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_system_settings_key (`key`)
) ENGINE=InnoDB;

INSERT INTO roles (name, description) VALUES
  ('admin', 'Full system access'),
  ('teacher', 'Faculty member'),
  ('student', 'Student member');

INSERT INTO library_branches (name, code, address) VALUES
  ('Main', 'MAIN', 'Main campus');

INSERT INTO system_settings (`key`, value) VALUES
  ('currency', JSON_OBJECT('code', 'INR')),
  ('loan_days', JSON_OBJECT('student', 14, 'teacher', 30)),
  ('loan_limit', JSON_OBJECT('student', 3, 'teacher', 5)),
  ('fine_per_day', JSON_OBJECT('student', '5.00', 'teacher', '2.00')),
  ('grace_days', JSON_OBJECT('days', 2)),
  ('max_renewals', JSON_OBJECT('count', 1)),
  ('reservation_hold_hours', JSON_OBJECT('hours', 48)),
  ('max_active_reservations', JSON_OBJECT('count', 2)),
  ('lost_processing_fee', JSON_OBJECT('amount', '50.00')),
  ('fine_block_threshold', JSON_OBJECT('amount', '100.00'));

-- Application login user. Create a MySQL account separately, for example:
-- CREATE USER 'lms'@'localhost' IDENTIFIED BY 'lms';
-- GRANT ALL PRIVILEGES ON lms.* TO 'lms'@'localhost';
-- FLUSH PRIVILEGES;
