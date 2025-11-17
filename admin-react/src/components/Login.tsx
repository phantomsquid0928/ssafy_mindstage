import { useState, FormEvent } from 'react';
import { login, tokenManager } from '../services/api';
import Message from './Message';
import type { Message as MessageType } from '../types';

interface LoginProps {
  onLoginSuccess: () => void;
}

export default function Login({ onLoginSuccess }: LoginProps) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [message, setMessage] = useState<MessageType | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();

    try {
      const response = await login({ email, password });

      if (response.success) {
        // 응답에서 토큰 확인 및 저장
        if (!response.data || !response.data.accessToken) {
          throw new Error('서버로부터 유효한 인증 토큰을 받지 못했습니다.');
        }
        
        tokenManager.setToken(response.data.accessToken);
        setMessage({ text: '로그인 성공!', type: 'success' as const });
        
        setTimeout(() => {
          onLoginSuccess();
        }, 1000);
      }
    } catch (error) {
      setMessage({
        text: `로그인 실패: ${error instanceof Error ? error.message : '알 수 없는 오류'}`,
        type: 'error' as const,
      });
    }
  };

  return (
    <div className="login-container">
      <div className="card">
        <h1>관리자 로그인</h1>
        <Message message={message} onClear={() => setMessage(null)} />
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="email">이메일</label>
            <input
              type="email"
              id="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              placeholder="user@example.com"
            />
          </div>
          <div className="form-group">
            <label htmlFor="password">비밀번호</label>
            <input
              type="password"
              id="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              placeholder="8자 이상 20자 이하"
            />
          </div>
          <button type="submit">로그인</button>
        </form>
      </div>
    </div>
  );
}

