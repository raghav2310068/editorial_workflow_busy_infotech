from django.urls import path

from . import api

urlpatterns = [
    path("dashboard/", api.dashboard_view, name="api_dashboard"),
    path("sections/", api.section_list_create_view, name="api_sections"),
    path("sections/<int:pk>/", api.section_detail_view, name="api_section_detail"),
    path("sections/<int:pk>/archive/", api.section_archive_view, name="api_section_archive"),
    path("sections/<int:pk>/restore/", api.section_restore_view, name="api_section_restore"),
    path("sections/<int:pk>/writers/", api.section_writers_view, name="api_section_writers"),
    path("sections/<int:pk>/writers/<int:writer_id>/", api.section_writer_detail_view, name="api_section_writer_detail"),
    path("articles/", api.article_list_create_view, name="api_articles"),
    path("articles/mine/", api.my_articles_view, name="api_my_articles"),
    path("articles/calendar.csv", api.calendar_csv_view, name="api_calendar_csv"),
    path("articles/overdue/", api.overdue_articles_view, name="api_overdue_articles"),
    path("articles/overdue/<int:pk>/dismiss/", api.overdue_dismiss_view, name="api_overdue_dismiss"),
    path("articles/<int:pk>/", api.article_detail_view, name="api_article_detail"),
    path("articles/<int:pk>/writers/", api.article_writers_view, name="api_article_writers"),
    path("articles/<int:pk>/writers/<int:writer_id>/", api.article_writer_detail_view, name="api_article_writer_detail"),
    path("articles/<int:pk>/submit/", api.article_submit_view, name="api_article_submit"),
    path("articles/<int:pk>/approve/", api.article_approve_view, name="api_article_approve"),
    path("articles/<int:pk>/schedule/", api.article_schedule_view, name="api_article_schedule"),
    path("articles/<int:pk>/publish/", api.article_publish_view, name="api_article_publish"),
    path("articles/<int:pk>/unpublish/", api.article_unpublish_view, name="api_article_unpublish"),
    path("articles/<int:pk>/comments/", api.article_comments_view, name="api_article_comments"),
    path("articles/<int:pk>/revisions/", api.article_revisions_view, name="api_article_revisions"),
    path("articles/<int:pk>/revisions/<int:rev_pk>/", api.revision_detail_view, name="api_revision_detail"),
    path("articles/<int:pk>/revisions/<int:rev_pk>/submit/", api.revision_submit_view, name="api_revision_submit"),
    path("articles/<int:pk>/revisions/<int:rev_pk>/approve/", api.revision_approve_view, name="api_revision_approve"),
    path("articles/<int:pk>/revisions/<int:rev_pk>/schedule/", api.revision_schedule_view, name="api_revision_schedule"),
    path("articles/<int:pk>/revisions/<int:rev_pk>/publish/", api.revision_publish_view, name="api_revision_publish"),
    path("articles/<int:pk>/revisions/<int:rev_pk>/unpublish/", api.revision_unpublish_view, name="api_revision_unpublish"),
]
