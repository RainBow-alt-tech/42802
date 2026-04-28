import request from './request'
import type {
  Issue,
  IssueListResponse,
  PriorityIssue,
  OverviewStats,
  WeeklyStats,
  MonthlyStats,
  CategoryStats,
  TimeDistribution,
  UrgencyImpactAnalysis,
  Comment,
  CommentListResponse,
  Attachment,
  AttachmentListResponse,
  Blocker,
  BlockerChain,
  TimelineEntry,
  TimelineListResponse,
  QuickSearchResult,
  AvailableFilters,
  CreateIssueParams,
  UpdateIssueParams,
  CreateCommentParams,
  UpdateCommentParams,
} from '@/types'

export const issuesApi = {
  getIssues: (params?: {
    skip?: number
    limit?: number
    status?: string
    category?: string
    urgency?: string
    search?: string
    sort_by?: string
    sort_order?: string
  }): Promise<IssueListResponse> => {
    return request.get('/api/v1/issues/', { params })
  },

  getIssue: (id: number): Promise<Issue> => {
    return request.get(`/api/v1/issues/${id}`)
  },

  createIssue: (data: CreateIssueParams): Promise<Issue> => {
    return request.post('/api/v1/issues/', data)
  },

  updateIssue: (id: number, data: UpdateIssueParams): Promise<Issue> => {
    return request.put(`/api/v1/issues/${id}`, data)
  },

  updateIssueStatus: (
    id: number,
    newStatus: string,
    actualHours?: number
  ): Promise<Issue> => {
    const params: Record<string, any> = { new_status: newStatus }
    if (actualHours !== undefined) {
      params.actual_hours = actualHours
    }
    return request.patch(`/api/v1/issues/${id}/status`, null, { params })
  },

  deleteIssue: (id: number): Promise<void> => {
    return request.delete(`/api/v1/issues/${id}`)
  },

  getPrioritizedIssues: (limit: number = 20, includeBlocked: boolean = false): Promise<PriorityIssue[]> => {
    return request.get('/api/v1/issues/prioritized', {
      params: { limit, include_blocked: includeBlocked }
    })
  },

  getCriticalIssues: (): Promise<Issue[]> => {
    return request.get('/api/v1/issues/critical')
  },
}

export const commentsApi = {
  getComments: (
    issueId: number,
    params?: {
      include_replies?: boolean
      skip?: number
      limit?: number
    }
  ): Promise<CommentListResponse> => {
    return request.get(`/api/v1/comments/issue/${issueId}`, { params })
  },

  getComment: (id: number): Promise<Comment> => {
    return request.get(`/api/v1/comments/${id}`)
  },

  createComment: (data: CreateCommentParams): Promise<Comment> => {
    return request.post('/api/v1/comments/', data)
  },

  updateComment: (id: number, data: UpdateCommentParams): Promise<Comment> => {
    return request.put(`/api/v1/comments/${id}`, data)
  },

  resolveComment: (id: number, resolvedBy?: string): Promise<Comment> => {
    return request.patch(`/api/v1/comments/${id}/resolve`, null, {
      params: resolvedBy ? { resolved_by: resolvedBy } : undefined
    })
  },

  deleteComment: (id: number): Promise<void> => {
    return request.delete(`/api/v1/comments/${id}`)
  },
}

