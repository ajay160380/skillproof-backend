from django.contrib import admin
from django.db import connection
from django.urls import path, include
from django.http import HttpResponse, JsonResponse


def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return JsonResponse({"status": "ok", "database": "ok"}, status=200)
    except Exception:
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)

def root_view(request):
    html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>SkillProof API</title>
    <style>
        *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", system-ui, sans-serif;
            background: #09090b;
            color: #fafafa;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
            -webkit-font-smoothing: antialiased;
            position: relative;
            overflow: hidden;
        }
        .glow {
            position: fixed;
            width: 560px;
            height: 560px;
            border-radius: 50%;
            background: radial-gradient(circle, rgba(16, 185, 129, 0.11) 0%, transparent 65%);
            top: 50%;
            left: 50%;
            transform: translate(-50%, -55%);
            pointer-events: none;
            animation: breathe 8s ease-in-out infinite alternate;
        }
        @keyframes breathe {
            0% { transform: translate(-50%, -55%) scale(0.95); opacity: 0.7; }
            100% { transform: translate(-50%, -55%) scale(1.08); opacity: 1; }
        }
        @keyframes rise {
            from { opacity: 0; transform: translateY(14px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @keyframes ping {
            0% { transform: scale(1); opacity: 0.75; }
            75%, 100% { transform: scale(2.4); opacity: 0; }
        }
        .card {
            position: relative;
            z-index: 1;
            width: 100%;
            max-width: 440px;
            background: rgba(17, 17, 20, 0.85);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 20px;
            padding: 32px;
            box-shadow: 0 24px 60px -20px rgba(0, 0, 0, 0.8);
            animation: rise 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
        }
        .header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 24px;
        }
        .logo {
            width: 34px;
            height: 34px;
            border-radius: 9px;
            background: #fafafa;
            color: #09090b;
            font-weight: 800;
            font-size: 15px;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .status {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-size: 12px;
            font-weight: 500;
            color: #34d399;
            background: rgba(16, 185, 129, 0.09);
            border: 1px solid rgba(16, 185, 129, 0.22);
            padding: 5px 11px;
            border-radius: 999px;
            font-family: ui-monospace, SFMono-Regular, monospace;
        }
        .dot {
            position: relative;
            width: 7px;
            height: 7px;
            display: inline-flex;
        }
        .dot::before {
            content: "";
            position: absolute;
            inset: 0;
            border-radius: 50%;
            background: #10b981;
            animation: ping 2s cubic-bezier(0, 0, 0.2, 1) infinite;
        }
        .dot::after {
            content: "";
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #10b981;
            position: relative;
        }
        h1 {
            font-size: 24px;
            font-weight: 650;
            letter-spacing: -0.03em;
            margin-bottom: 6px;
        }
        .tagline {
            font-size: 14px;
            color: #a1a1aa;
            line-height: 1.5;
            margin-bottom: 24px;
        }
        .list {
            border-top: 1px solid rgba(255, 255, 255, 0.07);
            margin-bottom: 24px;
        }
        .row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 12px 4px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.06);
            text-decoration: none;
            color: #e4e4e7;
            font-size: 13px;
            transition: color 0.18s ease, transform 0.18s ease;
        }
        .row:hover {
            color: #ffffff;
            transform: translateX(3px);
        }
        .row-left {
            display: flex;
            align-items: center;
            gap: 10px;
            font-family: ui-monospace, SFMono-Regular, monospace;
            font-size: 12.5px;
        }
        .row-right {
            font-size: 12px;
            color: #71717a;
            transition: color 0.18s ease;
        }
        .row:hover .row-right { color: #34d399; }
        .actions {
            display: flex;
            gap: 10px;
        }
        .btn {
            flex: 1;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            padding: 10px 14px;
            border-radius: 10px;
            font-size: 13.5px;
            font-weight: 550;
            text-decoration: none;
            cursor: pointer;
            border: 1px solid transparent;
            transition: all 0.18s ease;
            font-family: inherit;
        }
        .btn-primary {
            background: #fafafa;
            color: #09090b;
        }
        .btn-primary:hover {
            background: #e4e4e7;
            transform: translateY(-1px);
        }
        .btn-ghost {
            background: transparent;
            border-color: rgba(255, 255, 255, 0.12);
            color: #d4d4d8;
        }
        .btn-ghost:hover {
            border-color: rgba(255, 255, 255, 0.28);
            color: #ffffff;
        }
    </style>
</head>
<body>
    <div class="glow"></div>

    <main class="card">
        <div class="header">
            <div class="logo">S</div>
            <div class="status" id="status-pill">
                <span class="dot"></span>
                <span id="status-text">Online</span>
            </div>
        </div>

        <h1>SkillProof API</h1>
        <p class="tagline">Simple, secure backend powering verified skill assessments and OAuth sign-in.</p>

        <nav class="list" aria-label="API Endpoints">
            <a class="row" href="/api/health/">
                <span class="row-left">/api/health/</span>
                <span class="row-right">Health &nearr;</span>
            </a>
            <a class="row" href="/api/auth/oauth/config/">
                <span class="row-left">/api/auth/oauth/config/</span>
                <span class="row-right">OAuth &nearr;</span>
            </a>
            <a class="row" href="/api/skills/">
                <span class="row-left">/api/skills/</span>
                <span class="row-right">Skills &nearr;</span>
            </a>
            <a class="row" href="/api/jobs/">
                <span class="row-left">/api/jobs/</span>
                <span class="row-right">Jobs &nearr;</span>
            </a>
            <a class="row" href="/admin/">
                <span class="row-left">/admin/</span>
                <span class="row-right">Admin &nearr;</span>
            </a>
        </nav>

        <div class="actions">
            <a class="btn btn-primary" href="https://skillproof-eight.vercel.app" target="_blank" rel="noopener noreferrer">
                Open App &rarr;
            </a>
            <button class="btn btn-ghost" type="button" id="ping-btn">Check Status</button>
        </div>
    </main>

    <script>
        async function ping() {
            const textEl = document.getElementById('status-text');
            const start = performance.now();
            try {
                const res = await fetch('/api/health/', { cache: 'no-store' });
                const ms = Math.round(performance.now() - start);
                textEl.textContent = res.ok ? `Online · ${ms}ms` : `Error ${res.status}`;
            } catch {
                textEl.textContent = 'Offline';
            }
        }
        document.getElementById('ping-btn').addEventListener('click', ping);
        ping();
    </script>
</body>
</html>
    """
    return HttpResponse(html_content, status=200)

urlpatterns = [
    path('', root_view),
    path('admin/', admin.site.urls),
    path('api/health/', health_check),
    path('api/auth/', include('accounts.urls')),
    path('api/accounts/', include('accounts.urls')),
    path('api/skills/', include('skills.urls')),
    path('api/assessments/', include('assessments.urls')),
    path('api/badges/', include('badges.urls')),
    path('api/marketplace/', include('marketplace.urls')),
    path('api/network/', include('network.urls')),
    path('api/resumes/', include('resumes.urls')),
    path('api/assistant/', include('assistant.urls')),
    path('api/jobs/', include('jobs.urls')),
    path('api/portfolio/', include('portfolio.urls')),
    path('api/messages/', include('messaging.urls')),
    path('api/operations/', include('operations.urls')),
]

from django.conf import settings
from django.conf.urls.static import static

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
