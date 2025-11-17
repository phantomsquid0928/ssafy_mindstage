import { useState, useEffect, FormEvent, ChangeEvent } from 'react';
import {
  getJobPostingList,
  registerJobPosting,
  getPresignedUrl,
  uploadToS3,
} from '../services/api';
import { getSizeName, getPartName } from '../utils/helpers';
import { useCompanies } from '../contexts/CompanyContext';
import Message from './Message';
import type {
  JobPosting,
  JobPart,
  Question,
  Message as MessageType,
} from '../types';

export default function JobPostingManagement() {
  // Context에서 기업 데이터 가져오기
  const { companies, error: companiesError, clearError } = useCompanies();
  const [jobPostings, setJobPostings] = useState<JobPosting[]>([]);
  const [companyId, setCompanyId] = useState<number | ''>('');
  const [part, setPart] = useState<JobPart | ''>('');
  const [questions, setQuestions] = useState<Question[]>([
    { question: '', limit: 1000 },
  ]);
  const [createdAt, setCreatedAt] = useState('');
  const [expiredAt, setExpiredAt] = useState('');
  const [uploadedS3Key, setUploadedS3Key] = useState<string | null>(null);
  const [fileUploadInfo, setFileUploadInfo] = useState<string>('');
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

  // 채용 공고 목록 로드
  const loadJobPostings = async () => {
    try {
      const response = await getJobPostingList();
      setJobPostings(response.data || []);
    } catch (error) {
      setMessage({
        text: `채용 공고 목록 로드 실패: ${error instanceof Error ? error.message : '알 수 없는 오류'}`,
        type: 'error' as const,
      });
    }
  };

  useEffect(() => {
    loadJobPostings();
  }, []);

  // 질문 추가
  const addQuestion = () => {
    setQuestions([...questions, { question: '', limit: 1000 }]);
  };

  // 질문 삭제
  const removeQuestion = (index: number) => {
    if (questions.length > 1) {
      setQuestions(questions.filter((_, i) => i !== index));
    } else {
      alert('최소 1개의 질문이 필요합니다.');
    }
  };

  // 질문 내용 업데이트
  const updateQuestion = (index: number, field: keyof Question, value: string | number) => {
    const newQuestions = [...questions];
    if (field === 'question') {
      newQuestions[index].question = value as string;
    } else {
      newQuestions[index].limit = value as number;
    }
    setQuestions(newQuestions);
  };

  // PDF 파일 업로드 처리
  const handleFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (file.type !== 'application/pdf') {
      setMessage({ text: 'PDF 파일만 업로드 가능합니다.', type: 'error' as const });
      e.target.value = '';
      return;
    }

    setFileUploadInfo('파일 업로드 중...');

    try {
      // Presigned URL 발급
      const urlResponse = await getPresignedUrl(file.name);
      const uploadInfo = urlResponse.data;

      // S3에 파일 업로드
      const uploadResponse = await uploadToS3(uploadInfo.presignedUrl, file);

      if (uploadResponse.ok) {
        setUploadedS3Key(uploadInfo.s3Key);
        setFileUploadInfo(`✓ 파일 업로드 완료: ${file.name}\nS3 Key: ${uploadInfo.s3Key}`);
      } else {
        throw new Error('S3 업로드 실패');
      }
    } catch (error) {
      setMessage({
        text: `파일 업로드 실패: ${error instanceof Error ? error.message : '알 수 없는 오류'}`,
        type: 'error' as const,
      });
      setFileUploadInfo('');
      e.target.value = '';
      setUploadedS3Key(null);
    }
  };

  // 채용 공고 등록
  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();

    if (!companyId || !part) {
      setMessage({ text: '모든 필수 항목을 입력하세요', type: 'error' as const });
      return;
    }

    // 질문 유효성 검사
    const validQuestions = questions.filter((q) => q.question && q.limit >= 10);
    if (validQuestions.length === 0) {
      setMessage({ text: '최소 1개 이상의 유효한 질문이 필요합니다.', type: 'error' as const });
      return;
    }

    // 날짜 형식 변환
    const createdAtISO = createdAt ? new Date(createdAt).toISOString() : '';
    const expiredAtISO = expiredAt ? new Date(expiredAt).toISOString() : '';

    const requestData: any = {
      companyId: Number(companyId),
      part,
      questions: validQuestions,
      createdAt: createdAtISO,
      expiredAt: expiredAtISO,
    };

    if (uploadedS3Key) {
      requestData.s3PreferenceFileKey = uploadedS3Key;
    }

    try {
      await registerJobPosting(requestData);
      setMessage({ text: '채용 공고 등록 성공!', type: 'success' as const });
      // 폼 초기화
      setCompanyId('');
      setPart('');
      setQuestions([{ question: '', limit: 1000 }]);
      setCreatedAt('');
      setExpiredAt('');
      setUploadedS3Key(null);
      setFileUploadInfo('');
      loadJobPostings();
    } catch (error) {
      setMessage({
        text: `채용 공고 등록 실패: ${error instanceof Error ? error.message : '알 수 없는 오류'}`,
        type: 'error' as const,
      });
    }
  };

  return (
    <div className="card">
      <h2>채용 공고 관리</h2>
      <Message message={displayMessage} onClear={handleClearMessage} />

      <h3 style={{ marginTop: '20px', marginBottom: '15px' }}>채용 공고 등록</h3>
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label htmlFor="companyId">기업 선택</label>
          <select
            id="companyId"
            value={companyId}
            onChange={(e) => setCompanyId(Number(e.target.value))}
            required
          >
            <option value="">
              {companies.length === 0 ? '먼저 기업 목록을 불러오세요' : '기업을 선택하세요'}
            </option>
            {companies.map((company) => (
              <option key={company.companyId} value={company.companyId}>
                {company.companyName} ({getSizeName(company.size)})
              </option>
            ))}
          </select>
        </div>
        <div className="form-group">
          <label htmlFor="part">채용 직무</label>
          <select
            id="part"
            value={part}
            onChange={(e) => setPart(e.target.value as JobPart)}
            required
          >
            <option value="">선택하세요</option>
            <option value="MARKETING">국내영업 마케팅</option>
            <option value="SOFTWARE">SW개발 - 서버 소프트웨어</option>
            <option value="QUALITY">품질/서비스-품질</option>
          </select>
        </div>

        <div className="form-group">
          <label>면접 질문</label>
          <div id="questionsContainer">
            {questions.map((question, index) => (
              <div key={index} className="question-item">
                <h4>질문 {index + 1}</h4>
                <div className="form-group">
                  <label>질문 내용</label>
                  <textarea
                    rows={3}
                    value={question.question}
                    onChange={(e) => updateQuestion(index, 'question', e.target.value)}
                    required
                    placeholder="면접 질문을 입력하세요"
                  />
                </div>
                <div className="form-group">
                  <label>답변 글자 수 제한 (최소 10자)</label>
                  <input
                    type="number"
                    value={question.limit}
                    onChange={(e) => updateQuestion(index, 'limit', Number(e.target.value))}
                    min={10}
                    required
                    placeholder="1000"
                  />
                </div>
                {questions.length > 1 && (
                  <button
                    type="button"
                    className="remove-btn"
                    onClick={() => removeQuestion(index)}
                  >
                    질문 삭제
                  </button>
                )}
              </div>
            ))}
          </div>
          <button type="button" onClick={addQuestion} className="secondary">
            질문 추가
          </button>
        </div>

        <div className="form-group">
          <label htmlFor="createdAt">생성 일시</label>
          <input
            type="datetime-local"
            id="createdAt"
            value={createdAt}
            onChange={(e) => setCreatedAt(e.target.value)}
            required
          />
        </div>
        <div className="form-group">
          <label htmlFor="expiredAt">마감 일시</label>
          <input
            type="datetime-local"
            id="expiredAt"
            value={expiredAt}
            onChange={(e) => setExpiredAt(e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label>직무 우대사항 PDF 파일 (선택)</label>
          <input
            type="file"
            id="preferenceFile"
            accept=".pdf"
            onChange={handleFileChange}
          />
          {fileUploadInfo && (
            <div
              className={`file-upload-info ${uploadedS3Key ? 'success' : ''}`}
              style={{ whiteSpace: 'pre-line' }}
            >
              {fileUploadInfo}
            </div>
          )}
        </div>

        <button type="submit">채용 공고 등록</button>
      </form>

      <h3 style={{ marginTop: '30px', marginBottom: '15px' }}>채용 공고 목록</h3>
      <button onClick={loadJobPostings} className="secondary">
        목록 새로고침
      </button>
      {jobPostings.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>기업명</th>
              <th>직무</th>
              <th>질문 수</th>
            </tr>
          </thead>
          <tbody>
            {jobPostings.map((posting) => (
              <tr key={posting.jobPostingId}>
                <td>{posting.jobPostingId}</td>
                <td>{posting.companyName || 'N/A'}</td>
                <td>{getPartName(posting.part)}</td>
                <td>
                  {posting.questionResponseDtos
                    ? posting.questionResponseDtos.length
                    : 0}
                  개
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

