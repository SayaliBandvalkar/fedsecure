from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.views.decorators.cache import never_cache
from django.db.models import Count, Avg
from .models import ClientNode, FederatedRound, AttackLog, ModelPerformance, TrainingSession
from .federated import run_federated_simulation, predict_attack
import json
import random
from datetime import timedelta


def to_js(value):
    """
    JSON-encode a value for embedding inside a <script> block with |safe.
    Escapes <, > and & so user-supplied text (e.g. a client name containing
    "</script>") cannot break out of the script and run as code.
    """
    return (json.dumps(value)
            .replace('<', '\\u003c')
            .replace('>', '\\u003e')
            .replace('&', '\\u0026'))


@never_cache
def login_view(request):
    # One login page for everyone:
    #   - the website admin (superuser) goes to the Admin Panel,
    #   - analysts / clients go to the dashboard (view-only).
    if request.user.is_authenticated:
        return redirect(_home_for(request.user, request.GET.get('next')))

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)

        if user is None:
            messages.error(request, 'Invalid credentials. Please try again.')
        else:
            login(request, user)
            return redirect(_home_for(user, request.POST.get('next') or request.GET.get('next')))

    return render(request, 'core/login.html', {'demo_login': _demo_login(),
                                               'next': request.GET.get('next', '')})


def _home_for(user, next_url=None):
    """Where to send a user after login: a safe ?next= page, else their home page."""
    from django.utils.http import url_has_allowed_host_and_scheme
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts=None) and next_url.startswith('/'):
        # Only the admin may be sent into the admin panel.
        if user.is_superuser or not next_url.startswith('/admin/'):
            return next_url
    return '/admin/' if user.is_superuser else '/dashboard/'


def admin_only(view):
    """Analysts / clients are view-only: only the admin may change data."""
    from functools import wraps

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_superuser:
            msg = 'View-only account: only the admin can make changes.'
            return JsonResponse({'success': False, 'status': 'error', 'error': msg, 'message': msg},
                                status=403)
        return view(request, *args, **kwargs)
    return wrapped


def _demo_login():
    """
    Analyst login shown in the "Demo Credentials" box on the login page.
    Shown on your own computer (DEBUG=True), or on a live site only when
    SHOW_DEMO_LOGIN=True, so visitors can try the app. Never shows admin details.
    """
    import os
    from django.conf import settings
    if not (settings.DEBUG or os.environ.get('SHOW_DEMO_LOGIN', 'False') == 'True'):
        return None
    password = os.environ.get('ANALYST_PASSWORD', '').strip() or ('analyst123' if settings.DEBUG else '')
    if not password:
        return None
    return {'username': os.environ.get('ANALYST_USERNAME', 'analyst').strip() or 'analyst',
            'password': password}


def logout_view(request):
    logout(request)
    response = redirect('login')
    add_never_cache_headers(response)
    return response


@login_required
def dashboard(request):
    clients = ClientNode.objects.all()
    total_clients = clients.filter(status='active').count()
    total_attacks = AttackLog.objects.exclude(attack_type='Normal').count()
    latest_round = FederatedRound.objects.order_by('-round_number').first()
    current_round = latest_round.round_number if latest_round else 0
    global_accuracy = latest_round.global_accuracy if latest_round else 0

    # Chart data
    attack_type_data = {}
    for at in ['DoS', 'Port Scan', 'Brute Force', 'Botnet', 'SQL Injection', 'XSS']:
        attack_type_data[at] = AttackLog.objects.filter(attack_type=at).count()

    # Last 7 days trend
    dates = []
    counts = []
    for i in range(6, -1, -1):
        d = timezone.now().date() - timedelta(days=i)
        c = AttackLog.objects.filter(detected_at__date=d).exclude(attack_type='Normal').count()
        dates.append(d.strftime('%b %d'))
        counts.append(c)

    # Round accuracy data
    rounds = FederatedRound.objects.order_by('round_number')
    round_labels = [f"R{r.round_number}" for r in rounds]
    round_accuracies = [r.global_accuracy for r in rounds]

    # Client comparison
    client_names = [c.name for c in clients]
    client_accuracies = [c.local_accuracy for c in clients]

    # Live alerts (recent 5)
    recent_alerts = AttackLog.objects.exclude(attack_type='Normal').select_related('client')[:5]

    context = {
        'total_clients': total_clients,
        'total_attacks': total_attacks,
        'current_round': current_round,
        'global_accuracy': round(global_accuracy, 1),
        'recent_alerts': recent_alerts,
        'attack_type_data': to_js(attack_type_data),
        'trend_dates': to_js(dates),
        'trend_counts': to_js(counts),
        'round_labels': to_js(round_labels),
        'round_accuracies': to_js(round_accuracies),
        'client_names': to_js(client_names),
        'client_accuracies': to_js(client_accuracies),
        'active_page': 'dashboard',
    }
    return render(request, 'core/dashboard.html', context)


