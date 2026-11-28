import csv
from datetime import datetime

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import require_editor
from .models import Article, ArticleRevision, ArticleStatus, Section
from .serializers import ArticleRevisionSerializer, ArticleSerializer, SectionSerializer
from .services import (
    add_article_comment,
    approve_article,
    approve_revision,
    archive_section,
    assign_writer_to_article,
    assign_writer_to_section,
    create_article,
    create_section,
    dashboard_metrics_for,
    dismiss_overdue_alert,
    edit_article,
    edit_revision,
    my_articles_for,
    open_revision,
    overdue_articles_for,
    publish_article,
    publish_revision,
    remove_writer_from_article,
    remove_writer_from_section,
    require_can_view_article,
    require_can_view_section,
    restore_section,
    schedule_article,
    schedule_revision,
    submit_article,
    submit_revision,
    unpublish_article,
    unpublish_revision,
    update_section,
    visible_articles_for,
    visible_sections_for,
)


def service_error(exc):
    if isinstance(exc, ValidationError):
        detail = "; ".join(exc.messages)
    else:
        detail = str(exc)
    return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)


def parse_schedule(data):
    value = data.get("scheduled_for")
    if not value:
        return None
    parsed = parse_datetime(str(value).replace("Z", "+00:00"))
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(str(value))
        except ValueError:
            parsed = None
    if parsed is None:
        raise ValidationError("Enter a valid ISO-8601 publish time.")
    return parsed


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_view(request):
    if request.user.is_admin:
        return Response({"user": request.user.full_name, "dashboard": None})
    return Response(dashboard_metrics_for(request.user))


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def section_list_create_view(request):
    if request.method == "GET":
        include_archived = request.user.is_editor and request.query_params.get("show_archived") == "1"
        sections = visible_sections_for(request.user, include_archived=include_archived)
        return Response(SectionSerializer(sections, many=True).data)
    if not request.user.is_editor:
        raise PermissionDenied("Only editors can create sections.")
    try:
        owning_editor = User.objects.get(pk=request.data.get("owning_editor_id"), role=User.Role.EDITOR)
        section = create_section(
            actor=request.user,
            name=request.data.get("name", ""),
            description=request.data.get("description", ""),
            owning_editor=owning_editor,
        )
    except User.DoesNotExist:
        return Response({"detail": "Owning editor not found."}, status=status.HTTP_400_BAD_REQUEST)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(SectionSerializer(section).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def section_detail_view(request, pk):
    section = get_object_or_404(Section.objects.select_related("owning_editor").prefetch_related("assignments__writer"), pk=pk)
    try:
        require_can_view_section(request.user, section)
        if request.method == "PATCH":
            require_editor(request.user)
            owning_editor = section.owning_editor
            if request.data.get("owning_editor_id") is not None:
                owning_editor = User.objects.get(pk=request.data["owning_editor_id"], role=User.Role.EDITOR)
            section = update_section(
                actor=request.user,
                section=section,
                name=request.data.get("name", section.name),
                description=request.data.get("description", section.description),
                owning_editor=owning_editor,
            )
    except User.DoesNotExist:
        return Response({"detail": "Owning editor not found."}, status=status.HTTP_400_BAD_REQUEST)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(SectionSerializer(section).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def section_archive_view(request, pk):
    section = get_object_or_404(Section, pk=pk)
    try:
        archive_section(actor=request.user, section=section)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(SectionSerializer(section).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def section_restore_view(request, pk):
    section = get_object_or_404(Section, pk=pk)
    try:
        restore_section(actor=request.user, section=section)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(SectionSerializer(section).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def section_writers_view(request, pk):
    section = get_object_or_404(Section, pk=pk)
    try:
        writer = User.objects.get(pk=request.data.get("writer_id"), role=User.Role.WRITER)
        assign_writer_to_section(actor=request.user, section=section, writer=writer)
    except User.DoesNotExist:
        return Response({"detail": "Writer not found."}, status=status.HTTP_400_BAD_REQUEST)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(SectionSerializer(section).data)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def section_writer_detail_view(request, pk, writer_id):
    section = get_object_or_404(Section, pk=pk)
    writer = get_object_or_404(User, pk=writer_id)
    try:
        remove_writer_from_section(actor=request.user, section=section, writer=writer)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response({"detail": "Writer removed."})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def article_list_create_view(request):
    if request.method == "GET":
        articles = visible_articles_for(request.user)
        query = request.query_params.get("q", "").strip()
        if query:
            articles = articles.filter(Q(title__icontains=query) | Q(body__icontains=query))
        section_id = request.query_params.get("section")
        status_filter = request.query_params.get("status")
        author_id = request.query_params.get("author")
        if section_id:
            articles = articles.filter(section_id=section_id)
        if status_filter in ArticleStatus.values:
            articles = articles.filter(status=status_filter)
        if author_id:
            articles = articles.filter(author_id=author_id)
        sort = request.query_params.get("sort", "updated")
        articles = articles.order_by("status", "-updated_at", "-id") if sort == "status" else articles.order_by("-updated_at", "-id")
        return Response(ArticleSerializer(articles, many=True).data)
    try:
        section = Section.objects.get(pk=request.data.get("section_id"))
        article = create_article(
            actor=request.user,
            section=section,
            title=request.data.get("title", ""),
            body=request.data.get("body", ""),
        )
    except Section.DoesNotExist:
        return Response({"detail": "Section not found."}, status=status.HTTP_400_BAD_REQUEST)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_articles_view(request):
    return Response(ArticleSerializer(my_articles_for(request.user), many=True).data)


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def article_detail_view(request, pk):
    article = get_object_or_404(Article.objects.select_related("section", "author", "approved_by"), pk=pk)
    try:
        require_can_view_article(request.user, article)
        if request.method == "PATCH":
            article = edit_article(
                actor=request.user,
                article=article,
                title=request.data.get("title", article.title),
                body=request.data.get("body", article.body),
            )
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def article_writers_view(request, pk):
    article = get_object_or_404(Article.objects.select_related("section", "author"), pk=pk)
    try:
        writer = User.objects.get(pk=request.data.get("writer_id"), role=User.Role.WRITER)
        assign_writer_to_article(actor=request.user, article=article, writer=writer)
    except User.DoesNotExist:
        return Response({"detail": "Writer not found."}, status=status.HTTP_400_BAD_REQUEST)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def article_writer_detail_view(request, pk, writer_id):
    article = get_object_or_404(Article, pk=pk)
    writer = get_object_or_404(User, pk=writer_id)
    try:
        remove_writer_from_article(actor=request.user, article=article, writer=writer)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response({"detail": "Writer removed."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def article_submit_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    try:
        article = submit_article(actor=request.user, article=article)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def article_approve_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    try:
        article = approve_article(actor=request.user, article=article)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def article_schedule_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    try:
        article = schedule_article(
            actor=request.user,
            article=article,
            scheduled_for=parse_schedule(request.data),
        )
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def article_publish_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    try:
        article = publish_article(actor=request.user, article=article)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def article_unpublish_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    try:
        article = unpublish_article(actor=request.user, article=article)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleSerializer(article).data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def article_comments_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if request.method == "GET":
        try:
            require_can_view_article(request.user, article)
        except PermissionDenied as exc:
            return service_error(exc)
        comments = article.comments.select_related("author").all()
        return Response([
            {
                "id": comment.pk,
                "body": comment.body,
                "author": {"id": comment.author_id, "full_name": comment.author.full_name},
                "created_at": comment.created_at,
            }
            for comment in comments
        ])
    try:
        comment = add_article_comment(
            actor=request.user,
            article=article,
            body=request.data.get("body", ""),
        )
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response({
        "id": comment.pk,
        "body": comment.body,
        "author": {"id": comment.author_id, "full_name": comment.author.full_name},
        "created_at": comment.created_at,
    }, status=status.HTTP_201_CREATED)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def article_revisions_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if request.method == "GET":
        return Response(ArticleRevisionSerializer(article.revisions.select_related("created_by", "approved_by"), many=True).data)
    try:
        revision = open_revision(
            actor=request.user,
            article=article,
            title=request.data.get("title", ""),
            body=request.data.get("body", ""),
        )
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleRevisionSerializer(revision).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def revision_detail_view(request, pk, rev_pk):
    article = get_object_or_404(Article, pk=pk)
    revision = get_object_or_404(ArticleRevision, pk=rev_pk, article=article)
    if request.method == "PATCH":
        try:
            revision = edit_revision(
                actor=request.user,
                revision=revision,
                title=request.data.get("title", revision.title),
                body=request.data.get("body", revision.body),
            )
        except (ValidationError, PermissionDenied) as exc:
            return service_error(exc)
    return Response(ArticleRevisionSerializer(revision).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def revision_submit_view(request, pk, rev_pk):
    revision = get_object_or_404(ArticleRevision, pk=rev_pk, article_id=pk)
    try:
        revision = submit_revision(actor=request.user, revision=revision)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleRevisionSerializer(revision).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def revision_approve_view(request, pk, rev_pk):
    revision = get_object_or_404(ArticleRevision, pk=rev_pk, article_id=pk)
    try:
        revision = approve_revision(actor=request.user, revision=revision)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleRevisionSerializer(revision).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def revision_schedule_view(request, pk, rev_pk):
    revision = get_object_or_404(ArticleRevision, pk=rev_pk, article_id=pk)
    try:
        revision = schedule_revision(actor=request.user, revision=revision, scheduled_for=parse_schedule(request.data))
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleRevisionSerializer(revision).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def revision_publish_view(request, pk, rev_pk):
    revision = get_object_or_404(ArticleRevision, pk=rev_pk, article_id=pk)
    try:
        revision = publish_revision(actor=request.user, revision=revision)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleRevisionSerializer(revision).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def revision_unpublish_view(request, pk, rev_pk):
    revision = get_object_or_404(ArticleRevision, pk=rev_pk, article_id=pk)
    try:
        revision = unpublish_revision(actor=request.user, revision=revision)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response(ArticleRevisionSerializer(revision).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def overdue_articles_view(request):
    if not request.user.is_editor:
        raise PermissionDenied("Only editors can view overdue alerts.")
    return Response(ArticleSerializer(overdue_articles_for(request.user), many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def overdue_dismiss_view(request, pk):
    article = get_object_or_404(Article, pk=pk)
    try:
        dismiss_overdue_alert(actor=request.user, article=article)
    except (ValidationError, PermissionDenied) as exc:
        return service_error(exc)
    return Response({"detail": "Overdue alert dismissed."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def calendar_csv_view(request):
    rows = visible_articles_for(request.user).filter(
        status__in=[ArticleStatus.SCHEDULED, ArticleStatus.PUBLISHED]
    ).order_by("section__name", "scheduled_for", "published_at", "title")
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="editorial-calendar.csv"'
    writer = csv.writer(response)
    writer.writerow(["Article", "Section", "Author", "Status", "Publish time"])
    for article in rows:
        writer.writerow([
            article.title,
            article.section.name,
            article.author.full_name,
            article.get_status_display(),
            article.publish_time.isoformat() if article.publish_time else "",
        ])
    return response
