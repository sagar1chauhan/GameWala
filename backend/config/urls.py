from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from accounts import views as acc
from attendance import views as att
from audit.views import AuditLogViewSet
from billing import views as bill
from buyback.views import SellViewSet
from cart_orders import views as orders
from catalog import public_views as store
from catalog import views as cat
from cms import views as cms
from core import track
from core import views as core_views
from crm import views as crm
from customers import portal
from customers import views as cust
from hrm import views as hrm
from notifications import views as notif
from payments import views as pay
from rbac import views as rbac
from repairs import views as rep
from returns_mgmt.views import ReturnViewSet
from shipping import views as ship
from site_settings import views as sset
from trash import views as trash
from upgrades import views as upg
from whatsapp import views as wa

r = DefaultRouter()
r.register("staff", acc.StaffViewSet, basename="staff")
r.register("roles", rbac.RoleViewSet, basename="roles")
r.register("audit", AuditLogViewSet, basename="audit")
r.register("catalog/categories", cat.CategoryViewSet, basename="categories")
r.register("catalog/brands", cat.BrandViewSet, basename="brands")
r.register("catalog/products", cat.ProductViewSet, basename="products")
r.register("catalog/reviews", cat.ReviewViewSet, basename="reviews")
r.register("catalog/collections", cat.CollectionViewSet, basename="collections")
r.register("catalog/game-titles", cat.GameTitleViewSet, basename="game-titles")
r.register("inventory/suppliers", cat.SupplierViewSet, basename="suppliers")
r.register("inventory/purchases", cat.PurchaseViewSet, basename="purchases")
r.register("inventory/movements", cat.StockMovementViewSet, basename="movements")
r.register("inventory/serials", cat.SerialViewSet, basename="serials")
r.register("inventory/locations", cat.LocationViewSet, basename="locations")
r.register("cms/banners", cms.BannerViewSet, basename="banners")
r.register("cms/sections", cms.HomeSectionViewSet, basename="sections")
r.register("cms/pages", cms.PageViewSet, basename="pages")
r.register("cms/faqs", cms.FAQViewSet, basename="faqs")
r.register("cms/testimonials", cms.TestimonialViewSet, basename="testimonials")
r.register("cms/messages", cms.ContactMessageViewSet, basename="contact-messages")
r.register("cms/themes", cms.ThemeViewSet, basename="themes")
r.register("coupons", orders.CouponViewSet, basename="coupons")
r.register("orders", orders.OrderViewSet, basename="orders")
r.register("payments", pay.PaymentViewSet, basename="payments")
r.register("customers", cust.CustomerViewSet, basename="customers")
r.register("crm/tags", crm.TagViewSet, basename="tags")
r.register("crm/leads", crm.LeadViewSet, basename="leads")
r.register("crm/follow-ups", crm.FollowUpViewSet, basename="follow-ups")
r.register("billing/invoices", bill.InvoiceViewSet, basename="invoices")
r.register("billing/credit-notes", bill.CreditNoteViewSet, basename="credit-notes")
r.register("billing/tax-rates", bill.TaxRateViewSet, basename="tax-rates")
r.register("billing/warranties", bill.WarrantyViewSet, basename="warranties")
r.register("repairs", rep.RepairViewSet, basename="repairs")
r.register("returns", ReturnViewSet, basename="returns")
r.register("exchanges", upg.ExchangeViewSet, basename="exchanges")
r.register("sell-requests", SellViewSet, basename="sell-requests")
r.register("shipments", ship.ShipmentViewSet, basename="shipments")
r.register("notifications/templates", notif.TemplateViewSet, basename="notif-templates")
r.register("notifications/logs", notif.MessageLogViewSet, basename="notif-logs")
r.register("whatsapp/templates", wa.WATemplateViewSet, basename="wa-templates")
r.register("whatsapp/campaigns", wa.CampaignViewSet, basename="wa-campaigns")
r.register("whatsapp/conversations", wa.ConversationViewSet, basename="wa-conversations")
r.register("whatsapp/quick-replies", wa.QuickReplyViewSet, basename="wa-quick-replies")
r.register("hr/departments", hrm.DepartmentViewSet, basename="departments")
r.register("hr/shifts", hrm.ShiftViewSet, basename="shifts")
r.register("hr/holidays", hrm.HolidayViewSet, basename="holidays")
r.register("hr/leave-types", hrm.LeaveTypeViewSet, basename="leave-types")
r.register("hr/employees", hrm.EmployeeViewSet, basename="employees")
r.register("hr/leaves", hrm.LeaveViewSet, basename="leaves")
r.register("hr/adjustments", hrm.AdjustmentViewSet, basename="adjustments")
r.register("hr/payroll", hrm.PayrollRunViewSet, basename="payroll")
r.register("hr/payslips", hrm.PayslipViewSet, basename="payslips")
r.register("attendance/devices", att.DeviceViewSet, basename="devices")
r.register("attendance/punches", att.PunchViewSet, basename="punches")
r.register("attendance/days", att.DayViewSet, basename="attendance-days")
r.register("attendance/corrections", att.CorrectionViewSet, basename="corrections")

