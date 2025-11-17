import { useState, useEffect } from 'react';
import Login from './components/Login';
import CompanyManagement from './components/CompanyManagement';
import JobPostingManagement from './components/JobPostingManagement';
import { CompanyProvider } from './contexts/CompanyContext';
import { logout } from './services/api';
import './App.css';

export default function App() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  // 페이지 로드 시 토큰 확인
  useEffect(() => {
    const token = localStorage.getItem('accessToken');
    if (token) {
      setIsLoggedIn(true);
    }
  }, []);

  // 토큰 만료 이벤트 리스너 등록
  useEffect(() => {
    const handleTokenExpired = () => {
      // 사용자에게 알림 없이 자연스럽게 로그아웃 처리
      localStorage.removeItem('accessToken');
      setIsLoggedIn(false);
    };

    window.addEventListener('auth:tokenExpired', handleTokenExpired);

    return () => {
      window.removeEventListener('auth:tokenExpired', handleTokenExpired);
    };
  }, []);

  // 로그인 성공 처리
  const handleLoginSuccess = () => {
    setIsLoggedIn(true);
  };

  // 로그아웃 처리
  const handleLogout = async () => {
    try {
      await logout();
    } catch (error) {
      console.error('로그아웃 실패:', error);
    } finally {
      localStorage.removeItem('accessToken');
      setIsLoggedIn(false);
    }
  };

  // 로그인하지 않은 경우
  if (!isLoggedIn) {
    return <Login onLoginSuccess={handleLoginSuccess} />;
  }

  // 로그인한 경우 - 메인 관리자 화면
  // CompanyProvider로 감싸서 기업 데이터를 전역으로 관리
  return (
    <CompanyProvider>
      <div className="container">
        <button className="logout-btn" onClick={handleLogout}>
          로그아웃
        </button>

        <CompanyManagement />
        <JobPostingManagement />
      </div>
    </CompanyProvider>
  );
}

