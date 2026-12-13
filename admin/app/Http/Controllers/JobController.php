<?php

namespace App\Http\Controllers;

use Illuminate\Support\Facades\DB;
use Illuminate\View\View;

class JobController extends Controller
{
    public function index(): View
    {
        $rows = DB::table('job_runs')->orderByDesc('id')->paginate(50);
        $collected = DB::table('raw_payloads')
            ->select('channel', 'kind', DB::raw('max(fetched_at) as last_at'), DB::raw('max(row_count) as last_rows'))
            ->groupBy('channel', 'kind')->orderBy('channel')->get();

        return view('jobs', compact('rows', 'collected'));
    }
}
