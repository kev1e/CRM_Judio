// Public surface of the API contract. Everything here is generated from the
// OpenAPI schema exported by apps/api.
export type * from "./generated/types.gen";

/** Paths of the endpoints, kept next to their types so callers do not hard-code strings. */
export const API_PATHS = {
  health: "/api/v1/health",
  ready: "/api/v1/ready",
  login: "/api/v1/auth/login",
  loginComplete: "/api/v1/auth/login/complete",
  me: "/api/v1/auth/me",
  myPassword: "/api/v1/auth/me/password",
  myAvatar: "/api/v1/auth/me/avatar",
  avatars: "/api/v1/avatars",
  logout: "/api/v1/auth/logout",
  passwordSetup: "/api/v1/auth/password/setup",
  users: "/api/v1/users",
  departments: "/api/v1/departments",
  structure: "/api/v1/structure",
  structureHead: "/api/v1/structure/head",
  projects: "/api/v1/projects",
  projectCandidates: "/api/v1/project-candidates",
  projectInvitations: "/api/v1/project-invitations",
  requestTemplates: "/api/v1/request-templates",
  requestForms: "/api/v1/request-forms",
  requests: "/api/v1/requests",
  tasks: "/api/v1/tasks",
  employeeStatistics: "/api/v1/statistics/employees",
  bonuses: "/api/v1/bonuses",
  bonusViewers: "/api/v1/bonuses/viewers",
  daysOff: "/api/v1/days-off",
  daysOffSubstitute: "/api/v1/days-off/substitute",
  taskStatuses: "/api/v1/task-statuses",
  taskDepartments: "/api/v1/task-departments",
  workflowStatuses: "/api/v1/workflow/statuses",
  workflowOrder: "/api/v1/workflow/order",
  taskProjects: "/api/v1/task-projects",
  taskAssignees: "/api/v1/task-assignees",
} as const satisfies Record<string, `/api/v${number}/${string}`>;
