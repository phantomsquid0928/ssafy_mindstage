import { useNavigate } from 'react-router-dom';
import Login from '../components/Login';

export default function LoginPage() {
  const navigate = useNavigate();

  const handleLoginSuccess = () => {
    // 로그인 성공 시 메인 페이지로 이동
    navigate('/', { replace: true });
  };

  return <Login onLoginSuccess={handleLoginSuccess} />;
}

