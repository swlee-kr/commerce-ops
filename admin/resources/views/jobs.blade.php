@extends('layouts.app')
@section('title', '수집 로그')
@php use App\Support\Labels as L; @endphp
@section('content')
    <h1>수집 로그</h1>
    <p class="sub">단계별 실행 결과. 실패하면 자동으로 재시도하고, 그래도 실패하면 리포트 맨 위에 경고가 붙습니다.</p>
    <div class="card" style="margin-bottom:16px">
        <h2>판매처별 마지막 수집</h2>
        <table>
            <tr><th>판매처</th><th>종류</th><th>마지막 수집</th><th class="num">건수</th></tr>
            @foreach ($collected as $c)
                <tr><td>{{ L::get(L::CHANNELS, $c->channel) }}</td><td>{{ $c->kind }}</td><td>{{ $c->last_at }}</td>
                    <td class="num">{{ number_format($c->last_rows) }}</td></tr>
            @endforeach
        </table>
    </div>
    <div class="card" style="padding:0">
        <table>
            <tr><th>#</th><th>작업</th><th>실행일</th><th>시작</th><th>종료</th><th>상태</th><th class="num">건수</th><th>시도</th><th>메시지</th></tr>
            @forelse ($rows as $j)
                <tr>
                    <td>{{ $j->id }}</td><td>{{ $j->job }}</td><td>{{ $j->run_date }}</td>
                    <td class="small">{{ $j->started_at }}</td><td class="small">{{ $j->finished_at }}</td>
                    <td><span class="tag {{ $j->status === 'success' ? 't-green' : 't-red' }}">{{ L::get(L::JOB_STATUS, $j->status) }}</span></td>
                    <td class="num">{{ $j->row_count ?? '-' }}</td><td>{{ $j->attempts }}</td>
                    <td class="small">{{ \Illuminate\Support\Str::limit($j->message, 120) }}</td>
                </tr>
            @empty
                <tr><td colspan="9" class="empty">실행 기록 없음</td></tr>
            @endforelse
        </table>
    </div>
    <div class="pager">@include('partials.pager', ['p' => $rows])</div>
@endsection
