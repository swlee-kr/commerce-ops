<?php

namespace App\Http\Controllers;

use Illuminate\Support\Facades\DB;
use Illuminate\View\View;

class DashboardController extends Controller
{
    public function index(): View
    {
        $statusCounts = DB::table('reconcile_results')
            ->select('status', DB::raw('count(*) as cnt'), DB::raw('coalesce(sum(diff), 0) as total'))
            ->groupBy('status')->get()->keyBy('status');

        $byCause = DB::table('reconcile_results')
            ->whereIn('status', ['mismatch', 'missing'])
            ->select('cause', DB::raw('count(*) as cnt'), DB::raw('sum(diff) as total'))
            ->groupBy('cause')->orderBy('total')->get();

        $deposits = DB::table('deposit_checks')->where('status', '!=', 'matched')
            ->orderByDesc('settle_date')->get();

        $alerts = DB::table('sku_alerts')
            ->leftJoin('products', 'products.sku', '=', 'sku_alerts.sku')
            ->where('status', 'open')
            ->orderByRaw("case severity when 'high' then 0 else 1 end")
            ->orderByDesc('alert_date')
            ->select('sku_alerts.*', 'products.name')
            ->limit(10)->get();

        $lastRun = DB::table('job_runs')->max('started_at');
        $jobs = DB::table('job_runs')->where('started_at', '>=', $lastRun ? substr($lastRun, 0, 10) : '1970-01-01')
            ->orderByDesc('id')->limit(6)->get();

        $asOf = DB::table('reconcile_results')->max('checked_on');

        return view('dashboard', compact('statusCounts', 'byCause', 'deposits', 'alerts', 'jobs', 'asOf'));
    }
}
