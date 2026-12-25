import React, { useEffect, useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Home,
  Bird,
  Egg,
  Scale,
  Wheat,
  HeartPulse,
  Baby,
  ShoppingCart,
  Wallet,
  Bell,
  FileBarChart2,
  Settings,
  LogOut,
  Menu,
  X,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react';
import { useAuth } from '../lib/auth';
import { api } from '../lib/api';
import type { AlertItem } from '../types';
import { AssistantChat } from './AssistantChat';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  roles?: ('admin' | 'manager' | 'worker')[];
}

const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Dashboard', icon: <LayoutDashboard className="w-[18px] h-[18px]" /> },
  { to: '/sheds', label: 'Sheds', icon: <Home className="w-[18px] h-[18px]" /> },
  { to: '/livestock', label: 'Birds & Flocks', icon: <Bird className="w-[18px] h-[18px]" /> },
  { to: '/eggs', label: 'Eggs & Inventory', icon: <Egg className="w-[18px] h-[18px]" /> },
  { to: '/weights', label: 'Weight Tracking', icon: <Scale className="w-[18px] h-[18px]" /> },
  { to: '/feed', label: 'Feed Management', icon: <Wheat className="w-[18px] h-[18px]" /> },
  { to: '/health', label: 'Health & Mortality', icon: <HeartPulse className="w-[18px] h-[18px]" /> },
  { to: '/hatchery', label: 'Hatchery', icon: <Baby className="w-[18px] h-[18px]" /> },
  { to: '/sales', label: 'Sales & Customers', icon: <ShoppingCart className="w-[18px] h-[18px]" /> },
  { to: '/finance', label: 'Finance', icon: <Wallet className="w-[18px] h-[18px]" />, roles: ['admin', 'manager'] },
  { to: '/alerts', label: 'Alerts', icon: <Bell className="w-[18px] h-[18px]" /> },
  { to: '/reports', label: 'Reports', icon: <FileBarChart2 className="w-[18px] h-[18px]" />, roles: ['admin', 'manager'] },
  { to: '/admin', label: 'Administration', icon: <Settings className="w-[18px] h-[18px]" />, roles: ['admin'] },
];