@login_required
def clients(request):
    all_clients = ClientNode.objects.all().order_by('id')
    context = {
        'clients': all_clients,
        'active_page': 'clients',
    }
    return render(request, 'core/clients.html', context)


@login_required
def federated_training(request):
    rounds = FederatedRound.objects.all().order_by('round_number')
    sessions = TrainingSession.objects.all().order_by('-started_at')[:5]
    all_clients = ClientNode.objects.all()

    round_labels = [f"Round {r.round_number}" for r in rounds]
    round_accuracies = [r.global_accuracy for r in rounds]
    round_precision = [r.precision for r in rounds]
    round_recall = [r.recall for r in rounds]

    context = {
        'rounds': rounds,
        'sessions': sessions,
        'all_clients': all_clients,
        'round_labels': to_js(round_labels),
        'round_accuracies': to_js(round_accuracies),
        'round_precision': to_js(round_precision),
        'round_recall': to_js(round_recall),
        'active_page': 'training',
    }
    return render(request, 'core/federated_training.html', context)


@login_required
def intrusion_detection(request):
    prediction = None
    if request.method == 'POST':
        # Manual input
        features = {
            'duration': request.POST.get('duration', 0),
            'bytes': request.POST.get('bytes', 0),
            'packets': request.POST.get('packets', 0),
            'protocol': request.POST.get('protocol', 'TCP'),
            'port': request.POST.get('port', 80),
            'flags': request.POST.get('flags', 0),
        }
        csv_file = request.FILES.get('csv_file')
        if csv_file:
            try:
                content = csv_file.read().decode('utf-8-sig')
            except UnicodeDecodeError:
                messages.error(request, 'Could not read the CSV file. Please upload a UTF-8 encoded .csv file.')
                return render(request, 'core/intrusion_detection.html', {'prediction': None, 'active_page': 'detection'})
            lines = content.strip().splitlines()
            if len(lines) < 2:
                messages.error(request, 'The CSV file needs a header row and at least one data row.')
                return render(request, 'core/intrusion_detection.html', {'prediction': None, 'active_page': 'detection'})
            headers = lines[0].split(',')
            vals = lines[1].split(',')
            for h, v in zip(headers, vals):
                features[h.strip()] = v.strip()

        prediction = predict_attack(features)

    context = {
        'prediction': prediction,
        'active_page': 'detection',
    }
    return render(request, 'core/intrusion_detection.html', context)


@login_required
def attack_logs(request):
    logs = AttackLog.objects.select_related('client').order_by('-detected_at')
    severity_filter = request.GET.get('severity', '')
    type_filter = request.GET.get('type', '')
    client_filter = request.GET.get('client', '')

    if severity_filter:
        logs = logs.filter(severity=severity_filter)
    if type_filter:
        logs = logs.filter(attack_type=type_filter)
    if client_filter:
        # Ignore a non-numeric client id in the URL (e.g. ?client=abc)
        # instead of crashing with a 500 error.
        if client_filter.isdigit():
            logs = logs.filter(client__id=int(client_filter))
        else:
            client_filter = ''

    all_clients = ClientNode.objects.all()
    context = {
        'logs': logs[:200],
        'all_clients': all_clients,
        'severity_filter': severity_filter,
        'type_filter': type_filter,
        'client_filter': client_filter,
        'active_page': 'logs',
    }
    return render(request, 'core/attack_logs.html', context)


