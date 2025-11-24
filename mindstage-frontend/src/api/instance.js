import axios from 'axios';
import router from '@/router';

// Axios 인스턴스 생성
const instance = axios.create({
  baseURL: '/api', // Vite 프록시 사용
  withCredentials: true, // 쿠키 자동 포함
  headers: {
    'Content-Type': 'application/json',
  },
});

// 토큰 재발급 진행 중인지 확인하는 플래그
let isRefreshing = false;
// 재발급 대기 중인 요청 큐
let refreshSubscribers = [];

// 대기 중인 요청을 처리하는 함수
const onRefreshed = (accessToken) => {
  refreshSubscribers.forEach((callback) => callback(accessToken));
  refreshSubscribers = [];
};

const addRefreshSubscriber = (callback) => {
  refreshSubscribers.push(callback);
};

// 응답 인터셉터 설정
instance.interceptors.response.use(
  (response) => {
    return response;
  },
  async (error) => {
    const { config, response } = error;
    const originalRequest = config;

    // 401 에러가 발생했고, 아직 재시도하지 않은 요청인 경우
    if (response && response.status === 401 && !originalRequest._retry) {
      
      // 로그아웃 상태(의도적 로그아웃)인지 확인
      // localStorage 등을 통해 로그아웃 상태를 확인하거나,
      // store에 접근해야 하지만 axios 설정 파일에서는 직접 store 접근이 까다로울 수 있음.
      // 여기서는 간단히 localStorage에 'isLogout' 플래그를 사용하는 방식을 제안하거나
      // 로그아웃 API 호출 시점에는 리프레시를 하지 않도록 예외 처리

      // 만약 현재 요청이 로그아웃 요청이었다면 리프레시 하지 않음
      if (originalRequest.url.includes('/auth/logout')) {
          return Promise.reject(error);
      }

      // 사용자 명시적 로그아웃 상태 체크 (localStorage 활용)
      const isLoggedOut = localStorage.getItem('isLoggedOut') === 'true';
      if (isLoggedOut) {
        return Promise.reject(error);
      }
      
      // 이미 리프레시 토큰 요청 중이라면, 큐에 담아두고 대기
      if (isRefreshing) {
        return new Promise((resolve) => {
          addRefreshSubscriber(() => {
            resolve(instance(originalRequest));
          });
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        // 리프레시 토큰 발급 요청
        // 주의: 이 요청은 instance가 아닌 순수 axios를 사용하거나, 
        // 인터셉터가 없는 별도 인스턴스를 사용하는 것이 안전함 (무한 루프 방지)
        // 여기서는 프록시 설정을 따르기 위해 axios.post에 전체 URL 사용 혹은 같은 설정 사용
        await axios.post('/api/auth/refresh', {}, {
          withCredentials: true 
        });
        
        // 성공 시 대기 중이던 요청들 재실행
        // 쿠키 기반이므로 별도 토큰 설정 없이 재요청만 하면 됨
        isRefreshing = false;
        onRefreshed();
        
        return instance(originalRequest);

      } catch (refreshError) {
        console.error('토큰 갱신 실패:', refreshError);
        isRefreshing = false;
        refreshSubscribers = [];
        
        // 리프레시 실패 시 로그인 페이지로 이동
        // 단, 현재 페이지가 이미 로그인 페이지가 아닌 경우에만
        // 또한, 초기 로딩 시 유저 정보 확인 요청(/user/me) 실패는 세션 만료 알림 제외 (비로그인 접속)
        const isFetchUserRequest = originalRequest.url && originalRequest.url.includes('/user/me');

        if (!isFetchUserRequest && router.currentRoute.value.path !== '/login') {
          alert('세션이 만료되었습니다. 다시 로그인해주세요.');
          router.push('/login');
        }
        
        return Promise.reject(refreshError);
      }
    }

    return Promise.reject(error);
  }
);

export default instance;
