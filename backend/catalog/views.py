import csv
import io
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Avg, Count, F, Q
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from audit.service import audit_log
from core.uploads import IMAGE_EXT, SHEET_EXT, make_webp_thumb, validate_upload
from core.viewsets import GWModelViewSet

from .models import (Brand, Category, Collection, GameTitle, Product, ProductImage, ProductVariant, PurchaseRecord,
                     Review, SerialNumber, StockLocation, StockMovement, Supplier, unique_slug)
from .serializers import (BrandSerializer, CategorySerializer, CollectionSerializer, GameTitleSerializer,
                          LocationSerializer, ProductSerializer, PurchaseSerializer, ReviewSerializer,
                          SerialSerializer, StockMovementSerializer, SupplierSerializer, VariantSerializer)
from .stock import adjust_stock


def read_table(f):
    """Read CSV or XLSX upload into list of dicts (lower-case headers)."""
    name = f.name.lower()
    if name.endswith(".xlsx"):
        from openpyxl import load_workbook

        wb = load_workbook(f, read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        head = [str(h or "").strip().lower() for h in rows[0]]
        return [{head[i]: ("" if v is None else str(v)).strip() for i, v in enumerate(r) if i < len(head)} for r in rows[1:]]
    text = f.read().decode("utf-8-sig", errors="replace")
    return [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(io.StringIO(text))]


def _warranty_unit(v):
    """CSV value 'day(s)' / 'month(s)' / 'year(s)' → stored unit; anything else = month."""
    v = (v or "").strip().lower().rstrip("s")
    return v if v in ("day", "month", "year") else "month"


def _dec(v, default=None):
    if v in (None, ""):
        return default
    try:
        return Decimal(str(v).replace(",", ""))
    except InvalidOperation:
        return default


class CategoryViewSet(GWModelViewSet):
    module = "catalog"
    queryset = Category.objects.select_related("parent").all()
    serializer_class = CategorySerializer
    search_fields = ["name", "slug"]
    filterset_fields = ["parent", "is_active", "show_in_menu"]
    scope_fields = ()
    ordering = ["sort_order", "name"]
    pagination_class = None

    @action(detail=False, methods=["post"])
    def reorder(self, request):
        for i, cid in enumerate(request.data.get("ids") or []):
            Category.objects.filter(pk=cid).update(sort_order=i)
        return Response({"ok": True})

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser])
    def image(self, request, pk=None):
        c = self.get_object()
        f = request.FILES.get("file")
        validate_upload(f, IMAGE_EXT)
        c.image = f
        c.save(update_fields=["image"])
        return Response(CategorySerializer(c, context={"request": request}).data)


class BrandViewSet(GWModelViewSet):
    module = "catalog"
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    search_fields = ["name"]
    scope_fields = ()
    ordering = ["sort_order", "name"]

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser])
    def logo(self, request, pk=None):
        b = self.get_object()
        f = request.FILES.get("file")
        validate_upload(f, IMAGE_EXT)
        b.logo = f
        b.save(update_fields=["logo"])
        return Response(BrandSerializer(b, context={"request": request}).data)


