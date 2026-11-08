-- =====================================================================
-- DATABASE: faceattend
-- HỆ THỐNG ĐIỂM DANH SINH VIÊN BẰNG NHẬN DIỆN KHUÔN MẶT
-- Chuẩn kiến trúc MySQL 8.x / InnoDB (Bộ cài mới chuẩn hóa 22 bảng)
-- Lưu ý: Không dùng DROP TABLE IF EXISTS để bảo vệ dữ liệu.
-- =====================================================================

-- 1. Bảng roles
CREATE TABLE `roles` (
  `role_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `role_code` varchar(32) NOT NULL,
  `display_name` varchar(100) NOT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`role_id`),
  UNIQUE KEY `uq_roles_role_code` (`role_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 2. Bảng users
CREATE TABLE `users` (
  `user_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `email` varchar(254) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `display_name` varchar(160) NOT NULL,
  `phone_number` varchar(32) DEFAULT NULL,
  `account_status` enum('ACTIVE','PENDING','DISABLED','LOCKED') NOT NULL DEFAULT 'PENDING',
  `last_login_at` datetime(6) DEFAULT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `idx_users_status` (`account_status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 3. Bảng user_roles
CREATE TABLE `user_roles` (
  `user_id` bigint unsigned NOT NULL,
  `role_id` bigint unsigned NOT NULL,
  `assigned_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `assigned_by` bigint unsigned DEFAULT NULL,
  PRIMARY KEY (`user_id`,`role_id`),
  KEY `idx_user_roles_role` (`role_id`,`user_id`),
  KEY `fk_user_roles_assigner` (`assigned_by`),
  CONSTRAINT `fk_user_roles_assigner` FOREIGN KEY (`assigned_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL,
  CONSTRAINT `fk_user_roles_role` FOREIGN KEY (`role_id`) REFERENCES `roles` (`role_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_user_roles_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 4. Bảng user_sessions
CREATE TABLE `user_sessions` (
  `user_session_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `user_id` bigint unsigned NOT NULL,
  `token_hash` char(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `expires_at` datetime(6) NOT NULL,
  `revoked_at` datetime(6) DEFAULT NULL,
  `ip_address` varchar(45) DEFAULT NULL,
  `user_agent` varchar(512) DEFAULT NULL,
  PRIMARY KEY (`user_session_id`),
  UNIQUE KEY `uq_user_sessions_token_hash` (`token_hash`),
  KEY `idx_user_sessions_user_expiry` (`user_id`,`expires_at`),
  CONSTRAINT `fk_user_sessions_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE,
  CONSTRAINT `chk_user_sessions_expiry` CHECK ((`expires_at` > `created_at`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 5. Bảng departments
CREATE TABLE `departments` (
  `department_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `department_code` varchar(32) NOT NULL,
  `name` varchar(160) NOT NULL,
  `description` varchar(500) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`department_id`),
  UNIQUE KEY `uq_departments_code` (`department_code`),
  KEY `idx_departments_active_name` (`is_active`,`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 6. Bảng administrative_classes
CREATE TABLE `administrative_classes` (
  `administrative_class_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `department_id` bigint unsigned NOT NULL,
  `class_code` varchar(32) NOT NULL,
  `name` varchar(120) NOT NULL,
  `admission_year` year DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`administrative_class_id`),
  UNIQUE KEY `uq_admin_classes_department_code` (`department_id`,`class_code`),
  KEY `idx_admin_classes_department` (`department_id`),
  CONSTRAINT `fk_admin_classes_department` FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 7. Bảng students
CREATE TABLE `students` (
  `student_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `user_id` bigint unsigned NOT NULL,
  `administrative_class_id` bigint unsigned NOT NULL,
  `student_code` varchar(32) NOT NULL,
  `date_of_birth` date DEFAULT NULL,
  `student_status` enum('ACTIVE','SUSPENDED','GRADUATED','WITHDRAWN') NOT NULL DEFAULT 'ACTIVE',
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`student_id`),
  UNIQUE KEY `uq_students_user` (`user_id`),
  UNIQUE KEY `uq_students_code` (`student_code`),
  KEY `idx_students_admin_class_status` (`administrative_class_id`,`student_status`),
  CONSTRAINT `fk_students_admin_class` FOREIGN KEY (`administrative_class_id`) REFERENCES `administrative_classes` (`administrative_class_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_students_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 8. Bảng lecturers
CREATE TABLE `lecturers` (
  `lecturer_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `user_id` bigint unsigned NOT NULL,
  `department_id` bigint unsigned NOT NULL,
  `staff_code` varchar(32) NOT NULL,
  `lecturer_status` enum('ACTIVE','INACTIVE') NOT NULL DEFAULT 'ACTIVE',
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`lecturer_id`),
  UNIQUE KEY `uq_lecturers_user` (`user_id`),
  UNIQUE KEY `uq_lecturers_staff_code` (`staff_code`),
  KEY `idx_lecturers_department_status` (`department_id`,`lecturer_status`),
  CONSTRAINT `fk_lecturers_department` FOREIGN KEY (`department_id`) REFERENCES `departments` (`department_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_lecturers_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 9. Bảng subjects
CREATE TABLE `subjects` (
  `subject_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `subject_code` varchar(32) NOT NULL,
  `name` varchar(180) NOT NULL,
  `credit_count` tinyint unsigned NOT NULL,
  `description` varchar(1000) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`subject_id`),
  UNIQUE KEY `uq_subjects_code` (`subject_code`),
  KEY `idx_subjects_name` (`name`),
  CONSTRAINT `chk_subjects_credits` CHECK ((`credit_count` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 10. Bảng semesters
CREATE TABLE `semesters` (
  `semester_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `semester_code` varchar(32) NOT NULL,
  `name` varchar(100) NOT NULL,
  `starts_on` date NOT NULL,
  `ends_on` date NOT NULL,
  `semester_status` enum('PLANNED','ACTIVE','COMPLETED','CANCELLED') NOT NULL DEFAULT 'PLANNED',
  PRIMARY KEY (`semester_id`),
  UNIQUE KEY `uq_semesters_code` (`semester_code`),
  KEY `idx_semesters_dates` (`starts_on`,`ends_on`),
  CONSTRAINT `chk_semesters_dates` CHECK ((`ends_on` >= `starts_on`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 11. Bảng classrooms
CREATE TABLE `classrooms` (
  `classroom_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `campus_code` varchar(32) NOT NULL,
  `building_code` varchar(32) NOT NULL,
  `room_code` varchar(32) NOT NULL,
  `capacity` smallint unsigned NOT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`classroom_id`),
  UNIQUE KEY `uq_classrooms_location` (`campus_code`,`building_code`,`room_code`),
  KEY `idx_classrooms_active` (`is_active`),
  CONSTRAINT `chk_classrooms_capacity` CHECK ((`capacity` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 12. Bảng class_sections
CREATE TABLE `class_sections` (
  `class_section_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `subject_id` bigint unsigned NOT NULL,
  `semester_id` bigint unsigned NOT NULL,
  `lecturer_id` bigint unsigned NOT NULL,
  `section_code` varchar(32) NOT NULL,
  `capacity` smallint unsigned DEFAULT NULL,
  `section_status` enum('PLANNED','OPEN','IN_PROGRESS','COMPLETED','CANCELLED') NOT NULL DEFAULT 'PLANNED',
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`class_section_id`),
  UNIQUE KEY `uq_class_sections_semester_code` (`semester_id`,`section_code`),
  UNIQUE KEY `uq_class_sections_id_section` (`class_section_id`,`section_code`),
  KEY `idx_class_sections_subject_semester` (`subject_id`,`semester_id`),
  KEY `idx_class_sections_lecturer_semester` (`lecturer_id`,`semester_id`),
  CONSTRAINT `fk_class_sections_lecturer` FOREIGN KEY (`lecturer_id`) REFERENCES `lecturers` (`lecturer_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_class_sections_semester` FOREIGN KEY (`semester_id`) REFERENCES `semesters` (`semester_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_class_sections_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`subject_id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_class_sections_capacity` CHECK (((`capacity` is null) or (`capacity` > 0)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 13. Bảng enrollments
CREATE TABLE `enrollments` (
  `enrollment_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `student_id` bigint unsigned NOT NULL,
  `class_section_id` bigint unsigned NOT NULL,
  `enrollment_status` enum('REGISTERED','WITHDRAWN','COMPLETED') NOT NULL DEFAULT 'REGISTERED',
  `enrolled_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `status_changed_at` datetime(6) DEFAULT NULL,
  `created_by` bigint unsigned DEFAULT NULL,
  PRIMARY KEY (`enrollment_id`),
  UNIQUE KEY `uq_enrollments_student_section` (`student_id`,`class_section_id`),
  KEY `idx_enrollments_section_student` (`class_section_id`,`student_id`),
  KEY `idx_enrollments_section_status` (`class_section_id`,`enrollment_status`),
  KEY `idx_enrollments_student_status` (`student_id`,`enrollment_status`),
  KEY `fk_enrollments_creator` (`created_by`),
  CONSTRAINT `fk_enrollments_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL,
  CONSTRAINT `fk_enrollments_section` FOREIGN KEY (`class_section_id`) REFERENCES `class_sections` (`class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_enrollments_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`student_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 14. Bảng schedules
CREATE TABLE `schedules` (
  `schedule_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `class_section_id` bigint unsigned NOT NULL,
  `classroom_id` bigint unsigned NOT NULL,
  `weekday` tinyint unsigned NOT NULL,
  `starts_at` time NOT NULL,
  `ends_at` time NOT NULL,
  `effective_from` date NOT NULL,
  `effective_until` date DEFAULT NULL,
  `schedule_status` enum('ACTIVE','SUSPENDED','CANCELLED') NOT NULL DEFAULT 'ACTIVE',
  `created_by` bigint unsigned DEFAULT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`schedule_id`),
  UNIQUE KEY `uq_schedules_id_section` (`schedule_id`,`class_section_id`),
  KEY `idx_schedules_section_dates` (`class_section_id`,`effective_from`,`effective_until`),
  KEY `idx_schedules_room_weekday` (`classroom_id`,`weekday`,`starts_at`,`ends_at`),
  KEY `fk_schedules_creator` (`created_by`),
  CONSTRAINT `fk_schedules_classroom` FOREIGN KEY (`classroom_id`) REFERENCES `classrooms` (`classroom_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_schedules_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL,
  CONSTRAINT `fk_schedules_section` FOREIGN KEY (`class_section_id`) REFERENCES `class_sections` (`class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_schedules_effective_dates` CHECK (((`effective_until` is null) or (`effective_until` >= `effective_from`))),
  CONSTRAINT `chk_schedules_times` CHECK ((`ends_at` > `starts_at`)),
  CONSTRAINT `chk_schedules_weekday` CHECK ((`weekday` between 1 and 7))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 15. Bảng schedule_change_logs
CREATE TABLE `schedule_change_logs` (
  `schedule_change_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `schedule_id` bigint unsigned NOT NULL,
  `changed_by` bigint unsigned NOT NULL,
  `change_reason` varchar(500) NOT NULL,
  `before_data` json NOT NULL,
  `after_data` json NOT NULL,
  `changed_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`schedule_change_id`),
  KEY `idx_schedule_changes_schedule_time` (`schedule_id`,`changed_at`),
  KEY `idx_schedule_changes_actor_time` (`changed_by`,`changed_at`),
  CONSTRAINT `fk_schedule_changes_actor` FOREIGN KEY (`changed_by`) REFERENCES `users` (`user_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_schedule_changes_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`schedule_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 16. Bảng face_profiles
CREATE TABLE `face_profiles` (
  `face_profile_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `student_id` bigint unsigned NOT NULL,
  `registered_by` bigint unsigned NOT NULL,
  `encrypted_template` mediumblob NOT NULL,
  `encryption_key_version` varchar(64) NOT NULL,
  `model_name` varchar(100) NOT NULL,
  `model_version` varchar(64) NOT NULL,
  `consent_version` varchar(64) NOT NULL,
  `consented_at` datetime(6) NOT NULL,
  `profile_status` enum('ACTIVE','REVOKED','RE_ENROLLMENT_REQUIRED') NOT NULL DEFAULT 'ACTIVE',
  `revoked_at` datetime(6) DEFAULT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`face_profile_id`),
  UNIQUE KEY `uq_face_profiles_student` (`student_id`),
  KEY `idx_face_profiles_status` (`profile_status`),
  KEY `fk_face_profiles_registrar` (`registered_by`),
  CONSTRAINT `fk_face_profiles_registrar` FOREIGN KEY (`registered_by`) REFERENCES `users` (`user_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_face_profiles_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`student_id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_face_profiles_revoked_at` CHECK (((`profile_status` <> _utf8mb4'REVOKED') or (`revoked_at` is not null)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 17. Bảng attendance_sessions
CREATE TABLE `attendance_sessions` (
  `attendance_session_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `class_section_id` bigint unsigned NOT NULL,
  `schedule_id` bigint unsigned DEFAULT NULL,
  `session_date` date NOT NULL,
  `scheduled_start_at` datetime(6) NOT NULL,
  `scheduled_end_at` datetime(6) NOT NULL,
  `opened_at` datetime(6) DEFAULT NULL,
  `closed_at` datetime(6) DEFAULT NULL,
  `late_after_minutes` smallint unsigned NOT NULL DEFAULT '0',
  `session_status` enum('SCHEDULED','OPEN','CLOSED','CANCELLED') NOT NULL DEFAULT 'SCHEDULED',
  `created_by` bigint unsigned NOT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`attendance_session_id`),
  UNIQUE KEY `uq_attendance_sessions_id_section` (`attendance_session_id`,`class_section_id`),
  UNIQUE KEY `uq_attendance_sessions_schedule_date` (`schedule_id`,`session_date`),
  KEY `idx_attendance_sessions_section_date` (`class_section_id`,`session_date`),
  KEY `idx_attendance_sessions_creator` (`created_by`,`created_at`),
  KEY `fk_attendance_sessions_schedule_section` (`schedule_id`,`class_section_id`),
  CONSTRAINT `fk_attendance_sessions_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`user_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_attendance_sessions_schedule_section` FOREIGN KEY (`schedule_id`, `class_section_id`) REFERENCES `schedules` (`schedule_id`, `class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_attendance_sessions_section` FOREIGN KEY (`class_section_id`) REFERENCES `class_sections` (`class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_attendance_sessions_actual_times` CHECK (((`closed_at` is null) or (`opened_at` is null) or (`closed_at` >= `opened_at`))),
  CONSTRAINT `chk_attendance_sessions_scheduled_times` CHECK ((`scheduled_end_at` > `scheduled_start_at`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 18. Bảng attendance_records
CREATE TABLE `attendance_records` (
  `attendance_record_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `attendance_session_id` bigint unsigned NOT NULL,
  `class_section_id` bigint unsigned NOT NULL,
  `student_id` bigint unsigned NOT NULL,
  `attendance_status` enum('PRESENT','LATE','ABSENT','EXCUSED','NEEDS_REVIEW') NOT NULL DEFAULT 'ABSENT',
  `recognition_status` enum('NOT_ATTEMPTED','MATCHED','NO_MATCH','MANUAL') NOT NULL DEFAULT 'NOT_ATTEMPTED',
  `similarity_score` decimal(7,6) DEFAULT NULL,
  `attendance_source` enum('FACE','MANUAL','SYSTEM') NOT NULL DEFAULT 'SYSTEM',
  `marked_at` datetime(6) DEFAULT NULL,
  `updated_by` bigint unsigned DEFAULT NULL,
  `note` varchar(500) DEFAULT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`attendance_record_id`),
  UNIQUE KEY `uq_attendance_records_session_student` (`attendance_session_id`,`student_id`),
  KEY `idx_attendance_records_section_student` (`class_section_id`,`student_id`),
  KEY `idx_attendance_records_session_status` (`attendance_session_id`,`attendance_status`),
  KEY `idx_attendance_records_student_time` (`student_id`,`marked_at`),
  KEY `fk_attendance_records_session_section` (`attendance_session_id`,`class_section_id`),
  KEY `fk_attendance_records_enrollment` (`student_id`,`class_section_id`),
  KEY `fk_attendance_records_updater` (`updated_by`),
  CONSTRAINT `fk_attendance_records_enrollment` FOREIGN KEY (`student_id`, `class_section_id`) REFERENCES `enrollments` (`student_id`, `class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_attendance_records_session_section` FOREIGN KEY (`attendance_session_id`, `class_section_id`) REFERENCES `attendance_sessions` (`attendance_session_id`, `class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_attendance_records_updater` FOREIGN KEY (`updated_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL,
  CONSTRAINT `chk_attendance_records_similarity` CHECK (((`similarity_score` is null) or ((`similarity_score` >= 0) and (`similarity_score` <= 1))))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 19. Bảng recognition_attempts
CREATE TABLE `recognition_attempts` (
  `recognition_attempt_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `attendance_session_id` bigint unsigned NOT NULL,
  `class_section_id` bigint unsigned NOT NULL,
  `student_id` bigint unsigned NOT NULL,
  `outcome` enum('MATCHED','NO_MATCH','QUALITY_REJECTED','ERROR') NOT NULL,
  `similarity_score` decimal(7,6) DEFAULT NULL,
  `model_name` varchar(100) NOT NULL,
  `model_version` varchar(64) NOT NULL,
  `attempted_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`recognition_attempt_id`),
  KEY `idx_recognition_attempts_session_student_time` (`attendance_session_id`,`student_id`,`attempted_at`),
  KEY `idx_recognition_attempts_section_student` (`class_section_id`,`student_id`),
  KEY `fk_recognition_attempts_session_section` (`attendance_session_id`,`class_section_id`),
  KEY `fk_recognition_attempts_enrollment` (`student_id`,`class_section_id`),
  CONSTRAINT `fk_recognition_attempts_enrollment` FOREIGN KEY (`student_id`, `class_section_id`) REFERENCES `enrollments` (`student_id`, `class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_recognition_attempts_session_section` FOREIGN KEY (`attendance_session_id`, `class_section_id`) REFERENCES `attendance_sessions` (`attendance_session_id`, `class_section_id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_recognition_attempts_similarity` CHECK (((`similarity_score` is null) or ((`similarity_score` >= 0) and (`similarity_score` <= 1))))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 20. Bảng attendance_adjustments
CREATE TABLE `attendance_adjustments` (
  `attendance_adjustment_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `attendance_record_id` bigint unsigned NOT NULL,
  `changed_by` bigint unsigned NOT NULL,
  `old_status` enum('PRESENT','LATE','ABSENT','EXCUSED','NEEDS_REVIEW') NOT NULL,
  `new_status` enum('PRESENT','LATE','ABSENT','EXCUSED','NEEDS_REVIEW') NOT NULL,
  `reason` varchar(500) NOT NULL,
  `changed_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`attendance_adjustment_id`),
  KEY `idx_attendance_adjustments_record_time` (`attendance_record_id`,`changed_at`),
  KEY `idx_attendance_adjustments_actor_time` (`changed_by`,`changed_at`),
  CONSTRAINT `fk_attendance_adjustments_actor` FOREIGN KEY (`changed_by`) REFERENCES `users` (`user_id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_attendance_adjustments_record` FOREIGN KEY (`attendance_record_id`) REFERENCES `attendance_records` (`attendance_record_id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_attendance_adjustments_changed` CHECK ((`old_status` <> `new_status`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 21. Bảng audit_logs
CREATE TABLE `audit_logs` (
  `audit_log_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `actor_user_id` bigint unsigned DEFAULT NULL,
  `action_code` varchar(64) NOT NULL,
  `entity_type` varchar(64) NOT NULL,
  `entity_id` varchar(64) DEFAULT NULL,
  `occurred_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `ip_address` varchar(45) DEFAULT NULL,
  `request_id` varchar(64) DEFAULT NULL,
  `details` json DEFAULT NULL,
  PRIMARY KEY (`audit_log_id`),
  KEY `idx_audit_logs_actor_time` (`actor_user_id`,`occurred_at`),
  KEY `idx_audit_logs_entity_time` (`entity_type`,`entity_id`,`occurred_at`),
  KEY `idx_audit_logs_action_time` (`action_code`,`occurred_at`),
  CONSTRAINT `fk_audit_logs_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 22. Bảng email_otps
CREATE TABLE `email_otps` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `user_id` bigint unsigned NOT NULL,
  `otp_hash` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `purpose` enum('REGISTRATION','RESET_PASSWORD','LOGIN_VERIFICATION') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'REGISTRATION',
  `expires_at` datetime(6) NOT NULL,
  `attempts` int NOT NULL DEFAULT '0',
  `consumed_at` datetime(6) DEFAULT NULL,
  `created_at` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `idx_email_otps_user` (`user_id`),
  CONSTRAINT `fk_email_otps_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
