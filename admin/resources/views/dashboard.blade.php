@extends('layouts.app')
@php use App\Support\Labels as L; @endphp
@section('content')
    <h1>오늘 확인할 것</h1>
    <p class="sub">{{ $asOf ? $asOf.' 까지의 데이터 기준' : '아직 파이프라인이 실행되지 않았습니다. python -m app.cli run 을 먼저 실행하세요.' }}</p>

    @php
        $mismatch = $statusCounts['mismatch'] ?? null;
        $missing = $statusCounts['missing'] ?? null;
        $highAlerts = $alerts->where('severity', 'high')->count();
    @endphp
    <div class="grid g4">
        <div class="card kpi">
            <div class="label">정산 차액</div>
            <div class="val">{{ number_format($mismatch->cnt ?? 0) }}건</div>
            <div class="hint neg">{{ L::won((int) ($mismatch->total ?? 0)) }}</div>
        </div>
        <div class="card kpi">
            <div class="label">미정산 (예정일 경과)</div>
            <div class="val">{{ number_format($missing->cnt ?? 0) }}건</div>
            <div class="hint neg">{{ L::won((int) ($missing->total ?? 0)) }}</div>
        </div>
        <div class="card kpi">
            <div class="label">입금 이상</div>
            <div class="val">{{ $deposits->count() }}건</div>
            <div class="hint neg">{{ L::won((int) $deposits->sum('diff')) }}</div>
        </div>
        <div class="card kpi">
            <div class="label">처리 안 된 SKU 알림</div>
            <div class="val">{{ $alerts->count() }}건</div>
            <div class="hint">긴급 {{ $highAlerts }}건</div>
        </div>
    </div>

    <div class="grid g2" style="margin-top:16px">
        <div class="card">
            <h2>정산 차액 원인별</h2>
            @if ($byCause->isEmpty())
                <div class="empty">차액 없음</div>
            @else
            <table>
                <tr><th>원인</th><th class="num">건수</th><th class="num">합계</th></tr>
                @foreach ($byCause as $c)
                    <tr>
                        <td><a href="{{ route('settlements.index', ['cause' => $c->cause]) }}">{{ $c->cause }}</a></td>
                        <td class="num">{{ number_format($c->cnt) }}</td>
                        <td class="num neg">{{ L::won((int) $c->total) }}</td>
                    </tr>
                @endforeach
            </table>
            @endif
        </div>
        <div class="card">
            <h2>입금 이상</h2>
            @if ($deposits->isEmpty())
                <div class="empty">모든 정산금이 정상 입금됨</div>
            @else
            <table>
                <tr><th>정산일</th><th>판매처</th><th>상태</th><th class="num">차이</th></tr>
                @foreach ($deposits as $d)
                    <tr>
                        <td>{{ $d->settle_date }}</td>
                        <td>{{ L::get(L::CHANNELS, $d->channel) }}</td>
                        <td><span class="tag t-red">{{ L::get(L::DEPOSIT_STATUS, $d->status) }}</span></td>
                        <td class="num neg">{{ L::won($d->diff) }}</td>
                    </tr>
                @endforeach
            </table>
            @endif
        </div>
    </div>

    <div class="card" style="margin-top:16px">
        <h2>SKU 알림 <a class="small" href="{{ route('alerts.index') }}">전체 보기</a></h2>
        @include('alerts._table', ['rows' => $alerts, 'compact' => true])
    </div>

    <div class="card" style="margin-top:16px">
        <h2>최근 수집 <a class="small" href="{{ route('jobs.index') }}">로그 보기</a></h2>
        <table>
            <tr><th>작업</th><th>시작</th><th>상태</th><th class="num">건수</th><th>시도</th></tr>
            @forelse ($jobs as $j)
                <tr>
                    <td>{{ $j->job }}</td><td>{{ $j->started_at }}</td>
                    <td><span class="tag {{ $j->status === 'success' ? 't-green' : 't-red' }}">{{ L::get(L::JOB_STATUS, $j->status) }}</span></td>
                    <td class="num">{{ $j->row_count ?? '-' }}</td><td>{{ $j->attempts }}</td>
                </tr>
            @empty
                <tr><td colspan="5" class="empty">실행 기록 없음</td></tr>
            @endforelse
        </table>
    </div>
@endsection
