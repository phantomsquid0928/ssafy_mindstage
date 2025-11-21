import { BrowserRouter, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import { useEffect } from 'react';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import ProtectedRoute from './components/ProtectedRoute';
import { tokenManager } from './services/api';
import './App.css';

// 토큰 만료 이벤트를 처리하는 래퍼 컴포넌트
function AppContent() {
  const navigate = useNavigate();

  useEffect(() => {
    // 토큰 만료 이벤트 리스너 등록
    const handleTokenExpired = () => {
      // 토큰 제거 및 SPA 방식으로 로그인 페이지로 이동
      tokenManager.removeToken();
      navigate('/login', { replace: true });
    };

    window.addEventListener('auth:tokenExpired', handleTokenExpired);

    return () => {
      window.removeEventListener('auth:tokenExpired', handleTokenExpired);
    };
  }, [navigate]);

  return (
    <Routes>
      {/* 로그인 페이지 */}
      <Route path="/login" element={<LoginPage />} />
      
      {/* 대시보드 (인증 필요) */}
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <DashboardPage />
          </ProtectedRoute>
        }
      />
      
      {/* 404 - 존재하지 않는 경로는 메인으로 리다이렉트 */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}

