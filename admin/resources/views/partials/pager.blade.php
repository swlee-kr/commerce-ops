@if ($p->hasPages())
    <div class="filters">
        @if ($p->onFirstPage())<span class="btn muted">이전</span>@else<a class="btn" href="{{ $p->previousPageUrl() }}">이전</a>@endif
        <span class="muted">{{ $p->currentPage() }} / {{ $p->lastPage() }} 페이지 · 총 {{ number_format($p->total()) }}건</span>
        @if ($p->hasMorePages())<a class="btn" href="{{ $p->nextPageUrl() }}">다음</a>@else<span class="btn muted">다음</span>@endif
    </div>
@endif
