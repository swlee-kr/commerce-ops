<?php

namespace Tests\Feature;

use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\RateLimiter;
use Illuminate\Support\Facades\Schema;
use PhpOffice\PhpSpreadsheet\Cell\DataType;
use PhpOffice\PhpSpreadsheet\IOFactory;
use Tests\TestCase;

/** 보안 점검에서 고친 것들의 회귀 테스트. 스키마는 Python 쪽이 만들므로 여기서는 필요한 테이블만 흉내 냅니다. */
class SecurityTest extends TestCase
{
    private const PASSWORD = 'test-password-123';

    protected function setUp(): void
    {
        parent::setUp();
        config(['app.admin_user' => 'admin', 'app.admin_password' => self::PASSWORD]);
        RateLimiter::clear('admin-login:127.0.0.1');

        Schema::create('job_runs', function (Blueprint $t) {
            $t->id(); $t->string('job'); $t->date('run_date'); $t->dateTime('started_at');
            $t->dateTime('finished_at')->nullable(); $t->string('status'); $t->integer('row_count')->nullable();
            $t->integer('attempts')->default(1); $t->text('message')->nullable();
        });
        Schema::create('reconcile_results', function (Blueprint $t) {
            $t->id(); foreach (['channel', 'item_no', 'order_no', 'sku', 'status', 'cause', 'detail'] as $c) {
                $t->string($c)->nullable();
            }
            $t->date('order_date'); $t->date('due_date')->nullable(); $t->integer('expected');
            $t->integer('settled')->nullable(); $t->integer('diff')->nullable(); $t->date('checked_on');
        });
    }

    private function auth(string $password = self::PASSWORD): array
    {
        return ['PHP_AUTH_USER' => 'admin', 'PHP_AUTH_PW' => $password];
    }

    public function test_pages_require_login(): void
    {
        $this->get('/upload')->assertStatus(401)->assertHeader('WWW-Authenticate');
        $this->get('/upload', [], $this->auth('wrong'))->assertStatus(401);
        $this->call('GET', '/upload', [], [], [], $this->auth())->assertOk();
    }

    public function test_post_routes_also_require_login(): void
    {
        $this->post('/alerts/1/resolve')->assertStatus(401);
    }

    public function test_fails_closed_without_configured_password(): void
    {
        config(['app.admin_password' => '']);
        $this->call('GET', '/upload', [], [], [], $this->auth(''))->assertStatus(503);
    }

    public function test_accepts_hashed_password(): void
    {
        config(['app.admin_password' => password_hash(self::PASSWORD, PASSWORD_BCRYPT)]);
        $this->call('GET', '/upload', [], [], [], $this->auth())->assertOk();
    }

    public function test_repeated_failures_are_throttled(): void
    {
        for ($i = 0; $i < 10; $i++) {
            $this->call('GET', '/upload', [], [], [], $this->auth('wrong'))->assertStatus(401);
        }
        $this->call('GET', '/upload', [], [], [], $this->auth())->assertStatus(429);
    }

    public function test_security_headers(): void
    {
        $this->call('GET', '/upload', [], [], [], $this->auth())
            ->assertHeader('X-Frame-Options', 'DENY')
            ->assertHeader('X-Content-Type-Options', 'nosniff');
    }

    public function test_export_never_writes_formulas(): void
    {
        DB::table('reconcile_results')->insert([
            'channel' => 'coupang', 'item_no' => '=HYPERLINK("http://example.invalid","x")', 'order_no' => '+1+1',
            'sku' => '@SUM(1)', 'status' => 'mismatch', 'cause' => '=1+1', 'detail' => '-2+3',
            'order_date' => '2026-12-01', 'expected' => 1000, 'settled' => 900, 'diff' => -100,
            'checked_on' => '2026-12-12',
        ]);
        $response = $this->call('GET', '/settlements/export', [], [], [], $this->auth());
        $response->assertOk();
        $path = tempnam(sys_get_temp_dir(), 'xlsx');
        file_put_contents($path, $response->streamedContent());
        $sheet = IOFactory::load($path)->getActiveSheet();
        unlink($path);

        foreach (['B2', 'C2', 'D2', 'K2', 'L2'] as $cell) {
            $this->assertSame(DataType::TYPE_STRING, $sheet->getCell($cell)->getDataType(), $cell);
        }
        $this->assertSame('=HYPERLINK("http://example.invalid","x")', $sheet->getCell('C2')->getValue());
        $this->assertSame(DataType::TYPE_NUMERIC, $sheet->getCell('I2')->getDataType());
    }
}