class ProductViewSet(GWModelViewSet):
    module = "catalog"
    queryset = Product.objects.select_related("category", "brand").prefetch_related("images", "variants")
    serializer_class = ProductSerializer
    search_fields = ["name", "sku", "barcode", "platform", "tags"]
    filterset_fields = ["category", "brand", "condition", "platform", "is_active", "is_featured", "track_serial"]
    scope_fields = ()
    action_permissions = {"import_csv": "add", "bulk_update": "edit", "duplicate": "add", "images": "edit",
                          "delete_image": "edit", "variants": "edit", "lookup": "view", "low_stock": "view"}
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("low_stock") == "true":
            qs = qs.filter(stock_qty__lte=F("low_stock_threshold"))
        return qs

    def perform_create(self, serializer):
        obj = super().perform_create(serializer)
        if obj.stock_qty:
            qty, obj.stock_qty = obj.stock_qty, 0
            obj.save(update_fields=["stock_qty"])
            adjust_stock(obj.id, qty, "in", "Opening stock", user=self.request.user)

    def perform_update(self, serializer):
        # stock changes only through inventory movements (keeps history correct)
        serializer.validated_data.pop("stock_qty", None)
        return super().perform_update(serializer)

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """POS search by barcode / SKU / serial / name."""
        q = (request.query_params.get("q") or "").strip()
        if not q:
            return Response([])
        serial = SerialNumber.objects.filter(serial__iexact=q, status="in_stock").select_related("product").first()
        if serial:
            items = [serial.product]
        else:
            items = list(self.get_queryset().filter(Q(barcode=q) | Q(sku__iexact=q))[:1]) or list(
                self.get_queryset().filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(platform__icontains=q),
                                           is_active=True)[:15])
        data = []
        for p in items:
            data.append({"id": p.id, "name": p.name, "sku": p.sku, "price": str(p.price), "mrp": str(p.mrp or ""),
                         "hsn": p.effective_hsn(), "gst_rate": str(p.effective_gst_rate()), "stock": p.stock_qty,
                         "warranty_months": p.warranty_months, "warranty_unit": p.warranty_unit, "track_serial": p.track_serial,
                         "serial": serial.serial if serial else "", "condition": p.condition})
        return Response(data)

    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        p = self.get_object()
        compat = list(p.compatible_with.all())
        p.pk = None
        p.id = None
        p.slug = ""
        p.sku = f"{p.sku}-COPY"
        n = 2
        while Product.all_objects.filter(sku=p.sku).exists():
            p.sku = f"{p.sku.rsplit('-COPY', 1)[0]}-COPY{n}"
            n += 1
        p.name = f"{p.name} (copy)"
        p.stock_qty = 0
        p.is_active = False
        p.save()
        p.compatible_with.set(compat)
        audit_log(request, "create", p, module="catalog", extra="duplicated")
        return Response(ProductSerializer(p, context={"request": request}).data, status=201)

    @action(detail=True, methods=["post", "patch"])
    def images(self, request, pk=None):
        p = self.get_object()
        if request.method == "PATCH":  # reorder [{id, sort_order, alt}]
            for row in request.data.get("images") or []:
                ProductImage.objects.filter(product=p, pk=row.get("id")).update(
                    sort_order=row.get("sort_order", 0), alt=str(row.get("alt", ""))[:200])
        else:
            for f in request.FILES.getlist("files") or [request.FILES.get("file")]:
                validate_upload(f, IMAGE_EXT)
                img = ProductImage(product=p, image=f, alt=p.name, sort_order=p.images.count())
                img.thumb = make_webp_thumb(f)
                img.save()
        return Response(ProductSerializer(p, context={"request": request}).data)

    @action(detail=True, methods=["delete"], url_path=r"images/(?P<image_id>\d+)")
    def delete_image(self, request, pk=None, image_id=None):
        p = self.get_object()
        ProductImage.objects.filter(product=p, pk=image_id).delete()
        return Response(ProductSerializer(p, context={"request": request}).data)

    @action(detail=True, methods=["post", "put"])
    def variants(self, request, pk=None):
        p = self.get_object()
        rows = request.data.get("variants") or []
        keep = []
        for row in rows:
            ser = VariantSerializer(ProductVariant.objects.filter(product=p, pk=row.get("id")).first(), data=row)
            ser.is_valid(raise_exception=True)
            v = ser.save(product=p)
            keep.append(v.id)
        ProductVariant.objects.filter(product=p).exclude(pk__in=keep).update(is_active=False)
        return Response(ProductSerializer(p, context={"request": request}).data)

    @action(detail=False, methods=["post"], url_path="bulk-update")
    def bulk_update(self, request):
        """[{id, price?, mrp?, stock_qty?, is_active?}] – stock changes are written as adjustments."""
        changed = 0
        with transaction.atomic():
            for row in request.data.get("rows") or []:
                p = Product.objects.filter(pk=row.get("id")).first()
                if not p:
                    continue
                for f in ("price", "mrp"):
                    if row.get(f) not in (None, ""):
                        setattr(p, f, _dec(row[f], getattr(p, f)))
                if "is_active" in row:
                    p.is_active = bool(row["is_active"])
                p.save()
                if row.get("stock_qty") not in (None, ""):
                    diff = int(row["stock_qty"]) - p.stock_qty
                    if diff:
                        adjust_stock(p.id, diff, "adjust", "Bulk edit", user=request.user, allow_negative=True)
                changed += 1
        audit_log(request, "bulk_update", None, module="catalog", extra=f"{changed} products")
        return Response({"updated": changed})

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser])
    def import_csv(self, request):
        """Columns: sku,name,category,brand,platform,condition,price,mrp,stock,hsn,gst_rate,warranty_months,warranty_unit,description"""
        f = request.FILES.get("file")
        validate_upload(f, SHEET_EXT, max_mb=10)
        rows = read_table(f)
        created = updated = 0
        errors = []
        for i, r in enumerate(rows, start=2):
            sku = r.get("sku")
            if not sku or not r.get("name"):
                errors.append(f"Row {i}: sku and name are required")
                continue
            price = _dec(r.get("price"))
            if price is None:
                errors.append(f"Row {i}: price missing / invalid")
                continue
            cat = None
            if r.get("category"):
                cat = Category.objects.filter(Q(slug=r["category"]) | Q(name__iexact=r["category"])).first()
                if not cat:
                    cat = Category.objects.create(name=r["category"])
            brand = None
            if r.get("brand"):
                brand = Brand.objects.filter(name__iexact=r["brand"]).first() or Brand.objects.create(name=r["brand"])
            cond = (r.get("condition") or "new").lower().replace("-", "").replace(" ", "")
            if cond not in ("new", "preowned", "refurbished"):
                cond = "new"
            fields = {"name": r["name"], "category": cat, "brand": brand, "platform": r.get("platform", ""),
                      "condition": cond, "price": price, "mrp": _dec(r.get("mrp")), "hsn_code": r.get("hsn", ""),
                      "gst_rate": _dec(r.get("gst_rate")), "warranty_months": int(_dec(r.get("warranty_months"), 0)), "warranty_unit": _warranty_unit(r.get("warranty_unit")),
                      "description": r.get("description", "")}
            p = Product.all_objects.filter(sku=sku).first()
            try:
                with transaction.atomic():
                    if p:
                        for k, v in fields.items():
                            setattr(p, k, v)
                        p.save()
                        updated += 1
                    else:
                        p = Product.objects.create(sku=sku, **fields)
                        created += 1
                    stock = r.get("stock")
                    if stock not in (None, ""):
                        diff = int(_dec(stock, 0)) - p.stock_qty
                        if diff:
                            adjust_stock(p.id, diff, "adjust", "CSV import", user=request.user, allow_negative=True)
            except Exception as e:
                errors.append(f"Row {i}: {e}")
        audit_log(request, "import", None, module="catalog", extra=f"created {created}, updated {updated}")
        return Response({"created": created, "updated": updated, "errors": errors[:100]})


