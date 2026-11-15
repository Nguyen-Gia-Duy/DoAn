import React from 'react';

export interface UniversityBrandProps {
  variant?: 'navbar' | 'sidebar' | 'hero' | 'footer';
  className?: string;
  showDescription?: boolean;
}

export const UniversityBrand: React.FC<UniversityBrandProps> = ({
  variant = 'navbar',
  className = '',
  showDescription = true,
}) => {
  const logoSrc = '/assets/nguyenduy-university-logo.png';

  if (variant === 'hero') {
    return (
      <div className={`flex flex-col sm:flex-row items-center gap-4 sm:gap-5 ${className}`}>
        <img
          src={logoSrc}
          alt="Logo NguyenDuy University"
          className="h-16 sm:h-20 w-auto object-contain shrink-0 filter drop-shadow-xs"
        />
        <div className="text-center sm:text-left">
          <h1 className="text-xl sm:text-2xl font-black tracking-tight text-slate-900 dark:text-white uppercase leading-tight">
            NGUYENDUY UNIVERSITY
          </h1>
          {showDescription && (
            <p className="mt-1.5 text-xs sm:text-sm text-slate-600 dark:text-slate-400 font-medium leading-relaxed max-w-md">
              Hệ thống quản lý và điểm danh thông minh bằng nhận diện khuôn mặt
            </p>
          )}
        </div>
      </div>
    );
  }

  if (variant === 'sidebar') {
    return (
      <div className={`flex items-center gap-2.5 py-1.5 px-1 ${className}`}>
        <img
          src={logoSrc}
          alt="Logo NguyenDuy University"
          className="h-9 w-auto object-contain shrink-0"
        />
        <div className="min-w-0 flex-1">
          <h2 className="text-xs font-black tracking-tight text-slate-900 dark:text-white uppercase leading-tight truncate">
            NGUYENDUY UNIVERSITY
          </h2>
          {showDescription && (
            <p className="text-[10px] text-slate-500 dark:text-slate-400 leading-tight truncate mt-0.5">
              Hệ thống quản lý và điểm danh thông minh bằng nhận diện khuôn mặt
            </p>
          )}
        </div>
      </div>
    );
  }

  if (variant === 'footer') {
    return (
      <div className={`flex items-center gap-2.5 ${className}`}>
        <img
          src={logoSrc}
          alt="Logo NguyenDuy University"
          className="h-6 w-auto object-contain shrink-0"
        />
        <div className="flex flex-col sm:flex-row sm:items-center sm:gap-2 text-xs">
          <span className="font-bold text-slate-800 dark:text-slate-200 uppercase tracking-tight">
            NGUYENDUY UNIVERSITY
          </span>
          {showDescription && (
            <>
              <span className="hidden sm:inline text-slate-400">•</span>
              <span className="text-slate-500 dark:text-slate-400 text-[11px] sm:text-xs">
                Hệ thống quản lý và điểm danh thông minh bằng nhận diện khuôn mặt
              </span>
            </>
          )}
        </div>
      </div>
    );
  }

  // Default: 'navbar'
  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <img
        src={logoSrc}
        alt="Logo NguyenDuy University"
        className="h-10 w-auto object-contain shrink-0"
      />
      <div className="min-w-0">
        <h1 className="text-sm sm:text-base font-black tracking-tight text-slate-900 dark:text-white uppercase leading-tight whitespace-nowrap">
          NGUYENDUY UNIVERSITY
        </h1>
        {showDescription && (
          <p className="text-[10px] sm:text-xs text-slate-500 dark:text-slate-400 leading-tight hidden xs:block sm:block truncate max-w-xs md:max-w-md lg:max-w-lg">
            Hệ thống quản lý và điểm danh thông minh bằng nhận diện khuôn mặt
          </p>
        )}
      </div>
    </div>
  );
};

export default UniversityBrand;
