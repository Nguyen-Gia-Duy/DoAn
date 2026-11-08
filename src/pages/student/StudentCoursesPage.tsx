import React, { useEffect, useState } from 'react';
import axios from 'axios';
import { AlertCircle, BookOpen, Calendar, Clock } from 'lucide-react';
import api from '../../services/api';

interface StudentCourse {
  enrollment_id: number;
  section_code: string;
  subject_code: string;
  subject_name: string;
  semester_code: string;
  semester_name: string;
  lecturer_name: string;
  enrollment_status: 'REGISTERED' | 'WITHDRAWN' | 'COMPLETED';
  section_status: string;
  schedule_count: number;
}

interface StudentSchedule {
  schedule_id: number;
  section_code: string;
  subject_code: string;
  subject_name: string;
  semester_name: string;
  lecturer_name: string;
  room: string;
  weekday: number;
  starts_at: string;
  ends_at: string;
  effective_from: string;
  effective_until: string | null;
  schedule_status: 'ACTIVE' | 'SUSPENDED' | 'CANCELLED';
}

const weekdayNames = ['', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ Nhật'];

const errorMessage = (error: unknown) =>
  axios.isAxiosError(error)
    ? error.response?.data?.detail || 'Không thể tải dữ liệu học phần.'
    : 'Không thể tải dữ liệu học phần.';

export const StudentCoursesPage: React.FC = () => {
  const [courses, setCourses] = useState<StudentCourse[]>([]);
  const [schedule, setSchedule] = useState<StudentSchedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<StudentCourse[]>('/student/me/courses'),
      api.get<StudentSchedule[]>('/student/me/schedule'),
    ])
      .then(([courseResponse, scheduleResponse]) => {
        if (!active) return;
        setCourses(courseResponse.data);
        setSchedule(scheduleResponse.data);
      })
      .catch((requestError: unknown) => {
        if (active) setError(errorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  if (loading) return <div className="p-8 text-sm text-slate-500">Đang tải học phần và lịch học...</div>;
  if (error) return <div role="alert" className="m-8 flex items-center gap-2 text-sm text-red-700"><AlertCircle className="h-4 w-4" />{error}</div>;

  return (
    <div className="mx-auto max-w-6xl space-y-8 p-6 lg:p-8">
      <header>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white">Học phần và lịch học</h1>
        <p className="mt-2 text-sm text-slate-500">Thông tin được giới hạn theo các học phần đã ghi danh của bạn.</p>
      </header>

      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold"><BookOpen className="h-5 w-5 text-blue-600" />Học phần của tôi</h2>
        {courses.length ? courses.map((course) => (
          <article key={course.enrollment_id} className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="font-bold">{course.subject_name} <span className="font-medium text-slate-500">({course.subject_code})</span></h3>
                <p className="mt-1 text-sm text-slate-500">Lớp {course.section_code} · {course.semester_code} — {course.semester_name}</p>
                <p className="mt-1 text-sm text-slate-500">Giảng viên: {course.lecturer_name}</p>
              </div>
              <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700 dark:bg-blue-950 dark:text-blue-200">
                {course.enrollment_status === 'REGISTERED' ? 'Đang học'
                  : course.enrollment_status === 'COMPLETED' ? 'Đã hoàn thành' : 'Đã rút'}
              </span>
            </div>
            <p className="mt-3 text-xs text-slate-500">Lịch hiện có: {course.schedule_count} mục · Trạng thái lớp: {course.section_status}</p>
          </article>
        )) : (
          <p className="rounded-2xl border border-dashed border-slate-300 p-6 text-sm text-slate-500">
            Bạn chưa có học phần. Vui lòng liên hệ giảng viên hoặc quản trị viên; trang này không tự ghi danh.
          </p>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold"><Calendar className="h-5 w-5 text-blue-600" />Lịch học theo tuần</h2>
        {schedule.length ? schedule.map((item) => (
          <article key={item.schedule_id} className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold">{item.subject_name} ({item.section_code})</h3>
                <p className="mt-1 text-sm text-slate-500">{item.semester_name} · Giảng viên: {item.lecturer_name} · Phòng: {item.room}</p>
              </div>
              <span className={`rounded-full px-3 py-1 text-xs font-semibold ${item.schedule_status === 'ACTIVE' ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-200' : 'bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-200'}`}>
                {item.schedule_status === 'ACTIVE' ? 'Đang áp dụng' : item.schedule_status === 'SUSPENDED' ? 'Tạm ngưng' : 'Đã hủy'}
              </span>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-slate-600 dark:text-slate-300">
              <span className="flex items-center gap-1"><Clock className="h-4 w-4" />{weekdayNames[item.weekday] || 'Ngày chưa xác định'}, {item.starts_at}–{item.ends_at}</span>
              <span>Hiệu lực: {item.effective_from} – {item.effective_until || 'đến khi có cập nhật'}</span>
            </div>
          </article>
        )) : (
          <p className="rounded-2xl border border-dashed border-slate-300 p-6 text-sm text-slate-500">Chưa có lịch học cho các lớp đang ghi danh.</p>
        )}
      </section>
    </div>
  );
};

export default StudentCoursesPage;
