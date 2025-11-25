<template>
  <div class="app-wrapper">
    <header>
      <nav>
        <div class="logo">
          <router-link to="/">MindStage</router-link>
        </div>
        <div class="menu">
          <!-- 로그인 상태일 때만 메뉴 표시 -->
          <template v-if="authStore.isAuthenticated">
            <router-link to="/">채용 공고</router-link>
            <router-link to="/resume">자소서 조회</router-link>
            <router-link to="/report">레포트 조회</router-link>
            <span class="welcome-msg">{{ authStore.user?.name }}님 환영합니다</span>
            <button @click="handleLogout" class="logout-btn">로그아웃</button>
          </template>
        </div>
      </nav>
    </header>

    <main class="container">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { useAuthStore } from '@/stores/auth';
import { useRouter } from 'vue-router';

const authStore = useAuthStore();
const router = useRouter();

const handleLogout = async () => {
  await authStore.logout();
  router.push('/login');
};
</script>

<style scoped>
/* 
  Header and basic layout styles are handled globally in src/assets/style.css 
  to ensure consistent Navy Theme application.
*/
</style>

