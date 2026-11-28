"""Public storefront API (no login)."""
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.pagination import StandardPagination
from core.throttles import PublicThrottle

from .models import Brand, Category, GameTitle, Product, Review
from .serializers import PublicProductCardSerializer, PublicProductDetailSerializer


def public_products():
    return (Product.objects.filter(is_active=True)
            .filter(Q(category__isnull=True) | Q(category__is_active=True, category__deleted_at__isnull=True))
            .select_related("brand", "category").prefetch_related("images"))


def _cards(request, qs):
    return PublicProductCardSerializer(qs, many=True, context={"request": request}).data


@api_view(["GET"])
@permission_classes([AllowAny])
def category_tree(request):
    cats = list(Category.objects.filter(is_active=True).values("id", "name", "slug", "parent_id", "icon", "image",
                                                                   "show_in_menu", "description", "sort_order"))
    by_parent = {}
    for c in cats:
        c["image"] = request.build_absolute_uri("/media/" + c["image"]) if c["image"] else None
        by_parent.setdefault(c["parent_id"], []).append(c)

    def build(pid):
        return [{**c, "children": build(c["id"])} for c in sorted(by_parent.get(pid, []), key=lambda x: (x["sort_order"], x["name"]))]

    return Response(build(None))


@api_view(["GET"])
@permission_classes([AllowAny])
def product_list(request):
    p = request.query_params
    qs = public_products()
    cat = None
    if p.get("category"):
        cat = Category.objects.filter(slug=p["category"], is_active=True).first()
        if cat:
            qs = qs.filter(category_id__in=cat.descendant_ids())
        else:
            qs = qs.none()
    if p.get("q"):
        for word in p["q"].split()[:6]:
            qs = qs.filter(Q(name__icontains=word) | Q(platform__icontains=word) | Q(tags__icontains=word) |
                           Q(brand__name__icontains=word) | Q(sku__iexact=word))
    if p.get("brand"):
        qs = qs.filter(brand__slug__in=p["brand"].split(","))
    if p.get("platform"):
        qs = qs.filter(platform__in=p["platform"].split(","))
    if p.get("condition"):
        qs = qs.filter(condition__in=p["condition"].split(","))
    if p.get("min_price"):
        qs = qs.filter(price__gte=p["min_price"])
    if p.get("max_price"):
        qs = qs.filter(price__lte=p["max_price"])
    if p.get("in_stock") == "true":
        qs = qs.filter(stock_qty__gt=0)
    if p.get("discount") == "true":
        qs = qs.filter(mrp__gt=F("price"))
    if p.get("featured") == "true":
        qs = qs.filter(is_featured=True)
    if p.get("deals") == "true":
        qs = qs.filter(is_deal=True)
    if p.get("collection"):
        qs = qs.filter(collections__slug=p["collection"])
    sort = p.get("sort", "")
    qs = qs.order_by({"price_asc": "price", "price_desc": "-price", "newest": "-id", "rating": "-avg_rating",
                      "popular": "-view_count"}.get(sort, "-is_featured"), "-id")
    # facets for filter sidebar (computed before pagination)
    base = qs.order_by()
    facets = {
        "brands": list(base.exclude(brand__isnull=True).values("brand__slug", "brand__name").annotate(n=Count("id")).order_by("brand__name")),
        "platforms": list(base.exclude(platform="").values("platform").annotate(n=Count("id")).order_by("platform")),
        "conditions": list(base.values("condition").annotate(n=Count("id"))),
    }
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response(_cards(request, page))
    resp.data["facets"] = facets
    resp.data["category"] = {"name": cat.name, "slug": cat.slug, "description": cat.description,
                             "seo_title": cat.seo_title, "seo_description": cat.seo_description} if cat else None
    return resp


@api_view(["GET"])
@permission_classes([AllowAny])
def suggest(request):
    q = (request.query_params.get("q") or "").strip()
    if len(q) < 2:
        return Response({"products": [], "categories": []})
    prods = public_products().filter(Q(name__icontains=q) | Q(platform__icontains=q) | Q(sku__iexact=q))[:8]
    cats = Category.objects.filter(is_active=True, name__icontains=q).values("name", "slug")[:4]
    return Response({"products": _cards(request, prods), "categories": list(cats)})


@api_view(["GET"])
@permission_classes([AllowAny])
def product_detail(request, slug):
    prod = get_object_or_404(public_products().prefetch_related("variants"), slug=slug)
    Product.objects.filter(pk=prod.pk).update(view_count=F("view_count") + 1)
    data = PublicProductDetailSerializer(prod, context={"request": request}).data
    data["reviews"] = list(prod.reviews.filter(status="approved").values("name", "rating", "title", "body",
                                                                          "created_at", "verified_purchase")[:30])
    return Response(data)


@api_view(["GET"])
@permission_classes([AllowAny])
def recommendations(request, slug):
    from .recommend import recommend

    prod = get_object_or_404(public_products(), slug=slug)
    recent_ids = [int(x) for x in (request.query_params.get("recent") or "").split(",") if x.isdigit()][:12]
    rec = recommend(prod, recent_ids)
    return Response({k: _cards(request, v) for k, v in rec.items()})


@api_view(["GET"])
@permission_classes([AllowAny])
def by_ids(request):
    ids = [int(x) for x in (request.query_params.get("ids") or "").split(",") if x.isdigit()][:50]
    qs = public_products().filter(id__in=ids)
    order = {pid: i for i, pid in enumerate(ids)}
    return Response(sorted(_cards(request, qs), key=lambda c: order.get(c["id"], 0)))


@api_view(["GET"])
@permission_classes([AllowAny])
def brands(request):
    return Response(list(Brand.objects.filter(is_active=True).values("id", "name", "slug", "logo")))


@api_view(["GET"])
@permission_classes([AllowAny])
def game_lists(request):
    platform = request.query_params.get("platform")
    q = request.query_params.get("q", "").strip()
    platforms = list(GameTitle.objects.values("platform").annotate(n=Count("id")).order_by("platform"))
    qs = GameTitle.objects.all()
    if platform:
        qs = qs.filter(platform=platform)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(genre__icontains=q))
    pager = StandardPagination()
    page = pager.paginate_queryset(qs.order_by("title"), request)
    resp = pager.get_paginated_response([
        {"id": g.id, "title": g.title, "platform": g.platform, "genre": g.genre, "region": g.region,
         "price_note": g.price_note, "available": g.available, "product_slug": g.product.slug if g.product_id else None}
        for g in page])
    resp.data["platforms"] = platforms
    return resp


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def submit_review(request, slug):
    prod = get_object_or_404(public_products(), slug=slug)
    try:
        rating = int(request.data.get("rating"))
    except (TypeError, ValueError):
        rating = 0
    if not 1 <= rating <= 5:
        return Response({"detail": "Choose a rating from 1 to 5."}, status=400)
    name = (request.data.get("name") or "").strip()[:120]
    user = request.user if request.user.is_authenticated else None
    if not name:
        name = (user.get_full_name() if user else "") or "Customer"
    verified = False
    if user and user.is_customer and hasattr(user, "customer_profile"):
        from billing.models import InvoiceItem

        verified = InvoiceItem.objects.filter(invoice__customer=user.customer_profile, product=prod).exists()
    Review.objects.create(product=prod, user=user, name=name, rating=rating,
                          title=(request.data.get("title") or "")[:150], body=(request.data.get("body") or "")[:3000],
                          verified_purchase=verified)
    return Response({"ok": True, "message": "Thanks! Your review will appear after moderation."}, status=201)
