import React, { useEffect, useState } from 'react';
import { useAuth } from '../../contexts/AuthContext';
import api from '../../services/api';
import { AlertCircle, Layers, Calendar, Users, Eye, X } from 'lucide-react';
import { ClassSection } from '../../types';

interface ScheduleRow {
  id: number;
  class_section_id: number;
  section_code: string;
  subject_name: string;
  room_code: string;
  weekday: number;
  starts_at: string;
  ends_at: string;
  effective_from: string;
  effective_until: string | null;
  schedule_status: string;
}

interface EnrollmentRow {
  id: number;
  student_id: number;
  student_code: string;
  student_name: string;
  class_section_id: number;
  section_code: string;
  subject_name: string;
  enrollment_status: string;
}

const WEEKDAY_LABELS: Record<number, string> = {
  1: 'Thứ Hai',
  2: 'Thứ Ba',
  3: 'Thứ Tư',
  4: 'Thứ Năm',
  5: 'Thứ Sáu',
  6: 'Thứ Bảy',
  7: 'Chủ Nhật',
};

type ActiveTab = 'sections' | 'schedules' | 'enrollments';

export const LecturerClassSectionsPage: React.FC = () => {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<ActiveTab>('sections');
  const [sections, setSections] = useState<ClassSection[]>([]);
  const [schedules, setSchedules] = useState<ScheduleRow[]>([]);
  const [enrollments, setEnrollments] = useState<EnrollmentRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [details, setDetails] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    let isMounted = true;
    setLoading(true);
    setError(null);

    // Chỉ gọi các API giảng viên được phép truy cập
    // Backend tự lọc theo lecturer_id từ token, không tin client
    Promise.all([
      api.get('/class-sections'),
      api.get('/schedules'),
      api.get('/enrollments'),
    ])
      .then(([sectionsRes, schedulesRes, enrollmentsRes]) => {
        if (!isMounted) return;
        setSections(sectionsRes.data || []);
        setSchedules(schedulesRes.data || []);
        setEnrollments(enrollmentsRes.data || []);
      })
      .catch((err) => {
        if (isMounted) {
          const detail = err.response?.data?.detail;
          const status = err.response?.status;
          if (status === 403) {
            setError('Quyền truy cập bị từ chối. Vui lòng đăng xuất và đăng nhập lại.');
          } else {
            setError(detail || 'Không thể tải dữ liệu lớp học phần.');
          }
        }
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => { isMounted = false; };
  }, [user?.lecturer_id]);

  const tabClass = (tab: ActiveTab) =>
    `flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold transition-all ${
      activeTab === tab
        ? 'bg-indigo-600 text-white shadow-sm'
        : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
    }`;

  return (
    <div className="p-6 lg:p-8 space-y-6">
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
          LỚP HỌC PHẦN CỦA TÔI
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Lớp học phần, lịch dạy và sinh viên ghi danh trong phạm vi phân công
        </p>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3 overflow-x-auto">
        <button type="button" className={tabClass('sections')} onClick={() => setActiveTab('sections')}>
          <Layers className="w-4 h-4" /> Lớp học phần ({sections.length})
        </button>
        <button type="button" className={tabClass('schedules')} onClick={() => setActiveTab('schedules')}>
          <Calendar className="w-4 h-4" /> Lịch dạy ({schedules.length})
        </button>
        <button type="button" className={tabClass('enrollments')} onClick={() => setActiveTab('enrollments')}>
          <Users className="w-4 h-4" /> Sinh viên ghi danh ({enrollments.length})
        </button>
      </div>

      {error && (
        <div role="alert" className="flex items-center gap-2 text-sm text-red-700 bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800 px-4 py-3 rounded-xl">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          {error}
        </div>
      )}

      {loading && (
        <p className="text-sm text-slate-500 py-8 text-center">Đang tải dữ liệu...</p>
      )}

      {/* Lớp học phần */}
      {!loading && !error && activeTab === 'sections' && (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-900">
              <tr>
                {['Mã lớp HP', 'Tên môn học', 'Học kỳ', 'Sĩ số', 'Trạng thái', 'Thao tác'].map((h) => (
                  <th key={h} className="px-4 py-3 text-left font-semibold text-slate-600 dark:text-slate-400">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {sections.map((sec) => (
                <tr key={sec.id} className="hover:bg-slate-50 dark:hover:bg-slate-900/50">
                  <td className="px-4 py-3 font-mono font-bold text-indigo-600 dark:text-indigo-400">{sec.section_code}</td>
                  <td className="px-4 py-3 font-medium text-slate-900 dark:text-white">{sec.subject_name}</td>
                  <td className="px-4 py-3 text-slate-500">{sec.semester_name}</td>
                  <td className="px-4 py-3">{sec.current_enrollment} / {sec.capacity ?? '∞'}</td>
                  <td className="px-4 py-3">
                    <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                      {sec.status}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      title="Xem ghi danh của lớp này"
                      onClick={() => {
                        setActiveTab('enrollments');
                      }}
                      className="p-1.5 text-slate-500 hover:text-indigo-600 rounded-lg"
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
              {sections.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    Bạn chưa được phân công lớp học phần nào.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Lịch dạy */}
      {!loading && !error && activeTab === 'schedules' && (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-900">
              <tr>
                {['Lớp học phần', 'Môn học', 'Phòng', 'Thứ', 'Giờ học', 'Thời gian áp dụng', 'Trạng thái'].map((h) => (
                  <th key={h} className="px-4 py-3 text-left font-semibold text-slate-600 dark:text-slate-400">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {schedules.map((sch) => (
                <tr key={sch.id} className="hover:bg-slate-50 dark:hover:bg-slate-900/50">
                  <td className="px-4 py-3 font-mono font-bold text-indigo-600">{sch.section_code}</td>
                  <td className="px-4 py-3">{sch.subject_name}</td>
                  <td className="px-4 py-3 font-mono">{sch.room_code}</td>
                  <td className="px-4 py-3">{WEEKDAY_LABELS[sch.weekday] ?? `Thứ ${sch.weekday}`}</td>
                  <td className="px-4 py-3 font-medium">{sch.starts_at} – {sch.ends_at}</td>
                  <td className="px-4 py-3 text-slate-500">
                    {sch.effective_from} → {sch.effective_until ?? 'Không giới hạn'}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                      sch.schedule_status === 'ACTIVE'
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                        : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                    }`}>
                      {sch.schedule_status}
                    </span>
                  </td>
                </tr>
              ))}
              {schedules.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    Chưa có lịch dạy nào được xếp.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Sinh viên ghi danh */}
      {!loading && !error && activeTab === 'enrollments' && (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-900">
              <tr>
                {['MSSV', 'Họ tên sinh viên', 'Lớp học phần', 'Môn học', 'Trạng thái ghi danh'].map((h) => (
                  <th key={h} className="px-4 py-3 text-left font-semibold text-slate-600 dark:text-slate-400">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {enrollments.map((en) => (
                <tr key={en.id} className="hover:bg-slate-50 dark:hover:bg-slate-900/50">
                  <td className="px-4 py-3 font-mono font-bold text-slate-700 dark:text-slate-300">{en.student_code}</td>
                  <td className="px-4 py-3 font-medium text-slate-900 dark:text-white">{en.student_name}</td>
                  <td className="px-4 py-3 font-mono text-indigo-600">{en.section_code}</td>
                  <td className="px-4 py-3">{en.subject_name}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                      en.enrollment_status === 'REGISTERED'
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                        : en.enrollment_status === 'COMPLETED'
                        ? 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300'
                        : 'bg-slate-100 text-slate-600 dark:bg-slate-800'
                    }`}>
                      {en.enrollment_status}
                    </span>
                  </td>
                </tr>
              ))}
              {enrollments.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                    Chưa có sinh viên ghi danh nào.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Detail modal (nếu cần) */}
      {details && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4" role="dialog" aria-modal="true">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 space-y-3 max-h-[80vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">Chi tiết</h2>
              <button type="button" onClick={() => setDetails(null)} className="p-2 text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            {Object.entries(details).map(([key, value]) => (
              <p key={key} className="text-sm break-words">
                <strong className="text-slate-700 dark:text-slate-300">{key}:</strong>{' '}
                {value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value)}
              </p>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default LecturerClassSectionsPage;
