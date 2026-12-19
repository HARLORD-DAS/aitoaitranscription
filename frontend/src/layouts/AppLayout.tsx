import React, { useState } from 'react';
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bot,
  FileCode2,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Scale,
  Settings,
  ShieldCheck,
  Menu,
  X,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import type { NavTabId } from '../types/aipg';

interface NavItem {
  id: NavTabId;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'transactions', label: 'Transactions', icon: ArrowLeftRight },
  { id: 'protocol-studio', label: 'Protocol Studio', icon: FileCode2 },
  { id: 'agent-registry', label: 'AI Agent Registry', icon: Bot },
  { id: 'agent-workspaces', label: 'Agent Workspaces', icon: GitBranch },
  { id: 'communication-monitor', label: 'Communication Monitor', icon: Activity },
  { id: 'decision-engine', label: 'Decision Engine', icon: Scale },
  { id: 'reports', label: 'Reports & Analytics', icon: BarChart3 },
  { id: 'audit-logs', label: 'Audit Logs', icon: ShieldCheck },
  { id: 'settings', label: 'Settings', icon: Settings },
];

interface AppLayoutProps {
  activeTab: NavTabId;
  onSelectTab: (tab: NavTabId) => void;
  children: React.ReactNode;
}

export const AppLayout: React.FC<AppLayoutProps> = ({ activeTab, onSelectTab, children }) => {
  const { profile, signOut } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const currentItem = NAV_ITEMS.find((n) => n.id === activeTab) || NAV_ITEMS[0];

  const handleSelect = (id: NavTabId) => {
    onSelectTab(id);
    setMobileOpen(false);
  };

  return (
    <div className="min-h-screen flex bg-[#F5F8FC] text-[#172B4D]">
      {/* Desktop Navy Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-[#102A43] text-white flex flex-col border-r border-[#1C3D5E] transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="px-5 py-4 border-b border-[#1C3D5E] flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-md bg-[#1769E0] flex items-center justify-center text-xs font-bold tracking-wider">
                AI
              </div>
              <span className="text-base font-semibold tracking-tight text-white">AIPG</span>
            </div>
            <p className="text-[11px] text-[#9FB3C8] mt-1">AI-to-AI Banking Protocol</p>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1 text-[#9FB3C8] hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = item.id === activeTab;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleSelect(item.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors cursor-pointer ${
                  active
                    ? 'bg-[#1769E0] text-white'
                    : 'text-[#BCCCDC] hover:bg-[#1A3958] hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[#1C3D5E] bg-[#0B2034]">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <p className="text-xs font-medium text-white truncate">{profile?.full_name || profile?.email}</p>
              <p className="text-[11px] text-[#9FB3C8] capitalize truncate">Role: {profile?.role || 'operator'}</p>
            </div>
            <button
              type="button"
              onClick={signOut}
              title="Sign out"
              className="p-1.5 rounded-md text-[#9FB3C8] hover:text-white hover:bg-[#1A3958] cursor-pointer"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-white border-b border-[#DCE5EF] px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-md border border-[#DCE5EF] text-[#172B4D]"
            >
              <Menu className="w-4 h-4" />
            </button>
            <span className="text-sm font-semibold text-[#172B4D]">{currentItem.label}</span>
            <span className="hidden sm:inline-block text-xs px-2 py-0.5 rounded bg-[#EAF3FF] text-[#1769E0] font-medium">
              Simulated Ledger Environment
            </span>
          </div>
          <div className="text-xs text-[#62748A] hidden sm:block">
            {profile?.email}
          </div>
        </header>

        <main className="flex-1 p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
