import React, { useState } from 'react';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { AppLayout } from './layouts/AppLayout';
import { AgentRegistryPage } from './pages/AgentRegistryPage';
import { AgentWorkspacesPage } from './pages/AgentWorkspacesPage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { CommunicationMonitorPage } from './pages/CommunicationMonitorPage';
import { DecisionEnginePage } from './pages/DecisionEnginePage';
import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { ProtocolStudioPage } from './pages/ProtocolStudioPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';
import { TransactionsPage } from './pages/TransactionsPage';
import type { NavTabId } from './types/aipg';

const AuthenticatedShell: React.FC = () => {
  const { session, loading } = useAuth();
  const [activeTab, setActiveTab] = useState<NavTabId>('overview');

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F5F8FC] flex items-center justify-center text-sm text-[#62748A]">
        Verifying AIPG authentication session...
      </div>
    );
  }

  if (!session) {
    return <LoginPage />;
  }

  const renderPage = () => {
    switch (activeTab) {
      case 'overview':
        return <OverviewPage onNavigate={setActiveTab} />;
      case 'transactions':
        return <TransactionsPage />;
      case 'protocol-studio':
        return <ProtocolStudioPage />;
      case 'agent-registry':
        return <AgentRegistryPage />;
      case 'agent-workspaces':
        return <AgentWorkspacesPage />;
      case 'communication-monitor':
        return <CommunicationMonitorPage />;
      case 'decision-engine':
        return <DecisionEnginePage />;
      case 'reports':
        return <ReportsPage />;
      case 'audit-logs':
        return <AuditLogsPage />;
      case 'settings':
        return <SettingsPage />;
    }
  };

  return (
    <AppLayout activeTab={activeTab} onSelectTab={setActiveTab}>
      {renderPage()}
    </AppLayout>
  );
};

export default function App() {
  return (
    <AuthProvider>
      <AuthenticatedShell />
    </AuthProvider>
  );
}
