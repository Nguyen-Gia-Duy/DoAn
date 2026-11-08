import React, { useState, useEffect } from 'react';
import DataTable, { Column } from '../../components/DataTable';
import { Student, Department, AdministrativeClass } from '../../types';
import api from '../../services/api';
import { AlertCircle, UserPlus, CheckCircle2, XCircle, Pencil, LockKeyhole, UnlockKeyhole, Eye } from 'lucide-react';

export const StudentsManagementPage: React.FC = () => {
  const [students, setStudents] = useState<Student[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [adminClasses, setAdminClasses] = useState<AdministrativeClass[]>([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState<Student | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [details, setDetails] = useState<Student | null>(null);
  const [newStudent, setNewStudent] = useState({
    student_code: '',
    full_name: '',
    email: '',
    phone: '',
    password: '',
    administrative_class_id: 0,
    department_id: 0,
    date_of_birth: '',
  });

  const filteredClasses = adminClasses.filter(
    (item) => item.department_id === newStudent.department_id
  );

  useEffect(() => {
    let isMounted = true;
    const fetchData = async () => {
      try {
        const [resSt, resDept, resClass] = await Promise.all([
          api.get('/students'),
          api.get('/departments'),
          api.get('/administrative-classes'),
        ]);
        if (!isMounted) return;
        setStudents(resSt.data);
        setDepartments(resDept.data);
        setAdminClasses(resClass.data);
        // Chọn mặc định: khoa đầu tiên, lớp đầu tiên của khoa đó
        const firstDept = resDept.data[0];
        const firstDeptId = firstDept?.id || 0;
        const firstClass = resClass.data.find(
          (c: { department_id: number; id: number }) => c.department_id === firstDeptId
        );
        setNewStudent((current) => ({
          ...current,
          department_id: current.department_id || firstDeptId,
          administrative_class_id:
            current.administrative_class_id ||
            firstClass?.id ||
            0,
        }));
      } catch (requestError: any) {
        if (isMounted)
          setError(
            requestError.response?.data?.detail ||
              'Không thể tải danh sách sinh viên từ máy chủ.'
          );
      } finally {
        if (isMounted) setLoading(false);
      }
    };
    fetchData();
    return () => { isMounted = false; };
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    // Validate trước khi gửi
    if (!newStudent.department_id || newStudent.department_id === 0) {
      setError('Vui lòng chọn khoa đào tạo.');
      return;
    }
    if (!newStudent.administrative_class_id || newStudent.administrative_class_id === 0) {
      setError('Vui lòng chọn lớp sinh hoạt. Nếu khoa chưa có lớp, hãy tạo lớp hành chính trước.');
      return;
    }
    // Kiểm tra lớp thuộc đúng khoa
    const selectedClass = adminClasses.find(
      (c) => c.id === newStudent.administrative_class_id
    );
    if (!selectedClass || selectedClass.department_id !== newStudent.department_id) {
      setError('Lớp sinh hoạt không thuộc khoa đã chọn. Vui lòng chọn lại.');
      return;
    }

    setSaving(true);
    try {
      if (editingStudent) {
        await api.patch(`/students/${editingStudent.id}`, {
          full_name: newStudent.full_name,
          phone: newStudent.phone || null,
          administrative_class_id: newStudent.administrative_class_id,
          department_id: newStudent.department_id,
        });
        setNotice('Đã cập nhật hồ sơ sinh viên.');
      } else {
        const response = await api.post('/auth/register-student', {
          student_code: newStudent.student_code,
          full_name: newStudent.full_name,
          email: newStudent.email,
          phone: newStudent.phone || null,
          password: newStudent.password,
          administrative_class_id: newStudent.administrative_class_id,
          department_id: newStudent.department_id,
          date_of_birth: newStudent.date_of_birth || null,
        });
        setNotice(
          response.data.message ||
            'Tài khoản đã tạo ở trạng thái chờ xác minh OTP.'
        );
      }
      const response = await api.get('/students');
      setStudents(response.data);
      setIsModalOpen(false);
      setEditingStudent(null);
      const firstClass = adminClasses.find(
        (c) => c.department_id === (departments[0]?.id || 0)
      );
      setNewStudent({
        student_code: '',
        full_name: '',
        email: '',
        phone: '',
        password: '',
        administrative_class_id: firstClass?.id || 0,
        department_id: departments[0]?.id || 0,
        date_of_birth: '',
      });
    } catch (err: any) {
      // Hiển thị thông báo lỗi cụ thể từ API
      const detail = err.response?.data?.detail;
      const status = err.response?.status;
      if (status === 404) {
        setError(detail || 'Khoa hoặc lớp hành chính không tồn tại trong hệ thống. Vui lòng kiểm tra lại.');
      } else if (status === 409) {
        setError(detail || 'Mã sinh viên hoặc email đã tồn tại trong hệ thống.');
      } else if (status === 400) {
        setError(detail || 'Dữ liệu không hợp lệ. Vui lòng kiểm tra lại thông tin.');
      } else {
        setError(detail || 'Không thể lưu hồ sơ sinh viên.');
      }
    } finally {
      setSaving(false);
    }
  };

  const handleEdit = (student: Student) => {
    setEditingStudent(student);
    setNewStudent({
      student_code: student.student_code,
      full_name: student.full_name,
      email: student.email,
      phone: student.phone || '',
      password: '',
      administrative_class_id: student.administrative_class_id,
      department_id: student.department_id,
      date_of_birth: student.date_of_birth || '',
    });
    setIsModalOpen(true);
  };

  const handleAccountStatus = async (student: Student) => {
    if (!student.account_status) return;
    const account_status = student.account_status === 'ACTIVE' ? 'DISABLED' : student.account_status === 'PENDING' ? 'DISABLED' : 'ACTIVE';
    try {
      await api.patch(`/students/${student.id}/account-status`, { account_status });
      setStudents((current) => current.map((item) => item.id === student.id ? { ...item, account_status } : item));
      setNotice(account_status === 'ACTIVE' ? 'Đã mở khóa tài khoản.' : 'Đã khóa tài khoản.');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Không thể cập nhật trạng thái tài khoản.');
    }
  };

  const handleViewDetails = async (student: Student) => {
    try {
      const response = await api.get(`/students/${student.id}`);
      setDetails(response.data);
      setError(null);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể tải chi tiết sinh viên.');
    }
  };

  const columns: Column<Student>[] = [
    {
      header: 'MSSV',
      accessorKey: 'student_code',
      cell: (item) => (
        <span className="font-mono font-bold text-blue-600 dark:text-blue-400">
          {item.student_code}
        </span>
      ),
    },
    {
      header: 'Họ và Tên',
      accessorKey: 'full_name',
      cell: (item) => (
        <div>
          <div className="font-semibold text-slate-900 dark:text-white">{item.full_name}</div>
          <div className="text-xs text-slate-400">{item.email}</div>
        </div>
      ),
    },
    {
      header: 'Lớp sinh hoạt',
      accessorKey: 'class_code',
      cell: (item) => (
        <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-medium">
          {item.class_code || '—'}
        </span>
      ),
    },
    {
      header: 'Khoa đào tạo',
      accessorKey: 'department_name',
      cell: (item) => <span className="text-xs">{item.department_name || '—'}</span>,
    },
    {
      header: 'Tài khoản',
      cell: (item) => {
        const status = item.account_status || 'UNKNOWN';
        const statusLabel = status === 'ACTIVE' ? 'Đã kích hoạt' : status === 'PENDING' ? 'Chờ OTP' : status === 'UNKNOWN' ? 'Chưa rõ' : 'Đã khóa';
        const statusClass = status === 'ACTIVE'
          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
          : status === 'PENDING'
          ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
          : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300';
        return <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${statusClass}`}>{statusLabel}</span>;
      },
    },
    {
      header: 'Thao tác',
      cell: (item) => (
        <div className="flex items-center gap-1">
          <button type="button" title="Xem chi tiết" aria-label="Xem chi tiết sinh viên" onClick={() => void handleViewDetails(item)} className="p-2 text-slate-600 hover:text-blue-600">
            <Eye className="w-4 h-4" />
          </button>
          <button type="button" title="Sửa hồ sơ" aria-label="Sửa hồ sơ" onClick={() => handleEdit(item)} className="p-2 text-slate-600 hover:text-blue-600">
            <Pencil className="w-4 h-4" />
          </button>
          <button
            type="button"
            title={item.account_status === 'ACTIVE' ? 'Khóa tài khoản' : 'Mở khóa tài khoản'}
            aria-label={item.account_status === 'ACTIVE' ? 'Khóa tài khoản' : 'Mở khóa tài khoản'}
            disabled={!item.account_status}
            onClick={() => handleAccountStatus(item)}
            className="p-2 text-slate-600 hover:text-red-600 disabled:opacity-30"
          >
            {item.account_status === 'ACTIVE' || item.account_status === 'PENDING' ? <LockKeyhole className="w-4 h-4" /> : <UnlockKeyhole className="w-4 h-4" />}
          </button>
        </div>
      ),
    },
    {
      header: 'Hồ sơ Khuôn mặt AI',
      cell: (item) =>
        item.has_face_profile ? (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300">
            <CheckCircle2 className="w-3.5 h-3.5" /> Đã đăng ký
          </span>
        ) : (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
            <XCircle className="w-3.5 h-3.5" /> Chưa đăng ký
          </span>
        ),
    },
    {
      header: 'Trạng thái học tập',
      accessorKey: 'student_status',
      cell: (item) => (
        <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
          {item.student_status === 'ACTIVE'
            ? 'Đang theo học'
            : item.student_status === 'WITHDRAWN'
            ? 'Đã thôi học'
            : item.student_status}
        </span>
      ),
    },
  ];

  return (
    <div className="p-6 lg:p-8 space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            QUẢN LÝ SINH VIÊN
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Danh sách sinh viên, trạng thái hồ sơ sinh trắc học và quản lý học phần
          </p>
        </div>

        <button
          onClick={() => { setEditingStudent(null); setIsModalOpen(true); }}
          className="px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold flex items-center gap-2 shadow-md shadow-blue-500/20 transition-all"
        >
          <UserPlus className="w-4 h-4" /> Thêm sinh viên mới
        </button>
      </div>

      {notice && <div role="status" className="border-l-4 border-blue-600 bg-blue-50 dark:bg-blue-950/30 px-4 py-3 text-sm text-blue-800 dark:text-blue-200">{notice}</div>}
      {error && <div role="alert" className="flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{error}</div>}

      {loading ? <p className="text-sm text-slate-500">Đang tải danh sách sinh viên...</p> : <DataTable
        columns={columns}
        data={students}
        searchPlaceholder="Tìm kiếm sinh viên theo tên, MSSV, email..."
        searchFilter={(item, q) =>
          item.student_code.toLowerCase().includes(q.toLowerCase()) ||
          item.full_name.toLowerCase().includes(q.toLowerCase()) ||
          item.email.toLowerCase().includes(q.toLowerCase())
        }
        filters={[
          {
            label: 'khoa',
            options: departments.map((department) => ({ label: department.department_name, value: String(department.id) })),
            getValue: (student) => String(student.department_id),
          },
          {
            label: 'trạng thái tài khoản',
            options: ['ACTIVE', 'PENDING', 'DISABLED', 'LOCKED'].map((value) => ({ label: value, value })),
            getValue: (student) => student.account_status || '',
          },
        ]}
      />}

      {/* Modal Thêm sinh viên */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-800">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white mb-4">
              {editingStudent ? 'Cập nhật hồ sơ sinh viên' : 'Tạo tài khoản sinh viên'}
            </h2>
            <form onSubmit={handleCreate} className="space-y-4 text-xs">
              <div>
                <label className="font-semibold text-slate-700 dark:text-slate-300">Mã sinh viên (MSSV)</label>
                <input
                  type="text"
                  required
                  disabled={Boolean(editingStudent)}
                  value={newStudent.student_code}
                  onChange={(e) => setNewStudent({ ...newStudent, student_code: e.target.value })}
                  placeholder="VD: B20DCCN004"
                  className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              <div>
                <label className="font-semibold text-slate-700 dark:text-slate-300">Họ và tên</label>
                <input
                  type="text"
                  required
                  value={newStudent.full_name}
                  onChange={(e) => setNewStudent({ ...newStudent, full_name: e.target.value })}
                  placeholder="VD: Hoàng Văn Tuấn"
                  className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              <div>
                <label className="font-semibold text-slate-700 dark:text-slate-300">Email trường cấp</label>
                <input
                  type="email"
                  required
                  disabled={Boolean(editingStudent)}
                  value={newStudent.email}
                  onChange={(e) => setNewStudent({ ...newStudent, email: e.target.value })}
                  placeholder="student@gmail.com"
                  className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              {!editingStudent && (
                <div>
                  <label className="font-semibold text-slate-700 dark:text-slate-300">Mật khẩu khởi tạo</label>
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={newStudent.password}
                    onChange={(e) => setNewStudent({ ...newStudent, password: e.target.value })}
                    autoComplete="new-password"
                    className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                  />
                </div>
              )}
              {details && (
                <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Chi tiết sinh viên">
                  <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 space-y-3">
                    <h2 className="text-lg font-bold">Chi tiết sinh viên</h2>
                    <p><strong>MSSV:</strong> {details.student_code}</p>
                    <p><strong>Họ tên:</strong> {details.full_name}</p>
                    <p><strong>Email:</strong> {details.email}</p>
                    <p><strong>Điện thoại:</strong> {details.phone || '—'}</p>
                    <p><strong>Lớp hành chính:</strong> {details.class_code || '—'}</p>
                    <p><strong>Khoa:</strong> {details.department_name || '—'}</p>
                    <p><strong>Trạng thái học tập:</strong> {details.student_status}</p>
                    <p><strong>Trạng thái tài khoản:</strong> {details.account_status || '—'}</p>
                    <button type="button" onClick={() => setDetails(null)} className="mt-2 px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800">Đóng</button>
                  </div>
                </div>
              )}

              <div>
                <label className="font-semibold text-slate-700 dark:text-slate-300">Số điện thoại</label>
                <input
                  type="tel"
                  value={newStudent.phone}
                  onChange={(e) => setNewStudent({ ...newStudent, phone: e.target.value })}
                  className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700 dark:text-slate-300">Khoa</label>
                  <select
                    value={newStudent.department_id}
                    onChange={(e) => {
                      const department_id = Number(e.target.value);
                      const matchingClasses = adminClasses.filter(
                        (item) => item.department_id === department_id && item.is_active !== false
                      );
                      setNewStudent({
                        ...newStudent,
                        department_id,
                        administrative_class_id: matchingClasses[0]?.id || 0,
                      });
                    }}
                    className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                  >
                    <option value={0} disabled>— Chọn khoa —</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>{d.department_name}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="font-semibold text-slate-700 dark:text-slate-300">Lớp sinh hoạt</label>
                  {filteredClasses.length === 0 ? (
                    <p className="mt-1 text-xs text-amber-600 dark:text-amber-400 font-medium">
                      Khoa này chưa có lớp hành chính. Vui lòng tạo lớp trước tại mục Quản lý Danh mục.
                    </p>
                  ) : (
                    <select
                      value={newStudent.administrative_class_id}
                      onChange={(e) =>
                        setNewStudent({
                          ...newStudent,
                          administrative_class_id: Number(e.target.value),
                        })
                      }
                      className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                    >
                      <option value={0} disabled>— Chọn lớp —</option>
                      {filteredClasses.map((c) => (
                        <option key={c.id} value={c.id}>{c.class_code} – {c.class_name}</option>
                      ))}
                    </select>
                  )}
                </div>
              </div>

              <div className="flex justify-end gap-3 mt-6">
                <button
                  type="button"
                  onClick={() => { setIsModalOpen(false); setEditingStudent(null); }}
                  className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 text-slate-700 dark:text-slate-200"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={saving || (!editingStudent && filteredClasses.length === 0)}
                  title={!editingStudent && filteredClasses.length === 0 ? 'Khoa chưa có lớp hành chính, không thể tạo sinh viên' : undefined}
                  className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold"
                >
                    {saving ? 'Đang lưu...' : editingStudent ? 'Lưu thay đổi' : 'Tạo tài khoản & gửi OTP'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default StudentsManagementPage;
