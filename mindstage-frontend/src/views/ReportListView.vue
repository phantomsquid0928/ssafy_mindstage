<template>
  <div class="report-list-container">
    <h1>면접 리포트 목록</h1>
    <div v-if="loading" class="loading">로딩 중...</div>
    <div v-else-if="reports.length === 0" class="empty message">
      생성된 리포트가 없습니다.
    </div>
    <div v-else class="report-grid">
      <div v-for="report in reports" :key="report.reportId" class="card report-card" @click="goToDetail(report.reportId)">
        <div class="report-header-row">
          <h2>{{ report.CompanyName }}</h2>
          <span class="date">{{ formatDate(report.createdAt) }}</span>
        </div>
        <div class="report-info">
          <span class="label">직무:</span> <strong>{{ report.part }}</strong>
        </div>
        <button @click.stop="goToDetail(report.reportId)" class="view-btn" style="width: 100%; margin-top: 15px;">
          상세 보기
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { reportApi } from '@/api/report';

const reports = ref([]);
const loading = ref(true);
const router = useRouter();

onMounted(async () => {
  try {
    const response = await reportApi.getMyReports();
    if (response.data && response.data.success) {
      reports.value = response.data.data;
    }
  } catch (error) {
    console.error('리포트 목록 로드 실패', error);
  } finally {
    loading.value = false;
  }
});

const goToDetail = (id) => {
  router.push(`/report/${id}`);
};

const formatDate = (dateStr) => {
  return new Date(dateStr).toLocaleDateString() + ' ' + new Date(dateStr).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};
</script>

<style scoped>
.report-list-container {
  max-width: 900px;
  margin: 0 auto;
}

.report-grid {
  display: grid;
  gap: 20px;
}

.report-card {
  cursor: pointer;
  transition: transform 0.3s, box-shadow 0.3s;
  padding: 20px;
}

.report-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 10px 20px rgba(0,0,0,0.15);
}

.report-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  border-bottom: 1px solid #eee;
  padding-bottom: 10px;
}

.report-header-row h2 {
  margin: 0;
  border: none;
  padding: 0;
  font-size: 1.2rem;
}

.date {
  color: #888;
  font-size: 0.85rem;
}

.label {
  color: #666;
  margin-right: 5px;
}
</style>

