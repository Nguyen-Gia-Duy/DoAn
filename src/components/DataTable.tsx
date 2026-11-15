import React, { useState } from 'react';
import { Search, ChevronLeft, ChevronRight, Filter } from 'lucide-react';

export interface Column<T> {
  header: string;
  accessorKey?: keyof T;
  cell?: (item: T) => React.ReactNode;
  className?: string;
  headerClassName?: string;
}

export interface DataTableFilter<T> {
  label: string;
  options: { label: string; value: string }[];
  getValue: (item: T) => string;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  data: T[];
  searchPlaceholder?: string;
  searchFilter?: (item: T, search: string) => boolean;
  pageSize?: number;
  actions?: React.ReactNode;
  filters?: DataTableFilter<T>[];
}

export function DataTable<T extends { id?: number | string }>({
  columns,
  data,
  searchPlaceholder = 'Tìm kiếm dữ liệu...',
  searchFilter,
  pageSize = 8,
  actions,
  filters = [],
}: DataTableProps<T>) {
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [filterValues, setFilterValues] = useState<Record<number, string>>({});

  const filteredData = React.useMemo(() => {
    return data.filter((item) => {
      const matchesSearch = !searchTerm.trim() || !searchFilter || searchFilter(item, searchTerm.trim());
      const matchesFilters = filters.every((filter, index) => {
        const selectedValue = filterValues[index];
        if (!selectedValue) return true;
        const itemVal = filter.getValue(item);
        return itemVal === selectedValue || itemVal.split(',').includes(selectedValue);
      });
      return matchesSearch && matchesFilters;
    });
  }, [data, searchTerm, searchFilter, filters, filterValues]);

  const totalPages = Math.ceil(filteredData.length / pageSize) || 1;
  const startIndex = (currentPage - 1) * pageSize;
  const paginatedData = filteredData.slice(startIndex, startIndex + pageSize);

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
      {/* Table Toolbar */}
      <div className="p-4 sm:p-5 flex flex-col xl:flex-row items-stretch xl:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800">
        <div className="flex flex-1 flex-wrap items-center gap-2.5 min-w-0">
          <div className="relative w-full sm:w-72 lg:w-80 shrink-0">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              placeholder={searchPlaceholder}
              className="w-full pl-10 pr-4 py-2 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:outline-hidden focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 text-slate-900 dark:text-white placeholder-slate-400 transition-colors"
            />
          </div>
          {filters.map((filter, index) => (
            <select
              key={`${filter.label}-${index}`}
              aria-label={filter.label}
              value={filterValues[index] || ''}
              onChange={(event) => {
                setFilterValues((current) => ({ ...current, [index]: event.target.value }));
                setCurrentPage(1);
              }}
              className="w-full sm:w-auto px-3 py-2 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-700 dark:text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
            >
              <option value="">Tất cả {filter.label.toLowerCase()}</option>
              {filter.options.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          ))}
        </div>

        {actions && (
          <div className="flex items-center gap-3 shrink-0 self-end xl:self-center justify-end">
            {actions}
          </div>
        )}
      </div>

      {/* Table Content */}
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-slate-50/75 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 text-xs font-semibold uppercase tracking-wider">
              {columns.map((col, idx) => (
                <th key={idx} className={`py-3.5 px-4 sm:px-6 ${col.headerClassName ?? col.className ?? ''}`}>
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80 text-sm">
            {paginatedData.length > 0 ? (
              paginatedData.map((item, rowIdx) => (
                <tr
                  key={item.id ?? rowIdx}
                  className="group hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition-colors"
                >
                  {columns.map((col, colIdx) => (
                    <td key={colIdx} className={`py-4 px-4 sm:px-6 text-slate-700 dark:text-slate-300 ${col.className || ''}`}>
                      {col.cell
                        ? col.cell(item)
                        : col.accessorKey
                        ? String(item[col.accessorKey] ?? '—')
                        : '—'}
                    </td>
                  ))}
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={columns.length} className="py-12 text-center text-slate-400 dark:text-slate-500">
                  <div className="flex flex-col items-center justify-center">
                    <Filter className="w-8 h-8 text-slate-300 dark:text-slate-600 mb-2" />
                    <p className="text-sm font-medium">Không tìm thấy bản ghi dữ liệu phù hợp</p>
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      <div className="p-4 border-t border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500 dark:text-slate-400">
        <div>
          Hiển thị{' '}
          <span className="font-semibold text-slate-700 dark:text-slate-200">
            {filteredData.length > 0 ? startIndex + 1 : 0}
          </span>{' '}
          đến{' '}
          <span className="font-semibold text-slate-700 dark:text-slate-200">
            {Math.min(startIndex + pageSize, filteredData.length)}
          </span>{' '}
          trong tổng số{' '}
          <span className="font-semibold text-slate-700 dark:text-slate-200">
            {filteredData.length}
          </span>{' '}
          kết quả
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setCurrentPage((p) => Math.max(p - 1, 1))}
            disabled={currentPage <= 1}
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span className="font-medium text-slate-700 dark:text-slate-200">
            {currentPage} / {totalPages}
          </span>
          <button
            onClick={() => setCurrentPage((p) => Math.min(p + 1, totalPages))}
            disabled={currentPage >= totalPages}
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export default DataTable;