class ReviewViewSet(GWModelViewSet):
    module = "reviews"
    queryset = Review.objects.select_related("product").all()
    serializer_class = ReviewSerializer
    search_fields = ["name", "title", "body", "product__name"]
    filterset_fields = ["status", "product", "rating"]
    scope_fields = ()

    def perform_update(self, serializer):
        obj = super().perform_update(serializer)
        refresh_rating(obj.product)
        return obj

    def destroy(self, request, *args, **kwargs):
        r = self.get_object()
        product = r.product
        r.delete()  # moderation content, not business data
        refresh_rating(product)
        return Response(status=204)


def refresh_rating(product):
    agg = product.reviews.filter(status="approved").aggregate(a=Avg("rating"), c=Count("id"))
    product.avg_rating = round(agg["a"] or 0, 2)
    product.review_count = agg["c"] or 0
    product.save(update_fields=["avg_rating", "review_count"])


class CollectionViewSet(GWModelViewSet):
    module = "catalog"
    queryset = Collection.objects.all()
    serializer_class = CollectionSerializer
    search_fields = ["name"]
    scope_fields = ()


class GameTitleViewSet(GWModelViewSet):
    module = "catalog"
    queryset = GameTitle.objects.all()
    serializer_class = GameTitleSerializer
    search_fields = ["title", "platform", "genre"]
    filterset_fields = ["platform", "available"]
    scope_fields = ()
    ordering = ["platform", "title"]
    action_permissions = {"import_csv": "add"}

    def destroy(self, request, *args, **kwargs):
        g = self.get_object()
        g.delete()
        return Response(status=204)

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser])
    def import_csv(self, request):
        """Columns: platform,title,genre,region,price_note,available"""
        f = request.FILES.get("file")
        validate_upload(f, SHEET_EXT, max_mb=10)
        n = 0
        for r in read_table(f):
            if not r.get("platform") or not r.get("title"):
                continue
            GameTitle.objects.update_or_create(
                platform=r["platform"], title=r["title"],
                defaults={"genre": r.get("genre", ""), "region": r.get("region", ""), "price_note": r.get("price_note", ""),
                          "available": (r.get("available") or "yes").lower() not in ("no", "0", "false")})
            n += 1
        return Response({"imported": n})


