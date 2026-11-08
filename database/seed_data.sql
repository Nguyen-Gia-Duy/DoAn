-- =====================================================================
-- SEED DATA: faceattend
-- Dữ liệu mẫu khởi tạo cho cài đặt mới hệ thống FaceAttend Enterprise
-- Chuẩn hóa theo 22 bảng thực tế của hệ thống
-- Mật khẩu mặc định:
-- Admin: Admin@123
-- Lecturer: Lecturer@123
-- Student: Student@123
-- Bcrypt hash: $2b$12$K89nZf4k5aZtB0E4rBvLPeG5m1y6lR7aGq8w9e0r1t2y3u4i5o6p
-- =====================================================================

-- 1. Roles
INSERT INTO `roles` (`role_id`, `role_code`, `display_name`) VALUES
(1, 'ADMIN', 'Quản trị viên'),
(2, 'LECTURER', 'Giảng viên'),
(3, 'STUDENT', 'Sinh viên')
ON DUPLICATE KEY UPDATE `display_name` = VALUES(`display_name`);

-- 2. Users (Admin@123, Lecturer@123, Student@123)
-- Hash: $2b$12$4O.4QG74w5/0vA3J644Hfe.722vD4P9eI1qE.g4M8sP8h8gX6bA5G
INSERT INTO `users` (`user_id`, `email`, `password_hash`, `display_name`, `phone_number`, `account_status`) VALUES
(1, 'admin@faceattend.edu.vn', '$2b$12$4O.4QG74w5/0vA3J644Hfe.722vD4P9eI1qE.g4M8sP8h8gX6bA5G', 'Quản trị viên Hệ thống', '0901234567', 'ACTIVE'),
(2, 'an.nguyen@faceattend.edu.vn', '$2b$12$4O.4QG74w5/0vA3J644Hfe.722vD4P9eI1qE.g4M8sP8h8gX6bA5G', 'TS. Nguyễn Văn An', '0912345678', 'ACTIVE'),
(3, 'bich.tran@faceattend.edu.vn', '$2b$12$4O.4QG74w5/0vA3J644Hfe.722vD4P9eI1qE.g4M8sP8h8gX6bA5G', 'ThS. Trần Thị Bích', '0923456789', 'ACTIVE'),
(4, 'nguyengiaduy2005@gmail.com', '$2b$12$4O.4QG74w5/0vA3J644Hfe.722vD4P9eI1qE.g4M8sP8h8gX6bA5G', 'Nguyễn Gia Duy', '0934567890', 'ACTIVE'),
(5, 'nam.le@faceattend.edu.vn', '$2b$12$4O.4QG74w5/0vA3J644Hfe.722vD4P9eI1qE.g4M8sP8h8gX6bA5G', 'Lê Hoàng Nam', '0945678901', 'ACTIVE'),
(6, 'mai.pham@faceattend.edu.vn', '$2b$12$4O.4QG74w5/0vA3J644Hfe.722vD4P9eI1qE.g4M8sP8h8gX6bA5G', 'Phạm Thị Mai', '0956789012', 'ACTIVE');

-- 3. User Roles
INSERT INTO `user_roles` (`user_id`, `role_id`, `assigned_by`) VALUES
(1, 1, 1),
(2, 2, 1),
(3, 2, 1),
(4, 3, 1),
(5, 3, 1),
(6, 3, 1);

-- 4. Departments
INSERT INTO `departments` (`department_id`, `department_code`, `name`, `description`, `is_active`) VALUES
(1, 'CNTT', 'Khoa Công nghệ Thông tin', 'Khoa Công nghệ Thông tin & Truyền thông', 1),
(2, 'DTVT', 'Khoa Điện tử Viễn thông', 'Khoa Điện tử & Viễn thông', 1),
(3, 'KTQT', 'Khoa Kinh tế & Quản trị', 'Khoa Quản trị Kinh doanh', 1);

