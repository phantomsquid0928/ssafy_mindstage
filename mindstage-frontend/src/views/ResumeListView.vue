<template>
  <div class="resume-list-container">
    <h1>내 자소서 목록</h1>
    <div v-if="loading" class="loading">로딩 중...</div>
    <div v-else-if="resumes.length === 0" class="empty message">
      작성된 자소서가 없습니다.
    </div>
    
    <!-- Grid View instead of Table as per user preference in previous context -->
    <div v-else class="resume-grid">
      <div v-for="resume in resumes" :key="resume.resumeId" class="card resume-card" @click="goToDetail(resume)">
        <h2>{{ resume.companyName }}</h2>
        <div class="info-row">
          <span class="label">직무:</span>
          <span :class="['badge', 'part-badge', resume.part]">{{ getPartLabel(resume.part) }}</span>
        </div>
        <div class="info-row">
          <span class="label">상태:</span> 
          <span :class="['status-badge', resume.progressStatus]">{{ getStatusLabel(resume.progressStatus) }}</span>
        </div>
        <div class="info-row">
          <span class="label">작성일:</span> {{ formatDate(resume.createdAt) }}
        </div>
        
        <div class="btn-group" style="margin-top: 20px;">
          <button @click.stop="goToDetail(resume)" class="view-btn">조회</button>
          <button @click.stop="deleteResume(resume.resumeId)" class="danger">삭제</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { resumeApi } from '@/api/resume';
import { useRouter } from 'vue-router';

const router = useRouter();
const resumes = ref([]);
const loading = ref(true);

const getPartLabel = (part) => {
  const labels = {
    'SOFTWARE': 'SW개발',
    'MARKETING': '마케팅',
    'QUALITY': '제품 품질 관리'
  };
  return labels[part] || part;
};

const getStatusLabel = (status) => {
  const labels = {
    'CREATING': '면접 준비 중',
    'NOT_STARTED': '면접 준비 완료',
    'IN_PROGRESS': '면접 진행 중',
    'COMPLETED': '레포트 생성 중',
    'FAILED': '레포트 생성 실패',
    'REPORTED': '보고서 생성 완료'
  };
  return labels[status] || status;
};

const fetchResumes = async () => {
  try {
    loading.value = true;
    const response = await resumeApi.getMyResumes();
    if (response.data && response.data.success) {
      resumes.value = response.data.data;
    }
  } catch (error) {
    console.error('자소서 목록 조회 실패', error);
  } finally {
    loading.value = false;
  }
};

const deleteResume = async (id) => {
  if (!confirm('정말 삭제하시겠습니까?')) return;
  try {
    await resumeApi.deleteResume(id);
    await fetchResumes(); // 목록 갱신
  } catch (error) {
    alert('삭제 실패');
  }
};

const goToDetail = (resume) => {
  router.push({
    name: 'resumeDetail',
    params: { resumeId: resume.resumeId },
    query: { companyName: resume.companyName, part: resume.part }
  });
};

const formatDate = (dateStr) => {
  if (!dateStr) return '';
  return new Date(dateStr).toLocaleDateString();
};

onMounted(() => {
  fetchResumes();
});
</script>

<style scoped>
.resume-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 25px;
}

.resume-card {
  transition: transform 0.3s, box-shadow 0.3s;
  cursor: pointer;
}

.resume-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 15px 35px rgba(0,0,0,0.2);
}

.info-row {
  margin-bottom: 8px;
  color: #555;
}

.label {
  font-weight: 600;
  margin-right: 5px;
  color: #333;
}

.status-badge {
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 0.85rem;
  background: #eee;
}

.status-badge.COMPLETED {
  background: #d4edda;
  color: #155724;
}

.view-btn {
  flex: 1;
}

.danger {
  flex: 1;
}
</style>

