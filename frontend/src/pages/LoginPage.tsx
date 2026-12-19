import React, { useState } from 'react';
import { Lock, ShieldCheck } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

export const LoginPage: React.FC = () => {
  const { signIn, signUp } = useAuth();
  const [mode, setMode] = useState<'signin' | 'signup'>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      if (mode === 'signin') {
        await signIn(email.trim(), password);
      } else {
        const res = await signUp(email.trim(), password, fullName.trim());
        if (res.needsConfirmation) {
          setNotice('Account created. Please check your email to confirm before signing in.');
          setMode('signin');
        }
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F8FC] flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white border border-[#DCE5EF] rounded-xl shadow-sm overflow-hidden">
        <div className="bg-[#102A43] px-6 py-5 text-white">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-md bg-[#1769E0] flex items-center justify-center font-bold text-sm">
              AI
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight">AIPG Platform</h1>
              <p className="text-xs text-[#BCCCDC]">AI-to-AI Protocol for Intelligent Banking Transactions</p>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="flex items-center gap-2 text-xs text-[#62748A] bg-[#F5F8FC] border border-[#DCE5EF] rounded-lg px-3 py-2">
            <ShieldCheck className="w-4 h-4 text-[#1769E0] shrink-0" />
            <span>Authenticated via Supabase Auth with role-based access control.</span>
          </div>

          {error && (
            <div className="text-xs text-[#DC4545] bg-[#DC4545]/10 border border-[#DC4545]/25 rounded-lg px-3 py-2">
              {error}
            </div>
          )}
          {notice && (
            <div className="text-xs text-[#16A36A] bg-[#16A36A]/10 border border-[#16A36A]/25 rounded-lg px-3 py-2">
              {notice}
            </div>
          )}

          {mode === 'signup' && (
            <div>
              <label className="block text-xs font-medium text-[#172B4D] mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Karthik Rao"
                className="w-full px-3 py-2 text-sm border border-[#DCE5EF] rounded-lg focus:outline-none focus:border-[#1769E0]"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-[#172B4D] mb-1">Corporate Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="operator@institution.com"
              className="w-full px-3 py-2 text-sm border border-[#DCE5EF] rounded-lg focus:outline-none focus:border-[#1769E0]"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#172B4D] mb-1">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-3 py-2 text-sm border border-[#DCE5EF] rounded-lg focus:outline-none focus:border-[#1769E0]"
            />
          </div>

          <button
            type="submit"
            disabled={busy}
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-[#1769E0] hover:bg-[#1255BA] text-white text-sm font-medium disabled:opacity-60 cursor-pointer"
          >
            <Lock className="w-4 h-4" />
            {busy ? 'Authenticating...' : mode === 'signin' ? 'Sign In to AIPG' : 'Create AIPG Account'}
          </button>

          <div className="text-center pt-1">
            <button
              type="button"
              onClick={() => {
                setMode(mode === 'signin' ? 'signup' : 'signin');
                setError(null);
              }}
              className="text-xs text-[#1769E0] hover:underline cursor-pointer"
            >
              {mode === 'signin' ? 'Need an operator account? Register' : 'Already have an account? Sign in'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
