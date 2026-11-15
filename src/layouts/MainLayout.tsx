import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import Navbar from '../components/Navbar';
import Sidebar from '../components/Sidebar';
import UniversityBrand from '../components/UniversityBrand';

export const MainLayout: React.FC = () => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="h-screen flex flex-col bg-slate-50 dark:bg-slate-950 font-sans text-slate-900 dark:text-slate-100 antialiased selection:bg-blue-600 selection:text-white overflow-hidden">
      <Navbar onToggleMobileMenu={() => setMobileMenuOpen((prev) => !prev)} />
      <div className="flex-1 flex overflow-hidden relative">
        <Sidebar mobileOpen={mobileMenuOpen} onCloseMobile={() => setMobileMenuOpen(false)} />
        <main className="flex-1 h-full overflow-y-auto min-w-0 flex flex-col justify-between">
          <div className="flex-1">
            <Outlet />
          </div>
          <footer className="shrink-0 py-3 px-6 border-t border-slate-200/80 dark:border-slate-800/80 bg-white/50 dark:bg-slate-900/50 backdrop-blur-xs flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
            <UniversityBrand variant="footer" />
            <div className="text-[11px] text-slate-400">
              © {new Date().getFullYear()} NGUYENDUY UNIVERSITY. All rights reserved.
            </div>
          </footer>
        </main>
      </div>
    </div>
  );
};

export default MainLayout;
