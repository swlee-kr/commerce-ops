<?php

namespace App\Http\Controllers;

use App\Support\Labels;
use Illuminate\Database\Query\Builder;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\View\View;
use PhpOffice\PhpSpreadsheet\Cell\Coordinate;
use PhpOffice\PhpSpreadsheet\Cell\DataType;
use PhpOffice\PhpSpreadsheet\Spreadsheet;
use PhpOffice\PhpSpreadsheet\Writer\Xlsx;
use Symfony\Component\HttpFoundation\StreamedResponse;

class SettlementController extends Controller
{
    private function filtered(Request $request): Builder
    {
        $q = DB::table('reconcile_results');
        $status = $request->query('status', 'issues');
        if ($status === 'issues') {
            $q->whereIn('status', ['mismatch', 'missing']);
        } elseif (array_key_exists($status, Labels::RECONCILE_STATUS)) {
            $q->where('status', $status);
        }
        if ($channel = $request->query('channel')) {
            $q->where('channel', $channel);
        }
        if ($cause = $request->query('cause')) {
            $q->where('cause', $cause);
        }
        if ($month = $request->query('month')) {  // YYYY-MM
            $q->where('order_date', 'like', $month.'%');
        }
        if ($search = trim((string) $request->query('q'))) {
            $q->where(fn ($w) => $w->where('item_no', 'like', "%$search%")
                ->orWhere('order_no', 'like', "%$search%")->orWhere('sku', 'like', "%$search%"));
        }

        return $q->orderByRaw('abs(coalesce(diff, 0)) desc')->orderByDesc('order_date');
    }

    public function index(Request $request): View
    {
        $rows = $this->filtered($request)->paginate(50)->withQueryString();
        $causes = DB::table('reconcile_results')->whereNotNull('cause')->distinct()->orderBy('cause')->pluck('cause');
        $sum = $this->filtered($request)->sum('diff');

        return view('settlements.index', compact('rows', 'causes', 'sum'));
    }

    public function deposits(): View
    {
        $rows = DB::table('deposit_checks')->orderByDesc('settle_date')->orderBy('channel')->paginate(50);

        return view('settlements.deposits', compact('rows'));
    }

    /** 현재 필터 그대로 정산 대조표를 엑셀로 내려받기. */
    public function export(Request $request): StreamedResponse
    {
        $book = new Spreadsheet;
        $sheet = $book->getActiveSheet();
        $sheet->setTitle('정산대조');
        $sheet->fromArray(['판매처', '주문번호', '상품주문번호', 'SKU', '주문일', '정산예정일', '예상 정산액',
            '실제 정산액', '차액', '상태', '원인', '상세'], null, 'A1');
        $r = 2;
        foreach ($this->filtered($request)->cursor() as $row) {
            $values = [
                Labels::get(Labels::CHANNELS, $row->channel), $row->order_no, $row->item_no, $row->sku,
                $row->order_date, $row->due_date, $row->expected, $row->settled, $row->diff,
                Labels::get(Labels::RECONCILE_STATUS, $row->status), $row->cause, $row->detail,
            ];
            foreach ($values as $i => $value) {
                $cell = Coordinate::stringFromColumnIndex($i + 1).$r;
                if (is_int($value)) {
                    $sheet->setCellValueExplicit($cell, $value, DataType::TYPE_NUMERIC);
                } elseif ($value !== null) {
                    // 판매처·업로드 데이터에서 온 문자열이 '=' 로 시작해도 수식이 되지 않도록 항상 문자열로 기록
                    // (주문번호가 지수 표기로 바뀌는 것도 같이 막힘)
                    $sheet->setCellValueExplicit($cell, (string) $value, DataType::TYPE_STRING);
                }
            }
            $r++;
        }
        $sheet->getStyle("G2:I{$r}")->getNumberFormat()->setFormatCode('#,##0');
        foreach (range('A', 'L') as $col) {
            $sheet->getColumnDimension($col)->setAutoSize(true);
        }
        $sheet->setAutoFilter("A1:L1");
        $sheet->freezePane('A2');

        $name = '정산대조_'.now()->format('Ymd_His').'.xlsx';

        return response()->streamDownload(function () use ($book) {
            (new Xlsx($book))->save('php://output');
        }, $name, ['Content-Type' => 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']);
    }
}
