@extends('layouts.app')
@section('title', 'SKU 알림')
@php use App\Support\Labels as L; @endphp
@section('content')
    <h1>SKU 알림</h1>
    <p class="sub">품절 광고 누수, 재고 부족 임박, ROAS 급락. 조치를 끝내면 '처리 완료'를 눌러 주세요.</p>
    <form class="filters" method="get">
        <select name="status">
            <option value="open" @selected($status === 'open')>처리 전</option>
            <option value="resolved" @selected($status === 'resolved')>처리 완료</option>
            <option value="all" @selected($status === 'all')>전체</option>
        </select>
        <select name="rule">
            <option value="">모든 유형</option>
            @foreach (L::RULES as $k => $v)
                <option value="{{ $k }}" @selected(request('rule') === $k)>{{ $v }}</option>
            @endforeach
        </select>
        <button>적용</button>
    </form>
    <div class="card">@include('alerts._table', ['rows' => $rows])</div>
    <div class="pager">@include('partials.pager', ['p' => $rows])</div>
@endsection
