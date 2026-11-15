
import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  Camera,
  ShieldCheck,
  AlertCircle,
  BookOpen,
  Calendar,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../../services/api';
import { StudentDashboardData } from '../../types';

// Ánh xạ trạng thái điểm danh sang tiếng Việt
const getAttendanceStatus = (status: string) => {
  switch (status) {
    case 'PRESENT':
      return {
        label: 'Có mặt',
        className:
          'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300',
      };

    case 'LATE':
      return {
        label: 'Đi muộn',
        className:
          'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300',
      };

    case 'ABSENT':
      return {
        label: 'Vắng mặt',
        className:
          'bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300',
      };

    case 'NEEDS_REVIEW':
      return {
        label: 'Chờ xét duyệt',
        className:
          'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300',
      };

    case 'EXCUSED':
      return {
        label: 'Có phép',
        className:
          'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
      };

    default:
      return {
        label: 'Trạng thái khác',
        className:
          'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
      };
  }
};

export const StudentDashboardPage: React.FC = () => {
  const [dashboard, setDashboard] = useState<StudentDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [semesterId, setSemesterId] = useState('');

  useEffect(() => {
    let isMounted = true;

    setLoading(true);
    setError(null);

    const query = semesterId
      ? `?semester_id=${encodeURIComponent(semesterId)}`
      : '';

    api
      .get(`/dashboard/student${query}`)
      .then((response) => {
        if (isMounted) {
          setDashboard(response.data);
        }
      })
      .catch((requestError) => {
        if (isMounted) {
          setError(
            requestError.response?.data?.detail ||
              'Không thể tải dashboard sinh viên.',
          );
        }
      })
      .finally(() => {
        if (isMounted) {
          setLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [semesterId]);

  if (loading) {
    return (
      <div className="p-8 text-sm text-slate-500">
        Đang tải dashboard...
      </div>
    );
  }

  if (error || !dashboard) {
    return (
      <div
        role="alert"
        className="p-8 flex items-center gap-2 text-sm text-red-700"
      >
        <AlertCircle className="w-4 h-4" />
        {error || 'Chưa có dữ liệu dashboard.'}
      </div>
    );
  }

  return (
    <div className="p-6 lg:p-8 space-y-8 max-w-6xl mx-auto">
      {/* Student Banner */}
      <div className="p-6 lg:p-8 bg-gradient-to-r from-blue-700 via-indigo-700 to-sky-600 rounded-3xl text-white shadow-xl shadow-blue-500/15 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6">
        <div className="flex items-center gap-4">
          <div className="w-16 h-16 rounded-2xl bg-white/20 backdrop-blur-md flex items-center justify-center font-black text-2xl border border-white/30">
            {dashboard.student_name.charAt(0)}
          </div>

          <div>
            <h1 className="text-2xl font-black">
              {dashboard.student_name}
            </h1>

            <p className="text-xs text-sky-200 mt-1">
              MSSV: <strong>{dashboard.student_code}</strong> | Lớp sinh hoạt:{' '}
              <strong>{dashboard.class_name}</strong>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/student/check-in"
            className="px-5 py-2.5 bg-white text-blue-700 hover:bg-sky-50 rounded-xl text-xs font-bold shadow-md transition-all flex items-center gap-2"
          >
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            Điểm danh ngay
          </Link>

          <Link
            to="/student/register-face"
            className="px-4 py-2.5 bg-blue-800/80 hover:bg-blue-800 text-white rounded-xl text-xs font-semibold border border-white/20 transition-all flex items-center gap-1.5"
          >
            <Camera className="w-4 h-4" />
            Khuôn mặt AI
          </Link>
        </div>
      </div>

      {/* Semester Filter */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-slate-900 dark:text-white">
            Tổng quan theo học kỳ
          </h2>

          <p className="text-xs text-slate-500 mt-1">
            Lọc số lớp và chuyên cần theo học kỳ.
          </p>
        </div>

        <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
          Học kỳ

          <select
            value={semesterId}
            onChange={(event) => setSemesterId(event.target.value)}
            className="ml-2 min-w-56 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">Tất cả học kỳ</option>

            {dashboard.semesters.map((semester) => (
              <option key={semester.id} value={semester.id}>
                {semester.semester_code} · {semester.semester_name}
              </option>
            ))}
          </select>
        </label>
      </div>

      {/* KPI Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {/* Attendance Rate */}
        <div className="p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-400 font-semibold uppercase">
              Tỷ lệ chuyên cần
            </div>

            <div className="text-3xl font-black text-blue-600 dark:text-blue-400 mt-1">
              {typeof dashboard.attendance_rate === 'number' &&
              Number.isFinite(dashboard.attendance_rate)
                ? `${dashboard.attendance_rate.toFixed(1)}%`
                : 'Chưa có dữ liệu chuyên cần'}
            </div>

            <div className="text-[11px] text-slate-500 font-medium mt-1">
              {typeof dashboard.attendance_rate !== 'number' ||
              !Number.isFinite(dashboard.attendance_rate)
                ? 'Chưa có dữ liệu chuyên cần'
                : `${dashboard.total_attended_sessions} buổi đã tham dự`}
            </div>
          </div>

          <div className="w-14 h-14 rounded-2xl bg-blue-50 dark:bg-blue-950/50 flex items-center justify-center text-blue-600">
            <CheckCircle2 className="w-7 h-7" />
          </div>
        </div>

        {/* Face Profile Status */}
        <div className="p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-400 font-semibold uppercase">
              Hồ sơ khuôn mặt AI
            </div>

            <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
              {dashboard.face_profile_status === 'ACTIVE'
                ? 'Đang hoạt động'
                : dashboard.face_profile_status === 'REVOKED'
                  ? 'Đã thu hồi'
                  : dashboard.face_profile_status === 'RE_ENROLLMENT_REQUIRED'
                    ? 'Cần đăng ký lại'
                    : 'Chưa đăng ký'}
            </div>

            <div className="text-[11px] text-slate-500 mt-1">
              Trạng thái hồ sơ khuôn mặt
            </div>
          </div>

          <div className="w-14 h-14 rounded-2xl bg-emerald-50 dark:bg-emerald-950/50 flex items-center justify-center text-emerald-600">
            <ShieldCheck className="w-7 h-7" />
          </div>
        </div>

        {/* Enrolled Courses */}
        <div className="p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs flex items-center justify-between">
          <div>
            <div className="text-xs text-slate-400 font-semibold uppercase">
              Học phần theo bộ lọc
            </div>

            <div className="text-3xl font-black text-slate-900 dark:text-white mt-1">
              {Number.isInteger(dashboard.enrolled_courses_count) &&
              dashboard.enrolled_courses_count >= 0
                ? `${dashboard.enrolled_courses_count} lớp`
                : 'Không xác định'}
            </div>

            <div className="text-[11px] text-slate-500 mt-1">
              {dashboard.enrolled_courses_count === 0
                ? 'Bạn chưa có lớp ghi danh. Vui lòng liên hệ người quản lý.'
                : 'Học phần đã đăng ký'}
            </div>
          </div>

          <div className="w-14 h-14 rounded-2xl bg-indigo-50 dark:bg-indigo-950/50 flex items-center justify-center text-indigo-600">
            <BookOpen className="w-7 h-7" />
          </div>
        </div>
      </div>

      {/* Today's Classes */}
      <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs">
        <h2 className="text-base font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
          <Calendar className="w-4 h-4 text-slate-400" />
          Lịch học hôm nay
        </h2>

        {dashboard.today_classes.length > 0 ? (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {dashboard.today_classes.map((item) => (
              <div
                key={item.id}
                className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm"
              >
                <div>
                  <div className="font-semibold text-slate-900 dark:text-white">
                    {item.subject_name} ({item.section_code})
                  </div>

                  <div className="text-xs text-slate-500 mt-1">
                    {item.room}
                  </div>
                </div>

                <div className="font-mono text-slate-600 dark:text-slate-300">
                  {item.starts_at}–{item.ends_at}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-500">
            Hôm nay không có lịch học đã ghi danh.
          </p>
        )}
      </section>

      {/* Attendance History Table */}
      <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs">
        <h2 className="text-base font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
          <Clock className="w-4 h-4 text-slate-400" />
          Lịch sử điểm danh gần đây
        </h2>

        <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
          {dashboard.recent_attendance_history.map((record) => {
            const status = getAttendanceStatus(record.status);

            return (
              <div
                key={record.id}
                className="py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="font-bold text-slate-900 dark:text-white">
                    {record.subject_name} ({record.section_code})
                  </div>

                  <div className="text-slate-500 dark:text-slate-400 mt-1">
                    {record.session_date} | {record.marked_at || 'Không ghi nhận'}
                  </div>
                </div>

                <span
                  className={`inline-flex w-fit shrink-0 px-3 py-1.5 rounded-full text-xs font-bold ${status.className}`}
                >
                  {status.label}
                </span>
              </div>
            );
          })}

          {dashboard.recent_attendance_history.length === 0 && (
            <p className="py-4 text-xs text-slate-500 text-center">
              Chưa có lịch sử điểm danh.
            </p>
          )}
        </div>
      </section>
    </div>
  );
};

export default StudentDashboardPage;
