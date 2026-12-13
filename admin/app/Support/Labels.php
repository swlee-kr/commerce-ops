<?php

namespace App\Support;

/** DB의 코드값을 화면용 한국어로 바꿉니다. */
class Labels
{
    public const CHANNELS = ['naver' => '네이버', 'coupang' => '쿠팡'];

    public const RECONCILE_STATUS = [
        'mismatch' => '차액',
        'missing' => '미정산',
        'pending' => '정산 대기',
        'matched' => '일치',
    ];

    public const DEPOSIT_STATUS = [
        'matched' => '일치',
        'short' => '덜 들어옴',
        'over' => '더 들어옴',
        'missing' => '미입금',
    ];

    public const RULES = [
        'stockout_ad_leak' => '품절 광고 누수',
        'low_stock' => '재고 부족 임박',
        'roas_drop' => 'ROAS 급락',
    ];

    public const JOB_STATUS = [
        'success' => '성공',
        'failed' => '실패',
        'running' => '실행 중',
        'warning' => '경고',
    ];

    public static function get(array $map, ?string $key): string
    {
        return $key === null ? '-' : ($map[$key] ?? $key);
    }

    public static function won(?int $amount): string
    {
        return $amount === null ? '-' : number_format($amount).'원';
    }
}
