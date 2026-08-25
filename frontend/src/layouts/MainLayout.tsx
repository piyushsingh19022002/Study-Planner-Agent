import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { ErrorBoundary } from '../components/common/ErrorBoundary';

export const MainLayout: React.FC = () => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="app-container">
      {/* Sidebar Navigation */}
      <Sidebar
        isOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />

      {/* Main Content Area */}
      <div className="main-content">
        <Header onOpenMobileMenu={() => setMobileMenuOpen(true)} />

        <main className="page-wrapper animate-fade-in">
          <ErrorBoundary>
            <Outlet />
          </ErrorBoundary>
        </main>
      </div>

      <style>{`
        @media (max-width: 768px) {
          .sidebar-nav {
            transform: translateX(-100%);
          }
          .sidebar-nav.open {
            transform: translateX(0);
          }
          .mobile-menu-btn {
            display: block !important;
          }
          .mobile-close-btn {
            display: block !important;
          }
          .profile-name {
            display: none;
          }
        }
        @media (min-width: 769px) {
          .mobile-backdrop {
            display: none !important;
          }
          .header-subtitle {
            display: block !important;
          }
        }
      `}</style>
    </div>
  );
};
