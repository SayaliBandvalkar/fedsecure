from django.contrib import admin, messages
from django.db.models import Count
from django.urls import reverse
from django.utils.html import format_html

from .models import ClientNode, FederatedRound, AttackLog, ModelPerformance, TrainingSession


# ---------------------------------------------------------------------------
# Admin site: branding + "admins only"
# ---------------------------------------------------------------------------
admin.site.site_header = "FedSecure Admin Panel"
admin.site.site_title = "FedSecure Admin"
admin.site.index_title = "Admin Panel"
admin.site.site_url = "/dashboard/"   # "View App" button goes back to the app
admin.site.enable_nav_sidebar = False  # FedSecure uses its own sidebar (templates/admin/base.html)


def _superuser_only(request):
    # Only active superusers (the admin account) may open the admin panel.
    # Analysts and other users get the admin login page instead.
    return request.user.is_active and request.user.is_superuser


admin.site.has_permission = _superuser_only


# ---------------------------------------------------------------------------
# Admin home page data (stat cards + data cards)
# ---------------------------------------------------------------------------
_original_index = admin.site.index


def _index_with_stats(request, extra_context=None):
    from django.contrib.auth.models import User, Group
    from django.db import connection

    latest = FederatedRound.objects.order_by('-round_number').first()
    attacks = AttackLog.objects.exclude(attack_type='Normal')
    critical = attacks.filter(severity='critical').count()
    active = ClientNode.objects.filter(status='active').count()

    stats = [
        {'icon': '🖥️', 'label': 'Client Nodes', 'value': ClientNode.objects.count(),
         'badge': f'● {active} Active', 'color': 'green',
         'url': reverse('admin:core_clientnode_changelist')},
        {'icon': '⚠️', 'label': 'Attacks Logged', 'value': attacks.count(),
         'badge': f'{critical} Critical', 'color': 'red',
         'url': reverse('admin:core_attacklog_changelist')},
        {'icon': '🔄', 'label': 'FL Rounds', 'value': FederatedRound.objects.count(),
         'badge': f'Latest R{latest.round_number}' if latest else 'None yet', 'color': 'blue',
         'url': reverse('admin:core_federatedround_changelist')},
        {'icon': '🎯', 'label': 'Global Accuracy',
         'value': f"{latest.global_accuracy:.1f}%" if latest else '—',
         'badge': 'Global Model', 'color': 'purple',
         'url': reverse('admin:core_modelperformance_changelist')},
    ]

    def card(model_url, icon, name, desc, count, color):
        return {'icon': icon, 'name': name, 'desc': desc, 'count': count, 'color': color,
                'list_url': reverse(f'admin:{model_url}_changelist'),
                'add_url': reverse(f'admin:{model_url}_add')}

    groups = [
        {'title': 'Federated Learning', 'sub': 'Nodes, training rounds and sessions', 'models': [
            card('core_clientnode', '🖥️', 'Client Nodes', 'Participating FL nodes',
                 ClientNode.objects.count(), 'blue'),
            card('core_federatedround', '🔄', 'Federated Rounds', 'FedAvg aggregation rounds',
                 FederatedRound.objects.count(), 'purple'),
            card('core_trainingsession', '🧠', 'Training Sessions', 'Add one as Pending to start training',
                 TrainingSession.objects.count(), 'green'),
        ]},
        {'title': 'Analytics', 'sub': 'Detections and model metrics', 'models': [
            card('core_attacklog', '📋', 'Attack Logs', 'Detected intrusions per node',
                 AttackLog.objects.count(), 'red'),
            card('core_modelperformance', '📈', 'Model Performance', 'Accuracy, F1 and confusion matrix',
                 ModelPerformance.objects.count(), 'orange'),
        ]},
        {'title': 'Access Control', 'sub': 'Who can sign in', 'models': [
            card('auth_user', '👤', 'Users', 'Analyst and client accounts',
                 User.objects.filter(is_superuser=False).count(), 'blue'),
            card('auth_group', '👥', 'Groups', 'Permission groups', Group.objects.count(), 'purple'),
        ]},
    ]

    context = {
        'fs_stats': stats,
        'fs_groups': groups,
        'fs_db': {'vendor': 'PostgreSQL' if connection.vendor == 'postgresql' else connection.vendor,
                  'name': connection.settings_dict.get('NAME')},
    }
    context.update(extra_context or {})
    return _original_index(request, extra_context=context)


