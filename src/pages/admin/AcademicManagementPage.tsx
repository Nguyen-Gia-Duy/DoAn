import React, { useEffect, useState } from 'react';
import DataTable, { Column } from '../../components/DataTable';
import { Department, Subject, ClassSection, Classroom, AdministrativeClass, Semester, Student, Lecturer } from '../../types';
import api from '../../services/api';
import { AlertCircle, Building2, BookOpen, Layers, DoorOpen, Calendar, UserPlus, Pencil, Eye, Ban } from 'lucide-react';

type AcademicTab = 'depts' | 'subjects' | 'sections' | 'rooms' | 'classes' | 'semesters' | 'schedules' | 'enrollments';
type FormValue = string | number | boolean | null;
type SelectOption = { value: string; label: string };
type FormField = {
  key: string;
  label: string;
  type?: 'text' | 'email' | 'number' | 'date' | 'time' | 'select';
  required?: boolean;
  options?: SelectOption[];
  min?: number;
};
interface ScheduleRow {
  id: number;
  class_section_id: number;
  classroom_id: number;
  section_code: string;
  subject_name: string;
  room_code: string;
  weekday: number;
  starts_at: string;
  ends_at: string;
  effective_from: string;
  effective_until: string | null;
  schedule_status: 'ACTIVE' | 'SUSPENDED' | 'CANCELLED';
}
interface EnrollmentRow {
  id: number;
  student_id: number;
  student_code: string;
  student_name: string;
  class_section_id: number;
  section_code: string;
  subject_name: string;
  enrollment_status: 'REGISTERED' | 'WITHDRAWN' | 'COMPLETED';
}

