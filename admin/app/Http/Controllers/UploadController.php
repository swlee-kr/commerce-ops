<?php

namespace App\Http\Controllers;

use Illuminate\Http\RedirectResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;
use Illuminate\View\View;

/**
 * 광고 리포트·통장 입금 내역 업로드. 파일은 Python 수집기가 읽는 inbox 폴더에 저장되고,
 * 다음 파이프라인 실행 때 반영된 뒤 processed/ 로 옮겨집니다.
 */
class UploadController extends Controller
{
    public const TYPES = [
        'ads' => ['label' => '광고 리포트', 'columns' => '날짜, 매체, 상품코드, 광고비, 클릭수, 전환수, 전환매출액'],
        'bank' => ['label' => '통장 입금 내역', 'columns' => '거래일자, 입금자명, 입금액, 적요'],
    ];

    public function create(): View
    {
        $inbox = config('app.inbox_dir');
        $pending = [];
        foreach (array_keys(self::TYPES) as $type) {
            $pending[$type] = array_map('basename', glob("$inbox/$type/*.{csv,xlsx}", GLOB_BRACE) ?: []);
        }
        $jobs = DB::table('job_runs')->where('job', 'ingest_files')->orderByDesc('id')->limit(5)->get();

        return view('upload', ['types' => self::TYPES, 'pending' => $pending, 'jobs' => $jobs]);
    }

    public function store(Request $request): RedirectResponse
    {
        $data = $request->validate([
            'type' => 'required|in:'.implode(',', array_keys(self::TYPES)),
            'file' => 'required|file|max:10240|mimes:csv,txt,xlsx',
        ]);
        // 통장 입금 내역은 정산 대조 결과를 바꾸므로 누가 올렸는지 남깁니다.
        Log::info('inbox upload', ['type' => $data['type'], 'by' => $request->attributes->get('admin_user'),
            'original' => mb_substr($data['file']->getClientOriginalName(), 0, 120), 'ip' => $request->ip()]);
        $file = $data['file'];
        $ext = strtolower($file->getClientOriginalExtension()) === 'xlsx' ? 'xlsx' : 'csv';
        $name = $data['type'].'_upload_'.now()->format('Ymd_His').'.'.$ext;
        $dir = config('app.inbox_dir').'/'.$data['type'];
        if (! is_dir($dir)) {
            mkdir($dir, 0775, true);
        }
        $file->move($dir, $name);

        return back()->with('ok', "{$name} 업로드 완료. 다음 수집 때 반영됩니다.");
    }
}
