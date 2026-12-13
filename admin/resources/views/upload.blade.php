@extends('layouts.app')
@section('title', '파일 업로드')
@php use App\Support\Labels as L; @endphp
@section('content')
    <h1>파일 업로드</h1>
    <p class="sub">API로 받기 어려운 광고 리포트와 통장 입금 내역을 CSV 또는 엑셀(xlsx)로 올립니다. 다음 수집 때 반영됩니다.</p>
    <div class="grid g2">
        @foreach ($types as $type => $t)
            <div class="card">
                <h2>{{ $t['label'] }}</h2>
                <p class="muted small">필수 컬럼: {{ $t['columns'] }}</p>
                <form method="post" action="{{ route('upload.store') }}" enctype="multipart/form-data" class="filters">
                    @csrf
                    <input type="hidden" name="type" value="{{ $type }}">
                    <input type="file" name="file" accept=".csv,.xlsx" required>
                    <button class="primary">업로드</button>
                </form>
                <p class="small muted">반영 대기: {{ count($pending[$type]) ? implode(', ', $pending[$type]) : '없음' }}</p>
            </div>
        @endforeach
    </div>
    <div class="card" style="margin-top:16px">
        <h2>최근 파일 반영 기록</h2>
        <table>
            <tr><th>시작</th><th>상태</th><th class="num">반영 건수</th><th>메시지</th></tr>
            @forelse ($jobs as $j)
                <tr><td>{{ $j->started_at }}</td>
                    <td><span class="tag {{ $j->status === 'success' ? 't-green' : 't-red' }}">{{ L::get(L::JOB_STATUS, $j->status) }}</span></td>
                    <td class="num">{{ $j->row_count ?? '-' }}</td><td class="small">{{ $j->message }}</td></tr>
            @empty
                <tr><td colspan="4" class="empty">기록 없음</td></tr>
            @endforelse
        </table>
    </div>
@endsection
