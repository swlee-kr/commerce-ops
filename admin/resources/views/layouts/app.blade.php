<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>@yield('title', '대시보드') · {{ config('app.name') }}</title>
    <style>
        :root { --bg:#f6f7f9; --card:#fff; --line:#e4e7ec; --text:#1d2939; --muted:#667085; --brand:#2342a8;
                --red:#c4320a; --red-bg:#fef3f2; --amber:#b54708; --amber-bg:#fffaeb; --green:#067647; --green-bg:#ecfdf3; }
        * { box-sizing: border-box; }
        body { margin:0; font-family: -apple-system, "Pretendard", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
               background:var(--bg); color:var(--text); font-size:14px; }
        header { background:#fff; border-bottom:1px solid var(--line); }
        .wrap { max-width:1200px; margin:0 auto; padding:0 24px; }
        nav { display:flex; gap:4px; align-items:center; height:56px; }
        nav .logo { font-weight:700; margin-right:20px; }
        nav a { color:var(--muted); text-decoration:none; padding:8px 12px; border-radius:6px; }
        nav a.on, nav a:hover { color:var(--brand); background:#eef2fc; }
        main { padding:24px 0 48px; }
        h1 { font-size:20px; margin:0 0 4px; } .sub { color:var(--muted); margin:0 0 20px; }
        h2 { font-size:15px; margin:0 0 12px; }
        .grid { display:grid; gap:16px; } .g4 { grid-template-columns:repeat(4,1fr); } .g2 { grid-template-columns:1fr 1fr; }
        @media (max-width: 900px) { .g4, .g2 { grid-template-columns:1fr 1fr; } }
        .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:16px 18px; }
        .kpi .label { color:var(--muted); font-size:13px; } .kpi .val { font-size:24px; font-weight:700; margin-top:4px; }
        .kpi .hint { color:var(--muted); font-size:12px; margin-top:2px; }
        table { width:100%; border-collapse:collapse; }
        th, td { text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }
        th { color:var(--muted); font-weight:500; font-size:12px; background:#fafbfc; }
        td.num, th.num { text-align:right; font-variant-numeric: tabular-nums; }
        .neg { color:var(--red); } .pos { color:var(--green); }
        .tag { display:inline-block; padding:2px 8px; border-radius:99px; font-size:12px; white-space:nowrap; }
        .t-red { background:var(--red-bg); color:var(--red); } .t-amber { background:var(--amber-bg); color:var(--amber); }
        .t-green { background:var(--green-bg); color:var(--green); } .t-gray { background:#f2f4f7; color:var(--muted); }
        form.filters { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; align-items:center; }
        input, select, button, .btn { font:inherit; padding:7px 10px; border:1px solid var(--line); border-radius:6px; background:#fff; color:var(--text); }
        button, .btn { cursor:pointer; text-decoration:none; } .primary { background:var(--brand); border-color:var(--brand); color:#fff; }
        .flash { background:var(--green-bg); color:var(--green); padding:10px 14px; border-radius:8px; margin-bottom:16px; }
        .error { background:var(--red-bg); color:var(--red); padding:10px 14px; border-radius:8px; margin-bottom:16px; }
        .muted { color:var(--muted); } .small { font-size:12px; }
        .pager { margin-top:12px; } .pager nav { height:auto; }
        .pager svg { width:16px; height:16px; }
        .empty { padding:24px; text-align:center; color:var(--muted); }
        button, .btn, .nowrap { white-space:nowrap; }
    </style>
</head>
<body>
<header>
    <div class="wrap">
        <nav>
            <span class="logo">커머스 운영</span>
            <a href="{{ route('dashboard') }}" class="{{ request()->routeIs('dashboard') ? 'on' : '' }}">대시보드</a>
            <a href="{{ route('settlements.index') }}" class="{{ request()->routeIs('settlements.index') ? 'on' : '' }}">정산 대조</a>
            <a href="{{ route('settlements.deposits') }}" class="{{ request()->routeIs('settlements.deposits') ? 'on' : '' }}">입금 대조</a>
            <a href="{{ route('alerts.index') }}" class="{{ request()->routeIs('alerts.*') ? 'on' : '' }}">SKU 알림</a>
            <a href="{{ route('upload.create') }}" class="{{ request()->routeIs('upload.*') ? 'on' : '' }}">파일 업로드</a>
            <a href="{{ route('jobs.index') }}" class="{{ request()->routeIs('jobs.*') ? 'on' : '' }}">수집 로그</a>
        </nav>
    </div>
</header>
<main class="wrap">
    @if (session('ok'))<div class="flash">{{ session('ok') }}</div>@endif
    @if ($errors->any())<div class="error">{{ $errors->first() }}</div>@endif
    @yield('content')
</main>
</body>
</html>