@login_required
def performance(request):
    latest_round = FederatedRound.objects.order_by('-round_number').first()
    perf = None
    if latest_round:
        perf = ModelPerformance.objects.filter(federated_round=latest_round).first()

    rounds = FederatedRound.objects.order_by('round_number')
    round_labels = [f"R{r.round_number}" for r in rounds]
    round_accuracies = [r.global_accuracy for r in rounds]
    round_f1 = [r.f1_score for r in rounds]

    # Confusion matrix data from latest
    cm_data = [[85, 5], [3, 92]]
    if perf and perf.confusion_matrix:
        try:
            cm_data = json.loads(perf.confusion_matrix)
        except (ValueError, TypeError):
            pass

    context = {
        'perf': perf,
        'latest_round': latest_round,
        'round_labels': to_js(round_labels),
        'round_accuracies': to_js(round_accuracies),
        'round_f1': to_js(round_f1),
        'cm_data': to_js(cm_data),
        'active_page': 'performance',
    }
    return render(request, 'core/performance.html', context)


# ---- API Endpoints ----

@login_required
@require_POST
@admin_only
def api_run_training(request):
    try:
        data = json.loads(request.body)
        rounds = int(data.get('rounds', 5))
        rounds = min(max(rounds, 1), 20)

        # Created as 'running' so the post_save signal doesn't start a second run
        session = TrainingSession.objects.create(
            status='running',
            total_rounds=rounds,
            current_round=0
        )

        result = run_federated_simulation(rounds, session.id)

        return JsonResponse({'status': 'success', 'result': result})

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@login_required
def api_dashboard_stats(request):
    total_clients = ClientNode.objects.filter(status='active').count()
    total_attacks = AttackLog.objects.exclude(attack_type='Normal').count()
    latest_round = FederatedRound.objects.order_by('-round_number').first()
    current_round = latest_round.round_number if latest_round else 0
    global_accuracy = latest_round.global_accuracy if latest_round else 0

    recent = AttackLog.objects.exclude(attack_type='Normal').select_related('client').order_by('-detected_at')[:5]
    alerts = [{'client': a.client.name, 'type': a.attack_type, 'severity': a.severity, 'time': a.detected_at.strftime('%H:%M:%S')} for a in recent]

    return JsonResponse({
        'total_clients': total_clients,
        'total_attacks': total_attacks,
        'current_round': current_round,
        'global_accuracy': round(global_accuracy, 1),
        'alerts': alerts,
    })


@login_required
@require_POST
@admin_only
def api_add_client(request):
    try:
        data = json.loads(request.body)
        # Fall back to defaults when the name or IP is missing or left blank.
        name = str(data.get('name') or '').strip()[:100] or f'Client {ClientNode.objects.count()+1}'
        ip = str(data.get('ip') or '').strip()[:50] or '192.168.1.1'
        client = ClientNode.objects.create(
            name=name,
            ip_address=ip,
            local_samples=random.randint(3000, 8000),
            local_accuracy=round(random.uniform(88, 97), 1),
            status='active',
        )
        return JsonResponse({'status': 'success', 'id': client.id, 'name': client.name})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@login_required
@require_POST
@admin_only
def api_simulate_attack(request):
    """Simulate a random attack on a random client"""
    clients = ClientNode.objects.filter(status='active')
    if not clients.exists():
        return JsonResponse({'status': 'error', 'message': 'No active clients'}, status=400)

    client = random.choice(list(clients))
    attack_types = ['DoS', 'Port Scan', 'Brute Force', 'Botnet', 'SQL Injection']
    severities = ['low', 'medium', 'high', 'critical']
    protocols = ['TCP', 'UDP', 'ICMP', 'HTTP']

    attack = AttackLog.objects.create(
        client=client,
        attack_type=random.choice(attack_types),
        severity=random.choice(severities),
        probability=round(random.uniform(0.75, 0.99), 2),
        source_ip=f"192.168.{random.randint(1,254)}.{random.randint(1,254)}",
        destination_ip=f"10.0.{random.randint(0,10)}.{random.randint(1,50)}",
        protocol=random.choice(protocols),
        bytes_transferred=random.randint(500, 100000),
        duration=round(random.uniform(0.1, 30.0), 2),
    )
    return JsonResponse({
        'status': 'success',
        'attack': {
            'client': client.name,
            'type': attack.attack_type,
            'severity': attack.severity,
            'time': attack.detected_at.strftime('%H:%M:%S'),
        }
    })
