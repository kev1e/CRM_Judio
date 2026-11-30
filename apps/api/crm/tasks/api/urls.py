from django.urls import path

from crm.tasks.api import attachment_views, views, workflow_views

urlpatterns = [
    path("task-statuses", views.StatusListView.as_view(), name="task-statuses"),
    path("task-departments", views.TaskDepartmentsView.as_view(), name="task-departments"),
    path("task-projects", views.TaskProjectsView.as_view(), name="task-projects"),
    path("task-assignees", views.TaskAssigneesView.as_view(), name="task-assignees"),
    path(
        "statistics/employees",
        views.EmployeeStatisticsView.as_view(),
        name="statistics-employees",
    ),
    path("tasks", views.TaskCollectionView.as_view(), name="tasks"),
    path("tasks/<uuid:task_id>", views.TaskView.as_view(), name="task"),
    path(
        "tasks/<uuid:task_id>/transitions",
        views.TaskTransitionView.as_view(),
        name="task-transitions",
    ),
    path("tasks/<uuid:task_id>/archive", views.TaskArchiveView.as_view(), name="task-archive"),
    path("tasks/<uuid:task_id>/reopen", views.TaskReopenView.as_view(), name="task-reopen"),
    path("tasks/<uuid:task_id>/trash", views.TaskTrashView.as_view(), name="task-trash"),
    path("tasks/<uuid:task_id>/restore", views.TaskRestoreView.as_view(), name="task-restore"),
    path(
        "tasks/<uuid:task_id>/checkpoints",
        views.TaskCheckpointsView.as_view(),
        name="task-checkpoints",
    ),
    path(
        "tasks/<uuid:task_id>/checkpoints/<uuid:checkpoint_id>",
        views.TaskCheckpointView.as_view(),
        name="task-checkpoint",
    ),
    path("tasks/<uuid:task_id>/comments", views.TaskCommentsView.as_view(), name="task-comments"),
    path(
        "tasks/<uuid:task_id>/comments/<uuid:comment_id>",
        views.TaskCommentView.as_view(),
        name="task-comment",
    ),
    path(
        "tasks/<uuid:task_id>/attachments",
        attachment_views.TaskAttachmentsView.as_view(),
        name="task-attachments",
    ),
    path(
        "tasks/<uuid:task_id>/attachments/<uuid:attachment_id>",
        attachment_views.TaskAttachmentView.as_view(),
        name="task-attachment",
    ),
    path("workflow/statuses", workflow_views.WorkflowView.as_view(), name="workflow"),
    path("workflow/order", workflow_views.WorkflowOrderView.as_view(), name="workflow-order"),
    path(
        "workflow/statuses/<uuid:status_id>",
        workflow_views.WorkflowStatusView.as_view(),
        name="workflow-status",
    ),
    path(
        "workflow/statuses/<uuid:status_id>/retire",
        workflow_views.WorkflowRetireView.as_view(),
        name="workflow-retire",
    ),
    path(
        "workflow/statuses/<uuid:status_id>/restore",
        workflow_views.WorkflowRestoreView.as_view(),
        name="workflow-restore",
    ),
]