admin.site.index = _index_with_stats


# ---------------------------------------------------------------------------
# Base class: app-style page titles ("Attack Logs" + a short subtitle)
# ---------------------------------------------------------------------------
class FSTitleMixin:
    fs_subtitle = ''

    def changelist_view(self, request, extra_context=None):
        extra_context = {
            'title': str(self.model._meta.verbose_name_plural).title(),
            'subtitle': self.fs_subtitle,
            **(extra_context or {}),
        }
        return super().changelist_view(request, extra_context=extra_context)


class FSModelAdmin(FSTitleMixin, admin.ModelAdmin):
    pass


# ---------------------------------------------------------------------------
# Small display helpers (same badges as the FedSecure app)
# ---------------------------------------------------------------------------
def severity_badge(value):
    return format_html('<span class="sev sev-{}">{}</span>', value, value)


def status_dot(value, label):
    return format_html('<span class="status-dot status-{}">{}</span>', value, label)


def pct(value):
    return format_html('<span class="mono">{}%</span>', f'{value:.1f}')


def mono(value):
    return format_html('<span class="mono">{}</span>', value if value not in (None, '') else '—')


# ---------------------------------------------------------------------------
# Client nodes
# ---------------------------------------------------------------------------
@admin.register(ClientNode)
class ClientNodeAdmin(FSModelAdmin):
    fs_subtitle = "Federated learning participant nodes"
    list_display = ['name', 'ip', 'status_badge', 'local_samples', 'accuracy',
                    'attack_count', 'last_seen', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['name', 'ip_address']
    ordering = ['id']
    readonly_fields = ['created_at']
    fieldsets = [
        ('Node', {'fields': ['name', 'ip_address', 'status']}),
        ('Local model', {'fields': ['local_samples', 'local_accuracy']}),
        ('Timestamps', {'fields': ['last_seen', 'created_at']}),
    ]
    actions = ['mark_active', 'mark_idle', 'mark_offline']

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_attack_count=Count('attack_logs'))

    @admin.display(description='IP address', ordering='ip_address')
    def ip(self, obj):
        return mono(obj.ip_address)

    @admin.display(description='Status', ordering='status')
    def status_badge(self, obj):
        return status_dot(obj.status, obj.get_status_display())

    @admin.display(description='Local accuracy', ordering='local_accuracy')
    def accuracy(self, obj):
        return pct(obj.local_accuracy)

    @admin.display(description='Attacks', ordering='_attack_count')
    def attack_count(self, obj):
        # Click the number to see this client's attack logs.
        url = reverse('admin:core_attacklog_changelist') + f'?client__id__exact={obj.id}'
        return format_html('<a class="fs-count-link" href="{}">{}</a>', url, obj._attack_count)

    def _set_status(self, request, queryset, status):
        n = queryset.update(status=status)
        self.message_user(request, f"{n} client node(s) set to '{status}'.", messages.SUCCESS)

    @admin.action(description='Set selected nodes to Active')
    def mark_active(self, request, queryset):
        self._set_status(request, queryset, 'active')

    @admin.action(description='Set selected nodes to Idle')
    def mark_idle(self, request, queryset):
        self._set_status(request, queryset, 'idle')

    @admin.action(description='Set selected nodes to Offline')
    def mark_offline(self, request, queryset):
        self._set_status(request, queryset, 'offline')


