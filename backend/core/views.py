from django.db import connection
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import MediaAsset
from .permissions import IsStaffUser
from .uploads import IMAGE_EXT, make_webp_thumb, validate_upload


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return Response({"ok": True})


@api_view(["POST"])
@permission_classes([IsStaffUser])
@parser_classes([MultiPartParser])
def upload_asset(request):
    f = request.FILES.get("file")
    validate_upload(f, IMAGE_EXT)
    asset = MediaAsset(file=f, kind=request.data.get("kind", ""), uploaded_by=request.user)
    asset.thumb = make_webp_thumb(f)
    asset.save()
    return Response({"id": asset.id, "url": asset.file.url, "thumb": asset.thumb.url if asset.thumb else asset.file.url})
