import { defineStore } from 'pinia';
import { authApi } from '@/api/auth';

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null,
    isAuthenticated: false,
  }),
  actions: {
    // 로그인 처리
    async login(email, password) {
      try {
        const response = await authApi.login({ email, password });
        this.isAuthenticated = true;
        localStorage.setItem('isLoggedOut', 'false'); // 로그인 시 플래그 해제
        // 로그인 후 유저 정보 가져오기
        await this.fetchUser(); 
        return response.data;
      } catch (error) {
        console.error('Login failed:', error);
        throw error;
      }
    },
    
    // 로그아웃 처리
    async logout() {
      try {
        localStorage.setItem('isLoggedOut', 'true'); // 의도적 로그아웃 플래그 설정
        await authApi.logout();
      } catch (error) {
        console.error('Logout failed:', error);
      } finally {
        this.user = null;
        this.isAuthenticated = false;
        // 확실하게 상태 초기화
        localStorage.setItem('isLoggedOut', 'true');
      }
    },
    
    // 현재 사용자 정보 확인
    async fetchUser() {
      try {
        const response = await authApi.getMe();
        // 공통 응답 래퍼 처리: response.data.data에 실제 유저 정보가 있을 수 있음
        if (response.data && response.data.data) {
            this.user = response.data.data;
        } else {
            this.user = response.data;
        }
        this.isAuthenticated = true;
      } catch (error) {
        // 401 에러는 로그아웃 상태거나 토큰 만료이므로 콘솔 에러 출력 최소화
        if (error.response && error.response.status !== 401) {
          console.error('Fetch user failed:', error);
        }
        this.user = null;
        this.isAuthenticated = false;
        // 세션 만료 등으로 인한 에러 시 토큰 삭제 등의 처리가 필요할 수 있음
      }
    }
  }
});

