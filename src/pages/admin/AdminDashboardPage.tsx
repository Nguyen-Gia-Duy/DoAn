import React, { useState, useEffect } from 'react';
import {
  Users,
  GraduationCap,
  Building2,
  BookOpen,
  CalendarCheck,
  TrendingUp,
  AlertTriangle,
  AlertCircle,
  Clock,
  CheckCircle2,
  ShieldAlert,
} from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Legend, CartesianGrid } from 'recharts';
import api from '../../services/api';
import { AdminDashboardData } from '../../types';

export const AdminDashboardPage: React.FC = () => {
  const [stats, setStats] = useState<AdminDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchDashboard = async () => {
      try {
        const res = await api.get('/dashboard/admin');
        if (
          res.data &&
          typeof res.data === 'object' &&
          Array.isArray(res.data.attendance_trends) &&
          Array.isArray(res.data.recent_activities)
        ) {
          setStats(res.data);
        } else {
          throw new Error('Dữ liệu API dashboard chưa đầy đủ cấu trúc.');
        }
      } catch (err) {
        setError((err as any).response?.data?.detail || 'Không thể tải dữ liệu dashboard từ máy chủ.');
      } finally {
        setLoading(false);
      }
    };
    fetchDashboard();
  }, []);

  if (loading) {
    return (
      <div className="p-8 flex items-center justify-center min-h-[400px]">
        <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (error || !stats) {
    return <div role="alert" className="p-8 flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{error || 'Chưa có dữ liệu dashboard.'}</div>;
  }

  const statCards = [
    { title: 'Tổng sinh viên', value: stats.total_students, icon: <GraduationCap className="w-6 h-6 text-blue-600" />, bg: 'bg-blue-50 dark:bg-blue-950/40', emphasis: 'md:col-span-2 lg:col-span-2' },
    { title: 'Giảng viên', value: stats.total_lecturers, icon: <Users className="w-6 h-6 text-indigo-600" />, bg: 'bg-indigo-50 dark:bg-indigo-950/40', emphasis: '' },
    { title: 'Khoa đào tạo', value: stats.total_departments, icon: <Building2 className="w-6 h-6 text-emerald-600" />, bg: 'bg-emerald-50 dark:bg-emerald-950/40', emphasis: '' },
    { title: 'Lớp học phần', value: stats.total_class_sections, icon: <BookOpen className="w-6 h-6 text-amber-600" />, bg: 'bg-amber-50 dark:bg-amber-950/40', emphasis: '' },
    { title: 'Phiên điểm danh', value: stats.total_attendance_sessions, icon: <CalendarCheck className="w-6 h-6 text-purple-600" />, bg: 'bg-purple-50 dark:bg-purple-950/40', emphasis: '' },
    { title: 'Tỷ lệ chuyên cần', value: `${stats.overall_attendance_rate}%`, icon: <TrendingUp className="w-6 h-6 text-teal-600" />, bg: 'bg-teal-50 dark:bg-teal-950/40', emphasis: '' },
  ];

  return (
    <div className="p-6 lg:p-8 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            BẢNG ĐIỀU KHIỂN QUẢN TRỊ VIÊN
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Tổng quan hoạt động và hiệu quả điểm danh của hệ thống.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        {statCards.map((card, idx) => (
          <div
            key={idx}
            className={`p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-xs flex flex-col justify-between ${card.emphasis} ${idx === 0 ? 'ring-1 ring-blue-200 dark:ring-blue-800/80 bg-blue-50/70 dark:bg-blue-950/40' : ''}`}
          >
            <div className={`w-10 h-10 rounded-xl ${card.bg} flex items-center justify-center mb-3`}>
              {card.icon}
            </div>
            <div>
              <div className={`font-bold text-slate-900 dark:text-white ${idx === 0 ? 'text-2xl' : 'text-xl'}`}>{card.value}</div>
              <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{card.title}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Charts & Security Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Attendance Trends BarChart */}
        <div className="lg:col-span-2 p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Biểu đồ Tần suất Điểm danh 7 ngày qua
              </h2>
              <p className="text-xs text-slate-400">Số lượng sinh viên có mặt đúng giờ, đi muộn và vắng</p>
            </div>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stats.attendance_trends || []} margin={{ top: 10, right: 10, left: -20, bottom: 4 }} barGap={12}>
                <CartesianGrid strokeDasharray="4 4" vertical={false} stroke="#cbd5e1" opacity={0.7} />
                <XAxis dataKey="date" tick={{ fontSize: 12, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#1e293b',
                    borderRadius: '12px',
                    color: '#fff',
                    border: 'none',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
                <Bar dataKey="present" name="Có mặt" fill="#22c55e" radius={[6, 6, 0, 0]} barSize={36} />
                <Bar dataKey="late" name="Đi muộn" fill="#f59e0b" radius={[6, 6, 0, 0]} barSize={36} />
                <Bar dataKey="absent" name="Vắng mặt" fill="#ef4444" radius={[6, 6, 0, 0]} barSize={36} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <ShieldAlert className="w-5 h-5 text-amber-500" />
                Cảnh báo Nhận diện AI
              </h2>
            </div>
            <div className="space-y-3 text-xs">
              <div className="p-3.5 rounded-2xl bg-rose-50 dark:bg-rose-950/20 border border-rose-200 dark:border-rose-800/60 flex items-center justify-between gap-3">
                <span className="text-slate-700 dark:text-slate-200">Lượt nhận diện cần kiểm tra</span>
                <span className="font-bold text-rose-700 bg-rose-100 dark:bg-rose-950 dark:text-rose-300 px-2 py-0.5 rounded-lg">
                  {stats.failed_attempts_count} lượt
                </span>
              </div>
              <div className="p-3.5 rounded-2xl bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800/60 flex items-center justify-between gap-3">
                <span className="text-slate-700 dark:text-slate-200">Lượt nhận diện không thành công</span>
                <span className="font-bold text-amber-700 bg-amber-100 dark:bg-amber-950 dark:text-amber-300 px-2 py-0.5 rounded-lg">
                  {stats.failed_attempts_count} lượt
                </span>
              </div>
              <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 flex items-center justify-between gap-3">
                <span className="text-slate-700 dark:text-slate-200">Cảnh báo nhận diện gần đây</span>
                <span className="font-bold text-slate-700 dark:text-slate-200 bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded-lg">
                  {stats.failed_attempts_count > 0 ? `${stats.failed_attempts_count} cảnh báo` : 'Chưa có cảnh báo nhận diện'}
                </span>
              </div>
            </div>
          </div>

          <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-800 text-[11px] text-slate-500 dark:text-slate-400">
            {stats.failed_attempts_count > 0 ? 'Hệ thống đang theo dõi các trường hợp nhận diện cần kiểm tra.' : 'Chưa có cảnh báo nhận diện trong khoảng thời gian gần đây.'}
          </div>
        </div>
      </div>

      {/* Recent Activities */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs">
        <h2 className="text-base font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
          <Clock className="w-4 h-4 text-slate-400" />
          Nhật ký Hoạt động Hệ thống Gần đây (Audit Logs)
        </h2>
        <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
          {(stats.recent_activities || []).map((act) => (
            <div key={act.id} className="py-3 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <span className="w-2 h-2 rounded-full bg-blue-500" />
                <span className="font-semibold text-slate-800 dark:text-slate-200">{act.user_name}</span>
                <span className="text-slate-500 dark:text-slate-400">đã thực hiện thao tác:</span>
                <code className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-blue-600 dark:text-blue-400 font-mono">
                  {act.action}
                </code>
              </div>
              <span className="text-slate-400">{act.created_at}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default AdminDashboardPage;
