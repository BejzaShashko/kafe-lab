"""Basic management for the demonstration store."""

from django.contrib import admin
from django.db import transaction
from django.utils import timezone

from .models import Category, Compatibility, Order, OrderItem, Product, Shipment


admin.site.site_header = "кафе лаб · Управување"
admin.site.register(Category)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "discount", "stock", "active")
    list_filter = ("active", "category")
    search_fields = ("name",)
    list_editable = ("price", "discount", "stock", "active")


@admin.register(Compatibility)
class RuleAdmin(admin.ModelAdmin):
    list_display = ("base_product", "complementary_product", "relationship_type", "priority")


class PurchaseRecordAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class OrderLines(admin.TabularInline):
    model = OrderItem
    readonly_fields = ("product", "quantity", "unit_price", "recommendation")
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(PurchaseRecordAdmin):
    list_display = ("id", "user", "status", "sales_channel", "total", "created_at", "processed_at")
    list_filter = ("status", "sales_channel")
    search_fields = ("=id", "user__email")
    readonly_fields = ("user", "cart", "created_at", "status", "sales_channel", "total", "delivery_address")
    inlines = [OrderLines]


@admin.register(Shipment)
class ShipmentAdmin(PurchaseRecordAdmin):
    list_display = ("id", "order_id", "status", "attempt_count", "courier_service", "tracking_number")
    list_filter = ("status",)
    readonly_fields = ("order", "delivery_address", "phone", "status", "attempt_count",
                       "shipped_at", "delivered_at")
    actions = ("advance", "failed_attempt")

    @admin.action(description="Премини во следниот статус", permissions=["change"])
    def advance(self, request, queryset):
        self.transition(request, queryset, failed=False)

    @admin.action(description="Евидентирај неуспешен обид за достава", permissions=["change"])
    def failed_attempt(self, request, queryset):
        self.transition(request, queryset, failed=True)

    @transaction.atomic
    def transition(self, request, queryset, failed):
        status = Shipment.Status
        following = {
            status.CREATED: status.PREPARED, status.PREPARED: status.HANDED_OVER,
            status.HANDED_OVER: status.IN_TRANSIT, status.IN_TRANSIT: status.DELIVERED,
            status.FAILED: status.IN_TRANSIT,
        }
        changed = 0
        now = timezone.now()
        for shipment in queryset.select_related("order").select_for_update().order_by("pk"):
            if failed:
                if shipment.status != status.IN_TRANSIT:
                    continue
                shipment.record_failed_attempt()
            elif shipment.status in following:
                shipment.status = following[shipment.status]
            else:
                continue
            order = shipment.order
            if shipment.status == status.PREPARED and not order.processed_at:
                order.processed_at = now
            elif shipment.status == status.HANDED_OVER:
                shipment.shipped_at = now
            elif shipment.status == status.DELIVERED:
                shipment.delivered_at = now
                order.status = "completed"
            elif shipment.status == status.CANCELLED:
                order.status = "cancelled"
            order.save(update_fields=["status", "processed_at"])
            shipment.save()
            changed += 1
        self.message_user(request, f"Променети пратки · {changed}")
