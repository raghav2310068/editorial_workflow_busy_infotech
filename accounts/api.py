from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.middleware.csrf import get_token
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import EditorPromotionRequest, Notification, User
from .serializers import NotificationSerializer, UserSerializer
from .services import approve_editor_promotion, request_editor_promotion


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    email = request.data.get("email") or request.data.get("username")
    password = request.data.get("password")
    user = authenticate(request, username=email, password=password)
    if user is None:
        return Response({"detail": "Invalid email or password."}, status=status.HTTP_400_BAD_REQUEST)
    login(request, user)
    get_token(request)
    return Response(UserSerializer(user).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    logout(request)
    get_token(request)
    return Response({"detail": "Logged out."})


@api_view(["POST"])
@permission_classes([AllowAny])
def signup_view(request):
    if request.user.is_authenticated:
        return Response({"detail": "Already authenticated."}, status=status.HTTP_400_BAD_REQUEST)
    full_name = str(request.data.get("full_name", "")).strip()
    email = str(request.data.get("email", "")).strip()
    password = str(request.data.get("password", ""))
    password_confirm = str(request.data.get("password_confirm", password))
    if not full_name or not email or not password:
        return Response({"detail": "full_name, email, and password are required."}, status=status.HTTP_400_BAD_REQUEST)
    if len(full_name) > 150:
        return Response({"detail": "Full name must be 150 characters or fewer."}, status=status.HTTP_400_BAD_REQUEST)
    if password != password_confirm:
        return Response({"detail": "Passwords do not match."}, status=status.HTTP_400_BAD_REQUEST)
    try:
        validate_email(email)
        validate_password(password, user=User(email=email, full_name=full_name))
    except ValidationError as exc:
        return Response({"detail": "; ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
    if User.objects.filter(email__iexact=email).exists():
        return Response({"detail": "An account with this email already exists."}, status=status.HTTP_400_BAD_REQUEST)
    user = User.objects.create_user(email=email, password=password, full_name=full_name, role=User.Role.WRITER)
    login(request, user)
    get_token(request)
    return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    get_token(request)
    return Response(UserSerializer(request.user).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def team_view(request):
    if not request.user.is_editor:
        raise PermissionDenied("Only editors can view the team.")
    promotions = EditorPromotionRequest.objects.filter(status=EditorPromotionRequest.Status.PENDING).select_related(
        "writer", "requested_by"
    ).prefetch_related("approvals")
    return Response({
        "users": UserSerializer(User.objects.all(), many=True).data,
        "promotions": [
            {
                "id": item.pk,
                "writer": UserSerializer(item.writer).data,
                "requested_by": UserSerializer(item.requested_by).data,
                "status": item.status,
                "approval_count": item.approvals.count(),
            }
            for item in promotions
        ],
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def request_promotion_view(request, user_id):
    if not request.user.is_editor:
        raise PermissionDenied("Only editors can request promotions.")
    try:
        writer = User.objects.get(pk=user_id)
        promotion = request_editor_promotion(actor=request.user, writer=writer)
    except (User.DoesNotExist, ValidationError) as exc:
        detail = exc.message if isinstance(exc, ValidationError) else "User not found."
        return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)
    return Response({"id": promotion.pk, "status": promotion.status})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def approve_promotion_view(request, promotion_id):
    if not request.user.is_editor:
        raise PermissionDenied("Only editors can approve promotions.")
    try:
        promotion = EditorPromotionRequest.objects.select_related("writer").get(pk=promotion_id)
        promoted = approve_editor_promotion(actor=request.user, promotion=promotion)
    except EditorPromotionRequest.DoesNotExist:
        return Response({"detail": "Promotion not found."}, status=status.HTTP_404_NOT_FOUND)
    except ValidationError as exc:
        return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
    return Response({"id": promotion.pk, "promoted": promoted, "status": promotion.status})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def notifications_view(request):
    notifications = Notification.objects.filter(recipient=request.user)[:100]
    return Response(NotificationSerializer(notifications, many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def notification_read_view(request, notification_id):
    notification = Notification.objects.filter(pk=notification_id, recipient=request.user).first()
    if notification is None:
        return Response({"detail": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return Response(NotificationSerializer(notification).data)
