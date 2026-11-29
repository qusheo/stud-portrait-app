
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from portrait.models import ServiceLearningProject


@require_GET
def get_projects(request):
    """Возвращает актуальные проекты Добро.рф."""

    try:
        limit = int(request.GET.get("limit", 50))
        offset = int(request.GET.get("offset", 0))
    except ValueError:
        return JsonResponse(
            {
                "ok": False,
                "message": "limit и offset должны быть числами",
            },
            status=400,
        )

    if not 1 <= limit <= 200 or offset < 0:
        return JsonResponse(
            {
                "ok": False,
                "message": "Допустимо: limit от 1 до 200, offset от 0",
            },
            status=400,
        )

    projects = ServiceLearningProject.objects.filter(
        period_end__gte=timezone.localdate()
    )

    search = request.GET.get("q", "").strip()

    if search:
        projects = projects.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(organization__icontains=search)
        )

    projects = projects.order_by("id")

    total = projects.count()

    data = list(
        projects.values(
            "id",
            "title",
            "description",
            "organization",
            "published_at",
            "period_start",
            "period_end",
            "target_audience",
            "desired_product",
            "categories",
            "url",
        )[offset:offset + limit]
    )

    return JsonResponse({
        "ok": True,
        "data": data,
        "total": total,
        "limit": limit,
        "offset": offset,
    })
