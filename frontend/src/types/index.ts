export type IssueStatus = 'pending' | 'in_progress' | 'blocked' | 'resolved' | 'closed'

export type UrgencyLevel = 'low' | 'medium' | 'high' | 'critical'

export type ImpactScope = 'individual' | 'team' | 'project' | 'organization'

export interface Issue {
  id: number
  title: string
  description: string | null
  category: string | null
  tags: string[]
  urgency: UrgencyLevel
  impact: ImpactScope
  cost_estimate: number
  status: IssueStatus
  priority_score: number
  created_at: string
  updated_at: string
  resolved_at: string | null
  estimated_hours: number | null
  actual_hours: number | null
  assigned_to: string | null
  reporter: string | null
}

export interface PriorityIssue {
  id: number
  title: string
  priority_score: number
  urgency: UrgencyLevel
  impact: ImpactScope
  cost_estimate: number
  status: IssueStatus
  is_blocked: boolean
  has_blockers: boolean
  is_blocking_others: boolean
}

export interface IssueListResponse {
  items: Issue[]
  total: number
  skip: number
  limit: number
}

export interface Comment {
  id: number
  issue_id: number
  parent_id: number | null
  content: string
  created_by: string | null
  created_at: string
  updated_at: string
  is_resolved: number
  resolved_at: string | null
  resolved_by: string | null
  metadata: Record<string, any>
  replies: Comment[]
}

export interface CommentListResponse {
  items: Comment[]
  total: number
}

export interface Attachment {
  id: number
  issue_id: number
  filename: string
  original_filename: string
  file_size: number
  file_type: string | null
  description: string | null
  uploaded_by: string | null
  created_at: string
}

export interface AttachmentListResponse {
  items: Attachment[]
  total: number
}

export interface Blocker {
  id: number
  issue_id: number
  blocked_issue_id: number
  reason: string | null
  created_at: string
  issue_title: string | null
  blocked_issue_title: string | null
}

export interface BlockerChain {
  issue_id: number
  issue_title: string
  status: IssueStatus
  direct_blockers_count: number
  total_blockers_chain: number
  critical_issues: {
    issue_id: number
    title: string | null
    reason: string | null
    status: IssueStatus | null
  }[]
  blocker_chain: {
    id: number
    issue_id: number
    blocked_issue_id: number
    reason: string | null
    issue_title: string | null
    blocked_title: string | null
  }[]
}

export interface TimelineEntry {
  id: number
  issue_id: number
  entry_type: string
  title: string
  content: string | null
  duration_hours: number
  improvement: string | null
  metadata: Record<string, any>
  created_by: string | null
  created_at: string
}

export interface TimelineListResponse {
  items: TimelineEntry[]
  total: number
  skip: number
  limit: number
}

export interface OverviewStats {
  total_issues: number
  by_status: Record<IssueStatus, number>
  critical_issues: number
  blocker_relationships: number
  today_resolved: number
  completion_rate: number
  avg_resolution_hours: number
  total_actual_hours: number
  total_estimated_hours: number
}

export interface WeeklyStats {
  period_weeks: number
  start_date: string
  end_date: string
  weekly_data: {
    week_number: number
    start_date: string
    end_date: string
    issues_created: number
    issues_resolved: number
    total_hours_spent: number
  }[]
}

export interface MonthlyStats {
  period_months: number
  start_date: string
  end_date: string
  monthly_data: {
    month_number: number
    start_date: string
    end_date: string
    issues_created: number
    issues_resolved: number
    total_hours_spent: number
    avg_hours_per_issue: number
  }[]
}

export interface CategoryStats {
  categories: {
    category: string
    total: number
    pending: number
    resolved: number
    avg_priority: number
    avg_resolution_hours: number
  }[]
}

export interface TimeDistribution {
  period_weeks: number
  total_issues_analyzed: number
  time_distribution: {
    bucket: string
    count: number
    percentage: number
  }[]
}

export interface UrgencyImpactAnalysis {
  by_urgency: Record<string, number>
  by_impact: Record<string, number>
  urgency_impact_matrix: {
    urgency: string
    impact: string
    count: number
    avg_priority: number
  }[]
}

export interface QuickSearchResult {
  query: string
  results: {
    id: number
    title: string
    status: IssueStatus
    priority_score: number
    urgency: UrgencyLevel
    has_blockers: boolean
  }[]
  count: number
}

export interface AvailableFilters {
  statuses: {
    value: string
    label: string
  }[]
  urgencies: {
    value: string
    label: string
  }[]
  impacts: {
    value: string
    label: string
  }[]
  categories: string[]
  assignees: string[]
  reporters: string[]
  tags: string[]
}

export interface CreateIssueParams {
  title: string
  description?: string
  category?: string
  tags?: string[]
  urgency?: UrgencyLevel
  impact?: ImpactScope
  cost_estimate?: number
  assigned_to?: string
  reporter?: string
  estimated_hours?: number
}

export interface UpdateIssueParams {
  title?: string
  description?: string
  category?: string
  tags?: string[]
  urgency?: UrgencyLevel
  impact?: ImpactScope
  cost_estimate?: number
  status?: IssueStatus
  assigned_to?: string
  reporter?: string
  estimated_hours?: number
  actual_hours?: number
}

export interface CreateCommentParams {
  issue_id: number
  content: string
  created_by?: string
  parent_id?: number
}

export interface UpdateCommentParams {
  content?: string
}

export interface UploadAttachmentParams {
  issue_id: number
  file: File
  description?: string
  uploaded_by?: string
}
