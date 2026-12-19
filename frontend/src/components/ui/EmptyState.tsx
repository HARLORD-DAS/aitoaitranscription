import React from 'react';

interface EmptyStateProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center text-center py-12 px-6 bg-white border border-[#DCE5EF] rounded-xl">
    <div className="w-11 h-11 rounded-lg bg-[#EAF3FF] text-[#1769E0] flex items-center justify-center mb-3">
      {icon}
    </div>
    <h4 className="text-sm font-semibold text-[#172B4D]">{title}</h4>
    <p className="text-xs text-[#62748A] max-w-md mt-1">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const PageHeader: React.FC<{
  title: string;
  description: string;
  actions?: React.ReactNode;
}> = ({ title, description, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-6">
    <div>
      <h1 className="text-xl font-semibold text-[#172B4D] tracking-tight">{title}</h1>
      <p className="text-sm text-[#62748A] mt-0.5">{description}</p>
    </div>
    {actions && <div className="flex items-center gap-2.5 flex-wrap">{actions}</div>}
  </div>
);
