import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import {
  LayoutDashboard,
  Users,
  GraduationCap,
  BookOpen,
  Calendar,
  Camera,
  CheckCircle2,
  FileText,
  Clock,
  History,
  Layers,
  Settings,
  HelpCircle,
  FileCheck2,
  UserRound,
} from 'lucide-react';

interface NavItem {
  name: string;
  path: string;
  icon: React.ReactNode;
}

interface SidebarProps {
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen, onCloseMobile }) => {
  const { activeRole } = useAuth();

  const getNavItems = (): NavItem[] => {
    switch (activeRole) {
      case 'ADMIN':
        return [
          { name: 'Dashboard Tổng quan', path: '/admin/dashboard', icon: <LayoutDashboard className="w-5 h-5" /> },
          { name: 'Quản lý Sinh viên', path: '/admin/students', icon: <GraduationCap className="w-5 h-5" /> },
          { name: 'Quản lý Giảng viên', path: '/admin/lecturers', icon: <Users className="w-5 h-5" /> },
          { name: 'Quản lý Đào tạo', path: '/admin/academic', icon: <BookOpen className="w-5 h-5" /> },
          { name: 'Phiên điểm danh', path: '/admin/sessions', icon: <CheckCircle2 className="w-5 h-5" /> },
          { name: 'Nhận diện AI & Log', path: '/admin/recognition-attempts', icon: <History className="w-5 h-5" /> },
          { name: 'Đề nghị điểm danh', path: '/admin/reviews', icon: <FileCheck2 className="w-5 h-5" /> },
          { name: 'Hồ sơ tài khoản', path: '/account', icon: <UserRound className="w-5 h-5" /> },
        ];
      case 'LECTURER':
        return [
          { name: 'Dashboard Giảng viên', path: '/lecturer/dashboard', icon: <LayoutDashboard className="w-5 h-5" /> },
          { name: 'Lớp học phần phụ trách', path: '/lecturer/sections', icon: <Layers className="w-5 h-5" /> },
          { name: 'Phiên điểm danh Trực tiếp', path: '/lecturer/live-attendance', icon: <Camera className="w-5 h-5" /> },
          { name: 'Lịch giảng dạy', path: '/lecturer/schedules', icon: <Calendar className="w-5 h-5" /> },
          { name: 'Đề nghị điểm danh', path: '/lecturer/reviews', icon: <FileCheck2 className="w-5 h-5" /> },
          { name: 'Hồ sơ tài khoản', path: '/account', icon: <UserRound className="w-5 h-5" /> },
        ];
      case 'STUDENT':
      default:
        return [
          { name: 'Dashboard Sinh viên', path: '/student/dashboard', icon: <LayoutDashboard className="w-5 h-5" /> },
          { name: 'Đăng ký Khuôn mặt AI', path: '/student/register-face', icon: <Camera className="w-5 h-5" /> },
          { name: 'Điểm danh Trực tiếp', path: '/student/check-in', icon: <CheckCircle2 className="w-5 h-5" /> },
          { name: 'Lịch sử & Chuyên cần', path: '/student/history', icon: <Clock className="w-5 h-5" /> },
          { name: 'Học phần & Lịch học', path: '/student/courses', icon: <BookOpen className="w-5 h-5" /> },
          { name: 'Đề nghị xem xét', path: '/student/reviews', icon: <FileCheck2 className="w-5 h-5" /> },
          { name: 'Hồ sơ tài khoản', path: '/account', icon: <UserRound className="w-5 h-5" /> },
        ];
    }
  };

  const navItems = getNavItems();

  const content = (
    <div className="flex flex-col h-full">
      <div className="px-3 mb-2 mt-1 text-[11px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500">
        {activeRole === 'ADMIN' ? 'HỆ THỐNG QUẢN TRỊ' : activeRole === 'LECTURER' ? 'GIẢNG VIÊN ĐÀO TẠO' : 'CỔNG SINH VIÊN'}
      </div>
      <nav className="space-y-1 flex-1">
        {navItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            onClick={() => {
              if (onCloseMobile) onCloseMobile();
            }}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-blue-600 text-white shadow-sm shadow-blue-500/30'
                  : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-slate-900 dark:hover:text-white'
              }`
            }
          >
            {item.icon}
            <span>{item.name}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );

  return (
    <>
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex w-64 shrink-0 bg-slate-50 dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex-col p-4 h-full overflow-y-auto">
        {content}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative w-64 max-w-[80vw] bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex flex-col p-4 h-full overflow-y-auto shadow-2xl z-10">
            {content}
          </aside>
        </div>
      )}
    </>
  );
};

export default Sidebar;
