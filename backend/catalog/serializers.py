from rest_framework import serializers

from core.serializers import GWSerializer

from .models import (Brand, Category, Collection, GameTitle, Product, ProductImage, ProductVariant, PurchaseItem,
                     PurchaseRecord, Review, SerialNumber, StockLocation, StockMovement, Supplier)


def _url(request, f):
    if not f:
        return None
    return request.build_absolute_uri(f.url) if request else f.url


class CategorySerializer(GWSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default="")
    product_count = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Category
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        extra_kwargs = {"slug": {"required": False}}

    def get_product_count(self, o):
        return o.products.count()

    def get_image_url(self, o):
        return _url(self.context.get("request"), o.image)

    def validate_parent(self, parent):
        if parent and self.instance and parent.id in self.instance.descendant_ids():
            raise serializers.ValidationError("A category cannot be inside itself.")
        return parent


class BrandSerializer(GWSerializer):
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Brand
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        extra_kwargs = {"slug": {"required": False}}

    def get_logo_url(self, o):
        return _url(self.context.get("request"), o.logo)


class ProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    thumb_url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "url", "thumb_url", "alt", "sort_order"]

    def get_url(self, o):
        return _url(self.context.get("request"), o.image)

    def get_thumb_url(self, o):
        return _url(self.context.get("request"), o.thumb or o.image)


class VariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        fields = ["id", "name", "sku", "price", "mrp", "stock_qty", "is_active"]


class ProductSerializer(GWSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default="")
    brand_name = serializers.CharField(source="brand.name", read_only=True, default="")
    images = ProductImageSerializer(many=True, read_only=True)
    variants = VariantSerializer(many=True, read_only=True)
    discount_percent = serializers.IntegerField(read_only=True)
    image = serializers.SerializerMethodField()
    is_low_stock = serializers.SerializerMethodField()

    class Meta:
        model = Product
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        extra_kwargs = {"slug": {"required": False}, "avg_rating": {"read_only": True},
                        "review_count": {"read_only": True}, "view_count": {"read_only": True},
                        "stock_qty": {"required": False}}

    def get_image(self, o):
        imgs = list(o.images.all())
        return ProductImageSerializer(imgs[0], context=self.context).data["thumb_url"] if imgs else None

    def get_is_low_stock(self, o):
        return o.stock_qty <= o.low_stock_threshold

    def validate(self, attrs):
        price, mrp = attrs.get("price"), attrs.get("mrp")
        if price is not None and price < 0:
            raise serializers.ValidationError({"price": "Price cannot be negative."})
        if price is not None and mrp and mrp < price:
            raise serializers.ValidationError({"mrp": "MRP should be more than or equal to price."})
        gst = attrs.get("gst_rate")
        if gst is not None and not (0 <= gst <= 40):
            raise serializers.ValidationError({"gst_rate": "GST rate must be between 0 and 40."})
        return attrs


class PublicProductCardSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    discount_percent = serializers.IntegerField(read_only=True)
    in_stock = serializers.BooleanField(read_only=True)
    brand = serializers.CharField(source="brand.name", default="")
    category = serializers.CharField(source="category.name", default="")

    class Meta:
        model = Product
        fields = ["id", "name", "slug", "price", "mrp", "discount_percent", "image", "condition", "platform",
                  "in_stock", "avg_rating", "review_count", "brand", "category", "is_deal", "deal_ends_at",
                  "warranty_months", "warranty_unit"]

    def get_image(self, o):
        imgs = list(o.images.all())
        if not imgs:
            return None
        return _url(self.context.get("request"), imgs[0].thumb or imgs[0].image)


class PublicProductDetailSerializer(PublicProductCardSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    variants = serializers.SerializerMethodField()
    category_slug = serializers.CharField(source="category.slug", default="")
    breadcrumbs = serializers.SerializerMethodField()

    class Meta(PublicProductCardSerializer.Meta):
        fields = PublicProductCardSerializer.Meta.fields + [
            "sku", "short_description", "description", "specifications", "images", "variants", "category_slug",
            "breadcrumbs", "stock_qty", "seo_title", "seo_description", "tags", "weight_kg"]

    def get_variants(self, o):
        return VariantSerializer([v for v in o.variants.all() if v.is_active], many=True).data

    def get_breadcrumbs(self, o):
        out, c, seen = [], o.category, set()
        while c and c.id not in seen:
            out.insert(0, {"name": c.name, "slug": c.slug})
            seen.add(c.id)
            c = c.parent
        return out


class ReviewSerializer(GWSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = Review
        fields = "__all__"


class CollectionSerializer(GWSerializer):
    class Meta:
        model = Collection
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        extra_kwargs = {"slug": {"required": False}}


class GameTitleSerializer(serializers.ModelSerializer):
    class Meta:
        model = GameTitle
        fields = "__all__"
        read_only_fields = ["created_by"]


class SupplierSerializer(GWSerializer):
    class Meta:
        model = Supplier
        exclude = ["deleted_at", "deleted_by", "delete_reason"]


class PurchaseItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = PurchaseItem
        fields = ["id", "product", "product_name", "qty", "unit_cost", "serials"]


class PurchaseSerializer(GWSerializer):
    items = PurchaseItemSerializer(many=True, required=False)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True, default="")

    class Meta:
        model = PurchaseRecord
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["stock_posted", "total"]

    def _save_items(self, purchase, items):
        purchase.items.all().delete()
        total = 0
        for it in items:
            PurchaseItem.objects.create(purchase=purchase, **it)
            total += it["qty"] * it["unit_cost"]
        purchase.total = total
        purchase.save(update_fields=["total"])

    def create(self, data):
        items = data.pop("items", [])
        p = super().create(data)
        self._save_items(p, items)
        return p

    def update(self, inst, data):
        items = data.pop("items", None)
        if inst.stock_posted and items is not None:
            raise serializers.ValidationError("Stock already posted; items cannot change.")
        p = super().update(inst, data)
        if items is not None:
            self._save_items(p, items)
        return p


class StockMovementSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    by = serializers.SerializerMethodField()

    class Meta:
        model = StockMovement
        fields = "__all__"
        read_only_fields = ["balance_after", "created_by"]

    def get_by(self, o):
        return str(o.created_by) if o.created_by_id else ""


class SerialSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = SerialNumber
        fields = "__all__"


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockLocation
        fields = "__all__"