-- 5. Administrative Classes
INSERT INTO `administrative_classes` (`administrative_class_id`, `department_id`, `class_code`, `name`, `admission_year`, `is_active`) VALUES
(1, 1, 'CNTT-K20A', 'Lớp Kỹ nghệ phần mềm K20A', 2020, 1),
(2, 1, 'CNTT-K20B', 'Lớp Trí tuệ nhân tạo K20B', 2020, 1),
(3, 2, 'DTVT-K20A', 'Lớp Hệ thống nhúng K20A', 2020, 1);

-- 6. Students
INSERT INTO `students` (`student_id`, `user_id`, `administrative_class_id`, `student_code`, `date_of_birth`, `student_status`) VALUES
(1, 4, 1, 'B20DCCN001', '2002-05-15', 'ACTIVE'),
(2, 5, 1, 'B20DCCN002', '2002-08-20', 'ACTIVE'),
(3, 6, 2, 'B20DCCN003', '2002-11-10', 'ACTIVE');

-- 7. Lecturers
INSERT INTO `lecturers` (`lecturer_id`, `user_id`, `department_id`, `staff_code`, `lecturer_status`) VALUES
(1, 2, 1, 'GV001', 'ACTIVE'),
(2, 3, 1, 'GV002', 'ACTIVE');

-- 8. Subjects
INSERT INTO `subjects` (`subject_id`, `subject_code`, `name`, `credit_count`, `description`, `is_active`) VALUES
(1, 'INT1340', 'Trí tuệ Nhân tạo & Thị giác Máy tính', 3, 'Deep Learning, CNN, Nhận diện khuôn mặt', 1),
(2, 'INT1420', 'Kiến trúc Phần mềm Nâng cao', 3, 'Clean Architecture, Microservices', 1),
(3, 'INT1200', 'Cơ sở Dữ liệu Phân tán', 3, 'MySQL Optimization, Transactions, ACID', 1);

-- 9. Semesters
INSERT INTO `semesters` (`semester_id`, `semester_code`, `name`, `starts_on`, `ends_on`, `semester_status`) VALUES
(1, '2024_1', 'Học kỳ 1 (2024 - 2025)', '2024-09-01', '2025-01-15', 'ACTIVE'),
(2, '2024_2', 'Học kỳ 2 (2024 - 2025)', '2025-02-01', '2025-06-30', 'PLANNED');

-- 10. Classrooms
INSERT INTO `classrooms` (`classroom_id`, `campus_code`, `building_code`, `room_code`, `capacity`, `is_active`) VALUES
(1, 'CS1', 'A1', '301', 60, 1),
(2, 'CS1', 'B2', '204', 45, 1),
(3, 'CS1', 'C', 'LAB-AI', 40, 1);

-- 11. Class Sections
INSERT INTO `class_sections` (`class_section_id`, `subject_id`, `semester_id`, `lecturer_id`, `section_code`, `capacity`, `section_status`) VALUES
(1, 1, 1, 1, 'INT1340-01', 60, 'OPEN'),
(2, 2, 1, 2, 'INT1420-02', 60, 'OPEN');

-- 12. Enrollments
INSERT INTO `enrollments` (`enrollment_id`, `student_id`, `class_section_id`, `enrollment_status`, `created_by`) VALUES
(1, 1, 1, 'REGISTERED', 1),
(2, 2, 1, 'REGISTERED', 1),
(3, 3, 1, 'REGISTERED', 1),
(4, 1, 2, 'REGISTERED', 1),
(5, 2, 2, 'REGISTERED', 1);

-- 13. Schedules (1=Thứ 2, ..., 7=Chủ Nhật)
INSERT INTO `schedules` (`schedule_id`, `class_section_id`, `classroom_id`, `weekday`, `starts_at`, `ends_at`, `effective_from`, `effective_until`, `schedule_status`, `created_by`) VALUES
(1, 1, 3, 1, '07:30:00', '10:00:00', '2024-09-02', '2025-01-15', 'ACTIVE', 1),
(2, 1, 3, 4, '13:00:00', '15:30:00', '2024-09-05', '2025-01-15', 'ACTIVE', 1),
(3, 2, 1, 2, '08:00:00', '11:15:00', '2024-09-03', '2025-01-15', 'ACTIVE', 1);
