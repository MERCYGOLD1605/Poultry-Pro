import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldCheck, ArrowRight } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { AlertBanner, Button, Field, inputCls } from '../components/ui';

export const LoginPage: React.FC = () => {
  const { authStatus, login, setup } = useAuth();
  const navigate = useNavigate();
  const isFirstRun = authStatus && !authStatus.initialized;
  const demoLogins = [
    {
      role: 'Admin',
      username: import.meta.env.VITE_DEMO_ADMIN_USERNAME || '',
      password: import.meta.env.VITE_DEMO_ADMIN_PASSWORD || '',
    },
    {
      role: 'Manager',
      username: import.meta.env.VITE_DEMO_MANAGER_USERNAME || '',
      password: import.meta.env.VITE_DEMO_MANAGER_PASSWORD || '',
    },
    {
      role: 'User',
      username: import.meta.env.VITE_DEMO_USER_USERNAME || '',
      password: import.meta.env.VITE_DEMO_USER_PASSWORD || '',
    },
  ];

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [farmName, setFarmName] = useState('');
  const [location, setLocation] = useState('');
  const [currency, setCurrency] = useState('USD');
  const [adminFullName, setAdminFullName] = useState('');
  const [adminEmail, setAdminEmail] = useState('');
  const [adminUsername, setAdminUsername] = useState('');
  const [adminPassword, setAdminPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const submitLogin = async (loginUsername: string, loginPassword: string) => {
    setError('');
    setSubmitting(true);
    try {
      await login(loginUsername, loginPassword);
      navigate('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    await submitLogin(username, password);
  };

  const handleSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await setup({
        farm_name: farmName,
        location,
        currency,
        admin_full_name: adminFullName,
        admin_email: adminEmail,
        admin_username: adminUsername,
        admin_password: adminPassword,
      });
      navigate('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Setup failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-900 via-brand-900 to-emerald-900 p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-2xl overflow-hidden">
        <div className="px-7 pt-7 pb-5 border-b border-slate-100 text-center">
          <img
            src="/mouritech-logo.png"
            alt="MOURI Tech — Global Enterprise Solutions"
            className="h-12 mx-auto object-contain"
          />
          <p className="text-xs font-medium text-slate-500 mt-2">
            {isFirstRun ? 'First-Run Farm Onboarding' : 'Poultry Farm Management Platform'}
          </p>
        </div>

        <div className="p-7">
          {error && <AlertBanner type="error" message={error} onClose={() => setError('')} />}

          {isFirstRun ? (
            <form onSubmit={handleSetup} className="space-y-3.5">
              <div className="flex items-start gap-2 rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">
                <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
                <span>
                  No accounts exist yet. Create your farm profile and administrator account to start
                  with a clean, zero-data ledger.
                </span>
              </div>
              <Field label="Farm Name" required>
                <input
                  className={inputCls}
                  value={farmName}
                  onChange={(e) => setFarmName(e.target.value)}
                  placeholder="Greenfield Poultry Farm"
                  required
                />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Location">
                  <input
                    className={inputCls}
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="City / Region"
                  />
                </Field>
                <Field label="Currency" required>
                  <select className={inputCls} value={currency} onChange={(e) => setCurrency(e.target.value)}>
                    <option value="USD">USD</option>
                    <option value="EUR">EUR</option>
                    <option value="GBP">GBP</option>
                    <option value="INR">INR</option>
                    <option value="CAD">CAD</option>
                    <option value="AUD">AUD</option>
                    <option value="KES">KES</option>
                    <option value="NGN">NGN</option>
                  </select>
                </Field>
              </div>
              <Field label="Admin Full Name" required>
                <input
                  className={inputCls}
                  value={adminFullName}
                  onChange={(e) => setAdminFullName(e.target.value)}
                  placeholder="Jane Doe"
                  required
                />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Admin Username" required>
                  <input
                    className={inputCls}
                    value={adminUsername}
                    onChange={(e) => setAdminUsername(e.target.value)}
                    placeholder="admin"
                    required
                    minLength={3}
                  />
                </Field>
                <Field label="Admin Email" required>
                  <input
                    type="email"
                    className={inputCls}
                    value={adminEmail}
                    onChange={(e) => setAdminEmail(e.target.value)}
                    placeholder="owner@mouritech.com"
                    required
                  />
                </Field>
              </div>
              <Field label="Password (min 8 chars)" required>
                <input
                  type="password"
                  className={inputCls}
                  value={adminPassword}
                  onChange={(e) => setAdminPassword(e.target.value)}
                  required
                  minLength={8}
                />
              </Field>
              <Button type="submit" loading={submitting} className="w-full mt-2">
                Initialize Farm & Sign In <ArrowRight className="w-4 h-4" />
              </Button>
            </form>
          ) : (
            <div className="space-y-4">
              <form onSubmit={handleLogin} className="space-y-4">
                <p className="text-sm text-slate-600 text-center">
                  Sign in to access your MOURI Tech farm dashboard.
                </p>
                <Field label="Email or Username" required>
                  <input
                    className={inputCls}
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="Enter your email or username"
                    autoComplete="username"
                    required
                  />
                </Field>
                <Field label="Password" required>
                  <input
                    type="password"
                    className={inputCls}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    autoComplete="current-password"
                    required
                  />
                </Field>
                <Button type="submit" loading={submitting} className="w-full">
                  Sign In <ArrowRight className="w-4 h-4" />
                </Button>
              </form>
              <section
                aria-labelledby="demo-login-heading"
                className="space-y-2 rounded-lg border border-sky-200 bg-sky-50 p-3"
              >
                <h2 id="demo-login-heading" className="text-xs font-semibold text-sky-900">
                  Demo login autofill
                </h2>
                <div className="grid grid-cols-3 gap-2">
                  {demoLogins.map((demo) => (
                    <Button
                      key={demo.role}
                      type="button"
                      size="sm"
                      variant="secondary"
                      disabled={!demo.username || !demo.password || submitting}
                      loading={submitting}
                      aria-label={`Autofill ${demo.role.toLowerCase()} demo login`}
                      onClick={() => {
                        setUsername(demo.username);
                        setPassword(demo.password);
                        void submitLogin(demo.username, demo.password);
                      }}
                    >
                      {demo.role}
                    </Button>
                  ))}
                </div>
                <p className="text-xs text-sky-800">
                  Click a configured role to fill the form and sign in. Demo logins are for
                  demonstration purposes only; configure credentials for existing accounts in
                  frontend/.env. These values are visible to login-page visitors.
                </p>
              </section>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
