import { useNavigate } from 'react-router-dom';
import CompanyManagement from '../components/CompanyManagement';
import JobPostingManagement from '../components/JobPostingManagement';
import { CompanyProvider } from '../contexts/CompanyContext';
import { logout, tokenManager } from '../services/api';

export default function DashboardPage() {
  const navigate = useNavigate();

  // 로그아웃 처리
  const handleLogout = async () => {
    try {
      await logout();
    } catch (error) {
      console.error('로그아웃 실패:', error);
      // 에러가 발생해도 토큰은 제거
      tokenManager.removeToken();
    } finally {
      navigate('/login', { replace: true });
    }
  };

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

