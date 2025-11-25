<template>
  <div class="home">
    <h1>진행 중인 채용 공고</h1>
    <p class="subtitle">MindStage에서 면접을 준비할 기업을 선택하고 자소서를 작성해보세요.</p>

    <div v-if="loading" class="loading">로딩 중...</div>
    <div v-else-if="jobPostings.length === 0" class="empty message">
      현재 진행 중인 채용 공고가 없습니다.
    </div>
    
    <div v-else class="job-list">
      <div v-for="job in jobPostings" :key="job.jobPostingId" class="card job-card">
        <h2>{{ job.companyName }}</h2>
        <div class="part-info">
          <span :class="['badge', 'part-badge', job.part]">{{ getPartLabel(job.part) }}</span>
        </div>
        
        <!-- 마감일 표시 -->
        <p class="deadline" v-if="job.expiredAt">
          마감일: {{ new Date(job.expiredAt).toLocaleDateString() }}
        </p>

        <div class="btn-group">
            <button @click="goToWriteResume(job.jobPostingId)">자소서 작성하기</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { jobPostingApi } from '@/api/resume';

const router = useRouter();
const jobPostings = ref([]);
const loading = ref(true);

const getPartLabel = (part) => {
  const labels = {
    'SOFTWARE': 'SW개발',
    'MARKETING': '마케팅',
    'QUALITY': '제품 품질 관리'
  };
  return labels[part] || part;
};

onMounted(async () => {
  try {
    const response = await jobPostingApi.getAllJobPostings();
    if (response.data && response.data.success) {
       jobPostings.value = response.data.data;
    }
  } catch (error) {
    console.error('채용 공고 로딩 실패', error);
  } finally {
    loading.value = false;
  }
});

const goToWriteResume = (jobId) => {
  router.push(`/resume/write/${jobId}`);
};
</script>

<style scoped>
.subtitle {
    color: #666;
    margin-bottom: 30px;
}

.job-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 25px;
}

.job-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 200px;
  transition: transform 0.3s, box-shadow 0.3s;
}

.job-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 15px 35px rgba(0,0,0,0.2);
}

.part-info {
  margin-bottom: 1rem;
}

.deadline {
    color: #dc3545;
    font-size: 0.9rem;
    margin-bottom: 1.5rem;
    font-weight: 500;
}

.btn-group {
    margin-top: auto;
}

.btn-group button {
    width: 100%;
}
</style>

