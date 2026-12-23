from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse

def health_check(request):
    return HttpResponse("OK", status=200)

def root_view(request):
    html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>SkillProof API — Status</title>
    <style>
        *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
        :root {
            --bg: #070709;
            --surface: rgba(18, 18, 22, 0.82);
            --border: rgba(255, 255, 255, 0.08);
            --border-hover: rgba(16, 185, 129, 0.45);
            --text: #f4f4f5;
            --muted: #a1a1aa;
            --dim: #71717a;
            --accent: #10b981;
            --accent-glow: rgba(16, 185, 129, 0.25);
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", system-ui, sans-serif;
            background: var(--bg);
            color: var(--text);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 2rem 1.25rem;
            overflow-x: hidden;
            position: relative;
        }
        /* Subtle animated background grid & aurora glows */
        .bg-grid {
            position: fixed;
            inset: 0;
            background-image:
                linear-gradient(rgba(255,255,255,0.03) 1px, transparent 1px),
                linear-gradient(90deg, rgba(255,255,255,0.03) 1px, transparent 1px);
            background-size: 48px 48px;
            mask-image: radial-gradient(ellipse 65% 60% at 50% 50%, #000 30%, transparent 100%);
            -webkit-mask-image: radial-gradient(ellipse 65% 60% at 50% 50%, #000 30%, transparent 100%);
            pointer-events: none;
            z-index: 0;
        }
        .orb {
            position: fixed;
            border-radius: 50%;
            filter: blur(110px);
            pointer-events: none;
            z-index: 0;
            animation: drift 14s ease-in-out infinite alternate;
        }
        .orb-1 {
            width: 420px; height: 420px;
            background: rgba(16, 185, 129, 0.14);
            top: -120px; left: 10%;
        }
        .orb-2 {
            width: 360px; height: 360px;
            background: rgba(59, 130, 246, 0.10);
            bottom: -100px; right: 12%;
            animation-delay: -7s;
        }
        @keyframes drift {
            0% { transform: translate(0, 0) scale(1); }
            100% { transform: translate(35px, 25px) scale(1.08); }
        }
        @keyframes fadeUp {
            from { opacity: 0; transform: translateY(18px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @keyframes pulseRing {
            0% { transform: scale(0.95); opacity: 0.9; }
            70% { transform: scale(2.1); opacity: 0; }
            100% { transform: scale(2.1); opacity: 0; }
        }
        @keyframes shimmer {
            0% { background-position: -200% 0; }
            100% { background-position: 200% 0; }
        }
        .container {
            position: relative;
            z-index: 1;
            width: 100%;
            max-width: 760px;
            animation: fadeUp 0.65s cubic-bezier(0.16, 1, 0.3, 1) both;
        }
        .card {
            background: var(--surface);
            backdrop-filter: blur(22px);
            -webkit-backdrop-filter: blur(22px);
            border: 1px solid var(--border);
            border-radius: 24px;
            padding: 2.5rem;
            box-shadow: 0 25px 60px -15px rgba(0,0,0,0.7), inset 0 1px 0 rgba(255,255,255,0.06);
        }
        .topbar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
            margin-bottom: 2rem;
        }
        .brand {
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }
        .logo {
            width: 40px; height: 40px;
            border-radius: 12px;
            background: #ffffff;
            color: #070709;
            font-weight: 800;
            font-size: 1.15rem;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 4px 18px rgba(255,255,255,0.12);
        }
        .brand-name { font-weight: 700; font-size: 1.05rem; letter-spacing: -0.02em; }
        .brand-sub { font-size: 0.72rem; color: var(--dim); font-family: ui-monospace, SFMono-Regular, monospace; text-transform: uppercase; letter-spacing: 0.1em; }
        .status-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.55rem;
            padding: 0.45rem 0.9rem;
            border-radius: 999px;
            background: rgba(16, 185, 129, 0.1);
            border: 1px solid rgba(16, 185, 129, 0.28);
            color: #34d399;
            font-family: ui-monospace, SFMono-Regular, monospace;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }
        .dot-wrap { position: relative; width: 9px; height: 9px; display: inline-flex; align-items: center; justify-content: center; }
        .dot-core { width: 8px; height: 8px; border-radius: 50%; background: var(--accent); position: relative; z-index: 1; }
        .dot-ping { position: absolute; width: 8px; height: 8px; border-radius: 50%; background: var(--accent); animation: pulseRing 2s cubic-bezier(0, 0, 0.2, 1) infinite; }
        h1 {
            font-size: clamp(1.9rem, 4vw, 2.5rem);
            font-weight: 750;
            letter-spacing: -0.035em;
            line-height: 1.15;
            margin-bottom: 0.75rem;
            background: linear-gradient(110deg, #ffffff 30%, #a1a1aa 50%, #ffffff 70%);
            background-size: 200% auto;
            -webkit-background-clip: text;
            background-clip: text;
            color: transparent;
            animation: shimmer 7s linear infinite;
        }
        .subtitle {
            color: var(--muted);
            font-size: 0.98rem;
            line-height: 1.6;
            max-width: 58ch;
            margin-bottom: 2rem;
        }
        .metrics {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.85rem;
            margin-bottom: 2rem;
        }
        .metric {
            background: rgba(255,255,255,0.025);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 1rem 1.1rem;
            transition: border-color 0.2s, transform 0.2s;
        }
        .metric:hover { border-color: var(--border-hover); transform: translateY(-2px); }
        .metric-label { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--dim); margin-bottom: 0.35rem; }
        .metric-value { font-size: 1.05rem; font-weight: 650; color: #fff; font-family: ui-monospace, SFMono-Regular, monospace; }
        .metric-value.green { color: #34d399; }
        .section-title {
            font-family: ui-monospace, SFMono-Regular, monospace;
            font-size: 0.7rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            color: var(--dim);
            margin-bottom: 0.8rem;
        }
        .endpoints {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.65rem;
            margin-bottom: 2rem;
        }
        .ep {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.72rem 0.95rem;
            border-radius: 12px;
            background: rgba(255,255,255,0.02);
            border: 1px solid var(--border);
            text-decoration: none;
            color: var(--text);
            transition: all 0.2s ease;
            font-size: 0.85rem;
        }
        .ep:hover {
            border-color: var(--border-hover);
            background: rgba(16, 185, 129, 0.05);
            transform: translateX(2px);
        }
        .ep-path { font-family: ui-monospace, SFMono-Regular, monospace; color: #e4e4e7; font-size: 0.8rem; }
        .ep-tag { font-size: 0.7rem; color: var(--dim); }
        .actions {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.85rem;
            padding-top: 1.5rem;
            border-top: 1px solid var(--border);
        }
        .btn-group { display: flex; gap: 0.7rem; flex-wrap: wrap; }
        .btn {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            padding: 0.65rem 1.15rem;
            border-radius: 10px;
            font-size: 0.85rem;
            font-weight: 600;
            text-decoration: none;
            cursor: pointer;
            border: 1px solid transparent;
            transition: all 0.2s ease;
            font-family: inherit;
        }
        .btn-primary {
            background: var(--accent);
            color: #052e16;
            box-shadow: 0 6px 22px var(--accent-glow);
        }
        .btn-primary:hover { background: #34d399; transform: translateY(-1px); }
        .btn-secondary {
            background: rgba(255,255,255,0.04);
            border-color: var(--border);
            color: var(--text);
        }
        .btn-secondary:hover { border-color: rgba(255,255,255,0.22); background: rgba(255,255,255,0.08); }
        .footer-note { font-size: 0.75rem; color: var(--dim); font-family: ui-monospace, SFMono-Regular, monospace; }
        @media (max-width: 640px) {
            .card { padding: 1.6rem; }
            .metrics { grid-template-columns: 1fr; }
            .endpoints { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>
    <div class="bg-grid"></div>
    <div class="orb orb-1"></div>
    <div class="orb orb-2"></div>

    <main class="container">
        <section class="card">
            <div class="topbar">
                <div class="brand">
                    <div class="logo">S</div>
                    <div>
                        <div class="brand-name">SkillProof Backend</div>
                        <div class="brand-sub">Django REST · AI Verification API</div>
                    </div>
                </div>
                <div class="status-pill">
                    <span class="dot-wrap">
                        <span class="dot-ping"></span>
                        <span class="dot-core"></span>
                    </span>
                    All Systems Operational
                </div>
            </div>

            <h1>SkillProof API Engine</h1>
            <p class="subtitle">
                Core backend powering OAuth authentication, skill assessments, HMAC-signed badges, resume parsing, job matching, and AI career guidance.
            </p>

            <div class="metrics">
                <div class="metric">
                    <div class="metric-label">Status</div>
                    <div class="metric-value green" id="health-status">200 OK</div>
                </div>
                <div class="metric">
                    <div class="metric-label">API Latency</div>
                    <div class="metric-value" id="latency">measuring...</div>
                </div>
                <div class="metric">
                    <div class="metric-label">Auth Providers</div>
                    <div class="metric-value">JWT · OAuth</div>
                </div>
            </div>

            <div class="section-title">Primary Endpoints</div>
            <div class="endpoints">
                <a class="ep" href="/api/health/">
                    <span class="ep-path">/api/health/</span>
                    <span class="ep-tag">Health</span>
                </a>
                <a class="ep" href="/api/auth/oauth/config/">
                    <span class="ep-path">/api/auth/oauth/config/</span>
                    <span class="ep-tag">OAuth</span>
                </a>
                <a class="ep" href="/api/skills/">
                    <span class="ep-path">/api/skills/</span>
                    <span class="ep-tag">Assessments</span>
                </a>
                <a class="ep" href="/api/jobs/">
                    <span class="ep-path">/api/jobs/</span>
                    <span class="ep-tag">Jobs</span>
                </a>
                <a class="ep" href="/api/badges/">
                    <span class="ep-path">/api/badges/</span>
                    <span class="ep-tag">Badges</span>
                </a>
                <a class="ep" href="/admin/">
                    <span class="ep-path">/admin/</span>
                    <span class="ep-tag">Admin</span>
                </a>
            </div>

            <div class="actions">
                <div class="btn-group">
                    <a class="btn btn-primary" href="https://skillproof-eight.vercel.app" target="_blank" rel="noopener noreferrer">
                        Open SkillProof App &rarr;
                    </a>
                    <button class="btn btn-secondary" type="button" id="ping-btn">
                        Ping Health
                    </button>
                </div>
                <div class="footer-note">v1 · REST JSON · HTTPS</div>
            </div>
        </section>
    </main>

    <script>
        async function checkHealth() {
            const statusEl = document.getElementById('health-status');
            const latencyEl = document.getElementById('latency');
            const start = performance.now();
            try {
                const res = await fetch('/api/health/', { cache: 'no-store' });
                const ms = Math.round(performance.now() - start);
                if (res.ok) {
                    statusEl.textContent = res.status + ' OK';
                    statusEl.style.color = '#34d399';
                    latencyEl.textContent = ms + ' ms';
                } else {
                    statusEl.textContent = res.status + ' ERR';
                    statusEl.style.color = '#f87171';
                    latencyEl.textContent = ms + ' ms';
                }
            } catch (err) {
                statusEl.textContent = 'OFFLINE';
                statusEl.style.color = '#f87171';
                latencyEl.textContent = '--';
            }
        }
        document.getElementById('ping-btn').addEventListener('click', checkHealth);
        checkHealth();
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
