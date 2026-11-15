export type RoleName = 'ADMIN' | 'LECTURER' | 'STUDENT';

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  phone?: string;
  avatar_url?: string;
  account_status: 'ACTIVE' | 'PENDING' | 'DISABLED' | 'LOCKED';
  roles: RoleName[];
  student_id?: number;
  student_code?: string;
  lecturer_id?: number;
  lecturer_code?: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user_id: number;
  username: string;
  full_name: string;
  email: string;
  roles: RoleName[];
  student_id?: number;
  student_code?: string;
  lecturer_id?: number;
  lecturer_code?: string;
}

export interface Department {
  id: number;
  department_code: string;
  department_name: string;
  description?: string;
  is_active?: boolean;
  created_at: string;
}

export interface AdministrativeClass {
  id: number;
  class_code: string;
  class_name: string;
  department_id: number;
  department_name?: string;
  admission_year?: number | null;
  is_active: boolean;
}

export interface Student {
  id: number;
  user_id: number;
  student_code: string;
  full_name: string;
  email: string;
  phone?: string;
  administrative_class_id: number;
  class_code?: string;
  department_id: number;
  department_name?: string;
  date_of_birth?: string;
  student_status: 'ACTIVE' | 'SUSPENDED' | 'GRADUATED' | 'WITHDRAWN';
  account_status?: 'ACTIVE' | 'PENDING' | 'DISABLED' | 'LOCKED';
  has_face_profile: boolean;
  created_at: string;
}

export interface Lecturer {
  id: number;
  user_id: number;
  lecturer_code: string;
  full_name: string;
  email: string;
  phone?: string;
  department_id: number;
  department_name?: string;
  status: 'ACTIVE' | 'INACTIVE';
  account_status?: 'ACTIVE' | 'PENDING' | 'DISABLED' | 'LOCKED';
  created_at: string;
}

export interface Subject {
  id: number;
  subject_code: string;
  subject_name: string;
  credits: number;
  description?: string;
  is_active: boolean;
  department_ids?: number[];
  department_names?: string[];
}

export interface Semester {
  id: number;
  semester_code: string;
  semester_name: string;
  start_date: string;
  end_date: string;
  semester_status: 'PLANNED' | 'ACTIVE' | 'COMPLETED' | 'CANCELLED';
}

export interface Classroom {
  id: number;
  campus_code: string;
  room_code: string;
  building_code: string;
  capacity: number;
  is_active: boolean;
}

export interface ClassSection {
  id: number;
  section_code: string;
  subject_id: number;
  subject_code?: string;
  subject_name?: string;
  semester_id: number;
  semester_name?: string;
  lecturer_id: number;
  lecturer_name?: string;
  department_id?: number;
  department_name?: string;
  capacity: number | null;
  current_enrollment: number;
  status: 'PLANNED' | 'OPEN' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED';
  created_at: string;
}

export interface Schedule {
  id: number;
  class_section_id: number;
  section_code?: string;
  subject_id?: number;
  subject_name?: string;
  semester_id?: number;
  semester_name?: string;
  lecturer_id?: number;
  lecturer_name?: string;
  department_id?: number;
  department_name?: string;
  classroom_id?: number;
  room_code?: string;
  building_code?: string;
  weekday: number;
  starts_at: string;
  ends_at: string;
  effective_from: string;
  effective_until: string | null;
  schedule_status: 'ACTIVE' | 'SUSPENDED' | 'CANCELLED';
}

export interface AttendanceSession {
  id: number;
  session_code: string;
  class_section_id: number;
  section_code: string;
  subject_name: string;
  lecturer_name: string;
  session_date: string;
  scheduled_start_at: string;
  scheduled_end_at: string;
  opened_at?: string | null;
  closed_at?: string | null;
  session_status: 'SCHEDULED' | 'OPEN' | 'CLOSED' | 'CANCELLED';
  late_after_minutes: number;
  round_windows?: Partial<Record<'CHECK_IN' | 'CHECK_OUT', {
    opens_at: string;
    closes_at: string;
  }>>;
  total_enrolled?: number;
  present_count?: number;
  late_count?: number;
  absent_count?: number;
  created_at: string;
}

