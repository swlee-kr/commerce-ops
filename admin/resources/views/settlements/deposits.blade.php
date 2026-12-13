@extends('layouts.app')
@section('title', '입금 대조')
@php use App\Support\Labels as L; @endphp
@section('content')
    <h1>입금 대조</h1>
    <p class="sub">판매처가 정산한 합계와 통장에 실제 들어온 금액을 정산일 단위로 비교합니다.</p>
    <div class="card" style="padding:0">
        <table>
            <tr><th>정산일</th><th>판매처</th><th class="num">정산 합계</th><th class="num">실입금</th><th class="num">차이</th><th>상태</th></tr>
            @forelse ($rows as $r)
                <tr>
                    <td>{{ $r->settle_date }}</td>
                    <td>{{ L::get(L::CHANNELS, $r->channel) }}</td>
                    <td class="num">{{ L::won($r->settled_total) }}</td>
                    <td class="num">{{ L::won($r->deposited) }}</td>
                    <td class="num {{ ($r->diff ?? 0) < 0 ? 'neg' : '' }}">{{ L::won($r->diff) }}</td>
                    <td><span class="tag {{ $r->status === 'matched' ? 't-green' : 't-red' }}">{{ L::get(L::DEPOSIT_STATUS, $r->status) }}</span></td>
                </tr>
            @empty
                <tr><td colspan="6" class="empty">대조 기록 없음</td></tr>
            @endforelse
        </table>
    </div>
    <div class="pager">@include('partials.pager', ['p' => $rows])</div>
@endsection
