from django.core.paginator import Paginator
from django.db.models import Count, Q, Prefetch
from django.core.cache import cache
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Feature, Project, ProjectPlan, User


def get_optimized_features(filters=None, page=1, per_page=10):
    """کوئری بهینه شده برای قطعات"""

    # فقط فیلدهای مورد نیاز + select_related
    queryset = Feature.objects.select_related('project', 'operator').only(
        'id', 'feature_id', 'project__name', 'operator__username',
        'operator__first_name', 'operator__last_name',
        'land_use', 'area_sqm', 'recorded_at', 'status', 'photo',
        'review_note', 'address', 'owner_name', 'description'
    ).order_by('-recorded_at')

    # اعمال فیلترها (با ایندکس)
    if filters:
        if filters.get('project'):
            queryset = queryset.filter(project_id=filters['project'])
        if filters.get('operator'):
            queryset = queryset.filter(operator_id=filters['operator'])
        if filters.get('status'):
            queryset = queryset.filter(status=filters['status'])
        if filters.get('date_from'):
            queryset = queryset.filter(recorded_at__date__gte=filters['date_from'])
        if filters.get('date_to'):
            queryset = queryset.filter(recorded_at__date__lte=filters['date_to'])

    # دریافت آمار با یکبار کوئری
    stats = queryset.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='submitted')),
        approved=Count('id', filter=Q(status='approved')),
        rejected=Count('id', filter=Q(status='rejected'))
    )

    # صفحه‌بندی (کاهش تعداد در هر صفحه)
    paginator = Paginator(queryset, per_page)
    page_obj = paginator.get_page(page)

    return {
        'features': page_obj,
        'total': stats['total'],
        'pending': stats['pending'],
        'approved': stats['approved'],
        'rejected': stats['rejected'],
        'has_other_pages': page_obj.has_other_pages(),
    }


def get_operator_stats():
    """آمار اپراتورها با کش (30 دقیقه)"""
    cache_key = 'operator_stats_v2'
    stats = cache.get(cache_key)

    if stats is None:
        operators = User.objects.filter(groups__name='operator')
        stats = []

        for op in operators:
            stats.append({
                'name': op.get_full_name() or op.username,
                'features_count': Feature.objects.filter(operator=op).count(),
                'tafsili_count': ProjectPlan.objects.filter(
                    operator=op, plan_type='tafsili', status='approved'
                ).count(),
                'momayezi_count': ProjectPlan.objects.filter(
                    operator=op, plan_type='momayezi', status='approved'
                ).count(),
                'total_count': ProjectPlan.objects.filter(
                    operator=op, status='approved'
                ).count(),
            })

        cache.set(cache_key, stats, 1800)  # 30 دقیقه

    return stats


def get_filter_lists():
    """لیست پروژه‌ها و اپراتورها با کش (1 ساعت)"""
    cache_key = 'filter_lists_v2'
    data = cache.get(cache_key)

    if data is None:
        data = {
            'projects': Project.objects.filter(is_active=True).only('id', 'name'),
            'operators': User.objects.filter(groups__name='operator').only('id', 'username', 'first_name', 'last_name'),
        }
        cache.set(cache_key, data, 3600)

    return data