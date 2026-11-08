import React, { useEffect, useState } from 'react';
import DataTable, { Column } from '../../components/DataTable';
import { Department, Lecturer } from '../../types';
import api from '../../services/api';
import { AlertCircle, Mail, Phone, Building2, UserPlus, Pencil, Eye, LockKeyhole, UnlockKeyhole } from 'lucide-react';

export const LecturersManagementPage: React.FC = () => {
  const [lecturers, setLecturers] = useState<Lecturer[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState<Lecturer | null>(null);
  const [details, setDetails] = useState<Lecturer | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    lecturer_code: '',
    full_name: '',
    email: '',
    phone: '',
    password: '',
    department_id: 0,
    status: 'ACTIVE' as Lecturer['status'],
  });

  const loadData = async () => {
    const [lecturerResponse, departmentResponse] = await Promise.all([
      api.get('/lecturers'),
      api.get('/departments'),
    ]);
    setLecturers(lecturerResponse.data);
    setDepartments(departmentResponse.data);
  };

  useEffect(() => {
    let isMounted = true;
    Promise.all([api.get('/lecturers'), api.get('/departments')])
      .then(([lecturerResponse, departmentResponse]) => {
        if (isMounted) {
          setLecturers(lecturerResponse.data);
          setDepartments(departmentResponse.data);
        }
      })
      .catch((requestError) => {
        if (isMounted) setError(requestError.response?.data?.detail || 'Không thể tải danh sách giảng viên.');
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });
    return () => { isMounted = false; };
  }, []);

  const resetForm = () => setForm({
    lecturer_code: '',
    full_name: '',
    email: '',
    phone: '',
    password: '',
    department_id: departments[0]?.id || 0,
    status: 'ACTIVE',
  });

  const openCreate = () => {
    setEditing(null);
    resetForm();
    setError(null);
    setModalOpen(true);
  };

  const openEdit = (lecturer: Lecturer) => {
    setEditing(lecturer);
    setForm({
      lecturer_code: lecturer.lecturer_code,
      full_name: lecturer.full_name,
      email: lecturer.email,
      phone: lecturer.phone || '',
      password: '',
      department_id: lecturer.department_id,
      status: lecturer.status,
    });
    setError(null);
    setModalOpen(true);
  };

  const saveLecturer = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      if (editing) {
        await api.patch(`/lecturers/${editing.id}`, {
          full_name: form.full_name,
          phone: form.phone || null,
          department_id: form.department_id,
          status: form.status,
        });
        setNotice('Đã cập nhật thông tin giảng viên.');
      } else {
        await api.post('/lecturers', {
          lecturer_code: form.lecturer_code,
          full_name: form.full_name,
          email: form.email,
          phone: form.phone || null,
          password: form.password,
          department_id: form.department_id,
          status: form.status,
        });
        setNotice('Đã tạo tài khoản giảng viên.');
      }
      await loadData();
      setModalOpen(false);
      setEditing(null);
      resetForm();
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể lưu thông tin giảng viên.');
    } finally {
      setSaving(false);
    }
  };

  const toggleAccount = async (lecturer: Lecturer) => {
    const nextStatus = lecturer.account_status === 'ACTIVE' ? 'DISABLED' : 'ACTIVE';
    setError(null);
    try {
      if (nextStatus === 'DISABLED') await api.delete(`/lecturers/${lecturer.id}`);
      else await api.patch(`/lecturers/${lecturer.id}/account-status`, { account_status: nextStatus });
      await loadData();
      setNotice(nextStatus === 'ACTIVE' ? 'Đã kích hoạt lại tài khoản.' : 'Đã vô hiệu hóa tài khoản.');
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể thay đổi trạng thái tài khoản.');
    }
  };

  const showDetails = async (lecturer: Lecturer) => {
    setError(null);
    try {
      const response = await api.get(`/lecturers/${lecturer.id}`);
      setDetails(response.data);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể tải chi tiết giảng viên.');
    }
  };

  const columns: Column<Lecturer>[] = [
    {
      header: 'Mã GV',
      accessorKey: 'lecturer_code',
      cell: (lecturer) => <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400">{lecturer.lecturer_code}</span>,
    },
    { header: 'Họ và tên', accessorKey: 'full_name' },
    {
      header: 'Email & Số điện thoại',
      cell: (lecturer) => (
        <div className="text-xs space-y-0.5">
          <div className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
            <Mail className="w-3.5 h-3.5 text-slate-400" /> {lecturer.email}
          </div>
          <div className="flex items-center gap-1.5 text-slate-400">
            <Phone className="w-3.5 h-3.5" /> {lecturer.phone || '—'}
          </div>
        </div>
      ),
    },
    {
      header: 'Khoa đào tạo',
      accessorKey: 'department_name',
      cell: (lecturer) => (
        <span className="inline-flex items-center gap-1 text-xs">
          <Building2 className="w-3.5 h-3.5 text-slate-400" /> {lecturer.department_name}
        </span>
      ),
    },
    {
      header: 'Trạng thái',
      cell: (lecturer) => (
        <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${lecturer.account_status === 'ACTIVE' ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-700'}`}>
          {lecturer.account_status || lecturer.status}
        </span>
      ),
    },
    {
      header: 'Thao tác',
      cell: (lecturer) => (
        <div className="flex items-center gap-1">
          <button type="button" title="Xem chi tiết" aria-label="Xem chi tiết giảng viên" onClick={() => void showDetails(lecturer)} className="p-2 text-slate-600 hover:text-blue-600">
            <Eye className="w-4 h-4" />
          </button>
          <button type="button" title="Sửa giảng viên" aria-label="Sửa giảng viên" onClick={() => openEdit(lecturer)} className="p-2 text-slate-600 hover:text-blue-600">
            <Pencil className="w-4 h-4" />
          </button>
          <button type="button" title={lecturer.account_status === 'ACTIVE' ? 'Vô hiệu hóa' : 'Kích hoạt'} aria-label={lecturer.account_status === 'ACTIVE' ? 'Vô hiệu hóa tài khoản' : 'Kích hoạt tài khoản'} onClick={() => void toggleAccount(lecturer)} className="p-2 text-slate-600 hover:text-red-600">
            {lecturer.account_status === 'ACTIVE' ? <LockKeyhole className="w-4 h-4" /> : <UnlockKeyhole className="w-4 h-4" />}
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="p-6 lg:p-8 space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">QUẢN LÝ GIẢNG VIÊN</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Danh sách giảng viên phụ trách giảng dạy và giám sát các phiên điểm danh học phần
          </p>
        </div>
        <button type="button" onClick={openCreate} className="px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold flex items-center gap-2">
          <UserPlus className="w-4 h-4" /> Thêm giảng viên
        </button>
      </div>

      {notice && <p role="status" className="border-l-4 border-blue-600 bg-blue-50 px-4 py-3 text-sm text-blue-800">{notice}</p>}
      {error && <p role="alert" className="flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{error}</p>}
      {loading ? <p className="text-sm text-slate-500">Đang tải dữ liệu giảng viên...</p> : <DataTable
        columns={columns}
        data={lecturers}
        searchPlaceholder="Tìm kiếm giảng viên theo tên, mã GV, email..."
        searchFilter={(lecturer, query) =>
          lecturer.lecturer_code.toLowerCase().includes(query.toLowerCase()) ||
          lecturer.full_name.toLowerCase().includes(query.toLowerCase()) ||
          lecturer.email.toLowerCase().includes(query.toLowerCase())
        }
        filters={[
          {
            label: 'khoa',
            options: departments.map((department) => ({ label: department.department_name, value: String(department.id) })),
            getValue: (lecturer) => String(lecturer.department_id),
          },
          {
            label: 'trạng thái công tác',
            options: [{ label: 'Đang công tác', value: 'ACTIVE' }, { label: 'Ngừng công tác', value: 'INACTIVE' }],
            getValue: (lecturer) => lecturer.status,
          },
        ]}
      />}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <form onSubmit={saveLecturer} className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">{editing ? 'Cập nhật giảng viên' : 'Tạo tài khoản giảng viên'}</h2>
            {!editing && <label className="block text-xs font-semibold">Mã giảng viên<input required maxLength={32} value={form.lecturer_code} onChange={(event) => setForm({ ...form, lecturer_code: event.target.value })} className="mt-1 w-full rounded-xl border p-2.5 dark:bg-slate-800" /></label>}
            <label className="block text-xs font-semibold">Họ và tên<input required maxLength={160} value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} className="mt-1 w-full rounded-xl border p-2.5 dark:bg-slate-800" /></label>
            {!editing && <label className="block text-xs font-semibold">Email<input required type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} className="mt-1 w-full rounded-xl border p-2.5 dark:bg-slate-800" /></label>}
            {!editing && <label className="block text-xs font-semibold">Mật khẩu khởi tạo<input required type="password" minLength={6} autoComplete="new-password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} className="mt-1 w-full rounded-xl border p-2.5 dark:bg-slate-800" /></label>}
            <label className="block text-xs font-semibold">Số điện thoại<input type="tel" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} className="mt-1 w-full rounded-xl border p-2.5 dark:bg-slate-800" /></label>
            <label className="block text-xs font-semibold">Khoa<select required value={form.department_id} onChange={(event) => setForm({ ...form, department_id: Number(event.target.value) })} className="mt-1 w-full rounded-xl border p-2.5 dark:bg-slate-800">{departments.map((department) => <option key={department.id} value={department.id}>{department.department_name}</option>)}</select></label>
            <label className="block text-xs font-semibold">Trạng thái công tác<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value as Lecturer['status'] })} className="mt-1 w-full rounded-xl border p-2.5 dark:bg-slate-800"><option value="ACTIVE">Đang công tác</option><option value="INACTIVE">Ngừng công tác</option></select></label>
            {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => { setModalOpen(false); setError(null); }} className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800">Hủy</button>
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blue-600 text-white disabled:opacity-50">{saving ? 'Đang lưu...' : 'Lưu'}</button>
            </div>
          </form>
        </div>
      )}
      {details && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Chi tiết giảng viên">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 space-y-3">
            <h2 className="text-lg font-bold">Chi tiết giảng viên</h2>
            <p><strong>Mã:</strong> {details.lecturer_code}</p>
            <p><strong>Họ tên:</strong> {details.full_name}</p>
            <p><strong>Email:</strong> {details.email}</p>
            <p><strong>Điện thoại:</strong> {details.phone || '—'}</p>
            <p><strong>Khoa:</strong> {details.department_name || '—'}</p>
            <p><strong>Trạng thái hồ sơ:</strong> {details.status}</p>
            <p><strong>Trạng thái tài khoản:</strong> {details.account_status || '—'}</p>
            <button type="button" onClick={() => setDetails(null)} className="mt-2 px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800">Đóng</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default LecturersManagementPage;
