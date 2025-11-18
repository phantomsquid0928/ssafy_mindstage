import { Navigate } from 'react-router-dom';
import { ReactNode, useEffect, useState } from 'react';
import { tokenManager, initializeAuth } from '../services/api';

interface ProtectedRouteProps {
  children: ReactNode;
}

// 인증이 필요한 라우트를 보호하는 컴포넌트
export default function ProtectedRoute({ children }: ProtectedRouteProps) {
  const [isChecking, setIsChecking] = useState(true);
  const [isAuthenticated, setIsAuthenticated] = useState(false);

  useEffect(() => {
    const checkAuth = async () => {
      // 메모리에 토큰이 있는지 확인
      if (tokenManager.hasToken()) {
        setIsAuthenticated(true);
        setIsChecking(false);
        return;
      }

      // 토큰이 없으면 refreshToken으로 자동 재발급 시도
      const initialized = await initializeAuth();
      setIsAuthenticated(initialized);
      setIsChecking(false);
    };

    checkAuth();
  }, []);

  // 인증 확인 중
  if (isChecking) {
    return (
      <div style={{ 
        display: 'flex', 
        justifyContent: 'center', 
        alignItems: 'center', 
        height: '100vh',
        background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)'
      }}>
        <div style={{ color: 'white', fontSize: '18px' }}>로딩 중...</div>
      </div>
    );
  }

  // 인증 실패 시 로그인 페이지로 리다이렉트
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

