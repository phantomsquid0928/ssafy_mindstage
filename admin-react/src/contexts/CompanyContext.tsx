import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { getCompanyList } from '../services/api';
import type { Company, Message } from '../types';

interface CompanyContextType {
  companies: Company[];
  loading: boolean;
  error: Message | null;
  refreshCompanies: () => Promise<void>;
  clearError: () => void;
}

const CompanyContext = createContext<CompanyContextType | undefined>(undefined);

interface CompanyProviderProps {
  children: ReactNode;
}

// 기업 데이터를 전역으로 관리하는 Context Provider
export function CompanyProvider({ children }: CompanyProviderProps) {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Message | null>(null);

  // Context 에러 초기화
  const clearError = () => {
    setError(null);
  };

  // 기업 목록 로드
  const refreshCompanies = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const response = await getCompanyList();
      setCompanies(response.data || []);
    } catch (err) {
      const errorMessage = {
        text: `기업 목록 로드 실패: ${err instanceof Error ? err.message : '알 수 없는 오류'}`,
        type: 'error' as const,
      };
      setError(errorMessage);
      setCompanies([]);
    } finally {
      setLoading(false);
    }
  };

  // 컴포넌트 마운트 시 기업 목록 로드
  useEffect(() => {
    refreshCompanies();
  }, []);

  return (
    <CompanyContext.Provider
      value={{
        companies,
        loading,
        error,
        refreshCompanies,
        clearError,
      }}
    >
      {children}
    </CompanyContext.Provider>
  );
}

// Context를 사용하기 위한 커스텀 훅
export function useCompanies() {
  const context = useContext(CompanyContext);
  if (context === undefined) {
    throw new Error('useCompanies는 CompanyProvider 내부에서만 사용할 수 있습니다.');
  }
  return context;
}

