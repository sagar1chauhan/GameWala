from django.core.validators import RegexValidator
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.india import normalize_phone
from core.throttles import PublicThrottle
from core.uploads import IMAGE_EXT, validate_upload
from core.viewsets import GWModelViewSet

from .models import FAQ, Banner, ContactMessage, HomeSection, Page, Testimonial, Theme


def _abs(request, f):
    return request.build_absolute_uri(f.url) if f else None


class BannerSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    mobile_image_url = serializers.SerializerMethodField()

    class Meta:
        model = Banner
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        extra_kwargs = {"image": {"required": False}, "mobile_image": {"required": False}}

    def get_image_url(self, o):
        return _abs(self.context["request"], o.image)

    def get_mobile_image_url(self, o):
        return _abs(self.context["request"], o.mobile_image)


def simple(model_cls, excl=None):
    meta = type("Meta", (), {"model": model_cls, "exclude": excl} if excl else {"model": model_cls, "fields": "__all__"})
    return type(f"{model_cls.__name__}Serializer", (serializers.ModelSerializer,), {"Meta": meta})


SOFT_EXCL = ["deleted_at", "deleted_by", "delete_reason"]


class BannerViewSet(GWModelViewSet):
    module = "cms"
    queryset = Banner.objects.all()
    serializer_class = BannerSerializer
    search_fields = ["title", "subtitle"]
    filterset_fields = ["position", "is_active"]
    scope_fields = ()
    parser_classes = [JSONParser, MultiPartParser]
    ordering = ["position", "sort_order"]

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser])
    def upload(self, request, pk=None):
        b = self.get_object()
        field = "mobile_image" if request.data.get("field") == "mobile_image" else "image"
        f = request.FILES.get("file")
        validate_upload(f, IMAGE_EXT)
        setattr(b, field, f)
        b.save(update_fields=[field])
        return Response(BannerSerializer(b, context={"request": request}).data)


class _ConfigViewSet(GWModelViewSet):
    """Configuration rows (not business data) are deleted directly."""

    module = "cms"
    scope_fields = ()

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if hasattr(obj, "soft_delete"):
            return super().destroy(request, *args, **kwargs)
        obj.delete()
        return Response(status=204)


class HomeSectionViewSet(_ConfigViewSet):
    queryset = HomeSection.objects.all()
    serializer_class = simple(HomeSection)
    ordering = ["sort_order"]
    pagination_class = None


class PageViewSet(_ConfigViewSet):
    queryset = Page.objects.all()
    serializer_class = simple(Page, SOFT_EXCL)
    search_fields = ["title", "slug", "body"]


class FAQViewSet(_ConfigViewSet):
    queryset = FAQ.objects.all()
    serializer_class = simple(FAQ)
    search_fields = ["question", "answer"]
    ordering = ["sort_order"]


class TestimonialViewSet(_ConfigViewSet):
    queryset = Testimonial.objects.all()
    serializer_class = simple(Testimonial)
    search_fields = ["name", "text"]


HEX = r"^#[0-9a-fA-F]{6}$"
THEME_COLORS = ["bg", "panel", "line", "text", "muted", "accent", "accent2"]


class ThemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Theme
        fields = "__all__"
        extra_kwargs = {k: {"validators": [RegexValidator(HEX, "Use a colour like #8b5cf6")]} for k in THEME_COLORS}


class ThemeViewSet(_ConfigViewSet):
    queryset = Theme.objects.all()
    serializer_class = ThemeSerializer
    search_fields = ["name"]
    ordering = ["sort_order"]


class ContactMessageViewSet(_ConfigViewSet):
    queryset = ContactMessage.objects.all()
    serializer_class = simple(ContactMessage)
    search_fields = ["name", "phone", "email", "message"]
    filterset_fields = ["status"]