api = [
    path("", include(r.urls)),
    path("health/", core_views.health),
    path("upload/", core_views.upload_asset),
    path("upi-qr/", pay.upi_qr_svg),
    # auth
    path("auth/csrf/", acc.csrf),
    path("auth/login/", acc.staff_login),
    path("auth/logout/", acc.do_logout),
    path("auth/me/", acc.me),
    path("auth/change-password/", acc.change_password),
    path("auth/otp/request/", acc.otp_request),
    path("auth/otp/verify/", acc.otp_verify),
    path("auth/2fa/setup/", acc.twofa_setup),
    path("auth/2fa/enable/", acc.twofa_enable),
    path("auth/2fa/disable/", acc.twofa_disable),
    path("rbac/modules/", rbac.modules),
    path("staff-directory/", acc.staff_directory),
    # settings
    path("settings/public/", sset.public),
    path("settings/integrations/", sset.integrations),
    path("settings/integrations/<str:name>/", sset.integration_update),
    path("settings/<str:key>/", sset.section),
    # trash
    path("trash/", trash.trash_list),
    path("trash/<str:key>/<int:pk>/restore/", trash.trash_restore),
    path("trash/<str:key>/<int:pk>/purge/", trash.trash_purge),
    # dashboards / reports
    path("dashboard/", bill.dashboard),
    path("reports/<str:name>/", bill.report),
    path("crm/segments/", crm.segments),
    path("notifications/mine/", notif.my_notifications),
    path("notifications/mine/read/", notif.mark_read),
    # HR self service
    path("hr/me/", hrm.my_profile),
    path("hr/my-payslips/", hrm.my_payslips),
    path("attendance/me/", att.my_attendance),
    path("attendance/import/", att.import_file),
    path("attendance/bridge-keys/", att.bridge_keys),
    path("attendance/bridge/push/", att.BridgePush.as_view()),
    # storefront (public)
    path("store/categories/", store.category_tree),
    path("store/products/", store.product_list),
    path("store/products/by-ids/", store.by_ids),
    path("store/products/<slug:slug>/", store.product_detail),
    path("store/products/<slug:slug>/recommendations/", store.recommendations),
    path("store/products/<slug:slug>/reviews/", store.submit_review),
    path("store/suggest/", store.suggest),
    path("store/brands/", store.brands),
    path("store/game-lists/", store.game_lists),
    path("store/home/", cms.home),
    path("store/pages/", cms.footer_pages),
    path("store/pages/<slug:slug>/", cms.page),
    path("store/faqs/", cms.faqs),
    path("store/themes/", cms.themes),
    path("store/contact/", cms.contact),
    path("store/pin-check/", ship.pin_check),
    path("store/cart/quote/", orders.quote),
    path("store/checkout/", orders.checkout),
    path("store/orders/<str:number>/", orders.order_status),
    path("store/orders/<str:number>/razorpay/", pay.razorpay_start),
    path("store/orders/<str:number>/razorpay/verify/", pay.razorpay_verify),
    path("store/orders/<str:number>/razorpay/mock-pay/", pay.razorpay_mock_pay),
    path("store/orders/<str:number>/upi/", pay.upi_details),
    path("store/orders/<str:number>/manual-payment/", pay.manual_submit),
    # public links
    path("public/onboarding/<str:token>/", cust.onboarding),
    path("public/estimate/<str:token>/", rep.estimate),
    path("public/offer/<str:kind>/<str:token>/", upg.offer),
    path("public/invoice/<str:token>/pdf/", bill.public_invoice_pdf),
    path("public/track/", track.track),
    # customer portal
    path("portal/profile/", portal.profile),
    path("portal/overview/", portal.overview),
    path("portal/addresses/", portal.addresses),
    path("portal/addresses/<int:pk>/", portal.address_detail),
    path("portal/wishlist/", portal.wishlist),
    path("portal/purchases/", portal.purchases),
    path("portal/invoices/<int:pk>/pdf/", portal.invoice_pdf),
    path("portal/repairs/", portal.request_repair),
    path("portal/returns/", portal.request_return),
    path("portal/exchanges/", portal.request_exchange),
    path("portal/sell/", portal.request_sell),
    path("portal/timeline/<str:kind>/<int:pk>/", portal.item_timeline),
    # webhooks
    path("webhooks/razorpay/", pay.RazorpayWebhook.as_view()),
    path("webhooks/shiprocket/", ship.ShiprocketWebhook.as_view()),
    path("webhooks/courier-status/", ship.ShiprocketWebhook.as_view()),
    path("webhooks/whatsapp/", wa.WhatsAppWebhook.as_view()),
    path("shipments-simulate/", ship.simulate_tick),
    # docs
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

urlpatterns = [
    path("api/", include(api)),
    path("iclock/cdata", att.ADMS.as_view()),
    path("iclock/cdata.aspx", att.ADMS.as_view()),
    path("django-admin/", admin.site.urls),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif settings.SERVE_MEDIA:  # hosts without nginx (Render). Uploads there are temporary on the free plan.
    from django.urls import re_path
    from django.views.static import serve

    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]