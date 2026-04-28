<template>
  <div class="dashboard">
    <el-row :gutter="20" class="stats-row">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon primary">
              <el-icon><Document /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.total_issues }}</div>
              <div class="stat-label">总问题数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon warning">
              <el-icon><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.critical_issues }}</div>
              <div class="stat-label">紧急问题</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon success">
              <el-icon><CircleCheck /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.today_resolved }}</div>
              <div class="stat-label">今日解决</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon info">
              <el-icon><TrendCharts /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ overview.completion_rate }}%</div>
              <div class="stat-label">完成率</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="content-row">
      <el-col :span="16">
        <el-card shadow="never" class="section-card">
          <template #header>
            <div class="card-header">
              <span>优先级推荐</span>
              <el-button type="primary" link @click="goToIssues">查看全部</el-button>
            </div>
          </template>
          <el-table :data="prioritizedIssues" style="width: 100%" v-loading="loading">
            <el-table-column prop="priority_score" label="优先级" width="100">
              <template #default="scope">
                <el-tag :type="getPriorityTagType(scope.row.priority_score)" size="small">
                  {{ scope.row.priority_score.toFixed(2) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="title" label="问题标题" min-width="200" />
            <el-table-column prop="urgency" label="紧急程度" width="100">
              <template #default="scope">
                <el-tag :type="getUrgencyTagType(scope.row.urgency)" size="small">
                  {{ getUrgencyLabel(scope.row.urgency) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="100">
              <template #default="scope">
                <el-tag :type="getStatusTagType(scope.row.status)" size="small">
                  {{ getStatusLabel(scope.row.status) }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-card shadow="never" class="section-card">
          <template #header>
            <span>状态分布</span>
          </template>
          <div class="status-list">
            <div class="status-item" v-for="(count, status) in overview.by_status" :key="status">
              <div class="status-left">
                <el-tag :type="getStatusTagType(status)" size="small" class="status-tag">
                  {{ getStatusLabel(status) }}
                </el-tag>
              </div>
              <div class="status-right">
                <span class="status-count">{{ count }}</span>
              </div>
            </div>
          </div>
        </el-card>

        <el-card shadow="never" class="section-card" style="margin-top: 20px">
          <template #header>
            <span>阻塞关系</span>
          </template>
          <div class="blocker-info">
            <div class="blocker-item">
              <span class="blocker-label">阻塞关系数</span>
              <span class="blocker-value">{{ overview.blocker_relationships }}</span>
            </div>
            <el-divider />
            <div class="blocker-item">
              <span class="blocker-label">平均解决时间</span>
              <span class="blocker-value">{{ overview.avg_resolution_hours }} 小时</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Document,
  Warning,
  CircleCheck,
  TrendCharts,
} from '@element-plus/icons-vue'
import { getOverview, getPrioritizedIssues } from '@/api/issues'
import type { PriorityIssue, OverviewStats } from '@/types'

const router = useRouter()
const loading = ref(false)
const overview = ref<OverviewStats>({
  total_issues: 0,
  by_status: {
    pending: 0,
    in_progress: 0,
    blocked: 0,
    resolved: 0,
    closed: 0,
  },
  critical_issues: 0,
  blocker_relationships: 0,
  today_resolved: 0,
  completion_rate: 0,
  avg_resolution_hours: 0,
  total_actual_hours: 0,
  total_estimated_hours: 0,
})
const prioritizedIssues = ref<PriorityIssue[]>([])

const getUrgencyLabel = (urgency: string): string => {
  const labels: Record<string, string> = {
    low: '低',
    medium: '中',
    high: '高',
    critical: '紧急',
  }
  return labels[urgency] || urgency
}

const getStatusLabel = (status: string): string => {
  const labels: Record<string, string> = {
    pending: '待处理',
    in_progress: '进行中',
    blocked: '阻塞中',
    resolved: '已解决',
    closed: '已关闭',
  }
  return labels[status] || status
}

const getPriorityTagType = (score: number): string => {
  if (score >= 8) return 'danger'
  if (score >= 4) return 'warning'
  if (score >= 2) return 'primary'
  return 'info'
}

const getUrgencyTagType = (urgency: string): string => {
  const types: Record<string, string> = {
    low: 'info',
    medium: '',
    high: 'warning',
    critical: 'danger',
  }
  return types[urgency] || ''
}

const getStatusTagType = (status: string): string => {
  const types: Record<string, string> = {
    pending: 'info',
    in_progress: 'primary',
    blocked: 'warning',
    resolved: 'success',
    closed: 'info',
  }
  return types[status] || ''
}

const goToIssues = () => {
  router.push('/issues')
}

const loadData = async () => {
  loading.value = true
  try {
    const [overviewData, prioritizedData] = await Promise.all([
      getOverview(),
      getPrioritizedIssues(10),
    ])
    overview.value = overviewData
    prioritizedIssues.value = prioritizedData
  } catch (error) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.dashboard {
  padding: 20px;
}

.stats-row {
  margin-bottom: 20px;
}

.stat-card {
  cursor: pointer;
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-icon {
  width: 50px;
  height: 50px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
}

.stat-icon.primary {
  background-color: #ecf5ff;
  color: #409eff;
}

.stat-icon.warning {
  background-color: #fdf6ec;
  color: #e6a23c;
}

.stat-icon.success {
  background-color: #f0f9eb;
  color: #67c23a;
}

.stat-icon.info {
  background-color: #f4f4f5;
  color: #909399;
}

.stat-info {
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #909399;
}

.content-row {
  margin-top: 20px;
}

.section-card {
  height: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.status-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.status-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.status-tag {
  margin-right: 8px;
}

.status-count {
  font-size: 16px;
  font-weight: 500;
  color: #303133;
}

.blocker-info {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.blocker-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.blocker-label {
  color: #606266;
  font-size: 14px;
}

.blocker-value {
  color: #303133;
  font-size: 16px;
  font-weight: 500;
}
</style>
