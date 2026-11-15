export const attendanceStatusMeta: Record<string, { label: string; badgeClass: string; tone: 'success' | 'warning' | 'danger' | 'info' | 'neutral' }> = {
  PRESENT: { label: 'Có mặt', badgeClass: 'bg-emerald-100 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800', tone: 'success' },
  LATE: { label: 'Đi muộn', badgeClass: 'bg-amber-100 text-amber-800 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800', tone: 'warning' },
  ABSENT: { label: 'Vắng mặt', badgeClass: 'bg-rose-100 text-rose-800 border border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800', tone: 'danger' },
  EXCUSED: { label: 'Có phép', badgeClass: 'bg-blue-100 text-blue-800 border border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800', tone: 'info' },
  NEEDS_REVIEW: { label: 'Chờ xem xét', badgeClass: 'bg-orange-100 text-orange-800 border border-orange-200 dark:bg-orange-950/60 dark:text-orange-300 dark:border-orange-800', tone: 'warning' },
  PENDING: { label: 'Chờ xử lý', badgeClass: 'bg-amber-100 text-amber-800 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800', tone: 'warning' },
  APPROVED: { label: 'Đã duyệt', badgeClass: 'bg-emerald-100 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800', tone: 'success' },
  REJECTED: { label: 'Từ chối', badgeClass: 'bg-rose-100 text-rose-800 border border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800', tone: 'danger' },
  ACCEPTED: { label: 'Đã chấp nhận', badgeClass: 'bg-emerald-100 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800', tone: 'success' },
};

export const auditActionMeta: Record<string, { label: string; group: string; tone: 'success' | 'warning' | 'danger' | 'info' | 'neutral' }> = {
  USER_LOGIN_SUCCESS: { label: 'Đã đăng nhập', group: 'auth', tone: 'success' },
  USER_LOGIN_FAILED: { label: 'Đăng nhập thất bại', group: 'failure', tone: 'danger' },
  USER_LOGOUT: { label: 'Đã đăng xuất', group: 'auth', tone: 'info' },
  USER_CONTACT_UPDATED: { label: 'Cập nhật thông tin liên hệ', group: 'data', tone: 'info' },
  PASSWORD_CHANGED: { label: 'Thay đổi mật khẩu', group: 'data', tone: 'warning' },
  PASSWORD_RESET_SUCCESS: { label: 'Đặt lại mật khẩu thành công', group: 'data', tone: 'success' },
  ACCOUNT_ACTIVATED_VIA_OTP: { label: 'Kích hoạt tài khoản qua OTP', group: 'data', tone: 'success' },
  STUDENT_REGISTRATION_REQUESTED: { label: 'Yêu cầu đăng ký sinh viên', group: 'student', tone: 'warning' },
  STUDENT_ACCOUNT_STATUS_CHANGED: { label: 'Thay đổi trạng thái tài khoản sinh viên', group: 'student', tone: 'warning' },
  LECTURER_CREATED: { label: 'Thêm mới giảng viên', group: 'lecturer', tone: 'success' },
  LECTURER_UPDATED: { label: 'Cập nhật giảng viên', group: 'lecturer', tone: 'warning' },
  FACE_PROFILE_REVOKED: { label: 'Thu hồi hồ sơ khuôn mặt', group: 'data', tone: 'warning' },
  FACE_PROFILE_REJECTED: { label: 'Từ chối hồ sơ khuôn mặt', group: 'data', tone: 'danger' },
  ATTENDANCE_SESSION_CLOSED: { label: 'Đóng phiên điểm danh', group: 'attendance', tone: 'info' },
  ATTENDANCE_SESSIONS_AUTO_CLOSED: { label: 'Tự động đóng phiên điểm danh', group: 'attendance', tone: 'info' },
  ATTENDANCE_REVIEW_REQUESTED: { label: 'Gửi đề nghị xem xét điểm danh', group: 'attendance', tone: 'warning' },
  ATTENDANCE_REVIEW_DECISION: { label: 'Xử lý đề nghị xem xét', group: 'attendance', tone: 'success' },
  STUDENTS_BATCH_IMPORTED_CSV: { label: 'Nhập dữ liệu sinh viên theo CSV', group: 'student', tone: 'success' },
};

export const auditEntityMeta: Record<string, string> = {
  user: 'Tài khoản',
  student: 'Sinh viên',
  lecturer: 'Giảng viên',
  class_section: 'Lớp học phần',
  subject: 'Môn học',
  department: 'Khoa',
  attendance_session: 'Phiên điểm danh',
  attendance_record: 'Bản ghi điểm danh',
  face_profile: 'Hồ sơ khuôn mặt',
  review: 'Đề nghị xem xét',
  schedule: 'Lịch học',
  classroom: 'Phòng học',
  semester: 'Học kỳ',
};

export const getAttendanceStatusLabel = (value: string | null | undefined) => {
  if (!value) return 'Không rõ';
  return attendanceStatusMeta[value]?.label || 'Trạng thái khác';
};

export const getAttendanceStatusBadgeClass = (value: string | null | undefined) => {
  if (!value) return 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200';
  return attendanceStatusMeta[value]?.badgeClass || 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200';
};

export const getAuditActionLabel = (value: string | null | undefined) => {
  if (!value) return 'Hoạt động hệ thống';
  return auditActionMeta[value]?.label || 'Hoạt động khác';
};

export const getAuditActionGroup = (value: string | null | undefined) => {
  if (!value) return 'all';
  return auditActionMeta[value]?.group || 'other';
};

export const getAuditActionTone = (value: string | null | undefined) => {
  if (!value) return 'neutral';
  return auditActionMeta[value]?.tone || 'neutral';
};

export const getAuditEntityLabel = (value: string | null | undefined) => {
  if (!value) return 'Hệ thống';
  return auditEntityMeta[value] || value.replace(/[_-]/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());
};

export const formatDisplayDateTime = (value: string | null | undefined, fallback = 'Không ghi nhận') => {
  if (!value) return fallback;

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return fallback;

  const time = date.toLocaleTimeString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
  const fullDate = date.toLocaleDateString('vi-VN');

  return `${time} | ${fullDate}`;
};

export const formatDisplayDate = (value: string | null | undefined, fallback = 'Không có dữ liệu') => {
  if (!value) return fallback;

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return fallback;
  return date.toLocaleDateString('vi-VN');
};