export const AcademicManagementPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<AcademicTab>('sections');
  const [departments, setDepartments] = useState<Department[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [sections, setSections] = useState<ClassSection[]>([]);
  const [classrooms, setClassrooms] = useState<Classroom[]>([]);
  const [adminClasses, setAdminClasses] = useState<AdministrativeClass[]>([]);
  const [semesters, setSemesters] = useState<Semester[]>([]);
  const [schedules, setSchedules] = useState<ScheduleRow[]>([]);
  const [enrollments, setEnrollments] = useState<EnrollmentRow[]>([]);
  const [students, setStudents] = useState<Student[]>([]);
  const [lecturers, setLecturers] = useState<Lecturer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState<{ id: number } | null>(null);
  const [details, setDetails] = useState<Record<string, unknown> | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState<Record<string, FormValue>>({});

  const endpointByTab: Record<AcademicTab, string> = {
    depts: 'departments',
    subjects: 'subjects',
    sections: 'class-sections',
    rooms: 'classrooms',
    classes: 'administrative-classes',
    semesters: 'semesters',
    schedules: 'schedules',
    enrollments: 'enrollments',
  };

  const loadData = async () => {
    const [
      departmentResponse, subjectResponse, sectionResponse, classroomResponse, classResponse,
      semesterResponse, scheduleResponse, enrollmentResponse, studentResponse, lecturerResponse,
    ] = await Promise.all([
      api.get('/departments'),
      api.get('/subjects'),
      api.get('/class-sections'),
      api.get('/classrooms'),
      api.get('/administrative-classes'),
      api.get('/semesters'),
      api.get('/schedules'),
      api.get('/enrollments'),
      api.get('/students'),
      api.get('/lecturers'),
    ]);
    setDepartments(departmentResponse.data);
    setSubjects(subjectResponse.data);
    setSections(sectionResponse.data);
    setClassrooms(classroomResponse.data);
    setAdminClasses(classResponse.data);
    setSemesters(semesterResponse.data);
    setSchedules(scheduleResponse.data);
    setEnrollments(enrollmentResponse.data);
    setStudents(studentResponse.data);
    setLecturers(lecturerResponse.data);
  };

  useEffect(() => {
    let isMounted = true;
    loadData()
      .catch((requestError) => {
        if (isMounted) setError(requestError.response?.data?.detail || 'Không thể tải danh mục đào tạo từ máy chủ.');
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });
    return () => { isMounted = false; };
  }, []);

  const getFields = (tab: AcademicTab, isEditing: boolean): FormField[] => {
    const idOptions = <T extends { id: number },>(items: T[], labelKey: keyof T): SelectOption[] =>
      items.map((item) => ({ value: String(item.id), label: String(item[labelKey] ?? item.id) }));
    switch (tab) {
      case 'depts':
        return isEditing
          ? [{ key: 'department_name', label: 'Tên khoa', required: true }, { key: 'description', label: 'Mô tả' }, { key: 'is_active', label: 'Trạng thái', type: 'select', options: [{ value: 'true', label: 'Đang hoạt động' }, { value: 'false', label: 'Ngừng hoạt động' }] }]
          : [{ key: 'department_code', label: 'Mã khoa', required: true }, { key: 'department_name', label: 'Tên khoa', required: true }, { key: 'description', label: 'Mô tả' }];
      case 'classes':
        return isEditing
          ? [{ key: 'class_name', label: 'Tên lớp', required: true }, { key: 'admission_year', label: 'Năm tuyển sinh', type: 'number', min: 1901 }, { key: 'is_active', label: 'Trạng thái', type: 'select', options: [{ value: 'true', label: 'Đang hoạt động' }, { value: 'false', label: 'Ngừng hoạt động' }] }]
          : [{ key: 'class_code', label: 'Mã lớp', required: true }, { key: 'class_name', label: 'Tên lớp', required: true }, { key: 'department_id', label: 'Khoa', type: 'select', required: true, options: idOptions(departments, 'department_name') }, { key: 'admission_year', label: 'Năm tuyển sinh', type: 'number', min: 1901 }];
      case 'subjects':
        return isEditing
          ? [{ key: 'subject_name', label: 'Tên môn học', required: true }, { key: 'credits', label: 'Số tín chỉ', type: 'number', required: true, min: 1 }, { key: 'description', label: 'Mô tả' }, { key: 'is_active', label: 'Trạng thái', type: 'select', options: [{ value: 'true', label: 'Đang hoạt động' }, { value: 'false', label: 'Ngừng hoạt động' }] }]
          : [{ key: 'subject_code', label: 'Mã môn học', required: true }, { key: 'subject_name', label: 'Tên môn học', required: true }, { key: 'credits', label: 'Số tín chỉ', type: 'number', required: true, min: 1 }, { key: 'description', label: 'Mô tả' }];
      case 'semesters':
        return isEditing
          ? [{ key: 'semester_name', label: 'Tên học kỳ', required: true }, { key: 'start_date', label: 'Ngày bắt đầu', type: 'date', required: true }, { key: 'end_date', label: 'Ngày kết thúc', type: 'date', required: true }, { key: 'semester_status', label: 'Trạng thái', type: 'select', options: ['PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED'].map((value) => ({ value, label: value })) }]
          : [{ key: 'semester_code', label: 'Mã học kỳ', required: true }, { key: 'semester_name', label: 'Tên học kỳ', required: true }, { key: 'start_date', label: 'Ngày bắt đầu', type: 'date', required: true }, { key: 'end_date', label: 'Ngày kết thúc', type: 'date', required: true }];
      case 'rooms':
        return isEditing
          ? [{ key: 'capacity', label: 'Sức chứa', type: 'number', required: true, min: 1 }, { key: 'is_active', label: 'Trạng thái', type: 'select', options: [{ value: 'true', label: 'Đang sử dụng' }, { value: 'false', label: 'Ngừng sử dụng' }] }]
          : [{ key: 'campus_code', label: 'Mã cơ sở', required: true }, { key: 'building_code', label: 'Tòa nhà', required: true }, { key: 'room_code', label: 'Mã phòng', required: true }, { key: 'capacity', label: 'Sức chứa', type: 'number', required: true, min: 1 }];
      case 'sections':
        return isEditing
          ? [{ key: 'capacity', label: 'Sĩ số tối đa', type: 'number', min: 1 }, { key: 'lecturer_id', label: 'Giảng viên phụ trách', type: 'select', required: true, options: idOptions(lecturers, 'full_name') }, { key: 'section_status', label: 'Trạng thái', type: 'select', options: ['PLANNED', 'OPEN', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED'].map((value) => ({ value, label: value })) }]
          : [{ key: 'section_code', label: 'Mã lớp học phần', required: true }, { key: 'subject_id', label: 'Môn học', type: 'select', required: true, options: idOptions(subjects, 'subject_name') }, { key: 'semester_id', label: 'Học kỳ', type: 'select', required: true, options: idOptions(semesters, 'semester_name') }, { key: 'lecturer_id', label: 'Giảng viên phụ trách', type: 'select', required: true, options: idOptions(lecturers, 'full_name') }, { key: 'capacity', label: 'Sĩ số tối đa', type: 'number', min: 1 }];
      case 'schedules':
        return isEditing
          ? [{ key: 'classroom_id', label: 'Phòng học', type: 'select', required: true, options: idOptions(classrooms, 'room_code') }, { key: 'weekday', label: 'Thứ (ISO)', type: 'number', required: true, min: 1 }, { key: 'starts_at', label: 'Giờ bắt đầu', type: 'time', required: true }, { key: 'ends_at', label: 'Giờ kết thúc', type: 'time', required: true }, { key: 'effective_from', label: 'Áp dụng từ', type: 'date', required: true }, { key: 'effective_until', label: 'Áp dụng đến', type: 'date' }, { key: 'schedule_status', label: 'Trạng thái', type: 'select', options: ['ACTIVE', 'SUSPENDED', 'CANCELLED'].map((value) => ({ value, label: value })) }, { key: 'change_reason', label: 'Lý do thay đổi' }]
          : [{ key: 'class_section_id', label: 'Lớp học phần', type: 'select', required: true, options: idOptions(sections, 'section_code') }, { key: 'classroom_id', label: 'Phòng học', type: 'select', required: true, options: idOptions(classrooms, 'room_code') }, { key: 'weekday', label: 'Thứ (ISO, 1-7)', type: 'number', required: true, min: 1 }, { key: 'starts_at', label: 'Giờ bắt đầu', type: 'time', required: true }, { key: 'ends_at', label: 'Giờ kết thúc', type: 'time', required: true }, { key: 'effective_from', label: 'Áp dụng từ', type: 'date', required: true }, { key: 'effective_until', label: 'Áp dụng đến', type: 'date' }];
      case 'enrollments':
        return isEditing
          ? [{ key: 'enrollment_status', label: 'Trạng thái ghi danh', type: 'select', options: ['REGISTERED', 'WITHDRAWN', 'COMPLETED'].map((value) => ({ value, label: value })) }]
          : [{ key: 'student_id', label: 'Sinh viên', type: 'select', required: true, options: idOptions(students, 'full_name') }, { key: 'class_section_id', label: 'Lớp học phần', type: 'select', required: true, options: idOptions(sections, 'section_code') }];
    }
  };

  const currentFields = getFields(activeTab, Boolean(editing));
  const openCreate = () => {
    setEditing(null);
    setDetails(null);
    setForm(Object.fromEntries(getFields(activeTab, false).map((field) => [
      field.key,
      field.options?.[0]?.value ?? '',
    ])));
    setError(null);
    setModalOpen(true);
  };

  const openEdit = (record: { id: number }) => {
    setEditing(record);
    setDetails(null);
    const values = Object.fromEntries(Object.entries(record).map(([key, value]) => [key, value == null ? '' : String(value)]));
    if (activeTab === 'sections' && 'status' in record) values.section_status = String(record.status);
    setForm(values);
    setError(null);
    setModalOpen(true);
  };

  const showDetails = async (recordId: number) => {
    try {
      const response = await api.get(`/${endpointByTab[activeTab]}/${recordId}`);
      setDetails(response.data);
      setError(null);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể tải chi tiết dữ liệu.');
    }
  };

  const saveRecord = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload: Record<string, FormValue> = {};
      for (const field of currentFields) {
        const value = form[field.key];
        if (field.type === 'number') payload[field.key] = value === '' || value == null ? null : Number(value);
        else if (field.type === 'select' && ['is_active'].includes(field.key)) payload[field.key] = value === 'true';
        else payload[field.key] = value == null || value === '' ? null : value;
      }
      if (editing) {
        const id = Number(editing.id);
        if (activeTab === 'enrollments') {
          if (payload.enrollment_status === 'REGISTERED') {
            const enrollment = enrollments.find((item) => item.id === id);
            if (!enrollment) throw new Error('Không tìm thấy bản ghi ghi danh cần đăng ký lại.');
            await api.post('/enrollments', {
              student_id: enrollment.student_id,
              class_section_id: enrollment.class_section_id,
            });
          } else {
            await api.patch(`/enrollments/${id}/status`, payload);
          }
        } else {
          await api.patch(`/${endpointByTab[activeTab]}/${id}`, payload);
        }
        setNotice('Đã cập nhật dữ liệu.');
      } else {
        await api.post(`/${endpointByTab[activeTab]}`, payload);
        setNotice('Đã thêm dữ liệu mới.');
      }
      await loadData();
      setModalOpen(false);
      setEditing(null);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể lưu dữ liệu.');
    } finally {
      setSaving(false);
    }
  };

  const deactivateRecord = async (recordId: number) => {
    if (!window.confirm('Bản ghi sẽ được ngừng sử dụng hoặc chuyển trạng thái, không bị xóa khỏi lịch sử. Tiếp tục?')) return;
    try {
      await api.delete(`/${endpointByTab[activeTab]}/${recordId}`);
      await loadData();
      setNotice('Đã ngừng sử dụng hoặc chuyển trạng thái bản ghi; dữ liệu lịch sử được giữ nguyên.');
      setError(null);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể ngừng sử dụng bản ghi.');
    }
  };

  const actionColumn = <T extends { id: number }>(): Column<T> => ({
    header: 'Thao tác',
    cell: (record) => (
      <div className="flex items-center gap-1">
        <button type="button" title="Xem chi tiết" aria-label="Xem chi tiết" onClick={() => void showDetails(record.id)} className="p-2 text-slate-600 hover:text-blue-600"><Eye className="w-4 h-4" /></button>
        <button type="button" title="Sửa" aria-label="Sửa" onClick={() => openEdit(record)} className="p-2 text-slate-600 hover:text-blue-600"><Pencil className="w-4 h-4" /></button>
        <button type="button" title="Ngừng sử dụng" aria-label="Ngừng sử dụng" onClick={() => void deactivateRecord(record.id)} className="p-2 text-slate-600 hover:text-red-600"><Ban className="w-4 h-4" /></button>
      </div>
    ),
  });

  // Columns for Sections
  const sectionCols: Column<ClassSection>[] = [
    { header: 'Mã lớp HP', accessorKey: 'section_code', cell: (i) => <span className="font-mono font-bold text-blue-600">{i.section_code}</span> },
    { header: 'Tên môn học', accessorKey: 'subject_name' },
    { header: 'Giảng viên phụ trách', accessorKey: 'lecturer_name' },
    { header: 'Học kỳ', accessorKey: 'semester_name' },
    {
      header: 'Sĩ số',
      cell: (i) => (
        <span className="font-semibold">
          {i.current_enrollment} / {i.capacity ?? 'Không giới hạn'} sinh viên
        </span>
      ),
    },
    {
      header: 'Trạng thái',
      cell: (i) => (
        <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          {i.status}
        </span>
      ),
    },
    actionColumn(),
  ];

  // Columns for Subjects
  const subjectCols: Column<Subject>[] = [
    { header: 'Mã môn', accessorKey: 'subject_code', cell: (i) => <span className="font-mono font-bold">{i.subject_code}</span> },
    { header: 'Tên môn học', accessorKey: 'subject_name', cell: (i) => <span className="font-semibold">{i.subject_name}</span> },
    { header: 'Số tín chỉ', accessorKey: 'credits', cell: (i) => <span>{i.credits} TC</span> },
    actionColumn(),
  ];

  // Columns for Departments
  const deptCols: Column<Department>[] = [
    { header: 'Mã khoa', accessorKey: 'department_code', cell: (i) => <span className="font-mono font-bold">{i.department_code}</span> },
    { header: 'Tên khoa / Viện', accessorKey: 'department_name', cell: (i) => <span className="font-semibold">{i.department_name}</span> },
    { header: 'Mô tả', accessorKey: 'description' },
    actionColumn(),
  ];

  // Columns for Classrooms
  const roomCols: Column<Classroom>[] = [
    { header: 'Mã phòng', accessorKey: 'room_code', cell: (i) => <span className="font-mono font-bold">{i.room_code}</span> },
    { header: 'Tòa nhà', accessorKey: 'building_code' },
    { header: 'Sức chứa', accessorKey: 'capacity', cell: (i) => <span>{i.capacity} chỗ</span> },
    actionColumn(),
  ];

  const classCols: Column<AdministrativeClass>[] = [
    { header: 'Mã lớp', accessorKey: 'class_code' },
    { header: 'Tên lớp', accessorKey: 'class_name' },
    { header: 'Khoa', accessorKey: 'department_name' },
    { header: 'Năm tuyển sinh', accessorKey: 'admission_year' },
    actionColumn(),
  ];

  const semesterCols: Column<Semester>[] = [
    { header: 'Mã học kỳ', accessorKey: 'semester_code' },
    { header: 'Học kỳ', accessorKey: 'semester_name' },
    { header: 'Bắt đầu', accessorKey: 'start_date' },
    { header: 'Kết thúc', accessorKey: 'end_date' },
    { header: 'Trạng thái', accessorKey: 'semester_status' },
    actionColumn(),
  ];

  const scheduleCols: Column<ScheduleRow>[] = [
    { header: 'Lớp học phần', accessorKey: 'section_code' },
    { header: 'Môn học', accessorKey: 'subject_name' },
    { header: 'Phòng', accessorKey: 'room_code' },
    { header: 'Thứ (ISO)', accessorKey: 'weekday' },
    { header: 'Giờ học', cell: (item) => `${item.starts_at} - ${item.ends_at}` },
    { header: 'Thời gian áp dụng', cell: (item) => `${item.effective_from} - ${item.effective_until || 'Không giới hạn'}` },
    { header: 'Trạng thái', accessorKey: 'schedule_status' },
    actionColumn(),
  ];

  const enrollmentCols: Column<EnrollmentRow>[] = [
    { header: 'MSSV', accessorKey: 'student_code' },
    { header: 'Sinh viên', accessorKey: 'student_name' },
    { header: 'Lớp học phần', accessorKey: 'section_code' },
    { header: 'Môn học', accessorKey: 'subject_name' },
    { header: 'Trạng thái', accessorKey: 'enrollment_status' },
    actionColumn(),
  ];

  const createAction = (
    <button type="button" onClick={openCreate} className="px-3 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold flex items-center gap-2">
      <UserPlus className="w-4 h-4" /> Thêm mới
    </button>
  );

  return (
    <div className="p-6 lg:p-8 space-y-6">
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
          QUẢN LÝ DANH MỤC ĐÀO TẠO
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Quản lý các bảng cơ sở: Khoa, Môn học, Lớp học phần, Phòng học và Học kỳ trong hệ thống đào tạo
        </p>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3 overflow-x-auto text-xs font-semibold">
        <button
          onClick={() => setActiveTab('sections')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${
            activeTab === 'sections'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
          }`}
        >
          <Layers className="w-4 h-4" /> Lớp học phần ({sections.length})
        </button>

        <button
          onClick={() => setActiveTab('subjects')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${
            activeTab === 'subjects'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
          }`}
        >
          <BookOpen className="w-4 h-4" /> Môn học ({subjects.length})
        </button>

        <button
          onClick={() => setActiveTab('depts')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${
            activeTab === 'depts'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
          }`}
        >
          <Building2 className="w-4 h-4" /> Khoa đào tạo ({departments.length})
        </button>

        <button
          onClick={() => setActiveTab('rooms')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${
            activeTab === 'rooms'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
          }`}
        >
          <DoorOpen className="w-4 h-4" /> Phòng học ({classrooms.length})
        </button>
        <button
          onClick={() => setActiveTab('classes')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${activeTab === 'classes' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'}`}
        >
          Lớp hành chính ({adminClasses.length})
        </button>
        <button
          onClick={() => setActiveTab('semesters')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${activeTab === 'semesters' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'}`}
        >
          <Calendar className="w-4 h-4" /> Học kỳ ({semesters.length})
        </button>
        <button
          onClick={() => setActiveTab('schedules')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${activeTab === 'schedules' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'}`}
        >
          Lịch học ({schedules.length})
        </button>
        <button
          onClick={() => setActiveTab('enrollments')}
          className={`flex items-center gap-2 px-3.5 py-2 rounded-xl transition-all ${activeTab === 'enrollments' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'}`}
        >
          Ghi danh ({enrollments.length})
        </button>
      </div>

      {/* Tab Content */}
      {notice && <p role="status" className="border-l-4 border-blue-600 bg-blue-50 px-4 py-3 text-sm text-blue-800">{notice}</p>}
      {error && <p role="alert" className="flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{error}</p>}
      {loading && <p className="text-sm text-slate-500">Đang tải danh mục đào tạo...</p>}
      {!loading && !error && activeTab === 'sections' && (
        <DataTable
          columns={sectionCols}
          data={sections}
          searchPlaceholder="Tìm kiếm mã lớp học phần, môn học..."
          searchFilter={(item, q) =>
            item.section_code.toLowerCase().includes(q.toLowerCase()) ||
            (item.subject_name || '').toLowerCase().includes(q.toLowerCase())
          }
          filters={[
            { label: 'học kỳ', options: semesters.map((semester) => ({ value: String(semester.id), label: semester.semester_name })), getValue: (item) => String(item.semester_id) },
            { label: 'trạng thái', options: ['PLANNED', 'OPEN', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED'].map((value) => ({ value, label: value })), getValue: (item) => item.status },
          ]}
          actions={createAction}
        />
      )}

      {!loading && !error && activeTab === 'subjects' && (
        <DataTable
          columns={subjectCols}
          data={subjects}
          searchPlaceholder="Tìm kiếm mã môn học, tên môn..."
          searchFilter={(item, q) =>
            item.subject_code.toLowerCase().includes(q.toLowerCase()) ||
            item.subject_name.toLowerCase().includes(q.toLowerCase())
          }
          filters={[{ label: 'trạng thái', options: [{ value: 'true', label: 'Đang hoạt động' }, { value: 'false', label: 'Ngừng hoạt động' }], getValue: (item) => String(item.is_active) }]}
          actions={createAction}
        />
      )}

      {!loading && !error && activeTab === 'depts' && (
        <DataTable
          columns={deptCols}
          data={departments}
          searchPlaceholder="Tìm kiếm mã khoa, tên khoa..."
          searchFilter={(item, q) =>
            item.department_code.toLowerCase().includes(q.toLowerCase()) ||
            item.department_name.toLowerCase().includes(q.toLowerCase())
          }
          filters={[{ label: 'trạng thái', options: [{ value: 'true', label: 'Đang hoạt động' }, { value: 'false', label: 'Ngừng hoạt động' }], getValue: (item) => String(item.is_active) }]}
          actions={createAction}
        />
      )}

      {!loading && !error && activeTab === 'rooms' && (
        <DataTable
          columns={roomCols}
          data={classrooms}
          searchPlaceholder="Tìm kiếm phòng học..."
          searchFilter={(item, q) => `${item.campus_code} ${item.building_code} ${item.room_code}`.toLowerCase().includes(q.toLowerCase())}
          filters={[{ label: 'trạng thái', options: [{ value: 'true', label: 'Đang sử dụng' }, { value: 'false', label: 'Ngừng sử dụng' }], getValue: (item) => String(item.is_active) }]}
          actions={createAction}
        />
      )}
      {!loading && !error && activeTab === 'classes' && <DataTable
        columns={classCols}
        data={adminClasses}
        searchPlaceholder="Tìm kiếm lớp hành chính..."
        searchFilter={(item, query) => `${item.class_code} ${item.class_name} ${item.department_name || ''}`.toLowerCase().includes(query.toLowerCase())}
        filters={[
          { label: 'khoa', options: departments.map((department) => ({ value: String(department.id), label: department.department_name })), getValue: (item) => String(item.department_id) },
          { label: 'trạng thái', options: [{ value: 'true', label: 'Đang hoạt động' }, { value: 'false', label: 'Ngừng hoạt động' }], getValue: (item) => String(item.is_active) },
        ]}
        actions={createAction}
      />}
      {!loading && !error && activeTab === 'semesters' && <DataTable
        columns={semesterCols}
        data={semesters}
        searchPlaceholder="Tìm kiếm học kỳ..."
        searchFilter={(item, query) => `${item.semester_code} ${item.semester_name}`.toLowerCase().includes(query.toLowerCase())}
        filters={[{ label: 'trạng thái', options: ['PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED'].map((value) => ({ value, label: value })), getValue: (item) => item.semester_status }]}
        actions={createAction}
      />}
      {!loading && !error && activeTab === 'schedules' && <DataTable
        columns={scheduleCols}
        data={schedules}
        searchPlaceholder="Tìm kiếm lịch học..."
        searchFilter={(item, query) => `${item.section_code} ${item.subject_name} ${item.room_code}`.toLowerCase().includes(query.toLowerCase())}
        filters={[{ label: 'trạng thái', options: ['ACTIVE', 'SUSPENDED', 'CANCELLED'].map((value) => ({ value, label: value })), getValue: (item) => item.schedule_status }]}
        actions={createAction}
      />}
      {!loading && !error && activeTab === 'enrollments' && <DataTable
        columns={enrollmentCols}
        data={enrollments}
        searchPlaceholder="Tìm theo MSSV, tên sinh viên, lớp học phần..."
        searchFilter={(item, query) => `${item.student_code} ${item.student_name} ${item.section_code} ${item.subject_name}`.toLowerCase().includes(query.toLowerCase())}
        filters={[{ label: 'trạng thái ghi danh', options: ['REGISTERED', 'WITHDRAWN', 'COMPLETED'].map((value) => ({ value, label: value })), getValue: (item) => item.enrollment_status }]}
        actions={createAction}
      />}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <form onSubmit={saveRecord} className="bg-white dark:bg-slate-900 rounded-3xl max-w-xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">{editing ? 'Cập nhật dữ liệu' : 'Thêm dữ liệu mới'}</h2>
            <div className="grid sm:grid-cols-2 gap-3">
              {currentFields.map((field) => (
                <label key={field.key} className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {field.label}
                  {field.type === 'select' ? (
                    <select
                      required={field.required}
                      value={String(form[field.key] ?? '')}
                      onChange={(event) => setForm((current) => ({ ...current, [field.key]: event.target.value }))}
                      className="mt-1 w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    >
                      {!field.required && <option value="">—</option>}
                      {(field.options || []).map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                    </select>
                  ) : (
                    <input
                      required={field.required}
                      type={field.type || 'text'}
                      min={field.min}
                      maxLength={field.type === 'text' || !field.type ? 180 : undefined}
                      value={String(form[field.key] ?? '')}
                      onChange={(event) => setForm((current) => ({ ...current, [field.key]: event.target.value }))}
                      className="mt-1 w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  )}
                </label>
              ))}
            </div>
            {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => { setModalOpen(false); setError(null); }} className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800">Hủy</button>
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blue-600 text-white disabled:opacity-50">{saving ? 'Đang lưu...' : 'Lưu'}</button>
            </div>
          </form>
        </div>
      )}
      {details && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Chi tiết dữ liệu">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 space-y-3">
            <h2 className="text-lg font-bold">Chi tiết dữ liệu</h2>
            <div className="max-h-[65vh] overflow-y-auto space-y-2 text-sm">
              {Object.entries(details).map(([key, value]) => (
                <p key={key} className="break-words"><strong>{key}:</strong> {value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value)}</p>
              ))}
            </div>
            <button type="button" onClick={() => setDetails(null)} className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800">Đóng</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default AcademicManagementPage;
