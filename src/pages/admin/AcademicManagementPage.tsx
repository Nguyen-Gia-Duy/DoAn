import React, { useEffect, useState, useMemo } from 'react';
import DataTable, { Column } from '../../components/DataTable';
import { Department, Subject, ClassSection, Classroom, AdministrativeClass, Semester, Student, Lecturer } from '../../types';
import api from '../../services/api';
import {
  AlertCircle,
  Building2,
  BookOpen,
  Layers,
  DoorOpen,
  Calendar,
  UserPlus,
  Pencil,
  Eye,
  Ban,
  Search,
  CheckCircle2,
  Info,
  GraduationCap,
  Clock,
  UserCheck,
} from 'lucide-react';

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
  subject_id?: number;
  subject_name: string;
  lecturer_id?: number;
  lecturer_name?: string;
  department_id?: number;
  department_name?: string;
  semester_id?: number;
  semester_name?: string;
  room_code: string;
  building_code?: string;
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

  // Helper states for filtering & searching inside modals
  const [subjectSearch, setSubjectSearch] = useState('');
  const [lecturerSearch, setLecturerSearch] = useState('');
  const [sectionSearch, setSectionSearch] = useState('');
  const [selectedSubjectDepartmentIds, setSelectedSubjectDepartmentIds] = useState<number[]>([]);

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
      departmentResponse,
      subjectResponse,
      sectionResponse,
      classroomResponse,
      classResponse,
      semesterResponse,
      scheduleResponse,
      enrollmentResponse,
      studentResponse,
      lecturerResponse,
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
    return () => {
      isMounted = false;
    };
  }, []);

  const idOptions = <T extends { id: number }>(items: T[], labelKey: keyof T): SelectOption[] =>
    items.map((item) => ({ value: String(item.id), label: String(item[labelKey] ?? item.id) }));

  const getFields = (tab: AcademicTab, isEditing: boolean): FormField[] => {
    switch (tab) {
      case 'depts':
        return isEditing
          ? [
              { key: 'department_name', label: 'Tên khoa', required: true },
              { key: 'description', label: 'Mô tả' },
              {
                key: 'is_active',
                label: 'Trạng thái',
                type: 'select',
                options: [
                  { value: 'true', label: 'Đang hoạt động' },
                  { value: 'false', label: 'Ngừng hoạt động' },
                ],
              },
            ]
          : [
              { key: 'department_code', label: 'Mã khoa', required: true },
              { key: 'department_name', label: 'Tên khoa', required: true },
              { key: 'description', label: 'Mô tả' },
            ];
      case 'classes':
        return isEditing
          ? [
              { key: 'class_name', label: 'Tên lớp', required: true },
              { key: 'admission_year', label: 'Năm tuyển sinh', type: 'number', min: 1901 },
              {
                key: 'is_active',
                label: 'Trạng thái',
                type: 'select',
                options: [
                  { value: 'true', label: 'Đang hoạt động' },
                  { value: 'false', label: 'Ngừng hoạt động' },
                ],
              },
            ]
          : [
              { key: 'class_code', label: 'Mã lớp', required: true },
              { key: 'class_name', label: 'Tên lớp', required: true },
              {
                key: 'department_id',
                label: 'Khoa',
                type: 'select',
                required: true,
                options: idOptions(departments, 'department_name'),
              },
              { key: 'admission_year', label: 'Năm tuyển sinh', type: 'number', min: 1901 },
            ];
      case 'semesters':
        return isEditing
          ? [
              { key: 'semester_name', label: 'Tên học kỳ', required: true },
              { key: 'start_date', label: 'Ngày bắt đầu', type: 'date', required: true },
              { key: 'end_date', label: 'Ngày kết thúc', type: 'date', required: true },
              {
                key: 'semester_status',
                label: 'Trạng thái',
                type: 'select',
                options: ['PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED'].map((v) => ({ value: v, label: v })),
              },
            ]
          : [
              { key: 'semester_code', label: 'Mã học kỳ', required: true },
              { key: 'semester_name', label: 'Tên học kỳ', required: true },
              { key: 'start_date', label: 'Ngày bắt đầu', type: 'date', required: true },
              { key: 'end_date', label: 'Ngày kết thúc', type: 'date', required: true },
            ];
      case 'rooms':
        return isEditing
          ? [
              { key: 'capacity', label: 'Sức chứa', type: 'number', required: true, min: 1 },
              {
                key: 'is_active',
                label: 'Trạng thái',
                type: 'select',
                options: [
                  { value: 'true', label: 'Đang sử dụng' },
                  { value: 'false', label: 'Ngừng sử dụng' },
                ],
              },
            ]
          : [
              { key: 'campus_code', label: 'Mã cơ sở', required: true },
              { key: 'building_code', label: 'Tòa nhà', required: true },
              { key: 'room_code', label: 'Mã phòng', required: true },
              { key: 'capacity', label: 'Sức chứa', type: 'number', required: true, min: 1 },
            ];
      case 'enrollments':
        return isEditing
          ? [
              {
                key: 'enrollment_status',
                label: 'Trạng thái ghi danh',
                type: 'select',
                options: ['REGISTERED', 'WITHDRAWN', 'COMPLETED'].map((v) => ({ value: v, label: v })),
              },
            ]
          : [
              { key: 'student_id', label: 'Sinh viên', type: 'select', required: true, options: idOptions(students, 'full_name') },
              { key: 'class_section_id', label: 'Lớp học phần', type: 'select', required: true, options: idOptions(sections, 'section_code') },
            ];
      default:
        return [];
    }
  };

  const currentFields = getFields(activeTab, Boolean(editing));

  // Open Create Modal
  const openCreate = () => {
    setEditing(null);
    setDetails(null);
    setError(null);
    setSubjectSearch('');
    setLecturerSearch('');
    setSectionSearch('');

    if (activeTab === 'sections') {
      setForm({
        section_code: '',
        semester_id: semesters[0] ? String(semesters[0].id) : '',
        department_id: '',
        subject_id: '',
        lecturer_id: '',
        capacity: 40,
        section_status: 'PLANNED',
      });
    } else if (activeTab === 'schedules') {
      const activeSem = semesters.find((s) => s.semester_status === 'ACTIVE') || semesters[0];
      setForm({
        class_section_id: '',
        classroom_id: classrooms[0] ? String(classrooms[0].id) : '',
        weekday: '1',
        starts_at: '07:00',
        ends_at: '09:30',
        effective_from: activeSem?.start_date || new Date().toISOString().split('T')[0],
        effective_until: activeSem?.end_date || '',
        schedule_status: 'ACTIVE',
      });
    } else if (activeTab === 'subjects') {
      setSelectedSubjectDepartmentIds([]);
      setForm({
        subject_code: '',
        subject_name: '',
        credits: 3,
        description: '',
        is_active: 'true',
      });
    } else {
      setForm(
        Object.fromEntries(
          getFields(activeTab, false).map((field) => [
            field.key,
            field.options?.[0]?.value ?? '',
          ])
        )
      );
    }
    setModalOpen(true);
  };

  // Open Edit Modal
  const openEdit = (record: any) => {
    setEditing(record);
    setDetails(null);
    setError(null);
    setSubjectSearch('');
    setLecturerSearch('');
    setSectionSearch('');

    if (activeTab === 'sections') {
      const existingSubject = subjects.find((s) => s.id === record.subject_id);
      const existingLecturer = lecturers.find((l) => l.id === record.lecturer_id);
      const deptId = record.department_id || existingLecturer?.department_id || (existingSubject?.department_ids?.[0] ?? '');
      setForm({
        section_code: record.section_code,
        semester_id: String(record.semester_id),
        department_id: deptId ? String(deptId) : '',
        subject_id: String(record.subject_id),
        lecturer_id: String(record.lecturer_id),
        capacity: record.capacity ?? '',
        section_status: record.status || 'PLANNED',
      });
    } else if (activeTab === 'schedules') {
      setForm({
        class_section_id: String(record.class_section_id),
        classroom_id: String(record.classroom_id),
        weekday: String(record.weekday),
        starts_at: record.starts_at,
        ends_at: record.ends_at,
        effective_from: record.effective_from,
        effective_until: record.effective_until || '',
        schedule_status: record.schedule_status,
        change_reason: '',
      });
    } else if (activeTab === 'subjects') {
      setSelectedSubjectDepartmentIds(record.department_ids || []);
      setForm({
        subject_code: record.subject_code,
        subject_name: record.subject_name,
        credits: record.credits,
        description: record.description || '',
        is_active: String(record.is_active),
      });
    } else {
      const values = Object.fromEntries(
        Object.entries(record).map(([key, value]) => [key, value == null ? '' : String(value)])
      );
      setForm(values);
    }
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

  // Dynamic filter lists for Sections modal
  const selectedDeptId = form.department_id ? Number(form.department_id) : null;
  const selectedSubId = form.subject_id ? Number(form.subject_id) : null;
  const selectedSubject = selectedSubId ? subjects.find((s) => s.id === selectedSubId) : null;

  // Departments available in section modal
  const availableDepartmentsForSection = useMemo(() => {
    if (selectedSubject && selectedSubject.department_ids && selectedSubject.department_ids.length > 0) {
      return departments.filter((d) => selectedSubject.department_ids!.includes(d.id));
    }
    return departments;
  }, [departments, selectedSubject]);

  // Subjects available in section modal
  const availableSubjectsForSection = useMemo(() => {
    let list = subjects.filter((s) => s.is_active);
    if (selectedDeptId) {
      list = list.filter((s) => s.department_ids && s.department_ids.includes(selectedDeptId));
    }
    if (subjectSearch.trim()) {
      const q = subjectSearch.trim().toLowerCase();
      list = list.filter(
        (s) => s.subject_code.toLowerCase().includes(q) || s.subject_name.toLowerCase().includes(q)
      );
    }
    return list;
  }, [subjects, selectedDeptId, subjectSearch]);

  // Lecturers available in section modal
  const availableLecturersForSection = useMemo(() => {
    let list = lecturers.filter((l) => l.status === 'ACTIVE');
    if (selectedDeptId) {
      list = list.filter((l) => l.department_id === selectedDeptId);
    } else if (selectedSubject && selectedSubject.department_ids && selectedSubject.department_ids.length > 0) {
      list = list.filter((l) => selectedSubject.department_ids!.includes(l.department_id));
    }
    if (lecturerSearch.trim()) {
      const q = lecturerSearch.trim().toLowerCase();
      list = list.filter(
        (l) => l.lecturer_code.toLowerCase().includes(q) || l.full_name.toLowerCase().includes(q)
      );
    }
    return list;
  }, [lecturers, selectedDeptId, selectedSubject, lecturerSearch]);

  // Handlers for dynamic mutual filtering in Section Modal
  const handleSectionDepartmentChange = (newDeptIdStr: string) => {
    const newDeptId = newDeptIdStr ? Number(newDeptIdStr) : null;
    let nextSubjectId = form.subject_id;
    let nextLecturerId = form.lecturer_id;

    if (newDeptId) {
      // Validate subject
      if (nextSubjectId) {
        const sub = subjects.find((s) => s.id === Number(nextSubjectId));
        if (sub && sub.department_ids && !sub.department_ids.includes(newDeptId)) {
          nextSubjectId = '';
        }
      }
      // Validate lecturer
      if (nextLecturerId) {
        const lec = lecturers.find((l) => l.id === Number(nextLecturerId));
        if (lec && lec.department_id !== newDeptId) {
          nextLecturerId = '';
        }
      }
    }

    setForm((prev) => ({
      ...prev,
      department_id: newDeptIdStr,
      subject_id: nextSubjectId,
      lecturer_id: nextLecturerId,
    }));
  };

  const handleSectionSubjectChange = (newSubIdStr: string) => {
    const newSubId = newSubIdStr ? Number(newSubIdStr) : null;
    let nextDeptId = form.department_id;
    let nextLecturerId = form.lecturer_id;

    if (newSubId) {
      const sub = subjects.find((s) => s.id === newSubId);
      if (sub) {
        const deptIds = sub.department_ids || [];
        if (deptIds.length === 1) {
          nextDeptId = String(deptIds[0]);
          if (nextLecturerId) {
            const lec = lecturers.find((l) => l.id === Number(nextLecturerId));
            if (lec && lec.department_id !== deptIds[0]) {
              nextLecturerId = '';
            }
          }
        } else if (deptIds.length > 1) {
          // Shared / multi-department subject:
          // If current dept is one of the valid departments, keep it.
          // Otherwise, clear department_id so user can pick one (do NOT auto-pick first department!).
          if (nextDeptId && !deptIds.includes(Number(nextDeptId))) {
            nextDeptId = '';
          }
          if (nextLecturerId) {
            const lec = lecturers.find((l) => l.id === Number(nextLecturerId));
            if (lec && !deptIds.includes(lec.department_id)) {
              nextLecturerId = '';
            }
          }
        } else {
          // Unassigned subject
          setError(`Môn học '${sub.subject_name}' chưa được phân khoa. Vui lòng phân khoa cho môn học trước khi mở lớp học phần.`);
          return;
        }
      }
    }

    setError(null);
    setForm((prev) => ({
      ...prev,
      subject_id: newSubIdStr,
      department_id: nextDeptId,
      lecturer_id: nextLecturerId,
    }));
  };

  const handleSectionLecturerChange = (newLecIdStr: string) => {
    const newLecId = newLecIdStr ? Number(newLecIdStr) : null;
    let nextDeptId = form.department_id;
    let nextSubjectId = form.subject_id;

    if (newLecId) {
      const lec = lecturers.find((l) => l.id === newLecId);
      if (lec) {
        nextDeptId = String(lec.department_id);
        if (nextSubjectId) {
          const sub = subjects.find((s) => s.id === Number(nextSubjectId));
          if (sub && sub.department_ids && !sub.department_ids.includes(lec.department_id)) {
            nextSubjectId = '';
          }
        }
      }
    }

    setError(null);
    setForm((prev) => ({
      ...prev,
      lecturer_id: newLecIdStr,
      department_id: nextDeptId,
      subject_id: nextSubjectId,
    }));
  };

  // Class Section for Schedule Modal
  const selectedScheduleSection = useMemo(() => {
    if (!form.class_section_id) return null;
    return sections.find((s) => s.id === Number(form.class_section_id));
  }, [form.class_section_id, sections]);

  // Filtered Class Sections for Schedule Modal
  const filteredSectionsForSchedule = useMemo(() => {
    if (!sectionSearch.trim()) return sections;
    const q = sectionSearch.trim().toLowerCase();
    return sections.filter(
      (s) =>
        s.section_code.toLowerCase().includes(q) ||
        (s.subject_name && s.subject_name.toLowerCase().includes(q)) ||
        (s.lecturer_name && s.lecturer_name.toLowerCase().includes(q))
    );
  }, [sections, sectionSearch]);

  const saveRecord = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);

    try {
      if (activeTab === 'sections') {
        if (!form.semester_id) throw new Error('Vui lòng chọn học kỳ.');
        if (!form.subject_id) throw new Error('Vui lòng chọn môn học.');
        if (!form.lecturer_id) throw new Error('Vui lòng chọn giảng viên phụ trách.');
        const capacityNum = form.capacity ? Number(form.capacity) : null;

        if (editing) {
          const payload = {
            capacity: capacityNum,
            section_status: form.section_status,
            lecturer_id: Number(form.lecturer_id),
            subject_id: Number(form.subject_id),
          };
          await api.patch(`/class-sections/${editing.id}`, payload);
          setNotice('Đã cập nhật lớp học phần.');
        } else {
          if (!form.section_code) throw new Error('Vui lòng nhập mã lớp học phần.');
          const payload = {
            section_code: String(form.section_code).trim(),
            semester_id: Number(form.semester_id),
            subject_id: Number(form.subject_id),
            lecturer_id: Number(form.lecturer_id),
            capacity: capacityNum,
            section_status: form.section_status || 'PLANNED',
          };
          await api.post('/class-sections', payload);
          setNotice('Đã tạo lớp học phần mới thành công.');
        }
      } else if (activeTab === 'schedules') {
        if (!form.class_section_id) throw new Error('Vui lòng chọn lớp học phần.');
        if (!form.classroom_id) throw new Error('Vui lòng chọn phòng học.');
        const weekday = Number(form.weekday);
        if (isNaN(weekday) || weekday < 1 || weekday > 7) {
          throw new Error('Thứ trong tuần không hợp lệ (phải từ Thứ Hai [1] đến Chủ Nhật [7]).');
        }
        if (!form.starts_at || !form.ends_at) throw new Error('Vui lòng nhập giờ bắt đầu và giờ kết thúc.');
        if (String(form.starts_at) >= String(form.ends_at)) {
          throw new Error('Giờ bắt đầu phải trước giờ kết thúc tiết học.');
        }
        if (!form.effective_from) throw new Error('Vui lòng nhập ngày bắt đầu áp dụng.');
        if (form.effective_until && String(form.effective_from) > String(form.effective_until)) {
          throw new Error('Ngày bắt đầu áp dụng không được lớn hơn ngày kết thúc áp dụng.');
        }

        if (editing) {
          const payload = {
            classroom_id: Number(form.classroom_id),
            weekday,
            starts_at: String(form.starts_at),
            ends_at: String(form.ends_at),
            effective_from: String(form.effective_from),
            effective_until: form.effective_until ? String(form.effective_until) : null,
            schedule_status: form.schedule_status,
            change_reason: form.change_reason ? String(form.change_reason) : null,
          };
          await api.patch(`/schedules/${editing.id}`, payload);
          setNotice('Đã cập nhật lịch học thành công.');
        } else {
          const payload = {
            class_section_id: Number(form.class_section_id),
            classroom_id: Number(form.classroom_id),
            weekday,
            starts_at: String(form.starts_at),
            ends_at: String(form.ends_at),
            effective_from: String(form.effective_from),
            effective_until: form.effective_until ? String(form.effective_until) : null,
          };
          await api.post('/schedules', payload);
          setNotice('Đã tạo lịch học mới thành công.');
        }
      } else if (activeTab === 'subjects') {
        if (!form.subject_name) throw new Error('Vui lòng nhập tên môn học.');
        const credits = Number(form.credits);
        if (isNaN(credits) || credits < 1) throw new Error('Số tín chỉ phải lớn hơn hoặc bằng 1.');

        if (editing) {
          const payload = {
            subject_name: String(form.subject_name).trim(),
            credits,
            description: form.description ? String(form.description).trim() : null,
            is_active: form.is_active === 'true' || form.is_active === true,
            department_ids: selectedSubjectDepartmentIds,
          };
          await api.patch(`/subjects/${editing.id}`, payload);
          setNotice('Đã cập nhật môn học và phân công khoa.');
        } else {
          if (!form.subject_code) throw new Error('Vui lòng nhập mã môn học.');
          const payload = {
            subject_code: String(form.subject_code).trim(),
            subject_name: String(form.subject_name).trim(),
            credits,
            description: form.description ? String(form.description).trim() : null,
            is_active: form.is_active === 'true' || form.is_active === true,
            department_ids: selectedSubjectDepartmentIds,
          };
          await api.post('/subjects', payload);
          setNotice('Đã tạo môn học mới thành công.');
        }
      } else {
        // Generic tabs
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
              if (!enrollment) throw new Error('Không tìm thấy bản ghi ghi danh.');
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
      }

      await loadData();
      setModalOpen(false);
      setEditing(null);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || requestError.message || 'Không thể lưu dữ liệu.');
    } finally {
      setSaving(false);
    }
  };

  const deactivateRecord = async (recordId: number) => {
    if (!window.confirm('Bản ghi sẽ được ngừng sử dụng hoặc chuyển trạng thái, không bị xóa khỏi lịch sử. Tiếp tục?')) return;
    try {
      await api.delete(`/${endpointByTab[activeTab]}/${recordId}`);
      await loadData();
      setNotice('Đã ngừng sử dụng bản ghi; dữ liệu lịch sử được giữ nguyên.');
      setError(null);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể ngừng sử dụng bản ghi.');
    }
  };

  const tabNames: Record<AcademicTab, string> = {
    sections: 'Lớp học phần',
    subjects: 'Môn học',
    depts: 'Khoa đào tạo',
    rooms: 'Phòng học',
    classes: 'Lớp hành chính',
    semesters: 'Học kỳ',
    schedules: 'Lịch học',
    enrollments: 'Ghi danh',
  };

  const formatDetailFieldLabel = (key: string) => {
    const labels: Record<string, string> = {
      id: 'Mã nội bộ',
      campus_code: 'Cơ sở',
      building_code: 'Tòa nhà',
      room_code: 'Mã phòng',
      capacity: 'Sức chứa',
      is_active: 'Trạng thái',
      department_code: 'Mã khoa',
      department_name: 'Khoa',
      class_code: 'Mã lớp',
      class_name: 'Tên lớp',
      subject_code: 'Mã môn học',
      subject_name: 'Tên môn học',
      section_code: 'Mã lớp học phần',
      semester_code: 'Mã học kỳ',
      semester_name: 'Tên học kỳ',
      lecturer_name: 'Giảng viên phụ trách',
      lecturer_code: 'Mã giảng viên',
      student_code: 'Mã sinh viên',
      student_name: 'Họ tên sinh viên',
      full_name: 'Họ tên',
      email: 'Email',
      phone: 'Số điện thoại',
      status: 'Trạng thái',
      section_status: 'Trạng thái lớp học phần',
      schedule_status: 'Trạng thái lịch học',
      enrollment_status: 'Trạng thái ghi danh',
      semester_status: 'Trạng thái học kỳ',
      effective_from: 'Ngày hiệu lực từ',
      effective_until: 'Ngày hiệu lực đến',
      starts_at: 'Giờ bắt đầu',
      ends_at: 'Giờ kết thúc',
      weekday: 'Thứ trong tuần',
      created_at: 'Ngày tạo',
      updated_at: 'Ngày cập nhật',
      description: 'Mô tả',
    };

    return labels[key] ?? key.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());
  };

  const formatDetailFieldValue = (key: string, value: unknown) => {
    if (value == null || value === '') return '—';
    if (typeof value === 'boolean') return value ? 'Đang hoạt động' : 'Ngừng hoạt động';
    if (typeof value === 'string' && ['true', 'false'].includes(value.toLowerCase())) {
      return value.toLowerCase() === 'true' ? 'Đang hoạt động' : 'Ngừng hoạt động';
    }
    if (key === 'weekday' && typeof value !== 'string') {
      return formatWeekday(Number(value));
    }
    if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}/.test(value)) {
      const date = new Date(value);
      if (!Number.isNaN(date.getTime())) return date.toLocaleDateString('vi-VN');
    }
    if (typeof value === 'string' && /^\d{2}:\d{2}$/.test(value)) {
      return value;
    }
    if (typeof value === 'object') return JSON.stringify(value, null, 2);

    return String(value);
  };

  const renderBadge = (
    text: string,
    variant: 'emerald' | 'blue' | 'amber' | 'rose' | 'slate' | 'cyan'
  ) => {
    const colorStyles = {
      emerald:
        'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800',
      blue:
        'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300 border-blue-200 dark:border-blue-800',
      amber:
        'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300 border-amber-200 dark:border-amber-800',
      rose:
        'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300 border-rose-200 dark:border-rose-800',
      slate:
        'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-200 dark:border-slate-700',
      cyan:
        'bg-cyan-50 text-cyan-700 dark:bg-cyan-950/60 dark:text-cyan-300 border-cyan-200 dark:border-cyan-800',
    };

    return (
      <span
        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${colorStyles[variant]} whitespace-nowrap`}
      >
        {text}
      </span>
    );
  };

  const actionColumn = <T extends { id: number }>(): Column<T> => ({
    header: 'Thao tác',
    headerClassName:
      'sticky right-0 z-10 text-right whitespace-nowrap min-w-[120px] bg-slate-50 dark:bg-slate-800 shadow-[-6px_0_10px_-4px_rgba(0,0,0,0.06)] dark:shadow-[-6px_0_10px_-4px_rgba(0,0,0,0.3)]',
    className:
      'sticky right-0 z-10 text-right whitespace-nowrap min-w-[120px] bg-white group-hover:bg-slate-50 dark:bg-slate-900 dark:group-hover:bg-slate-800 shadow-[-6px_0_10px_-4px_rgba(0,0,0,0.06)] dark:shadow-[-6px_0_10px_-4px_rgba(0,0,0,0.3)]',
    cell: (record) => (
      <div className="flex items-center gap-1 justify-end">
        <button
          type="button"
          title="Xem chi tiết"
          aria-label="Xem chi tiết"
          onClick={() => void showDetails(record.id)}
          className="p-1.5 rounded-lg text-slate-500 hover:text-blue-600 hover:bg-blue-50 dark:text-slate-400 dark:hover:text-blue-400 dark:hover:bg-blue-950/50 transition-colors cursor-pointer"
        >
          <Eye className="w-4 h-4" />
        </button>
        <button
          type="button"
          title="Chỉnh sửa"
          aria-label="Chỉnh sửa"
          onClick={() => openEdit(record)}
          className="p-1.5 rounded-lg text-slate-500 hover:text-amber-600 hover:bg-amber-50 dark:text-slate-400 dark:hover:text-amber-400 dark:hover:bg-amber-950/50 transition-colors cursor-pointer"
        >
          <Pencil className="w-4 h-4" />
        </button>
        <button
          type="button"
          title="Vô hiệu hóa"
          aria-label="Vô hiệu hóa"
          onClick={() => void deactivateRecord(record.id)}
          className="p-1.5 rounded-lg text-slate-500 hover:text-red-600 hover:bg-red-50 dark:text-slate-400 dark:hover:text-red-400 dark:hover:bg-red-950/50 transition-colors cursor-pointer"
        >
          <Ban className="w-4 h-4" />
        </button>
      </div>
    ),
  });

  const formatWeekday = (weekday: number | string) => {
    const num = Number(weekday);
    const map: Record<number, string> = {
      1: 'Thứ Hai',
      2: 'Thứ Ba',
      3: 'Thứ Tư',
      4: 'Thứ Năm',
      5: 'Thứ Sáu',
      6: 'Thứ Bảy',
      7: 'Chủ Nhật',
    };
    return map[num] || `Thứ ${num}`;
  };

  // Columns for Sections
  const sectionCols: Column<ClassSection>[] = [
    {
      header: 'Mã lớp HP',
      accessorKey: 'section_code',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.section_code}</span>,
    },
    {
      header: 'Khoa đào tạo',
      accessorKey: 'department_name',
      className: 'min-w-[150px]',
      cell: (i) => (
        <span className="font-medium text-slate-700 dark:text-slate-300">
          {i.department_name || '—'}
        </span>
      ),
    },
    {
      header: 'Tên môn học',
      accessorKey: 'subject_name',
      className: 'min-w-[170px]',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.subject_name || '—'}</span>,
    },
    {
      header: 'Giảng viên phụ trách',
      accessorKey: 'lecturer_name',
      className: 'min-w-[150px]',
      cell: (i) => <span className="text-slate-700 dark:text-slate-300">{i.lecturer_name || '—'}</span>,
    },
    {
      header: 'Học kỳ',
      accessorKey: 'semester_name',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => <span className="text-slate-600 dark:text-slate-400">{i.semester_name || '—'}</span>,
    },
    {
      header: 'Sĩ số',
      className: 'whitespace-nowrap min-w-[100px]',
      cell: (i) => (
        <span className="font-semibold text-slate-800 dark:text-slate-200 font-mono text-xs">
          {i.current_enrollment} / {i.capacity ?? '∞'}
        </span>
      ),
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => {
        switch (i.status) {
          case 'OPEN':
            return renderBadge(i.status, 'emerald');
          case 'IN_PROGRESS':
            return renderBadge(i.status, 'cyan');
          case 'PLANNED':
            return renderBadge(i.status, 'blue');
          case 'COMPLETED':
            return renderBadge(i.status, 'slate');
          case 'CANCELLED':
            return renderBadge(i.status, 'rose');
          default:
            return renderBadge(i.status, 'slate');
        }
      },
    },
    actionColumn(),
  ];

  // Columns for Subjects
  const subjectCols: Column<Subject>[] = [
    {
      header: 'Mã môn',
      accessorKey: 'subject_code',
      className: 'whitespace-nowrap min-w-[110px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.subject_code}</span>,
    },
    {
      header: 'Tên môn học',
      accessorKey: 'subject_name',
      className: 'min-w-[180px]',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.subject_name}</span>,
    },
    {
      header: 'Khoa phụ trách',
      className: 'min-w-[180px]',
      cell: (i) => {
        if (!i.department_names || i.department_names.length === 0) {
          return (
            <span className="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-semibold bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300 border border-amber-200 dark:border-amber-800 whitespace-nowrap">
              ⚠️ Chưa phân khoa
            </span>
          );
        }
        return (
          <div className="flex flex-wrap gap-1 max-w-xs">
            {i.department_names.map((name, idx) => (
              <span
                key={idx}
                className="px-2 py-0.5 rounded-md text-xs font-medium bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 whitespace-nowrap"
              >
                {name}
              </span>
            ))}
          </div>
        );
      },
    },
    {
      header: 'Số tín chỉ',
      accessorKey: 'credits',
      className: 'whitespace-nowrap min-w-[90px]',
      cell: (i) => <span className="font-medium text-slate-700 dark:text-slate-300">{i.credits} TC</span>,
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) =>
        i.is_active
          ? renderBadge('Đang hoạt động', 'emerald')
          : renderBadge('Ngừng hoạt động', 'slate'),
    },
    actionColumn(),
  ];

  // Columns for Departments
  const deptCols: Column<Department>[] = [
    {
      header: 'Mã khoa',
      accessorKey: 'department_code',
      className: 'whitespace-nowrap min-w-[110px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.department_code}</span>,
    },
    {
      header: 'Tên khoa / Viện',
      accessorKey: 'department_name',
      className: 'min-w-[180px]',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.department_name}</span>,
    },
    {
      header: 'Mô tả',
      accessorKey: 'description',
      className: 'min-w-[220px]',
      cell: (i) => <span className="text-slate-600 dark:text-slate-400 text-xs line-clamp-2">{i.description || '—'}</span>,
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) =>
        i.is_active !== false
          ? renderBadge('Đang hoạt động', 'emerald')
          : renderBadge('Ngừng hoạt động', 'slate'),
    },
    actionColumn(),
  ];

  // Columns for Classrooms
  const roomCols: Column<Classroom>[] = [
    {
      header: 'Mã phòng',
      accessorKey: 'room_code',
      className: 'whitespace-nowrap min-w-[110px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.room_code}</span>,
    },
    {
      header: 'Tòa nhà',
      accessorKey: 'building_code',
      className: 'whitespace-nowrap min-w-[100px]',
      cell: (i) => <span className="font-semibold text-slate-800 dark:text-slate-200">{i.building_code}</span>,
    },
    {
      header: 'Cơ sở',
      accessorKey: 'campus_code',
      className: 'whitespace-nowrap min-w-[100px]',
      cell: (i) => <span className="text-slate-600 dark:text-slate-400">{i.campus_code || '—'}</span>,
    },
    {
      header: 'Sức chứa',
      accessorKey: 'capacity',
      className: 'whitespace-nowrap min-w-[100px]',
      cell: (i) => <span className="font-medium text-slate-700 dark:text-slate-300">{i.capacity} chỗ</span>,
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) =>
        i.is_active !== false
          ? renderBadge('Đang sử dụng', 'emerald')
          : renderBadge('Ngừng sử dụng', 'slate'),
    },
    actionColumn(),
  ];

  // Columns for Administrative Classes
  const classCols: Column<AdministrativeClass>[] = [
    {
      header: 'Mã lớp',
      accessorKey: 'class_code',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.class_code}</span>,
    },
    {
      header: 'Tên lớp',
      accessorKey: 'class_name',
      className: 'min-w-[160px]',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.class_name}</span>,
    },
    {
      header: 'Khoa',
      accessorKey: 'department_name',
      className: 'min-w-[150px]',
      cell: (i) => <span className="text-slate-700 dark:text-slate-300">{i.department_name || '—'}</span>,
    },
    {
      header: 'Năm tuyển sinh',
      accessorKey: 'admission_year',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => <span className="font-medium text-slate-700 dark:text-slate-300">{i.admission_year || '—'}</span>,
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) =>
        i.is_active !== false
          ? renderBadge('Đang hoạt động', 'emerald')
          : renderBadge('Ngừng hoạt động', 'slate'),
    },
    actionColumn(),
  ];

  // Columns for Semesters
  const semesterCols: Column<Semester>[] = [
    {
      header: 'Mã học kỳ',
      accessorKey: 'semester_code',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.semester_code}</span>,
    },
    {
      header: 'Học kỳ',
      accessorKey: 'semester_name',
      className: 'min-w-[160px]',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.semester_name}</span>,
    },
    {
      header: 'Bắt đầu',
      accessorKey: 'start_date',
      className: 'whitespace-nowrap min-w-[110px]',
      cell: (i) => <span className="font-mono text-xs text-slate-600 dark:text-slate-400">{i.start_date}</span>,
    },
    {
      header: 'Kết thúc',
      accessorKey: 'end_date',
      className: 'whitespace-nowrap min-w-[110px]',
      cell: (i) => <span className="font-mono text-xs text-slate-600 dark:text-slate-400">{i.end_date}</span>,
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => {
        switch (i.semester_status) {
          case 'ACTIVE':
            return renderBadge(i.semester_status, 'emerald');
          case 'PLANNED':
            return renderBadge(i.semester_status, 'blue');
          case 'COMPLETED':
            return renderBadge(i.semester_status, 'slate');
          case 'CANCELLED':
            return renderBadge(i.semester_status, 'rose');
          default:
            return renderBadge(i.semester_status, 'slate');
        }
      },
    },
    actionColumn(),
  ];

  // Columns for Schedules
  const scheduleCols: Column<ScheduleRow>[] = [
    {
      header: 'Lớp học phần',
      accessorKey: 'section_code',
      className: 'whitespace-nowrap min-w-[140px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.section_code}</span>,
    },
    {
      header: 'Môn học',
      accessorKey: 'subject_name',
      className: 'min-w-[160px]',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.subject_name}</span>,
    },
    {
      header: 'Khoa đào tạo',
      accessorKey: 'department_name',
      className: 'min-w-[150px]',
      cell: (i) => <span className="text-slate-700 dark:text-slate-300">{i.department_name || '—'}</span>,
    },
    {
      header: 'Giảng viên',
      accessorKey: 'lecturer_name',
      className: 'min-w-[150px]',
      cell: (i) => <span className="text-slate-700 dark:text-slate-300">{i.lecturer_name || '—'}</span>,
    },
    {
      header: 'Phòng học',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => (
        <span className="font-semibold text-slate-800 dark:text-slate-200">
          {i.room_code} {i.building_code ? `(${i.building_code})` : ''}
        </span>
      ),
    },
    {
      header: 'Thứ trong tuần',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) => (
        <span className="inline-flex items-center px-2.5 py-1 rounded-lg text-xs font-semibold bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800 whitespace-nowrap shadow-2xs">
          {formatWeekday(i.weekday)}
        </span>
      ),
    },
    {
      header: 'Giờ học',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) => (
        <span className="font-mono text-xs text-slate-700 dark:text-slate-300 whitespace-nowrap">
          {i.starts_at} - {i.ends_at}
        </span>
      ),
    },
    {
      header: 'Thời gian áp dụng',
      className: 'whitespace-nowrap min-w-[190px]',
      cell: (i) => (
        <span className="font-mono text-xs text-slate-600 dark:text-slate-400 whitespace-nowrap">
          {i.effective_from} - {i.effective_until || 'Không giới hạn'}
        </span>
      ),
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[120px]',
      cell: (i) => {
        switch (i.schedule_status) {
          case 'ACTIVE':
            return renderBadge(i.schedule_status, 'emerald');
          case 'SUSPENDED':
            return renderBadge(i.schedule_status, 'amber');
          case 'CANCELLED':
            return renderBadge(i.schedule_status, 'rose');
          default:
            return renderBadge(i.schedule_status, 'slate');
        }
      },
    },
    actionColumn(),
  ];

  // Columns for Enrollments
  const enrollmentCols: Column<EnrollmentRow>[] = [
    {
      header: 'MSSV',
      accessorKey: 'student_code',
      className: 'whitespace-nowrap min-w-[110px]',
      cell: (i) => <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{i.student_code}</span>,
    },
    {
      header: 'Sinh viên',
      accessorKey: 'student_name',
      className: 'min-w-[160px]',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.student_name}</span>,
    },
    {
      header: 'Lớp học phần',
      accessorKey: 'section_code',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) => <span className="font-mono text-slate-700 dark:text-slate-300">{i.section_code}</span>,
    },
    {
      header: 'Môn học',
      accessorKey: 'subject_name',
      className: 'min-w-[160px]',
      cell: (i) => <span className="text-slate-800 dark:text-slate-200">{i.subject_name || '—'}</span>,
    },
    {
      header: 'Trạng thái',
      className: 'whitespace-nowrap min-w-[130px]',
      cell: (i) => {
        switch (i.enrollment_status) {
          case 'REGISTERED':
            return renderBadge(i.enrollment_status, 'emerald');
          case 'WITHDRAWN':
            return renderBadge(i.enrollment_status, 'amber');
          case 'COMPLETED':
            return renderBadge(i.enrollment_status, 'blue');
          default:
            return renderBadge(i.enrollment_status, 'slate');
        }
      },
    },
    actionColumn(),
  ];

  const createAction = (
    <button
      type="button"
      onClick={openCreate}
      className="px-4 py-2 bg-blue-600 hover:bg-blue-700 active:bg-blue-800 text-white rounded-xl text-xs font-bold flex items-center gap-2 shadow-xs transition-colors whitespace-nowrap shrink-0 cursor-pointer"
    >
      <UserPlus className="w-4 h-4 shrink-0" />
      <span>Thêm mới</span>
    </button>
  );

  const tabConfigs: {
    id: AcademicTab;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    count: number;
  }[] = [
    { id: 'sections', label: 'Lớp học phần', icon: Layers, count: sections.length },
    { id: 'subjects', label: 'Môn học', icon: BookOpen, count: subjects.length },
    { id: 'depts', label: 'Khoa đào tạo', icon: Building2, count: departments.length },
    { id: 'rooms', label: 'Phòng học', icon: DoorOpen, count: classrooms.length },
    { id: 'classes', label: 'Lớp hành chính', icon: GraduationCap, count: adminClasses.length },
    { id: 'semesters', label: 'Học kỳ', icon: Calendar, count: semesters.length },
    { id: 'schedules', label: 'Lịch học', icon: Clock, count: schedules.length },
    { id: 'enrollments', label: 'Ghi danh', icon: UserCheck, count: enrollments.length },
  ];

  return (
    <div className="p-6 lg:p-8 space-y-6">
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
          QUẢN LÝ DANH MỤC ĐÀO TẠO
        </h1>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3 overflow-x-auto text-xs font-semibold">
        {tabConfigs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-3.5 py-2.5 rounded-xl transition-all whitespace-nowrap shrink-0 cursor-pointer ${
                isActive
                  ? 'bg-blue-600 text-white shadow-xs font-bold'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{tab.label}</span>
              <span
                className={`ml-0.5 px-1.5 py-0.5 rounded-full text-[10px] font-bold ${
                  isActive
                    ? 'bg-blue-700/70 text-white'
                    : 'bg-slate-200/80 dark:bg-slate-800 text-slate-600 dark:text-slate-400'
                }`}
              >
                {tab.count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Notice / Alerts */}
      {notice && (
        <div className="flex items-center justify-between border-l-4 border-emerald-500 bg-emerald-50 dark:bg-emerald-950/40 p-4 rounded-r-xl text-emerald-800 dark:text-emerald-300 text-sm">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
            <span>{notice}</span>
          </div>
          <button onClick={() => setNotice(null)} className="text-xs font-semibold hover:underline">
            Đóng
          </button>
        </div>
      )}

      {error && (
        <div className="flex items-center justify-between border-l-4 border-red-500 bg-red-50 dark:bg-red-950/40 p-4 rounded-r-xl text-red-800 dark:text-red-300 text-sm">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-red-600 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-xs font-semibold hover:underline">
            Đóng
          </button>
        </div>
      )}

      {loading && (
        <div className="flex items-center justify-center p-12 text-slate-500 dark:text-slate-400">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mr-3"></div>
          <span>Đang nạp dữ liệu danh mục đào tạo...</span>
        </div>
      )}

      {/* Tab: Sections */}
      {!loading && activeTab === 'sections' && (
        <DataTable
          columns={sectionCols}
          data={sections}
          searchPlaceholder="Tìm kiếm mã lớp học phần, môn học, giảng viên..."
          searchFilter={(item, q) =>
            item.section_code.toLowerCase().includes(q.toLowerCase()) ||
            (item.subject_name || '').toLowerCase().includes(q.toLowerCase()) ||
            (item.lecturer_name || '').toLowerCase().includes(q.toLowerCase()) ||
            (item.department_name || '').toLowerCase().includes(q.toLowerCase())
          }
          filters={[
            {
              label: 'khoa',
              options: departments.map((d) => ({ value: String(d.id), label: d.department_name })),
              getValue: (item) => String(item.department_id ?? ''),
            },
            {
              label: 'học kỳ',
              options: semesters.map((semester) => ({ value: String(semester.id), label: semester.semester_name })),
              getValue: (item) => String(item.semester_id),
            },
            {
              label: 'trạng thái',
              options: ['PLANNED', 'OPEN', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED'].map((v) => ({ value: v, label: v })),
              getValue: (item) => item.status,
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Tab: Subjects */}
      {!loading && activeTab === 'subjects' && (
        <DataTable
          columns={subjectCols}
          data={subjects}
          searchPlaceholder="Tìm kiếm mã môn học, tên môn..."
          searchFilter={(item, q) =>
            item.subject_code.toLowerCase().includes(q.toLowerCase()) ||
            item.subject_name.toLowerCase().includes(q.toLowerCase()) ||
            Boolean(item.department_names?.some((name) => name.toLowerCase().includes(q.toLowerCase())))
          }
          filters={[
            {
              label: 'khoa',
              options: [
                { value: '__unassigned__', label: '⚠️ Chưa phân khoa' },
                ...departments.map((d) => ({ value: String(d.id), label: d.department_name })),
              ],
              getValue: (item) => {
                if (!item.department_ids || item.department_ids.length === 0) return '__unassigned__';
                return item.department_ids.map(String).join(',');
              },
            },
            {
              label: 'trạng thái',
              options: [
                { value: 'true', label: 'Đang hoạt động' },
                { value: 'false', label: 'Ngừng hoạt động' },
              ],
              getValue: (item) => String(item.is_active),
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Tab: Departments */}
      {!loading && activeTab === 'depts' && (
        <DataTable
          columns={deptCols}
          data={departments}
          searchPlaceholder="Tìm kiếm mã khoa, tên khoa..."
          searchFilter={(item, q) =>
            item.department_code.toLowerCase().includes(q.toLowerCase()) ||
            item.department_name.toLowerCase().includes(q.toLowerCase())
          }
          filters={[
            {
              label: 'trạng thái',
              options: [
                { value: 'true', label: 'Đang hoạt động' },
                { value: 'false', label: 'Ngừng hoạt động' },
              ],
              getValue: (item) => String(item.is_active),
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Tab: Classrooms */}
      {!loading && activeTab === 'rooms' && (
        <DataTable
          columns={roomCols}
          data={classrooms}
          searchPlaceholder="Tìm kiếm phòng học..."
          searchFilter={(item, q) =>
            `${item.campus_code} ${item.building_code} ${item.room_code}`.toLowerCase().includes(q.toLowerCase())
          }
          filters={[
            {
              label: 'trạng thái',
              options: [
                { value: 'true', label: 'Đang sử dụng' },
                { value: 'false', label: 'Ngừng sử dụng' },
              ],
              getValue: (item) => String(item.is_active),
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Tab: Administrative Classes */}
      {!loading && activeTab === 'classes' && (
        <DataTable
          columns={classCols}
          data={adminClasses}
          searchPlaceholder="Tìm kiếm lớp hành chính..."
          searchFilter={(item, query) =>
            `${item.class_code} ${item.class_name} ${item.department_name || ''}`.toLowerCase().includes(query.toLowerCase())
          }
          filters={[
            {
              label: 'khoa',
              options: departments.map((d) => ({ value: String(d.id), label: d.department_name })),
              getValue: (item) => String(item.department_id),
            },
            {
              label: 'trạng thái',
              options: [
                { value: 'true', label: 'Đang hoạt động' },
                { value: 'false', label: 'Ngừng hoạt động' },
              ],
              getValue: (item) => String(item.is_active),
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Tab: Semesters */}
      {!loading && activeTab === 'semesters' && (
        <DataTable
          columns={semesterCols}
          data={semesters}
          searchPlaceholder="Tìm kiếm học kỳ..."
          searchFilter={(item, query) => `${item.semester_code} ${item.semester_name}`.toLowerCase().includes(query.toLowerCase())}
          filters={[
            {
              label: 'trạng thái',
              options: ['PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED'].map((v) => ({ value: v, label: v })),
              getValue: (item) => item.semester_status,
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Tab: Schedules */}
      {!loading && activeTab === 'schedules' && (
        <DataTable
          columns={scheduleCols}
          data={schedules}
          searchPlaceholder="Tìm kiếm lớp HP, môn, phòng, giảng viên, thứ..."
          searchFilter={(item, query) =>
            `${item.section_code || ''} ${item.subject_name || ''} ${item.lecturer_name || ''} ${item.department_name || ''} ${item.room_code || ''} ${item.building_code || ''} ${formatWeekday(item.weekday)}`
              .toLowerCase()
              .includes(query.toLowerCase())
          }
          filters={[
            {
              label: 'khoa',
              options: departments.map((d) => ({ value: String(d.id), label: d.department_name })),
              getValue: (item) => String(item.department_id ?? ''),
            },
            {
              label: 'học kỳ',
              options: semesters.map((s) => ({ value: String(s.id), label: s.semester_name })),
              getValue: (item) => String(item.semester_id ?? ''),
            },
            {
              label: 'thứ',
              options: [
                { value: '1', label: 'Thứ Hai' },
                { value: '2', label: 'Thứ Ba' },
                { value: '3', label: 'Thứ Tư' },
                { value: '4', label: 'Thứ Năm' },
                { value: '5', label: 'Thứ Sáu' },
                { value: '6', label: 'Thứ Bảy' },
                { value: '7', label: 'Chủ Nhật' },
              ],
              getValue: (item) => String(item.weekday),
            },
            {
              label: 'môn học',
              options: subjects.map((sub) => ({ value: String(sub.id), label: sub.subject_name })),
              getValue: (item) => String(item.subject_id ?? ''),
            },
            {
              label: 'giảng viên',
              options: lecturers.map((l) => ({ value: String(l.id), label: l.full_name })),
              getValue: (item) => String(item.lecturer_id ?? ''),
            },
            {
              label: 'trạng thái',
              options: ['ACTIVE', 'SUSPENDED', 'CANCELLED'].map((v) => ({ value: v, label: v })),
              getValue: (item) => item.schedule_status,
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Tab: Enrollments */}
      {!loading && activeTab === 'enrollments' && (
        <DataTable
          columns={enrollmentCols}
          data={enrollments}
          searchPlaceholder="Tìm theo MSSV, tên sinh viên, lớp học phần..."
          searchFilter={(item, query) =>
            `${item.student_code} ${item.student_name} ${item.section_code} ${item.subject_name}`.toLowerCase().includes(query.toLowerCase())
          }
          filters={[
            {
              label: 'trạng thái ghi danh',
              options: ['REGISTERED', 'WITHDRAWN', 'COMPLETED'].map((v) => ({ value: v, label: v })),
              getValue: (item) => item.enrollment_status,
            },
          ]}
          actions={createAction}
        />
      )}

      {/* Specialized & General Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <form
            onSubmit={saveRecord}
            className="bg-white dark:bg-slate-900 rounded-3xl max-w-2xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto shadow-2xl border border-slate-200 dark:border-slate-800"
          >
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                {editing
                  ? `Cập nhật ${tabNames[activeTab] || 'dữ liệu'}`
                  : `Thêm mới ${tabNames[activeTab] || 'dữ liệu'}`}
              </h2>
              <button
                type="button"
                onClick={() => {
                  setModalOpen(false);
                  setError(null);
                }}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 text-lg font-bold"
              >
                ✕
              </button>
            </div>

            {/* SECTION MODAL */}
            {activeTab === 'sections' && (
              <div className="space-y-4 text-xs font-semibold text-slate-700 dark:text-slate-300">
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1">Mã lớp học phần *</label>
                    <input
                      required
                      type="text"
                      disabled={Boolean(editing)}
                      placeholder="VD: IT001-K23-01"
                      value={String(form.section_code ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, section_code: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800 disabled:opacity-50"
                    />
                  </div>

                  <div>
                    <label className="block mb-1">Học kỳ *</label>
                    <select
                      required
                      value={String(form.semester_id ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, semester_id: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    >
                      <option value="">— Chọn học kỳ —</option>
                      {semesters.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.semester_name} ({s.semester_code})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Khoa đào tạo Selector */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="block">Khoa đào tạo / Viện quản lý</label>
                    {selectedSubject && selectedSubject.department_ids && selectedSubject.department_ids.length > 1 && (
                      <span className="text-[11px] text-blue-600 dark:text-blue-400 font-normal">
                        Môn dùng chung ({selectedSubject.department_ids.length} khoa phụ trách)
                      </span>
                    )}
                  </div>
                  <select
                    value={String(form.department_id ?? '')}
                    onChange={(e) => handleSectionDepartmentChange(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                  >
                    <option value="">— Tất cả / Chưa chọn khoa —</option>
                    {availableDepartmentsForSection.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.department_name} ({d.department_code})
                      </option>
                    ))}
                  </select>
                </div>

                {/* Môn học with Search */}
                <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700/80 space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="block text-slate-800 dark:text-slate-200">Môn học *</label>
                    <span className="text-[11px] text-slate-500 font-normal">
                      {form.department_id
                        ? `Lọc theo khoa đã chọn (${availableSubjectsForSection.length} môn)`
                        : 'Tìm kiếm hoặc chọn khoa để lọc môn'}
                    </span>
                  </div>

                  <div className="relative">
                    <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                    <input
                      type="text"
                      placeholder="Tìm kiếm môn học theo tên hoặc mã môn..."
                      value={subjectSearch}
                      onChange={(e) => setSubjectSearch(e.target.value)}
                      className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs dark:bg-slate-800"
                    />
                  </div>

                  <select
                    required
                    value={String(form.subject_id ?? '')}
                    onChange={(e) => handleSectionSubjectChange(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                  >
                    <option value="">— Chọn môn học —</option>
                    {availableSubjectsForSection.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.subject_name} ({s.subject_code} - {s.credits} TC)
                        {s.department_names && s.department_names.length > 0 ? ` [${s.department_names.join(', ')}]` : ''}
                      </option>
                    ))}
                  </select>

                  {!form.department_id && !subjectSearch.trim() && (
                    <p className="text-[11px] text-slate-500 italic">
                      * Nhập từ khóa phía trên hoặc chọn Khoa để thu hẹp danh sách môn học.
                    </p>
                  )}
                </div>

                {/* Giảng viên with Search */}
                <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700/80 space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="block text-slate-800 dark:text-slate-200">Giảng viên phụ trách *</label>
                    <span className="text-[11px] text-slate-500 font-normal">
                      {form.department_id
                        ? `Giảng viên thuộc khoa (${availableLecturersForSection.length} GV)`
                        : 'Tìm kiếm giảng viên hoặc chọn môn/khoa'}
                    </span>
                  </div>

                  <div className="relative">
                    <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                    <input
                      type="text"
                      placeholder="Tìm giảng viên theo tên hoặc mã GV..."
                      value={lecturerSearch}
                      onChange={(e) => setLecturerSearch(e.target.value)}
                      className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs dark:bg-slate-800"
                    />
                  </div>

                  <select
                    required
                    value={String(form.lecturer_id ?? '')}
                    onChange={(e) => handleSectionLecturerChange(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                  >
                    <option value="">— Chọn giảng viên phụ trách —</option>
                    {availableLecturersForSection.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.full_name} ({l.lecturer_code}) - {l.department_name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1">Sĩ số tối đa</label>
                    <input
                      type="number"
                      min={1}
                      placeholder="Không giới hạn"
                      value={String(form.capacity ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, capacity: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  </div>

                  <div>
                    <label className="block mb-1">Trạng thái lớp học phần</label>
                    <select
                      value={String(form.section_status ?? 'PLANNED')}
                      onChange={(e) => setForm((c) => ({ ...c, section_status: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    >
                      {['PLANNED', 'OPEN', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED'].map((v) => (
                        <option key={v} value={v}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>
            )}

            {/* SCHEDULE MODAL */}
            {activeTab === 'schedules' && (
              <div className="space-y-4 text-xs font-semibold text-slate-700 dark:text-slate-300">
                {/* Lớp học phần Selector */}
                <div>
                  <label className="block mb-1">Lớp học phần *</label>
                  {!editing ? (
                    <div className="space-y-2">
                      <div className="relative">
                        <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                        <input
                          type="text"
                          placeholder="Tìm lớp học phần theo mã hoặc môn học..."
                          value={sectionSearch}
                          onChange={(e) => setSectionSearch(e.target.value)}
                          className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs dark:bg-slate-800"
                        />
                      </div>
                      <select
                        required
                        value={String(form.class_section_id ?? '')}
                        onChange={(e) => setForm((c) => ({ ...c, class_section_id: e.target.value }))}
                        className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                      >
                        <option value="">— Chọn lớp học phần —</option>
                        {filteredSectionsForSchedule.map((sec) => (
                          <option key={sec.id} value={sec.id}>
                            {sec.section_code} - {sec.subject_name} ({sec.lecturer_name}) [{sec.semester_name}]
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : (
                    <div className="p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-200 font-mono">
                      {form.class_section_id ? sections.find((s) => s.id === Number(form.class_section_id))?.section_code : '—'}
                    </div>
                  )}
                </div>

                {/* Readonly info derived from Class Section */}
                {selectedScheduleSection && (
                  <div className="p-3 bg-blue-50/70 dark:bg-blue-950/30 rounded-2xl border border-blue-200 dark:border-blue-900/60 grid sm:grid-cols-2 gap-2 text-xs">
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Môn học:</span>
                      <p className="font-bold text-slate-900 dark:text-white">
                        {selectedScheduleSection.subject_name} ({selectedScheduleSection.subject_code})
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Giảng viên:</span>
                      <p className="font-bold text-slate-900 dark:text-white">
                        {selectedScheduleSection.lecturer_name || 'Chưa phân công'}
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Khoa phụ trách:</span>
                      <p className="font-bold text-slate-900 dark:text-white">
                        {selectedScheduleSection.department_name || '—'}
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Học kỳ:</span>
                      <p className="font-bold text-slate-900 dark:text-white">
                        {selectedScheduleSection.semester_name || '—'}
                      </p>
                    </div>
                  </div>
                )}

                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1">Phòng học *</label>
                    <select
                      required
                      value={String(form.classroom_id ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, classroom_id: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    >
                      <option value="">— Chọn phòng học —</option>
                      {classrooms.map((room) => (
                        <option key={room.id} value={room.id}>
                          {room.room_code} - Tòa {room.building_code} (Sức chứa: {room.capacity})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block mb-1">Thứ trong tuần *</label>
                    <select
                      required
                      value={String(form.weekday ?? '1')}
                      onChange={(e) => setForm((c) => ({ ...c, weekday: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    >
                      <option value="1">Thứ Hai</option>
                      <option value="2">Thứ Ba</option>
                      <option value="3">Thứ Tư</option>
                      <option value="4">Thứ Năm</option>
                      <option value="5">Thứ Sáu</option>
                      <option value="6">Thứ Bảy</option>
                      <option value="7">Chủ Nhật</option>
                    </select>
                  </div>
                </div>

                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1">Giờ bắt đầu *</label>
                    <input
                      required
                      type="time"
                      value={String(form.starts_at ?? '07:00')}
                      onChange={(e) => setForm((c) => ({ ...c, starts_at: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  </div>

                  <div>
                    <label className="block mb-1">Giờ kết thúc *</label>
                    <input
                      required
                      type="time"
                      value={String(form.ends_at ?? '09:30')}
                      onChange={(e) => setForm((c) => ({ ...c, ends_at: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  </div>
                </div>

                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1">Áp dụng từ ngày *</label>
                    <input
                      required
                      type="date"
                      value={String(form.effective_from ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, effective_from: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  </div>

                  <div>
                    <label className="block mb-1">Áp dụng đến ngày (tùy chọn)</label>
                    <input
                      type="date"
                      value={String(form.effective_until ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, effective_until: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  </div>
                </div>

                {editing && (
                  <div className="grid sm:grid-cols-2 gap-3 border-t border-slate-100 dark:border-slate-800 pt-3">
                    <div>
                      <label className="block mb-1">Trạng thái lịch học</label>
                      <select
                        value={String(form.schedule_status ?? 'ACTIVE')}
                        onChange={(e) => setForm((c) => ({ ...c, schedule_status: e.target.value }))}
                        className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                      >
                        <option value="ACTIVE">ACTIVE</option>
                        <option value="SUSPENDED">SUSPENDED</option>
                        <option value="CANCELLED">CANCELLED</option>
                      </select>
                    </div>

                    <div>
                      <label className="block mb-1">Lý do điều chỉnh lịch (Ghi log kiểm toán)</label>
                      <input
                        type="text"
                        placeholder="VD: Đổi phòng theo yêu cầu khoa"
                        value={String(form.change_reason ?? '')}
                        onChange={(e) => setForm((c) => ({ ...c, change_reason: e.target.value }))}
                        className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                      />
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* SUBJECT MODAL (Supports multi-department assignment) */}
            {activeTab === 'subjects' && (
              <div className="space-y-4 text-xs font-semibold text-slate-700 dark:text-slate-300">
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1">Mã môn học *</label>
                    <input
                      required
                      type="text"
                      disabled={Boolean(editing)}
                      placeholder="VD: INT1001"
                      value={String(form.subject_code ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, subject_code: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800 disabled:opacity-50"
                    />
                  </div>

                  <div>
                    <label className="block mb-1">Tên môn học *</label>
                    <input
                      required
                      type="text"
                      placeholder="VD: Lập trình Python nâng cao"
                      value={String(form.subject_name ?? '')}
                      onChange={(e) => setForm((c) => ({ ...c, subject_name: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  </div>
                </div>

                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block mb-1">Số tín chỉ *</label>
                    <input
                      required
                      type="number"
                      min={1}
                      value={String(form.credits ?? '3')}
                      onChange={(e) => setForm((c) => ({ ...c, credits: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                    />
                  </div>

                  {editing && (
                    <div>
                      <label className="block mb-1">Trạng thái môn học</label>
                      <select
                        value={String(form.is_active ?? 'true')}
                        onChange={(e) => setForm((c) => ({ ...c, is_active: e.target.value }))}
                        className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                      >
                        <option value="true">Đang hoạt động</option>
                        <option value="false">Ngừng hoạt động</option>
                      </select>
                    </div>
                  )}
                </div>

                <div>
                  <label className="block mb-1">Mô tả môn học</label>
                  <textarea
                    rows={2}
                    placeholder="Mô tả nội dung, đề cương môn học..."
                    value={String(form.description ?? '')}
                    onChange={(e) => setForm((c) => ({ ...c, description: e.target.value }))}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                  />
                </div>

                {/* Khoa đào tạo phụ trách (Multi-Select checkboxes) */}
                <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="block text-slate-800 dark:text-slate-200">
                      Khoa đào tạo / Viện phụ trách (Hỗ trợ môn dùng chung)
                    </label>
                    <span className="text-[11px] text-blue-600 dark:text-blue-400">
                      Đã chọn: {selectedSubjectDepartmentIds.length} khoa
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 font-normal">
                    Chọn các khoa phụ trách giảng dạy môn này. Chỉ giảng viên thuộc các khoa được chọn mới được phép phân công lớp học phần.
                  </p>
                  <div className="grid sm:grid-cols-2 gap-2 max-h-48 overflow-y-auto p-1">
                    {departments.map((dept) => {
                      const isChecked = selectedSubjectDepartmentIds.includes(dept.id);
                      return (
                        <label
                          key={dept.id}
                          className={`flex items-center gap-2 p-2 rounded-xl border cursor-pointer transition-colors text-xs ${
                            isChecked
                              ? 'bg-blue-50/80 dark:bg-blue-950/40 border-blue-400 text-blue-900 dark:text-blue-200 font-bold'
                              : 'border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 font-normal'
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onChange={(e) => {
                              if (e.target.checked) {
                                setSelectedSubjectDepartmentIds((prev) => [...prev, dept.id]);
                              } else {
                                setSelectedSubjectDepartmentIds((prev) => prev.filter((id) => id !== dept.id));
                              }
                            }}
                            className="rounded-sm text-blue-600"
                          />
                          <span>
                            {dept.department_name} ({dept.department_code})
                          </span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}

            {/* GENERIC TABS MODAL (Depts, Rooms, Classes, Semesters, Enrollments) */}
            {activeTab !== 'sections' && activeTab !== 'schedules' && activeTab !== 'subjects' && (
              <div className="grid sm:grid-cols-2 gap-3">
                {currentFields.map((field) => (
                  <label key={field.key} className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    {field.label} {field.required ? '*' : ''}
                    {field.type === 'select' ? (
                      <select
                        required={field.required}
                        value={String(form[field.key] ?? '')}
                        onChange={(event) => setForm((current) => ({ ...current, [field.key]: event.target.value }))}
                        className="mt-1 w-full rounded-xl border border-slate-200 dark:border-slate-700 p-2.5 dark:bg-slate-800"
                      >
                        {!field.required && <option value="">—</option>}
                        {(field.options || []).map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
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
            )}

            {error && (
              <p role="alert" className="text-xs text-red-600 bg-red-50 dark:bg-red-950/40 p-3 rounded-xl border border-red-200 dark:border-red-800">
                {error}
              </p>
            )}

            <div className="flex justify-end gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
              <button
                type="button"
                onClick={() => {
                  setModalOpen(false);
                  setError(null);
                }}
                className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-semibold text-xs hover:bg-slate-200 transition-colors"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={saving}
                className="px-4 py-2 rounded-xl bg-blue-600 text-white font-semibold text-xs hover:bg-blue-700 disabled:opacity-50 transition-colors shadow-xs"
              >
                {saving ? 'Đang lưu...' : 'Lưu dữ liệu'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Details Dialog */}
      {details && (
        <div
          className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Chi tiết dữ liệu"
        >
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 space-y-3 shadow-2xl border border-slate-200 dark:border-slate-800">
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-2">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Info className="w-5 h-5 text-blue-600" /> Chi tiết dữ liệu
              </h2>
              <button
                type="button"
                onClick={() => setDetails(null)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 text-lg font-bold"
              >
                ✕
              </button>
            </div>
            <div className="max-h-[65vh] overflow-y-auto space-y-2 text-sm divide-y divide-slate-100 dark:divide-slate-800/60">
              {Object.entries(details)
                .filter(([key]) => !['id', 'user_id', 'student_id', 'lecturer_id', 'subject_id', 'class_section_id', 'semester_id', 'classroom_id', 'department_id', 'administrative_class_id'].includes(key))
                .map(([key, value]) => (
                  <div key={key} className="pt-2 first:pt-0 flex flex-col sm:flex-row sm:justify-between gap-1 text-xs">
                    <span className="font-semibold text-slate-500 dark:text-slate-400">{formatDetailFieldLabel(key)}:</span>
                    <span className="text-slate-900 dark:text-slate-100 break-words">
                      {formatDetailFieldValue(key, value)}
                    </span>
                  </div>
                ))}
            </div>
            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setDetails(null)}
                className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-semibold text-xs hover:bg-slate-200 transition-colors"
              >
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default AcademicManagementPage;
