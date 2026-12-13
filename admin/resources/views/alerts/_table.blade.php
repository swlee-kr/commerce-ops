@php use App\Support\Labels as L; @endphp
<table>
    <tr><th>날짜</th><th>SKU</th><th>유형</th><th>내용</th><th>권장 조치</th><th>담당</th><th></th></tr>
    @forelse ($rows as $a)
        <tr>
            <td class="nowrap">{{ $a->alert_date }}</td>
            <td>{{ $a->sku }}<div class="muted small">{{ $a->name }}</div></td>
            <td><span class="tag {{ $a->severity === 'high' ? 't-red' : 't-amber' }}">{{ L::get(L::RULES, $a->rule) }}</span></td>
            <td>{{ $a->message }}</td>
            <td>{{ $a->action }}</td>
            <td class="nowrap">{{ $a->owner }}</td>
            <td>
                @if ($a->status === 'open')
                    <form method="post" action="{{ route('alerts.resolve', $a->id) }}">@csrf<button>처리 완료</button></form>
                @elseif (empty($compact))
                    <form method="post" action="{{ route('alerts.reopen', $a->id) }}">@csrf<button>다시 열기</button></form>
                    <div class="muted small">{{ $a->resolved_at }} {{ $a->resolved_by }}</div>
                @endif
            </td>
        </tr>
    @empty
        <tr><td colspan="7" class="empty">알림 없음</td></tr>
    @endforelse
</table>
