import { Navigate } from 'react-router-dom';
import { ReactNode } from 'react';

interface ProtectedRouteProps {
  children: ReactNode;
}

// 인증이 필요한 라우트를 보호하는 컴포넌트
export default function ProtectedRoute({ children }: ProtectedRouteProps) {
  const accessToken = localStorage.getItem('accessToken');

  // 토큰이 없으면 로그인 페이지로 리다이렉트
  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