# ---------------------------------------------------------------------------
# Federated rounds + their performance
# ---------------------------------------------------------------------------
class ModelPerformanceInline(admin.StackedInline):
    model = ModelPerformance
    extra = 0
    can_delete = True
    readonly_fields = ['created_at']


@admin.register(FederatedRound)
class FederatedRoundAdmin(FSModelAdmin):
    fs_subtitle = "FedAvg aggregation rounds and their metrics"
    list_display = ['round_label', 'accuracy', 'prec', 'rec', 'f1',
                    'participating_clients', 'aggregation_time', 'started_at', 'completed_at']
    search_fields = ['round_number', 'notes']
    list_filter = ['started_at']
    ordering = ['-round_number']
    date_hierarchy = 'started_at'
    inlines = [ModelPerformanceInline]

    @admin.display(description='Round', ordering='round_number')
    def round_label(self, obj):
        return format_html('<span class="fs-badge fs-badge-blue">R{}</span>', obj.round_number)

    @admin.display(description='Accuracy', ordering='global_accuracy')
    def accuracy(self, obj):
        return pct(obj.global_accuracy)

    @admin.display(description='Precision', ordering='precision')
    def prec(self, obj):
        return pct(obj.precision)

    @admin.display(description='Recall', ordering='recall')
    def rec(self, obj):
        return pct(obj.recall)

    @admin.display(description='F1 score', ordering='f1_score')
    def f1(self, obj):
        return pct(obj.f1_score)


# ---------------------------------------------------------------------------
# Attack logs
# ---------------------------------------------------------------------------
@admin.register(AttackLog)
class AttackLogAdmin(FSModelAdmin):
    fs_subtitle = "All detected intrusions across federated nodes"
    list_display = ['id', 'attack_type', 'sev', 'client', 'prob', 'src', 'dst',
                    'protocol', 'bytes_transferred', 'federated_round', 'detected_at']
    list_display_links = ['id', 'attack_type']
    list_filter = ['severity', 'attack_type', 'protocol', 'client', 'detected_at']
    search_fields = ['attack_type', 'source_ip', 'destination_ip', 'client__name']
    list_select_related = ['client', 'federated_round']
    autocomplete_fields = ['client', 'federated_round']
    date_hierarchy = 'detected_at'
    ordering = ['-detected_at']
    list_per_page = 50
    fieldsets = [
        ('Detection', {'fields': ['client', 'attack_type', 'severity', 'probability', 'federated_round', 'detected_at']}),
        ('Traffic', {'fields': ['source_ip', 'destination_ip', 'protocol', 'bytes_transferred', 'duration']}),
        ('Raw data', {'fields': ['raw_features'], 'classes': ['collapse']}),
    ]
    actions = ['mark_critical', 'mark_high', 'mark_medium', 'mark_low']

    @admin.display(description='Severity', ordering='severity')
    def sev(self, obj):
        return severity_badge(obj.severity)

    @admin.display(description='Confidence', ordering='probability')
    def prob(self, obj):
        return pct(obj.probability * 100)

    @admin.display(description='Source IP', ordering='source_ip')
    def src(self, obj):
        return mono(obj.source_ip)

    @admin.display(description='Destination IP', ordering='destination_ip')
    def dst(self, obj):
        return mono(obj.destination_ip)

    def _set_severity(self, request, queryset, level):
        n = queryset.update(severity=level)
        self.message_user(request, f"{n} log(s) set to {level.capitalize()}.", messages.SUCCESS)

    @admin.action(description='Set severity of selected logs to Critical')
    def mark_critical(self, request, queryset):
        self._set_severity(request, queryset, 'critical')

    @admin.action(description='Set severity of selected logs to High')
    def mark_high(self, request, queryset):
        self._set_severity(request, queryset, 'high')

    @admin.action(description='Set severity of selected logs to Medium')
    def mark_medium(self, request, queryset):
        self._set_severity(request, queryset, 'medium')

    @admin.action(description='Set severity of selected logs to Low')
    def mark_low(self, request, queryset):
        self._set_severity(request, queryset, 'low')


