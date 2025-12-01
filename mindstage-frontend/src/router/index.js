import { createRouter, createWebHistory } from 'vue-router';
import HomeView from '@/views/HomeView.vue';
import LoginView from '@/views/LoginView.vue';
import SignUpView from '@/views/SignUpView.vue';
import ResumeListView from '@/views/ResumeListView.vue';
import ResumeWriteView from '@/views/ResumeWriteView.vue';
import ResumeDetailView from '@/views/ResumeDetailView.vue';
import ReportListView from '@/views/ReportListView.vue';
import ReportDetailView from '@/views/ReportDetailView.vue';

import { useAuthStore } from '@/stores/auth';

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
      meta: { requiresAuth: true } // 로그인한 사용자만 접근 가능
    },
    {
      path: '/login',
      name: 'login',
      component: LoginView,
    },
    {
      path: '/signup',
      name: 'signup',
      component: SignUpView,
    },
    {
      path: '/resume',
      name: 'resumeList',
      component: ResumeListView,
      meta: { requiresAuth: true }
    },
    {
      path: '/resume/write/:jobPostingId',
      name: 'resumeWrite',
      component: ResumeWriteView,
      meta: { requiresAuth: true }
    },
    {
      path: '/resume/:resumeId',
      name: 'resumeDetail',
      component: ResumeDetailView,
      meta: { requiresAuth: true }
    },
    {
      path: '/report',
      name: 'reportList',
      component: ReportListView,
      meta: { requiresAuth: true }
    },
    {
      path: '/report/:reportId',
      name: 'reportDetail',
      component: ReportDetailView,
      meta: { requiresAuth: true }
    }
  ],
});

// 네비게이션 가드: 인증이 필요한 페이지 접근 제어
router.beforeEach(async (to, from, next) => {
  const authStore = useAuthStore();
  
  // 새로고침 시 유저 정보가 없으면 다시 확인
  if (!authStore.user && !authStore.isAuthenticated) {
     await authStore.fetchUser();
  }

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    next({ name: 'login' });
  } else {
    next();
  }
});

export default router;