# ---------------------------------------------------------------- public
@api_view(["GET"])
@permission_classes([AllowAny])
def home(request):
    from catalog.models import Brand, Category
    from catalog.public_views import _cards, public_products

    now = timezone.now()
    banners = Banner.objects.filter(is_active=True).filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now)).filter(
        Q(ends_at__isnull=True) | Q(ends_at__gte=now))
    sections = []
    for s in HomeSection.objects.filter(is_active=True):
        limit = int((s.config or {}).get("limit", 8))
        item = {"id": s.id, "type": s.type, "title": s.title, "subtitle": s.subtitle, "config": s.config}
        if s.type == "hero":
            item["banners"] = BannerSerializer(banners.filter(position="hero"), many=True, context={"request": request}).data
        elif s.type == "category_tiles":
            ids = (s.config or {}).get("category_ids")
            cats = Category.objects.filter(is_active=True, parent__isnull=True) if not ids else Category.objects.filter(id__in=ids)
            item["categories"] = [{"name": c.name, "slug": c.slug, "icon": c.icon, "image": _abs(request, c.image),
                                   "description": c.description,
                                   "in_stock": public_products().filter(Q(category=c) | Q(category__parent=c), stock_qty__gt=0).count()}
                                  for c in cats[:12]]
        elif s.type == "featured":
            item["products"] = _cards(request, public_products().filter(is_featured=True)[:limit])
        elif s.type == "new":
            item["products"] = _cards(request, public_products().order_by("-id")[:limit])
        elif s.type == "deals":
            item["products"] = _cards(request, public_products().filter(is_deal=True)[:limit])
            ends = [p.deal_ends_at for p in public_products().filter(is_deal=True, deal_ends_at__gte=now)[:1]]
            item["ends_at"] = ends[0] if ends else None
            item["offers"] = BannerSerializer(banners.filter(position="offer"), many=True, context={"request": request}).data
        elif s.type == "collection":
            item["products"] = _cards(request, public_products().filter(collections__slug=(s.config or {}).get("collection", ""))[:limit])
        elif s.type == "brands":
            item["brands"] = [{"name": b.name, "slug": b.slug, "logo": _abs(request, b.logo)} for b in Brand.objects.filter(is_active=True)[:20]]
        elif s.type == "testimonials":
            active = Testimonial.objects.filter(is_active=True)
            item["testimonials"] = list(active.values("name", "text", "rating", "location")[:10])
            agg = active.aggregate(avg=Avg("rating"), n=Count("id"))
            item["rating_avg"] = round(float(agg["avg"]), 1) if agg["avg"] else None
            item["rating_count"] = agg["n"]
        sections.append(item)
    return Response({"sections": sections})


@api_view(["GET"])
@permission_classes([AllowAny])
def page(request, slug):
    p = get_object_or_404(Page, slug=slug, is_active=True)
    return Response({"title": p.title, "body": p.body, "slug": p.slug, "seo_description": p.seo_description,
                     "updated_at": p.updated_at})


@api_view(["GET"])
@permission_classes([AllowAny])
def footer_pages(request):
    return Response(list(Page.objects.filter(is_active=True, show_in_footer=True).values("title", "slug")))


@api_view(["GET"])
@permission_classes([AllowAny])
def faqs(request):
    return Response(list(FAQ.objects.filter(is_active=True).values("question", "answer", "category")))


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def contact(request):
    d = request.data
    name, msg = (d.get("name") or "").strip(), (d.get("message") or "").strip()
    phone = normalize_phone(d.get("phone", ""))
    if not name or not msg:
        return Response({"detail": "Name and message are required."}, status=400)
    if d.get("phone") and not phone:
        return Response({"detail": "Enter a valid mobile number."}, status=400)
    ContactMessage.objects.create(name=name[:120], phone=phone, email=(d.get("email") or "")[:254],
                                  subject=(d.get("subject") or "")[:150], message=msg[:5000])
    return Response({"ok": True, "message": "Thanks! We will get back to you soon."}, status=201)


@api_view(["GET"])
@permission_classes([AllowAny])
def themes(request):
    rows = list(Theme.objects.filter(is_active=True).values("id", "name", "mode", "is_default", *THEME_COLORS))
    return Response(rows)