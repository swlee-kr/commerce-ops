@extends('layouts.app')
@section('title', '정산 대조')
@php use App\Support\Labels as L; @endphp
@section('content')
    <h1>정산 대조</h1>
    <p class="sub">우리가 계산한 예상 정산액과 판매처 정산 내역을 주문 단위로 비교합니다. 현재 조건 합계: <b class="neg">{{ L::won((int) $sum) }}</b></p>
    <form class="filters" method="get">
        <select name="status">
            <option value="issues" @selected(request('status', 'issues') === 'issues')>차액 + 미정산</option>
            @foreach (L::RECONCILE_STATUS as $k => $v)
                <option value="{{ $k }}" @selected(request('status') === $k)>{{ $v }}</option>
            @endforeach
            <option value="all" @selected(request('status') === 'all')>전체</option>
        </select>
        <select name="channel">
            <option value="">모든 판매처</option>
            @foreach (L::CHANNELS as $k => $v)
                <option value="{{ $k }}" @selected(request('channel') === $k)>{{ $v }}</option>
            @endforeach
        </select>
        <select name="cause">
            <option value="">모든 원인</option>
            @foreach ($causes as $c)
                <option value="{{ $c }}" @selected(request('cause') === $c)>{{ $c }}</option>
            @endforeach
        </select>
        <input type="month" name="month" value="{{ request('month') }}">
        <input type="search" name="q" value="{{ request('q') }}" placeholder="주문번호·SKU">
        <button>조회</button>
        <a class="btn primary" href="{{ route('settlements.export', request()->query()) }}">엑셀 다운로드</a>
    </form>
    <div class="card" style="padding:0">
        <table>
            <tr><th>판매처</th><th>상품주문번호</th><th>SKU</th><th>주문일</th><th>정산예정</th>
                <th class="num">예상</th><th class="num">실제</th><th class="num">차액</th><th>상태</th><th>원인 / 상세</th></tr>
            @forelse ($rows as $r)
                <tr>
                    <td>{{ L::get(L::CHANNELS, $r->channel) }}</td>
                    <td>{{ $r->item_no }}<div class="muted small">{{ $r->order_no }}</div></td>
                    <td>{{ $r->sku }}</td>
                    <td>{{ $r->order_date }}</td>
                    <td>{{ $r->due_date ?? '-' }}</td>
                    <td class="num">{{ L::won($r->expected) }}</td>
                    <td class="num">{{ L::won($r->settled) }}</td>
                    <td class="num {{ ($r->diff ?? 0) < 0 ? 'neg' : '' }}">{{ L::won($r->diff) }}</td>
                    <td>
                        @php $tone = ['mismatch' => 't-red', 'missing' => 't-red', 'matched' => 't-green'][$r->status] ?? 't-gray'; @endphp
                        <span class="tag {{ $tone }}">{{ L::get(L::RECONCILE_STATUS, $r->status) }}</span>
                    </td>
                    <td>{{ $r->cause ?? '' }}<div class="muted small">{{ $r->detail }}</div></td>
                </tr>
            @empty
                <tr><td colspan="10" class="empty">조건에 맞는 주문이 없습니다.</td></tr>
            @endforelse
        </table>
    </div>
    <div class="pager">@include('partials.pager', ['p' => $rows])</div>
@endsection
