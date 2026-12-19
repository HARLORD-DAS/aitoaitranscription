import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  processed: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  eligible_to_proceed: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  eligible: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  approved: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  operational: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  healthy: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  valid: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  compliant: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  completed: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  acknowledged: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  passed: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  success: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  active: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',
  low: 'bg-[#16A36A]/10 text-[#16A36A] border-[#16A36A]/25',

  validated: 'bg-[#1769E0]/10 text-[#1769E0] border-[#1769E0]/25',
  ready: 'bg-[#1769E0]/10 text-[#1769E0] border-[#1769E0]/25',
  processing: 'bg-[#1769E0]/10 text-[#1769E0] border-[#1769E0]/25',
  running: 'bg-[#1769E0]/10 text-[#1769E0] border-[#1769E0]/25',
  sent: 'bg-[#1769E0]/10 text-[#1769E0] border-[#1769E0]/25',
  delivered: 'bg-[#1769E0]/10 text-[#1769E0] border-[#1769E0]/25',
  info: 'bg-[#1769E0]/10 text-[#1769E0] border-[#1769E0]/25',

  pending: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  draft: 'bg-[#62748A]/10 text-[#62748A] border-[#62748A]/25',
  requires_review: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  requires_manual_review: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  review_required: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  under_review: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  degraded: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  moderate: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  medium: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  elevated: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  flagged: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  warning: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',
  agents_offline: 'bg-[#E5A12B]/12 text-[#B87B14] border-[#E5A12B]/30',

  rejected: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  failed: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  failure: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  offline: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  unavailable: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  invalid: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  ineligible: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  non_compliant: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  frozen: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  closed: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  high: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  critical: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  timed_out: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',
  error: 'bg-[#DC4545]/10 text-[#DC4545] border-[#DC4545]/25',

  disabled: 'bg-[#62748A]/10 text-[#62748A] border-[#62748A]/25',
  unknown: 'bg-[#62748A]/10 text-[#62748A] border-[#62748A]/25',
};

export const StatusBadge: React.FC<{ status?: string | null }> = ({ status }) => {
  const key = (status || 'unknown').toLowerCase();
  const cls = STATUS_STYLES[key] || 'bg-[#62748A]/10 text-[#62748A] border-[#62748A]/25';
  const label = (status || 'unknown').replace(/_/g, ' ');
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium border capitalize ${cls}`}>
      {label}
    </span>
  );
};