# ---------------------------------------------------------------------------
# Model performance
# ---------------------------------------------------------------------------
@admin.register(ModelPerformance)
class ModelPerformanceAdmin(FSModelAdmin):
    fs_subtitle = "Accuracy, precision, recall and confusion matrix per round"
    list_display = ['federated_round', 'acc', 'prec', 'rec', 'f1',
                    'true_positives', 'true_negatives', 'false_positives', 'false_negatives', 'created_at']
    list_select_related = ['federated_round']
    autocomplete_fields = ['federated_round']
    search_fields = ['federated_round__round_number']
    ordering = ['-federated_round__round_number']
    readonly_fields = ['created_at']

    @admin.display(description='Accuracy', ordering='accuracy')
    def acc(self, obj):
        return pct(obj.accuracy)

    @admin.display(description='Precision', ordering='precision')
    def prec(self, obj):
        return pct(obj.precision)

    @admin.display(description='Recall', ordering='recall')
    def rec(self, obj):
        return pct(obj.recall)

    @admin.display(description='F1 score', ordering='f1_score')
    def f1(self, obj):
        return pct(obj.f1_score)


# ---------------------------------------------------------------------------
# Training sessions
# ---------------------------------------------------------------------------
_SESSION_COLORS = {'pending': 'orange', 'running': 'blue', 'completed': 'green', 'failed': 'red'}


@admin.register(TrainingSession)
class TrainingSessionAdmin(FSModelAdmin):
    fs_subtitle = "Add a session with status Pending to start federated training"
    list_display = ['id', 'status_badge', 'total_rounds', 'current_round', 'started_at', 'completed_at']
    list_display_links = ['id', 'status_badge']
    list_filter = ['status', 'started_at']
    ordering = ['-started_at']
    filter_horizontal = ['participating_clients']
    date_hierarchy = 'started_at'

    @admin.display(description='Status', ordering='status')
    def status_badge(self, obj):
        return format_html('<span class="fs-badge fs-badge-{}">{}</span>',
                           _SESSION_COLORS.get(obj.status, 'blue'), obj.get_status_display())

    def get_changeform_initial_data(self, request):
        # A new session saved with status "Pending" runs federated training straight away.
        return {'status': 'pending', 'total_rounds': 5}


# ---------------------------------------------------------------------------
# Users & groups: Django's own admin, with FedSecure page titles
# ---------------------------------------------------------------------------
from django.contrib.auth.admin import GroupAdmin, UserAdmin  # noqa: E402
from django.contrib.auth.models import Group, User  # noqa: E402


class FSUserAdmin(FSTitleMixin, UserAdmin):
    fs_subtitle = "Analyst and client accounts (admin accounts are hidden here)"
    list_display = ['username', 'email', 'role', 'is_active', 'last_login', 'date_joined']
    list_filter = ['is_active', 'groups']

    # The website admin (superuser) accounts are hidden from this list and cannot
    # be opened, edited or deleted here. Change your own password with
    # "Change Password" in the top bar instead.
    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_superuser=False)

    def _is_admin_account(self, obj):
        return obj is not None and obj.is_superuser

    def has_view_permission(self, request, obj=None):
        return not self._is_admin_account(obj) and super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return not self._is_admin_account(obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return not self._is_admin_account(obj) and super().has_delete_permission(request, obj)

    @admin.display(description='Role', ordering='is_superuser')
    def role(self, obj):
        if obj.is_superuser:
            return format_html('<span class="fs-badge fs-badge-purple">Admin</span>')
        return format_html('<span class="fs-badge fs-badge-blue">Analyst</span>')


class FSGroupAdmin(FSTitleMixin, GroupAdmin):
    fs_subtitle = "Permission groups"


admin.site.unregister(User)
admin.site.register(User, FSUserAdmin)
admin.site.unregister(Group)
admin.site.register(Group, FSGroupAdmin)
