import { useNavigate } from 'react-router-dom';
import CompanyManagement from '../components/CompanyManagement';
import JobPostingManagement from '../components/JobPostingManagement';
import { CompanyProvider } from '../contexts/CompanyContext';
import { logout } from '../services/api';

export default function DashboardPage() {
  const navigate = useNavigate();

  // 로그아웃 처리
  const handleLogout = async () => {
    try {
      await logout();
    } catch (error) {
      console.error('로그아웃 실패:', error);
    } finally {
      localStorage.removeItem('accessToken');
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

