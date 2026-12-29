from datetime import datetime
from decimal import Decimal

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Avg, Count, F, Q, Sum
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from .models import Order, Recommendation


def rate(part, total):
    return Decimal(part) * 100 / total if total else None


@staff_member_required
@require_GET
def reports(request):
    try:
        month = datetime.strptime(request.GET.get("month", ""), "%Y-%m").date()
        if not 1 < month.year < 9999:
            raise ValueError
    except ValueError:
        month = timezone.localdate()
    orders = Order.objects.filter(created_at__year=month.year, created_at__month=month.month)
    sales = orders.realized().aggregate(
        count=Count("pk"), web=Count("pk", filter=Q(sales_channel__iexact="web")),
        average=Avg("total"), revenue=Sum("total", default=0),
    )
    processed = orders.filter(processed_at__isnull=False).aggregate(
        count=Count("pk"), duration=Avg(F("processed_at") - F("created_at")),
    )
    # Use display month for attribution. An unpurchased offer still counts.
    purchased = Q(order_items__order__in=Order.objects.realized())
    rules = (
        Recommendation.objects.filter(displayed_at__year=month.year, displayed_at__month=month.month)
        .values("rule_id", "rule__base_product__name", "rule__complementary_product__name")
        .annotate(
            shown=Count("pk", distinct=True),
            accepted=Count("pk", distinct=True, filter=Q(accepted=True)),
            purchases=Count("pk", distinct=True, filter=purchased),
            revenue=Sum(F("order_items__quantity") * F("order_items__unit_price"),
                        filter=purchased, default=0),
        ).order_by("rule_id")
    )
    for rule in rules:
        rule["rate"] = rate(rule["accepted"], rule["shown"])
    return render(request, "store/reports.html", {
        "month": month.strftime("%Y-%m"), "sales": sales, "processed": processed,
        "share": rate(sales["web"], sales["count"]), "rules": rules,
    })
