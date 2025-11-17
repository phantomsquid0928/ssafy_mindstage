import type { CompanySize, JobPart } from '../types';

// 기업 규모 이름 변환
export function getSizeName(size: CompanySize): string {
  const sizeMap: Record<CompanySize, string> = {
    ENTERPRISE: '대기업',
    MID_SIZED: '중견기업',
    SME: '중소기업',
    STARTUP: '스타트업',
  };
  return sizeMap[size] || size;
}

// 직무 이름 변환
export function getPartName(part: JobPart): string {
  const partMap: Record<JobPart, string> = {
    MARKETING: '국내영업 마케팅',
    SOFTWARE: 'SW개발 - 서버 소프트웨어',
    QUALITY: '품질/서비스-품질',
  };
  return partMap[part] || part;
}

// 날짜 시간 포맷팅
export function formatDateTime(dateTimeString: string | undefined): string {
  if (!dateTimeString) return 'N/A';
  const date = new Date(dateTimeString);
  return date.toLocaleString('ko-KR');
}

