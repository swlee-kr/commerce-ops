<?php

namespace App\Http\Controllers;

use Illuminate\Http\RedirectResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\View\View;

class AlertController extends Controller
{
    public function index(Request $request): View
    {
        $status = $request->query('status', 'open');
        $q = DB::table('sku_alerts')
            ->leftJoin('products', 'products.sku', '=', 'sku_alerts.sku')
            ->select('sku_alerts.*', 'products.name', 'products.category');
        if (in_array($status, ['open', 'resolved'], true)) {
            $q->where('status', $status);
        }
        if ($rule = $request->query('rule')) {
            $q->where('rule', $rule);
        }
        $rows = $q->orderByDesc('alert_date')
            ->orderByRaw("case severity when 'high' then 0 else 1 end")
            ->paginate(50)->withQueryString();

        return view('alerts.index', compact('rows', 'status'));
    }

    /** 담당자가 조치를 끝냈다고 표시. 같은 날 파이프라인을 다시 돌려도 처리 상태는 유지됩니다. */
    public function resolve(Request $request, int $id): RedirectResponse
    {
        DB::table('sku_alerts')->where('id', $id)->update([
            'status' => 'resolved', 'resolved_at' => now(),
            'resolved_by' => $request->attributes->get('admin_user'),
        ]);

        return back()->with('ok', '처리 완료로 표시했습니다.');
    }

    public function reopen(Request $request, int $id): RedirectResponse
    {
        DB::table('sku_alerts')->where('id', $id)->update([
            'status' => 'open', 'resolved_at' => null,
            'resolved_by' => $request->attributes->get('admin_user'),
        ]);

        return back()->with('ok', '다시 열었습니다.');
    }
}
