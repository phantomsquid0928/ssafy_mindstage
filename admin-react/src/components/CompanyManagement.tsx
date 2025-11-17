import { useState, FormEvent } from 'react';
import {
  registerCompany,
  deleteCompany,
} from '../services/api';
import { getSizeName } from '../utils/helpers';
import { useCompanies } from '../contexts/CompanyContext';
import Message from './Message';
import type { CompanySize, Message as MessageType } from '../types';

export default function CompanyManagement() {
  // Context에서 기업 데이터 가져오기
  const { companies, error: companiesError, refreshCompanies, clearError } = useCompanies();
  const [companyName, setCompanyName] = useState('');
  const [size, setSize] = useState<CompanySize | ''>('');
  const [message, setMessage] = useState<MessageType | null>(null);

  // Context에서 발생한 에러가 있으면 표시
  const displayMessage = message || companiesError;

  // 메시지 초기화 핸들러 (로컬 message와 Context error 모두 처리)
  const handleClearMessage = () => {
    setMessage(null);
    if (companiesError) {
      clearError();
    }
  };

  // 기업 등록 처리
  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();

    if (!size) {
      setMessage({ text: '기업 규모를 선택하세요', type: 'error' as const });
      return;
    }

    try {
      await registerCompany({ companyName, size });
      setMessage({ text: '기업 등록 성공!', type: 'success' as const });
      setCompanyName('');
      setSize('');
      // Context의 refreshCompanies 사용
      await refreshCompanies();
    } catch (error) {
      setMessage({
        text: `기업 등록 실패: ${error instanceof Error ? error.message : '알 수 없는 오류'}`,
        type: 'error' as const,
      });
    }
  };

  // 기업 삭제 처리
  const handleDelete = async (companyId: number) => {
    if (!window.confirm('정말 삭제하시겠습니까?')) return;

    try {
      await deleteCompany(companyId);
      setMessage({ text: '기업 삭제 성공!', type: 'success' as const });
      // Context의 refreshCompanies 사용
      await refreshCompanies();
    } catch (error) {
      setMessage({
        text: `기업 삭제 실패: ${error instanceof Error ? error.message : '알 수 없는 오류'}`,
        type: 'error' as const,
      });
    }
  };

  return (
    <div className="card">
      <h2>기업 관리</h2>
      <Message message={displayMessage} onClear={handleClearMessage} />

      <h3 style={{ marginTop: '20px', marginBottom: '15px' }}>기업 등록</h3>
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="companyName">기업명</label>
          <input
            type="text"
            id="companyName"
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
            required
            placeholder="예: 현대오토에버"
          />
        </div>
        <div className="form-group">
          <label htmlFor="companySize">기업 규모</label>
          <select
            id="companySize"
            value={size}
            onChange={(e) => setSize(e.target.value as CompanySize)}
            required
          >
            <option value="">선택하세요</option>
            <option value="ENTERPRISE">대기업</option>
            <option value="MID_SIZED">중견기업</option>
            <option value="SME">중소기업</option>
            <option value="STARTUP">스타트업</option>
          </select>
        </div>
        <button type="submit">기업 등록</button>
      </form>

      <h3 style={{ marginTop: '30px', marginBottom: '15px' }}>기업 목록</h3>
      <button onClick={refreshCompanies} className="secondary">
        목록 새로고침
      </button>
      {companies.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>기업명</th>
              <th>규모</th>
              <th>작업</th>
            </tr>
          </thead>
          <tbody>
            {companies.map((company) => (
              <tr key={company.companyId}>
                <td>{company.companyId}</td>
                <td>{company.companyName}</td>
                <td>{getSizeName(company.size)}</td>
                <td>
                  <button
                    className="danger remove-btn"
                    onClick={() => handleDelete(company.companyId)}
                  >
                    삭제
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