class SupplierViewSet(GWModelViewSet):
    module = "inventory"
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    search_fields = ["name", "phone", "gstin"]
    scope_fields = ()


class PurchaseViewSet(GWModelViewSet):
    module = "inventory"
    queryset = PurchaseRecord.objects.select_related("supplier").prefetch_related("items__product")
    serializer_class = PurchaseSerializer
    search_fields = ["bill_no", "supplier__name"]
    filterset_fields = ["supplier", "stock_posted"]
    scope_fields = ()
    action_permissions = {"post_stock": "approve"}

    @action(detail=True, methods=["post"], url_path="post-stock")
    def post_stock(self, request, pk=None):
        p = self.get_object()
        if p.stock_posted:
            return Response({"detail": "Already posted."}, status=400)
        with transaction.atomic():
            for it in p.items.all():
                adjust_stock(it.product_id, it.qty, "purchase", f"Purchase {p.bill_no or p.pk}", user=request.user)
                Product.objects.filter(pk=it.product_id).update(cost_price=it.unit_cost)
                for s in [x.strip() for x in (it.serials or "").splitlines() if x.strip()]:
                    SerialNumber.objects.get_or_create(serial=s, defaults={"product_id": it.product_id,
                                                                           "reference": f"Purchase {p.pk}"})
            p.stock_posted = True
            p.save(update_fields=["stock_posted"])
        audit_log(request, "post_stock", p, module="inventory")
        return Response(PurchaseSerializer(p, context={"request": request}).data)


class StockMovementViewSet(GWModelViewSet):
    """History list + create manual movement (in/out/adjust/transfer/damaged)."""

    module = "inventory"
    queryset = StockMovement.objects.select_related("product", "created_by")
    serializer_class = StockMovementSerializer
    search_fields = ["product__name", "product__sku", "reference", "note"]
    filterset_fields = ["product", "type"]
    date_filter_field = "created_at"
    scope_fields = ()
    http_method_names = ["get", "post"]

    def create(self, request, *args, **kwargs):
        t = request.data.get("type")
        if t not in ("in", "out", "adjust", "transfer", "damaged"):
            return Response({"detail": "Choose a valid movement type."}, status=400)
        try:
            qty = int(request.data.get("qty"))
        except (TypeError, ValueError):
            return Response({"detail": "Quantity is required."}, status=400)
        product = request.data.get("product")
        note = request.data.get("note", "")
        damaged = 0
        if t == "out":
            qty = -abs(qty)
        elif t == "in":
            qty = abs(qty)
        elif t == "damaged":
            damaged, qty = abs(qty), -abs(qty)
        elif t == "transfer":
            # transfers move stock between locations; total stock is unchanged
            m = StockMovement.objects.create(
                product_id=product, type="transfer", qty=0, reference=request.data.get("reference", ""),
                note=f"{abs(qty)} units moved. {note}"[:255], created_by=request.user,
                location_from_id=request.data.get("location_from") or None,
                location_to_id=request.data.get("location_to") or None,
                balance_after=Product.objects.get(pk=product).stock_qty)
            return Response(StockMovementSerializer(m).data, status=201)
        m = adjust_stock(product, qty, t, request.data.get("reference", ""), note=note, user=request.user,
                         damaged_delta=damaged, allow_negative=(t == "adjust"))
        audit_log(request, "stock", m.product, module="inventory", extra=f"{t} {qty}")
        return Response(StockMovementSerializer(m).data, status=status.HTTP_201_CREATED)


class SerialViewSet(GWModelViewSet):
    module = "inventory"
    queryset = SerialNumber.objects.select_related("product")
    serializer_class = SerialSerializer
    search_fields = ["serial", "product__name", "reference"]
    filterset_fields = ["status", "product"]
    scope_fields = ()

    def destroy(self, request, *args, **kwargs):
        return Response({"detail": "Serials are kept for warranty history."}, status=400)


class LocationViewSet(GWModelViewSet):
    module = "inventory"
    queryset = StockLocation.objects.all()
    serializer_class = LocationSerializer
    scope_fields = ()
    pagination_class = None

    def destroy(self, request, *args, **kwargs):
        loc = self.get_object()
        loc.delete()
        return Response(status=204)


__all__ = ["unique_slug"]