export interface AttendanceRecord {
  id: number;
  attendance_session_id: number;
  session_code?: string;
  student_id: number;
  student_code: string;
  student_name: string;
  attendance_status: 'PRESENT' | 'LATE' | 'ABSENT' | 'EXCUSED' | 'NEEDS_REVIEW';
  marked_at?: string | null;
  recognition_status: 'NOT_ATTEMPTED' | 'MATCHED' | 'NO_MATCH' | 'MANUAL';
  similarity_score?: number | null;
  attendance_source: 'FACE' | 'MANUAL' | 'SYSTEM';
  rounds?: Array<{
    round_type: 'CHECK_IN' | 'CHECK_OUT';
    attendance_status: 'PRESENT' | 'LATE' | 'ABSENT' | 'EXCUSED' | 'NEEDS_REVIEW';
    marked_at?: string | null;
    recognition_status?: 'NOT_ATTEMPTED' | 'MATCHED' | 'NO_MATCH' | 'MANUAL';
    attendance_source?: 'FACE' | 'MANUAL' | 'SYSTEM';
    similarity_score?: number | null;
  }>;
  created_at: string;
  updated_at: string;
}

export interface RecognitionAttempt {
  id: number;
  attendance_session_id: number;
  student_id?: number;
  student_code?: string;
  student_name?: string;
  outcome: 'MATCHED' | 'NO_MATCH' | 'QUALITY_REJECTED' | 'ERROR';
  similarity_score?: number | null;
  model_name: string;
  model_version: string;
  attempted_at: string;
}

export interface AuditLog {
  id: number;
  user_id?: number;
  user_name: string;
  user_email?: string;
  action: string;
  entity_type: string;
  entity_id?: string;
  details?: any;
  ip_address?: string;
  created_at: string;
}

export interface AdminDashboardData {
  total_students: number;
  total_lecturers: number;
  total_departments: number;
  total_class_sections: number;
  total_subjects: number;
  total_attendance_sessions: number;
  overall_attendance_rate: number;
  today_sessions_count: number;
  late_count: number;
  absent_count: number;
  failed_attempts_count: number;
  attendance_trends: Array<{
    date: string;
    present: number;
    late: number;
    absent: number;
  }>;
  recent_activities: Array<{
    id: number;
    action: string;
    user_name: string;
    entity_type: string;
    created_at: string;
  }>;
}

export interface LecturerDashboardData {
  assigned_sections_count: number;
  total_students: number;
  active_sessions_count: number;
  average_attendance_rate: number;
  recent_sessions: Array<{
    id: number;
    scheduled_start_at: string;
    scheduled_end_at: string;
    section_code: string;
    subject_name: string;
    session_date: string;
    status: string;
  }>;
}

export interface StudentDashboardData {
  student_id: number;
  student_code: string;
  student_name: string;
  class_name: string;
  has_face_profile: boolean;
  face_profile_status: 'ACTIVE' | 'REVOKED' | 'RE_ENROLLMENT_REQUIRED' | 'NOT_REGISTERED';
  enrolled_courses_count: number;
  semesters: Array<{
    id: number;
    semester_code: string;
    semester_name: string;
  }>;
  selected_semester_id: number | null;
  total_attended_sessions: number;
  attendance_rate: number | null;
  today_classes: Array<{
    id: number;
    section_code: string;
    subject_name: string;
    room: string;
    starts_at: string;
    ends_at: string;
  }>;
  recent_attendance_history: Array<{
    id: number;
    session_code: string;
    section_code: string;
    subject_name: string;
    session_date: string;
    marked_at: string | null;
    status: string;
    similarity_score?: number | null;
  }>;
}
