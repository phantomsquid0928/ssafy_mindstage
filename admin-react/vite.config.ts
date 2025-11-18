import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  // SPA 라우팅을 위한 설정
  server: {
    // 개발 서버에서 모든 경로를 index.html로 폴백
    historyApiFallback: true,
  },
  // 프로덕션 빌드 설정
  build: {
    // 빌드 출력 디렉토리
    outDir: 'dist',
    // 소스맵 생성 (프로덕션에서는 false 권장)
    sourcemap: false,
  },
});