const SIDEBAR_KEY = 'mouritech_sidebar_collapsed';

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, authStatus, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(SIDEBAR_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const [openAlertCount, setOpenAlertCount] = useState(0);

  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_KEY, String(collapsed));
    } catch {
      // ignore storage errors
    }
  }, [collapsed]);

  useEffect(() => {
    let active = true;
    api
      .get<AlertItem[]>('/alerts?include_acknowledged=false')
      .then((items) => {
        if (active) setOpenAlertCount(items.length);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const visibleNav = NAV_ITEMS.filter(
    (item) => !item.roles || (user && item.roles.includes(user.role))
  );

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const renderSidebar = (isMobileDrawer = false) => {
    const isMini = !isMobileDrawer && collapsed;
    return (
      <div className="flex flex-col h-full bg-brand-900 text-white">
        {/* Brand header */}
        <div
          className={`flex items-center border-b border-white/10 transition-all ${
            isMini ? 'justify-center px-2 py-4' : 'justify-between px-4 py-4'
          }`}
        >
          {isMini ? (
            <button
              onClick={() => setCollapsed(false)}
              title="Expand sidebar (MOURI Tech)"
              aria-label="Expand sidebar"
              className="w-10 h-10 rounded-xl bg-white p-1 shadow-sm hover:scale-105 transition flex items-center justify-center"
            >
              <img
                src="/mouritech-icon.png"
                alt="MOURI Tech"
                className="w-full h-full object-contain"
              />
            </button>
          ) : (
            <div className="flex-1 min-w-0">
              <div className="bg-white rounded-lg px-2.5 py-1.5 shadow-sm inline-flex items-center max-w-full">
                <img
                  src="/mouritech-logo.png"
                  alt="MOURI Tech"
                  className="h-7 w-auto object-contain"
                />
              </div>
              <div className="text-[11px] text-emerald-200/80 mt-1.5 truncate px-0.5">
                {authStatus?.farm_name || 'Farm Management'}
              </div>
            </div>
          )}

          {isMobileDrawer ? (
            <button
              onClick={() => setSidebarOpen(false)}
              className="ml-2 p-1 text-emerald-100 hover:text-white"
              aria-label="Close navigation"
            >
              <X className="w-5 h-5" />
            </button>
          ) : (
            !isMini && (
              <button
                onClick={() => setCollapsed(true)}
                className="ml-2 p-1.5 rounded-lg text-emerald-200 hover:bg-white/10 hover:text-white shrink-0"
                title="Collapse sidebar"
                aria-label="Collapse sidebar"
              >
                <PanelLeftClose className="w-4 h-4" />
              </button>
            )
          )}
        </div>

        {/* Navigation links */}
        <nav className={`flex-1 overflow-y-auto py-3 space-y-1 ${isMini ? 'px-2' : 'px-3'}`}>
          {visibleNav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              title={isMini ? item.label : undefined}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `relative flex items-center rounded-lg text-sm font-medium transition ${
                  isMini ? 'flex-col justify-center gap-1 px-1 py-2' : 'justify-between gap-2.5 px-3 py-2'
                } ${
                  isActive
                    ? 'bg-emerald-600 text-white shadow-sm'
                    : 'text-emerald-100/85 hover:bg-white/10 hover:text-white'
                }`
              }
            >
              <span className={`flex min-w-0 ${isMini ? 'flex-col items-center gap-0.5' : 'items-center gap-2.5'}`}>
                <span className="shrink-0">{item.icon}</span>
                {!isMini && <span className="truncate">{item.label}</span>}
                {isMini && (
                  <span className="max-w-[68px] text-[9px] leading-tight text-center text-emerald-100 whitespace-normal">
                    {item.label}
                  </span>
                )}
              </span>
              {item.to === '/alerts' && openAlertCount > 0 && (
                isMini ? (
                  <span className="absolute top-1 right-1 min-w-[16px] h-4 px-1 rounded-full bg-amber-400 text-[10px] font-bold text-slate-900 flex items-center justify-center">
                    {openAlertCount}
                  </span>
                ) : (
                  <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-amber-400 text-slate-900">
                    {openAlertCount}
                  </span>
                )
              )}
            </NavLink>
          ))}
        </nav>

        {/* Expand button when collapsed */}
        {isMini && (
          <div className="px-2 pb-2 flex justify-center">
            <button
              onClick={() => setCollapsed(false)}
              className="p-2 rounded-lg text-emerald-200 hover:bg-white/10 hover:text-white transition"
              title="Expand sidebar"
              aria-label="Expand sidebar"
            >
              <PanelLeftOpen className="w-[18px] h-[18px]" />
            </button>
          </div>
        )}

        {/* User footer */}
        <div className={`border-t border-white/10 ${isMini ? 'p-2 flex flex-col items-center gap-2' : 'p-4'}`}>
          {isMini ? (
            <>
              <div
                className="w-9 h-9 rounded-full bg-emerald-700 text-white flex items-center justify-center text-xs font-bold uppercase"
                title={`${user?.full_name || 'User'} (${user?.role || ''})`}
              >
                {(user?.full_name || 'U').slice(0, 1)}
              </div>
              <button
                onClick={handleLogout}
                className="p-2 rounded-lg text-emerald-200 hover:bg-white/10 hover:text-white"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </>
          ) : (
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-sm font-medium truncate">{user?.full_name}</div>
                <div className="text-[11px] uppercase tracking-wider text-emerald-300 font-semibold">
                  {user?.role}
                </div>
              </div>
              <button
                onClick={handleLogout}
                className="p-2 rounded-lg text-emerald-200 hover:bg-white/10 hover:text-white"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop collapsible sidebar */}
      <aside
        className={`hidden lg:block shrink-0 sticky top-0 h-screen transition-[width] duration-200 ease-in-out ${
          collapsed ? 'w-[72px]' : 'w-64'
        }`}
      >
        {renderSidebar(false)}
      </aside>

      {/* Mobile drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="w-64 h-full shadow-2xl">{renderSidebar(true)}</div>
          <div className="flex-1 bg-slate-900/50" onClick={() => setSidebarOpen(false)} />
        </div>
      )}

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="lg:hidden sticky top-0 z-30 flex items-center justify-between bg-white border-b border-slate-200 px-4 py-2.5">
          <button
            onClick={() => setSidebarOpen(true)}
            className="p-1.5 rounded-lg text-slate-700 hover:bg-slate-100"
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5" />
          </button>
          <img
            src="/mouritech-logo.png"
            alt="MOURI Tech"
            className="h-7 object-contain"
          />
          <NavLink to="/alerts" className="relative p-1.5 text-slate-600">
            <Bell className="w-5 h-5" />
            {openAlertCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-amber-500 text-[10px] font-bold text-white flex items-center justify-center">
                {openAlertCount}
              </span>
            )}
          </NavLink>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
      <AssistantChat />
    </div>
  );
};