export const attachmentsApi = {
  getAttachments: (issueId: number): Promise<AttachmentListResponse> => {
    return request.get(`/api/v1/attachments/issue/${issueId}`)
  },

  getAttachment: (id: number): Promise<Attachment> => {
    return request.get(`/api/v1/attachments/${id}`)
  },

  uploadAttachment: (
    issueId: number,
    file: File,
    description?: string,
    uploadedBy?: string
  ): Promise<Attachment> => {
    const formData = new FormData()
    formData.append('file', file)
    if (description) {
      formData.append('description', description)
    }
    if (uploadedBy) {
      formData.append('uploaded_by', uploadedBy)
    }
    return request.post(`/api/v1/attachments/issue/${issueId}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },

  deleteAttachment: (id: number): Promise<void> => {
    return request.delete(`/api/v1/attachments/${id}`)
  },
}

export const blockersApi = {
  getBlockers: (issueId?: number): Promise<{ items: Blocker[] }> => {
    return request.get('/api/v1/blockers/', {
      params: issueId ? { issue_id: issueId } : undefined
    })
  },

  getBlockerChain: (issueId: number): Promise<BlockerChain> => {
    return request.get(`/api/v1/blockers/chain/${issueId}`)
  },

  createBlocker: (
    issueId: number,
    blockedIssueId: number,
    reason?: string
  ): Promise<Blocker> => {
    const params: Record<string, any> = {
      issue_id: issueId,
      blocked_issue_id: blockedIssueId,
    }
    if (reason) {
      params.reason = reason
    }
    return request.post('/api/v1/blockers/', null, { params })
  },

  deleteBlocker: (id: number): Promise<void> => {
    return request.delete(`/api/v1/blockers/${id}`)
  },

  removeBlockerRelationship: (issueId: number, blockedIssueId: number): Promise<void> => {
    return request.delete('/api/v1/blockers/', {
      params: { issue_id: issueId, blocked_issue_id: blockedIssueId }
    })
  },
}

export const timelineApi = {
  getTimeline: (params?: {
    issue_id?: number
    entry_type?: string
    start_date?: string
    end_date?: string
    skip?: number
    limit?: number
  }): Promise<TimelineListResponse> => {
    return request.get('/api/v1/timeline/', { params })
  },

  getResolvedTimeline: (params?: { weeks?: number; months?: number }): Promise<TimelineListResponse> => {
    return request.get('/api/v1/timeline/resolved', { params })
  },

  getTimelineEntry: (id: number): Promise<TimelineEntry> => {
    return request.get(`/api/v1/timeline/${id}`)
  },

  updateTimelineEntry: (
    id: number,
    params: {
      title?: string
      content?: string
      improvement?: string
      duration_hours?: number
    }
  ): Promise<TimelineEntry> => {
    return request.put(`/api/v1/timeline/${id}`, null, { params })
  },

  deleteTimelineEntry: (id: number): Promise<void> => {
    return request.delete(`/api/v1/timeline/${id}`)
  },
}

export const statsApi = {
  getOverview: (): Promise<OverviewStats> => {
    return request.get('/api/v1/stats/overview')
  },

  getWeeklyStats: (weeks?: number): Promise<WeeklyStats> => {
    return request.get('/api/v1/stats/weekly', {
      params: weeks ? { weeks } : undefined
    })
  },

  getMonthlyStats: (months?: number): Promise<MonthlyStats> => {
    return request.get('/api/v1/stats/monthly', {
      params: months ? { months } : undefined
    })
  },

  getCategoryStats: (): Promise<CategoryStats> => {
    return request.get('/api/v1/stats/categories')
  },

  getTimeDistribution: (weeks?: number): Promise<TimeDistribution> => {
    return request.get('/api/v1/stats/time-distribution', {
      params: weeks ? { weeks } : undefined
    })
  },

  getUrgencyImpactAnalysis: (): Promise<UrgencyImpactAnalysis> => {
    return request.get('/api/v1/stats/urgency-impact-analysis')
  },
}

export const searchApi = {
  searchIssues: (params?: {
    query?: string
    status?: string[]
    category?: string
    urgency?: string[]
    impact?: string[]
    tags?: string[]
    assigned_to?: string
    reporter?: string
    priority_min?: number
    priority_max?: number
    created_from?: string
    created_to?: string
    resolved_from?: string
    resolved_to?: string
    has_blockers?: boolean
    has_attachments?: boolean
    has_comments?: boolean
    sort_by?: string
    sort_order?: string
    skip?: number
    limit?: number
  }): Promise<IssueListResponse> => {
    return request.get('/api/v1/search/issues', { params })
  },

  quickSearch: (q: string, limit?: number): Promise<QuickSearchResult> => {
    return request.get('/api/v1/search/quick', {
      params: { q, limit }
    })
  },

  getAvailableFilters: (): Promise<AvailableFilters> => {
    return request.get('/api/v1/search/filters')
  },
}

export const exportApi = {
  exportIssuesJSON: (params?: {
    status?: string[]
    category?: string
    urgency?: string[]
    impact?: string[]
    tags?: string[]
    assigned_to?: string
    reporter?: string
  }): Promise<any> => {
    return request.get('/api/v1/export/issues/json', { params })
  },

  exportIssuesCSV: (params?: {
    status?: string[]
    category?: string
    urgency?: string[]
    impact?: string[]
    tags?: string[]
    assigned_to?: string
    reporter?: string
  }): Promise<Blob> => {
    return request.get('/api/v1/export/issues/csv', {
      params,
      responseType: 'blob'
    })
  },

  exportTimelineJSON: (params?: {
    weeks?: number
    months?: number
    entry_type?: string
  }): Promise<any> => {
    return request.get('/api/v1/export/timeline/json', { params })
  },

  exportTimelineCSV: (params?: {
    weeks?: number
    months?: number
    entry_type?: string
  }): Promise<Blob> => {
    return request.get('/api/v1/export/timeline/csv', {
      params,
      responseType: 'blob'
    })
  },

  exportStatsJSON: (): Promise<any> => {
    return request.get('/api/v1/export/stats/json')
  },
}

export const getOverview = statsApi.getOverview
export const getPrioritizedIssues = issuesApi.getPrioritizedIssues

export default {
  issues: issuesApi,
  comments: commentsApi,
  attachments: attachmentsApi,
  blockers: blockersApi,
  timeline: timelineApi,
  stats: statsApi,
  search: searchApi,
  export: exportApi,
}
